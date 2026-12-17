#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""teamflow.py — Agent Team 本地流程状态机与看板（仅标准库）。

用法:
  python teamflow.py list [--root DIR]
  python teamflow.py start <flow_id> --title "..." [--root DIR]
  python teamflow.py status [run_id] [--json] [--root DIR]
  python teamflow.py advance <run_id> <step_id> --status in_progress|done|failed|skipped \
      [--by ROLE] [--agent-id ID] [--artifact PATH ...] [--note TEXT] [--root DIR]
  python teamflow.py card [run_id] [--root DIR]
  python teamflow.py cancel <run_id> --reason "..." [--root DIR]
  python teamflow.py validate

状态存储: <root>/.zcode/team/runs/<run_id>/{board.json,board.md,board.html}
root 解析: --root > $ZCODE_PROJECT_DIR > 当前目录
"""
from __future__ import annotations

import argparse
import datetime as _dt
import html
import json
import os
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

SKILL_DIR = Path(__file__).resolve().parent.parent
FLOWS_DIR = SKILL_DIR / "flows"
PROFILES_DIR = SKILL_DIR / "profiles"

STEP_STATUSES = ("pending", "in_progress", "done", "failed", "skipped")
ALLOWED_TRANSITIONS = {
    "pending": {"in_progress", "done", "failed", "skipped"},
    "in_progress": {"done", "failed", "skipped"},
    "failed": {"in_progress", "done", "skipped"},
    "done": set(),
    "skipped": set(),
}
TERMINAL = {"done", "skipped"}


class FlowError(Exception):
    """带退出码的流程错误。"""

    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


def _now() -> str:
    return _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def resolve_root(arg: str | None = None) -> Path:
    if arg:
        return Path(arg).resolve()
    env = os.environ.get("ZCODE_PROJECT_DIR")
    if env:
        return Path(env).resolve()
    return Path.cwd().resolve()


def _split_cells(line: str) -> list[str]:
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def parse_frontmatter(lines: list[str]) -> tuple[dict, int]:
    meta: dict[str, str] = {}
    if not lines or lines[0].strip() != "---":
        return meta, 0
    end = None
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            end = i
            break
    if end is None:
        return meta, 0
    for line in lines[1:end]:
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"\'')
    return meta, end + 1


def parse_flow(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    meta, start = parse_frontmatter(lines)
    fid = meta.get("id") or path.stem
    steps: list[dict] = []
    header_seen = False
    for line in lines[start:]:
        s = line.strip()
        if not s.startswith("|"):
            if header_seen and steps:
                break
            continue
        cells = _split_cells(s)
        if len(cells) < 7:
            continue
        if not header_seen:
            if cells[0].replace(" ", "") in ("步骤ID", "步骤id", "step_id", "id"):
                header_seen = True
            continue
        # 分隔行
        if set(cells[0].replace(" ", "")) <= set("-: "):
            continue
        step_id, name, owner, agent, deliverable, deps, gate = cells[:7]
        if not step_id or step_id.lower() in ("none", "-"):
            continue
        dep_list: list[str] = []
        if deps not in ("-", "—", "无", ""):
            dep_list = [d.strip() for d in re.split(r"[,，、;；]\s*", deps) if d.strip()]
        gate_flag = gate.strip().lower() in ("yes", "true", "y", "是", "1")
        steps.append(
            {
                "id": step_id,
                "name": name,
                "owner": owner,
                "agent": agent,
                "deliverable": deliverable,
                "depends_on": dep_list,
                "gate": gate_flag,
                "status": "pending",
                "artifacts": [],
                "note": "",
                "agent_id": None,
                "started_at": None,
                "finished_at": None,
                "by": None,
            }
        )
    flow = {
        "id": fid,
        "name": meta.get("name", fid),
        "description": meta.get("description", ""),
        "triggers": meta.get("triggers", ""),
        "steps": steps,
        "path": str(path),
    }
    return flow


def validate_flow(flow: dict) -> list[str]:
    errs: list[str] = []
    if not flow["steps"]:
        errs.append("flow 没有步骤步骤表")
        return errs
    ids = [s["id"] for s in flow["steps"]]
    if len(ids) != len(set(ids)):
        errs.append(f"步骤 id 重复: {ids}")
    idset = set(ids)
    for s in flow["steps"]:
        for d in s["depends_on"]:
            if d not in idset:
                errs.append(f"步骤 {s['id']} 依赖不存在的步骤 {d}")
            if d == s["id"]:
                errs.append(f"步骤 {s['id']} 依赖自身")
    # 环检测
    color: dict[str, int] = {}

    def dfs(u: str, stack: list[str]) -> None:
        color[u] = 1
        for v in next((s["depends_on"] for s in flow["steps"] if s["id"] == u), []):
            if v not in idset:
                continue
            if color.get(v) == 1:
                errs.append("依赖成环: " + " -> ".join(stack + [v]))
            elif color.get(v, 0) == 0:
                dfs(v, stack + [v])
        color[u] = 2

    for i in ids:
        if color.get(i, 0) == 0:
            dfs(i, [i])
    return errs


def load_flows() -> dict[str, dict]:
    flows: dict[str, dict] = {}
    if not FLOWS_DIR.exists():
        return flows
    for p in sorted(FLOWS_DIR.glob("*.md")):
        if p.name.startswith("_"):
            continue
        try:
            f = parse_flow(p)
        except Exception as e:  # noqa: BLE001
            raise FlowError(f"解析 flow 失败 {p.name}: {e}")
        flows[f["id"]] = f
    return flows


def load_profiles() -> dict[str, dict]:
    profiles: dict[str, dict] = {}
    if not PROFILES_DIR.exists():
        return profiles
    for p in sorted(PROFILES_DIR.glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            raise FlowError(f"解析 profile 失败 {p.name}: {e}")
        profiles[d.get("id") or p.stem] = d
    return profiles


def validate_profile(profile: dict) -> list[str]:
    errs: list[str] = []
    pid = profile.get("id") or "?"
    if not profile.get("name"):
        errs.append(f"{pid}: 缺少 name")
    kind = profile.get("kind") or ""
    if kind == "game-dev":
        for k in ("root", "workspace", "ledger"):
            if not profile.get(k):
                errs.append(f"{pid}: game-dev 缺 {k}")
    elif kind == "local-llm-dispatch":
        for k in ("gateway", "model", "rules"):
            if not profile.get(k):
                errs.append(f"{pid}: local-llm-dispatch 缺 {k}")
    elif kind == "maintenance":
        for k in ("logs_dir", "daily_check", "dsf_maintainer"):
            if not profile.get(k):
                errs.append(f"{pid}: maintenance 缺 {k}")
    else:
        errs.append(f"{pid}: 未知 kind '{kind}'")
    return errs


def cmd_profile(args: argparse.Namespace) -> int:
    profiles = load_profiles()
    if not getattr(args, "name", None):
        for pid, p in profiles.items():
            print(f"{pid}: {p.get('name','')} (kind={p.get('kind')})")
        return 0
    if args.name not in profiles:
        raise FlowError(f"未知 profile: {args.name}；可用: {', '.join(profiles) or '(无)'}", 2)
    print(json.dumps(profiles[args.name], ensure_ascii=False, indent=2))
    return 0


def flow_levels(flow: dict) -> dict[str, int]:
    by_id = {s["id"]: s for s in flow["steps"]}
    memo: dict[str, int] = {}

    def lvl(sid: str) -> int:
        if sid in memo:
            return memo[sid]
        deps = [d for d in by_id[sid]["depends_on"] if d in by_id]
        memo[sid] = 0 if not deps else 1 + max(lvl(d) for d in deps)
        return memo[sid]

    return {s["id"]: lvl(s["id"]) for s in flow["steps"]}


def runs_dir(root: Path) -> Path:
    return root / ".zcode" / "team" / "runs"


def latest_run_id(root: Path) -> str | None:
    marker = root / ".zcode" / "team" / "latest"
    if marker.exists():
        rid = marker.read_text(encoding="utf-8").strip()
        if (runs_dir(root) / rid / "board.json").exists():
            return rid
    rdirs = [d for d in runs_dir(root).glob("*") if (d / "board.json").exists()] if runs_dir(root).exists() else []
    if not rdirs:
        return None
    rdirs.sort(key=lambda d: (d / "board.json").stat().st_mtime, reverse=True)
    return rdirs[0].name


def load_board(root: Path, run_id: str | None = None) -> tuple[dict, Path]:
    rid = run_id or latest_run_id(root)
    if not rid:
        raise FlowError("当前项目还没有 Agent Team 运行记录，先 `teamflow.py start <flow> --title ...`", 8)
    bdir = runs_dir(root) / rid
    bpath = bdir / "board.json"
    if not bpath.exists():
        raise FlowError(f"找不到运行记录: {rid}", 8)
    board = json.loads(bpath.read_text(encoding="utf-8"))
    return board, bdir


def _atomic_write(path: Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _journal(bdir: Path, entry: dict) -> None:
    bdir.mkdir(parents=True, exist_ok=True)
    with (bdir / "journal.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _ready_gates(board: dict) -> list[dict]:
    by_id = {s["id"]: s for s in board["steps"]}
    out = []
    for s in board["steps"]:
        if s.get("gate") and s["status"] == "pending":
            if all(by_id[d]["status"] in TERMINAL for d in s["depends_on"] if d in by_id):
                out.append(s)
    return out


def save_board(root: Path, board: dict, bdir: Path) -> None:
    board["updated_at"] = _now()
    bdir.mkdir(parents=True, exist_ok=True)
    _atomic_write(bdir / "board.json", json.dumps(board, ensure_ascii=False, indent=2))
    _atomic_write(bdir / "board.md", render_md(board))
    _atomic_write(bdir / "board.html", render_html(board))
    gates = _ready_gates(board)
    if gates:
        lines = [f"# 待用户确认 — {board['title']}", "", f"run: {board['run_id']}"]
        for g in gates:
            lines.append(f"- [ ] {g['id']} {g['name']}（交付物: {g['deliverable']}）")
        lines.append("")
        lines.append(f"确认后执行: python teamflow.py advance {board['run_id']} <step_id> --status done --by user --note \"<决定>\" --root \"<root>\"")
        _atomic_write(bdir / "inbox.md", "\n".join(lines) + "\n")
    elif (bdir / "inbox.md").exists():
        (bdir / "inbox.md").unlink()
    marker_dir = root / ".zcode" / "team"
    marker_dir.mkdir(parents=True, exist_ok=True)
    _atomic_write(marker_dir / "latest", board["run_id"])


def _status_line(board: dict) -> str:
    steps = board["steps"]
    done = sum(1 for s in steps if s["status"] in TERMINAL)
    failed = sum(1 for s in steps if s["status"] == "failed")
    return f"{done}/{len(steps)} 完成" + (f"，{failed} 失败" if failed else "")


def render_md(board: dict) -> str:
    lines = [
        f"# Agent Team 看板 — {board['title']}",
        "",
        f"- run: `{board['run_id']}` | flow: `{board['flow']}` | 状态: **{board['status']}** | 进度: {_status_line(board)}",
        f"- 更新: {board['updated_at']}",
        "",
        "| 步骤 | 负责 | 子代理 | 状态 | 交付物 | 产物 |",
        "|---|---|---|---|---|---|",
    ]
    for s in board["steps"]:
        arts = "<br>".join(f"`{a}`" for a in s["artifacts"]) if s["artifacts"] else "-"
        gate = " 🔒" if s.get("gate") else ""
        lines.append(
            f"| {s['id']}{gate} {s['name']} | {s['owner']} | {s['agent']} | {s['status']} | {s['deliverable']} | {arts} |"
        )
    if board.get("log"):
        lines.append("")
        lines.append("## 日志")
        for e in board["log"][-30:]:
            lines.append(f"- `{e['ts']}` {e['action']} {e.get('step') or ''} {e.get('status') or ''} {e.get('note') or ''}".rstrip())
    return "\n".join(lines) + "\n"


def render_html(board: dict) -> str:
    esc = html.escape
    try:
        levels = flow_levels(board)
    except Exception:  # noqa: BLE001
        levels = {s["id"]: i for i, s in enumerate(board["steps"])}
    max_lvl = max(levels.values()) if levels else 0
    rows: list[str] = []
    for lv in range(max_lvl + 1):
        cards = []
        for s in board["steps"]:
            if levels.get(s["id"], 0) != lv:
                continue
            arts = "".join(f"<div class='art'>{esc(a)}</div>" for a in s["artifacts"]) or "<span class='muted'>—</span>"
            gate = "<span class='gate'>🔒 人工门</span>" if s.get("gate") else ""
            note = f"<div class='note'>{esc(s['note'])}</div>" if s.get("note") else ""
            cards.append(
                f"""<div class="step st-{esc(s['status'])}">
  <div class="st-head"><span class="sid">{esc(s['id'])}</span><span class="badge b-{esc(s['status'])}">{esc(s['status'])}</span></div>
  <div class="sname">{esc(s['name'])} {gate}</div>
  <div class="meta"><b>{esc(s['owner'])}</b> · {esc(s['agent'])}</div>
  <div class="deliv">交付物: {esc(s['deliverable'])}</div>
  <div class="arts">产物: {arts}</div>
  {note}
  <div class="ts">{esc(s.get('started_at') or '')} {('→ ' + esc(s['finished_at'])) if s.get('finished_at') else ''}</div>
</div>"""
            )
        rows.append(f"<div class='level'><div class='lvl-label'>阶段 {lv + 1}</div><div class='cards'>{''.join(cards)}</div></div>")
    logs = "".join(
        f"<li><code>{esc(e['ts'])}</code> {esc(e['action'])} {esc(str(e.get('step') or ''))} {esc(str(e.get('status') or ''))} {esc(str(e.get('note') or ''))}</li>"
        for e in board.get("log", [])[-40:]
    )
    body = f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Agent Team 看板 — {esc(board['title'])}</title>
<style>
:root{{--bg:#0f1419;--card:#17202a;--line:#2b3a4a;--fg:#e6edf3;--muted:#8b9bb0;--ok:#2ea043;--run:#d29922;--fail:#f85149;--pend:#6e7681;--gate:#a371f7;}}
*{{box-sizing:border-box}} body{{margin:0;padding:24px;background:var(--bg);color:var(--fg);font-family:"Microsoft YaHei","Segoe UI",system-ui,sans-serif;}}
h1{{font-size:20px;margin:0 0 8px}} .sub{{color:var(--muted);font-size:13px;margin-bottom:16px}}
.bar{{height:8px;background:#222c37;border-radius:6px;overflow:hidden;margin:12px 0 22px}} .bar>i{{display:block;height:100%;background:var(--ok)}}
.level{{display:flex;gap:14px;margin-bottom:16px;align-items:stretch}} .lvl-label{{writing-mode:vertical-rl;color:var(--muted);font-size:12px;padding:2px 4px;border-left:2px solid var(--line)}}
.cards{{display:flex;gap:14px;flex-wrap:wrap;flex:1}}
.step{{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--pend);border-radius:10px;padding:12px 14px;min-width:220px;max-width:340px;flex:1 1 220px}}
.step.st-done{{border-left-color:var(--ok)}} .step.st-in_progress{{border-left-color:var(--run)}} .step.st-failed{{border-left-color:var(--fail)}} .step.st-skipped{{border-left-color:var(--gate)}}
.st-head{{display:flex;justify-content:space-between;align-items:center;margin-bottom:6px}} .sid{{font-size:12px;color:var(--muted);font-family:Consolas,monospace}}
.badge{{font-size:11px;padding:2px 8px;border-radius:99px;background:#2b3a4a}} .b-done{{background:#1f6f36}} .b-in_progress{{background:#7a5a12}} .b-failed{{background:#8b2620}} .b-skipped{{background:#4b2a7a}}
.sname{{font-size:15px;font-weight:600;margin:4px 0}} .meta{{font-size:12px;color:var(--muted)}} .deliv,.arts{{font-size:12px;margin-top:6px;word-break:break-all}} .art{{font-family:Consolas,monospace;font-size:11px;color:#9ecbff}}
.note{{font-size:12px;color:#c9d1d9;margin-top:6px;border-top:1px dashed var(--line);padding-top:6px}} .ts{{font-size:11px;color:var(--muted);margin-top:8px}}
.gate{{font-size:11px;background:#3a2757;color:#d2b8ff;padding:1px 6px;border-radius:6px;font-weight:400}} .muted{{color:var(--muted)}}
.log{{margin-top:26px;font-size:12px;color:var(--muted)}} .log li{{margin:4px 0}}
footer{{margin-top:20px;color:var(--muted);font-size:11px}}
</style></head><body>
<h1>Agent Team 看板 — {esc(board['title'])}</h1>
<div class="sub">run <code>{esc(board['run_id'])}</code> · flow <code>{esc(board['flow'])}</code> · 状态 <b>{esc(board['status'])}</b> · 进度 {esc(_status_line(board))} · 更新 {esc(board['updated_at'])}</div>
<div class="bar"><i style="width:{int(100 * sum(1 for s in board['steps'] if s['status'] in TERMINAL) / max(1, len(board['steps'])))}%"></i></div>
{''.join(rows)}
<div class="log"><b>日志</b><ul>{logs}</ul></div>
<footer>由 teamflow.py 生成 · <code>python teamflow.py card {esc(board['run_id'])}</code></footer>
</body></html>"""
    return body


def make_run_id(flow_id: str, title: str) -> str:
    ts = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    slug = re.sub(r"[^a-zA-Z0-9\u4e00-\u9fff]+", "-", title).strip("-")[:24] or flow_id
    return f"{ts}-{flow_id}-{slug}"


def cmd_list(args: argparse.Namespace) -> int:
    flows = load_flows()
    print("Flows:")
    for f in flows.values():
        print(f"  - {f['id']:16s} {f['name']} · {len(f['steps'])} 步 · 触发: {f['triggers'] or '-'}")
    profiles = load_profiles()
    print("\nProfiles:")
    for p in profiles.values():
        print(f"  - {p['id']:12s} {p.get('name','')} · kind={p.get('kind')}")
    root = resolve_root(args.root)
    rdir = runs_dir(root)
    runs: list[dict] = []
    if rdir.exists():
        for d in rdir.glob("*"):
            bp = d / "board.json"
            if bp.exists():
                try:
                    b = json.loads(bp.read_text(encoding="utf-8"))
                    runs.append(b)
                except Exception:  # noqa: BLE001
                    pass
    runs.sort(key=lambda b: b.get("created_at", ""), reverse=True)
    print(f"\nRuns ({root}):")
    if not runs:
        print("  (暂无)")
    for b in runs[:12]:
        print(f"  - {b['run_id']} · {b['status']} · {_status_line(b)} · {b['title']}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    flows = load_flows()
    bad = 0
    for f in flows.values():
        errs = validate_flow(f)
        if errs:
            bad += 1
            print(f"FAIL {f['id']}: {'; '.join(errs)}")
        else:
            print(f"OK   {f['id']}: {len(f['steps'])} 步 / {sum(1 for s in f['steps'] if s['gate'])} 个人工门")
    profiles = load_profiles()
    for pid, prof in profiles.items():
        errs = validate_profile(prof)
        if errs:
            bad += 1
            print(f"FAIL profile {pid}: {'; '.join(errs)}")
        else:
            print(f"OK   profile {pid}: kind={prof.get('kind')} 路由/根目录/约束已声明")
    print(f"\n{len(flows)} 个 flow，{len(profiles)} 个 profile，{bad} 个失败")
    return 0 if bad == 0 else 1


def cmd_start(args: argparse.Namespace) -> int:
    flows = load_flows()
    if args.flow not in flows:
        raise FlowError(f"未知 flow: {args.flow}；可用: {', '.join(flows)}", 2)
    flow = flows[args.flow]
    errs = validate_flow(flow)
    if errs:
        raise FlowError(f"flow 定义有误: {'; '.join(errs)}", 2)
    root = resolve_root(args.root)
    rid = args.id or make_run_id(flow["id"], args.title)
    bdir = runs_dir(root) / rid
    if (bdir / "board.json").exists():
        raise FlowError(f"run 已存在: {rid}", 2)
    rdir = runs_dir(root)
    if rdir.exists() and not getattr(args, "force", False):
        for d in rdir.glob("*"):
            bp = d / "board.json"
            if bp.exists():
                try:
                    b = json.loads(bp.read_text(encoding="utf-8"))
                except Exception:  # noqa: BLE001
                    continue
                if b.get("flow") == flow["id"] and b.get("title") == args.title and b.get("status") == "running":
                    raise FlowError(f"已有同名进行中 run: {b['run_id']}（续作请复用；确需新建加 --force）", 2)
    steps = []
    for s in flow["steps"]:
        s2 = dict(s)
        s2["artifacts"] = []
        s2["note"] = ""
        s2["agent_id"] = None
        s2["started_at"] = None
        s2["finished_at"] = None
        s2["by"] = None
        s2["attempts"] = 0
        steps.append(s2)
    board = {
        "schema": 1,
        "run_id": rid,
        "flow": flow["id"],
        "flow_name": flow["name"],
        "title": args.title,
        "status": "running",
        "created_at": _now(),
        "updated_at": _now(),
        "steps": steps,
        "log": [{"ts": _now(), "action": "start", "step": None, "status": "running", "note": f"flow {flow['id']}"}],
    }
    bdir.mkdir(parents=True, exist_ok=True)
    (bdir / "artifacts").mkdir(exist_ok=True)
    save_board(root, board, bdir)
    _journal(bdir, board["log"][-1])
    ready = [s["id"] for s in steps if not s["depends_on"]]
    print(f"OK run_id={rid}")
    print(f"board: {bdir / 'board.html'} (md: {bdir / 'board.md'})")
    print(f"ready: {', '.join(ready)}  (共 {len(steps)} 步)")
    return 0


def _ready_steps(board: dict) -> list[dict]:
    by_id = {s["id"]: s for s in board["steps"]}
    out = []
    for s in board["steps"]:
        if s["status"] != "pending":
            continue
        if all(by_id[d]["status"] in TERMINAL for d in s["depends_on"] if d in by_id):
            out.append(s)
    return out


def cmd_advance(args: argparse.Namespace) -> int:
    root = resolve_root(args.root)
    board, bdir = load_board(root, args.run_id)
    if board["status"] == "cancelled":
        raise FlowError("run 已取消，不能再推进", 5)
    step = next((s for s in board["steps"] if s["id"] == args.step_id), None)
    if step is None:
        raise FlowError(f"未知步骤: {args.step_id}；可用: {', '.join(s['id'] for s in board['steps'])}", 7)
    target = args.status
    if target not in STEP_STATUSES:
        raise FlowError(f"非法状态: {target}", 5)
    cur = step["status"]
    if target == cur:
        raise FlowError(f"步骤 {step['id']} 已是 {cur}", 5)
    if target not in ALLOWED_TRANSITIONS.get(cur, set()):
        raise FlowError(f"非法状态迁移: {cur} -> {target}", 5)
    # 依赖检查
    by_id = {s["id"]: s for s in board["steps"]}
    if cur == "pending":
        unmet = [d for d in step["depends_on"] if d in by_id and by_id[d]["status"] not in TERMINAL]
        if unmet:
            raise FlowError(f"依赖未完成: {', '.join(unmet)}", 6)
    # 产物校验
    artifacts: list[str] = []
    for a in args.artifact or []:
        p = Path(a)
        full = p if p.is_absolute() else (root / p)
        if not full.exists():
            raise FlowError(f"产物不存在: {a}", 3)
        artifacts.append(str(p))
    if target == "done":
        needs_art = not step.get("gate") and step.get("deliverable", "-") not in ("-", "—", "无", "")
        if needs_art and not artifacts:
            raise FlowError(f"步骤 {step['id']} 缺少交付物（deliverable: {step['deliverable']}），请传 --artifact", 3)
        if step.get("gate"):
            if args.by != "user":
                raise FlowError(f"人工门 {step['id']} 必须由用户确认（--by user）", 4)
            if not (args.note or artifacts):
                raise FlowError(f"人工门 {step['id']} 需 --note 记录决定或 --artifact", 4)
    # 写状态
    if args.by:
        step["by"] = args.by
    elif not step.get("by"):
        step["by"] = step["owner"]
    if args.agent_id:
        step["agent_id"] = args.agent_id
    if target == "in_progress" and not step.get("started_at"):
        step["started_at"] = _now()
    if target in ("done", "failed", "skipped"):
        if not step.get("started_at"):
            step["started_at"] = _now()
        step["finished_at"] = _now()
        if artifacts:
            step["artifacts"] = artifacts
        if args.note:
            step["note"] = (step["note"] + " | " + args.note) if step["note"] else args.note
    elif args.note:
        step["note"] = (step["note"] + " | " + args.note) if step["note"] else args.note
    step["status"] = target
    board["log"].append(
        {
            "ts": _now(),
            "action": "advance",
            "step": step["id"],
            "status": target,
            "by": step.get("by"),
            "agent_id": step.get("agent_id"),
            "artifacts": artifacts,
            "note": args.note or "",
        }
    )
    # 重算 run 状态
    sts = [s["status"] for s in board["steps"]]
    if all(x in TERMINAL for x in sts):
        board["status"] = "completed" if all(x == "done" for x in sts) or "failed" not in sts else "failed"
    elif all(x in TERMINAL or x == "pending" for x in sts) and "failed" in sts:
        board["status"] = "running"
    save_board(root, board, bdir)
    _journal(bdir, board["log"][-1])
    print(f"OK {board['run_id']} / {step['id']} -> {target} ({_status_line(board)})")
    ready = _ready_steps(board)
    if board["status"] == "completed":
        print("run completed")
    elif ready:
        print("ready: " + ", ".join(f"{s['id']}({s['owner']}/{s['agent']})" for s in ready))
    return 0


def cmd_claim(args: argparse.Namespace) -> int:
    """原子认领一个步骤：防重复派发（锁 TTL 可抢占）+ 重试计数。"""
    root = resolve_root(args.root)
    board, bdir = load_board(root, args.run_id)
    if board["status"] == "cancelled":
        raise FlowError("run 已取消，不能认领", 5)
    step = next((s for s in board["steps"] if s["id"] == args.step_id), None)
    if step is None:
        raise FlowError(f"未知步骤: {args.step_id}", 7)
    if step["status"] in TERMINAL:
        raise FlowError(f"步骤 {step['id']} 已终结: {step['status']}", 5)
    by_id = {s["id"]: s for s in board["steps"]}
    if step["status"] == "in_progress":
        lock = bdir / "locks" / f"{step['id']}.lock"
        expired = True
        if lock.exists():
            try:
                lk = json.loads(lock.read_text(encoding="utf-8"))
                t0 = _dt.datetime.fromisoformat(lk["claimed_at"])
                expired = ((_dt.datetime.now() - t0).total_seconds() / 60.0) > args.ttl_min
            except Exception:  # noqa: BLE001
                expired = True
        if not expired:
            raise FlowError(f"步骤 {step['id']} 已被认领（agent_id={step.get('agent_id')}），不重复派发", 9)
    if step["status"] == "failed" and step.get("attempts", 0) >= 3:
        raise FlowError(f"步骤 {step['id']} 重试已达上限 2 次，请升级用户或拆小", 10)
    if step["status"] == "pending":
        unmet = [d for d in step["depends_on"] if d in by_id and by_id[d]["status"] not in TERMINAL]
        if unmet:
            raise FlowError(f"依赖未完成: {', '.join(unmet)}", 6)
    step["status"] = "in_progress"
    step["attempts"] = step.get("attempts", 0) + 1
    step["started_at"] = step.get("started_at") or _now()
    step["by"] = args.by or step["owner"]
    step["agent_id"] = args.agent_type or args.by or step.get("agent_id")
    lock = bdir / "locks" / f"{step['id']}.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    _atomic_write(
        lock,
        json.dumps(
            {"claimed_at": _dt.datetime.now().isoformat(timespec="seconds"), "by": step["by"], "agent_id": step["agent_id"], "ttl_min": args.ttl_min},
            ensure_ascii=False,
        ),
    )
    board["log"].append(
        {"ts": _now(), "action": "claim", "step": step["id"], "status": "in_progress", "by": step["by"], "agent_id": step.get("agent_id"), "note": f"attempt {step['attempts']}"}
    )
    save_board(root, board, bdir)
    _journal(bdir, board["log"][-1])
    print(f"OK claimed {board['run_id']} / {step['id']} attempt={step['attempts']} by={step['by']}")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    root = resolve_root(args.root)
    board, bdir = load_board(root, args.run_id)
    if args.json:
        print(json.dumps(board, ensure_ascii=False, indent=2))
        return 0
    print(f"{board['title']} [{board['run_id']}] flow={board['flow']} status={board['status']} ({_status_line(board)})")
    for s in board["steps"]:
        gate = " [人工门]" if s.get("gate") else ""
        arts = ", ".join(s["artifacts"]) if s["artifacts"] else "-"
        extra = f" agent={s['agent_id']}" if s.get("agent_id") else ""
        print(f"  {s['status']:11s} {s['id']:16s} {s['owner']}/{s['agent']}{gate}{extra}  deliverable={s['deliverable']}  artifacts={arts}")
    print(f"board: {bdir / 'board.html'}")
    return 0


def cmd_board(args: argparse.Namespace) -> int:
    root = resolve_root(args.root)
    board, bdir = load_board(root, args.run_id)
    print(f"run_id: {board['run_id']}")
    for name in ("board.html", "board.md", "board.json"):
        p = bdir / name
        print(f"{name}: {p} ({p.stat().st_size if p.exists() else 0} bytes)")
    if args.print_md:
        print()
        print((bdir / "board.md").read_text(encoding="utf-8"))
    return 0


def cmd_card(args: argparse.Namespace) -> int:
    root = resolve_root(args.root)
    board, bdir = load_board(root, args.run_id)
    running = [s for s in board["steps"] if s["status"] in ("in_progress", "failed")]
    ready = _ready_steps(board)
    gates = [s for s in board["steps"] if s.get("gate") and s["status"] != "done"]
    arts = [a for s in board["steps"] for a in s["artifacts"]]
    lines = [
        f"[Agent Team] {board['title']} · {board['flow']} · {board['status']}",
        f"进度: {_status_line(board)}",
        "进行中: " + (", ".join(f"{s['id']}({s['owner']})" for s in running) if running else "无"),
        "下一步: " + (", ".join(f"{s['id']}({s['owner']})" for s in ready) if ready else "无"),
        "待你确认: " + (", ".join(s["id"] for s in gates) if gates else "无"),
        "产物: " + (", ".join(arts[-3:]) if arts else "无"),
    ]
    print("\n".join(lines))
    return 0


def cmd_cancel(args: argparse.Namespace) -> int:
    root = resolve_root(args.root)
    board, bdir = load_board(root, args.run_id)
    board["status"] = "cancelled"
    board["log"].append({"ts": _now(), "action": "cancel", "step": None, "status": "cancelled", "note": args.reason or ""})
    save_board(root, board, bdir)
    _journal(bdir, board["log"][-1])
    print(f"OK cancelled {board['run_id']}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Agent Team 本地流程状态机与看板")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("list", help="列出 flows 与当前项目 runs")
    sp.add_argument("--root")
    sp.set_defaults(func=cmd_list)

    sp = sub.add_parser("validate", help="校验全部 flow 定义与 profile")
    sp.set_defaults(func=cmd_validate)

    sp = sub.add_parser("profile", help="查看项目/工作流 profile（warfront/xjfy/qwen4/maintenance）")
    sp.add_argument("name", nargs="?")
    sp.set_defaults(func=cmd_profile)

    sp = sub.add_parser("start", help="按 flow 新建 run")
    sp.add_argument("flow")
    sp.add_argument("--title", required=True)
    sp.add_argument("--id")
    sp.add_argument("--force", action="store_true", help="允许同名进行中 run 再开一条")
    sp.add_argument("--root")
    sp.set_defaults(func=cmd_start)

    sp = sub.add_parser("claim", help="原子认领步骤（防重复派发，带锁 TTL 与重试计数）")
    sp.add_argument("run_id")
    sp.add_argument("step_id")
    sp.add_argument("--by")
    sp.add_argument("--agent-type", dest="agent_type")
    sp.add_argument("--ttl-min", dest="ttl_min", type=float, default=60.0)
    sp.add_argument("--root")
    sp.set_defaults(func=cmd_claim)

    sp = sub.add_parser("advance", help="推进步骤状态")
    sp.add_argument("run_id")
    sp.add_argument("step_id")
    sp.add_argument("--status", required=True, choices=STEP_STATUSES)
    sp.add_argument("--by")
    sp.add_argument("--agent-id", dest="agent_id")
    sp.add_argument("--artifact", action="append", default=[])
    sp.add_argument("--note")
    sp.add_argument("--root")
    sp.set_defaults(func=cmd_advance)

    sp = sub.add_parser("status", help="查看运行状态")
    sp.add_argument("run_id", nargs="?")
    sp.add_argument("--json", action="store_true")
    sp.add_argument("--root")
    sp.set_defaults(func=cmd_status)

    sp = sub.add_parser("board", help="打印看板文件路径（可 --print-md）")
    sp.add_argument("run_id", nargs="?")
    sp.add_argument("--print-md", action="store_true")
    sp.add_argument("--root")
    sp.set_defaults(func=cmd_board)

    sp = sub.add_parser("card", help="输出精简卡片（≤6 行）")
    sp.add_argument("run_id", nargs="?")
    sp.add_argument("--root")
    sp.set_defaults(func=cmd_card)

    sp = sub.add_parser("cancel", help="取消运行")
    sp.add_argument("run_id")
    sp.add_argument("--reason", default="")
    sp.add_argument("--root")
    sp.set_defaults(func=cmd_cancel)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except FlowError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return e.code


if __name__ == "__main__":
    raise SystemExit(main())
