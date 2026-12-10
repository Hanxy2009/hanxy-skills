#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""双模型验收状态机（dual-model-acceptance）。

职责：把「开工登记判据 -> 完工验收 -> 收口」固化成文件状态，供 Stop hook 闸门检查。
不调用任何模型，不联网；只读写当前工作区的 .zcode/acceptance/。

用法：
  python acceptance.py start  --kind general --task "任务名" --criteria "判据1；判据2"
  python acceptance.py status
  python acceptance.py finish --task-id <id> --verdict PASS --report <path>
  python acceptance.py cancel --reason "改期"
  python acceptance.py list
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import sys
from datetime import datetime, timedelta

STATE_REL = os.path.join(".zcode", "acceptance")
PENDING = "pending.json"
SCHEMA = 1
MAX_PARENT = 4


def _utf8_stdout() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def now() -> datetime:
    return datetime.now().astimezone()


def iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def slug(text: str, limit: int = 24) -> str:
    """任务 ID 只保留 ASCII，避免中文文件名在 Git Bash/云同步里出现编码问题。"""
    base = re.sub(r"[^A-Za-z0-9]+", "-", text.strip()).strip("-").lower()
    if base:
        return base[:limit].strip("-") or "task"
    return "task-" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:6]


def project_root() -> str:
    """ZCode 会话根目录；Stop hook 的 cwd 就是它，pending 必须落这里才稳。"""
    return (os.environ.get("ZCODE_PROJECT_DIR") or os.environ.get("CLAUDE_PROJECT_DIR") or "").strip()


def state_dir(start: str | None = None, create: bool = False) -> str:
    """定位 .zcode/acceptance。

    写（create=True）优先用 ZCODE_PROJECT_DIR，保证 Stop hook 从会话根目录一定能找到；
    读（status/finish/cancel）先向上找最近的既有目录，再回退到项目根，最后回退 cwd。
    """
    cur = os.path.abspath(start or os.getcwd())
    root = project_root()

    if create and root:
        d = os.path.join(root, STATE_REL)
        os.makedirs(d, exist_ok=True)
        return d

    probe = cur
    for _ in range(MAX_PARENT + 1):
        d = os.path.join(probe, STATE_REL)
        if os.path.isdir(d):
            return d
        parent = os.path.dirname(probe)
        if parent == probe:
            break
        probe = parent

    if root:
        d = os.path.join(root, STATE_REL)
        if os.path.isdir(d) or create:
            os.makedirs(d, exist_ok=True)
            return d

    d = os.path.join(cur, STATE_REL)
    if create:
        os.makedirs(d, exist_ok=True)
    return d


def read_json(path: str) -> dict | None:
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def write_json(path: str, obj: dict) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def write_text(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        if not text.endswith("\n"):
            f.write("\n")
    os.replace(tmp, path)


def verdict_path(d: str, task_id: str) -> str:
    return os.path.join(d, task_id + ".verdict.json")


def criteria_path(d: str, task_id: str) -> str:
    return os.path.join(d, task_id + ".criteria.md")


def expired(pending: dict) -> bool:
    raw = pending.get("expires_at")
    if not raw:
        return False
    try:
        return datetime.fromisoformat(raw) < now()
    except Exception:
        return False


def active_pending(d: str) -> tuple[dict | None, str | None]:
    p = os.path.join(d, PENDING)
    pending = read_json(p)
    if not pending:
        return None, p
    if pending.get("status") in ("done", "cancelled"):
        return None, p
    if expired(pending):
        return None, p
    return pending, p


def cmd_start(args: argparse.Namespace) -> int:
    d = state_dir(create=True)
    old, _ = active_pending(d)
    if old and not args.force:
        print(json.dumps({
            "ok": False,
            "error": "ACTIVE_TASK_EXISTS",
            "task_id": old.get("task_id"),
            "task": old.get("task"),
            "hint": "先 finish/cancel，或加 --force 覆盖",
        }, ensure_ascii=False))
        return 2

    criteria = args.criteria or ""
    if args.criteria_file:
        with open(args.criteria_file, encoding="utf-8") as f:
            criteria = f.read().strip()
    if not criteria:
        print(json.dumps({
            "ok": False,
            "error": "CRITERIA_REQUIRED",
            "hint": "验收判据必须预注册：--criteria 或 --criteria-file",
        }, ensure_ascii=False))
        return 2

    ts = now()
    task_id = "%s-%s" % (ts.strftime("%Y%m%d-%H%M%S"), slug(args.task))
    cpath = criteria_path(d, task_id)
    nonce = secrets.token_hex(8)
    pending = {
        "schema": SCHEMA,
        "task_id": task_id,
        "task": args.task,
        "kind": args.kind,
        "criteria": criteria,
        "criteria_path": cpath,
        "criteria_file_sha256": "",
        "nonce": nonce,
        "created_at": iso(ts),
        "expires_at": iso(ts + timedelta(hours=args.ttl_hours)),
        "status": "pending",
        "cwd": os.getcwd(),
        "session_id": os.environ.get("ZCODE_SESSION_ID") or os.environ.get("CLAUDE_SESSION_ID") or "",
        "round": 0,
    }
    write_text(cpath, "# 验收判据（预注册）\n\n" + criteria + "\n")
    pending["criteria_file_sha256"] = sha256_file(cpath)
    write_json(os.path.join(d, PENDING), pending)
    print(json.dumps({
        "ok": True,
        "task_id": task_id,
        "kind": args.kind,
        "nonce": nonce,
        "criteria_file_sha256": pending["criteria_file_sha256"],
        "state_dir": d,
        "pending": os.path.join(d, PENDING),
        "criteria_path": cpath,
        "expires_at": pending["expires_at"],
    }, ensure_ascii=False))
    return 0


def cmd_finish(args: argparse.Namespace) -> int:
    d = state_dir(create=False)
    pending = read_json(os.path.join(d, PENDING))
    if not pending:
        print(json.dumps({"ok": False, "error": "NO_PENDING_TASK"}, ensure_ascii=False))
        return 2
    if args.task_id and args.task_id != pending.get("task_id"):
        print(json.dumps({
            "ok": False,
            "error": "TASK_ID_MISMATCH",
            "expected": pending.get("task_id"),
            "given": args.task_id,
        }, ensure_ascii=False))
        return 2

    task_id = pending["task_id"]

    # 判据锁定：开工时写入的 criteria 文件被改动则验收无效
    cf_expected = pending.get("criteria_file_sha256") or ""
    if cf_expected:
        cpath = pending.get("criteria_path") or criteria_path(d, task_id)
        try:
            cf_actual = sha256_file(cpath)
        except Exception:
            cf_actual = ""
        if cf_actual != cf_expected:
            print(json.dumps({
                "ok": False,
                "error": "CRITERIA_TAMPERED",
                "detail": "判据文件与开工时不一致，验收无效",
                "criteria_path": cpath,
                "hint": "恢复判据文件，或 cancel 后重新 start（不得改判据凑 PASS）",
            }, ensure_ascii=False))
            return 2

    rounds_done = int(pending.get("round") or 0)
    if rounds_done >= 2 and args.verdict in ("FAIL", "UNCERTAIN", "SKIPPED") and not args.human_override:
        print(json.dumps({
            "ok": False,
            "error": "MAX_ROUNDS_REACHED",
            "round": rounds_done,
            "hint": "已 2 轮未通过；不得自动 SKIPPED/cancel 放行。请用户决定：cancel，或明确要求继续后加 --human-override \"<用户原话>\"。",
        }, ensure_ascii=False))
        return 2

    report_text = args.notes or ""
    if args.report:
        try:
            with open(args.report, encoding="utf-8") as f:
                report_text = f.read()
        except Exception as e:
            print(json.dumps({
                "ok": False,
                "error": "REPORT_READ_FAILED",
                "detail": repr(e),
                "hint": "先写报告再 finish；报告必须来自验收员输出",
            }, ensure_ascii=False))
            return 2

    nonce = pending.get("nonce") or ""
    if args.verdict in ("PASS", "FAIL", "UNCERTAIN"):
        if not args.report:
            print(json.dumps({
                "ok": False,
                "error": "REPORT_REQUIRED",
                "hint": "PASS/FAIL/UNCERTAIN 必须附验收员原始报告（含 nonce 与 verdict），--report <path>",
            }, ensure_ascii=False))
            return 2
        if nonce and nonce not in report_text:
            print(json.dumps({
                "ok": False,
                "error": "ATTESTATION_MISSING",
                "nonce": nonce,
                "hint": "把验收员原始 JSON（含 \"nonce\": \"%s\"）保存为报告后再 finish" % nonce,
            }, ensure_ascii=False))
            return 2
        if args.verdict.lower() not in report_text.lower():
            print(json.dumps({
                "ok": False,
                "error": "ATTESTATION_VERDICT_MISSING",
                "verdict": args.verdict,
                "hint": "报告里必须出现验收员给出的 verdict（PASS/FAIL）",
            }, ensure_ascii=False))
            return 2
    elif not (args.fallback_reason or report_text):
        print(json.dumps({
            "ok": False,
            "error": "SKIP_REASON_REQUIRED",
            "hint": "SKIPPED 必须给 --fallback-reason 或 --notes 说明原因",
        }, ensure_ascii=False))
        return 2

    record = {
        "schema": SCHEMA,
        "task_id": task_id,
        "task": pending.get("task"),
        "kind": pending.get("kind"),
        "verdict": args.verdict,
        "verifier": args.verifier,
        "round": int(pending.get("round") or 0) + 1,
        "finished_at": iso(now()),
        "report_path": os.path.abspath(args.report) if args.report else "",
        "report_sha256": sha256_file(args.report) if args.report else sha256_text(report_text),
        "notes": report_text,
        "fallback_reason": args.fallback_reason or "",
        "nonce": nonce,
        "criteria_file_sha256": cf_expected,
        "attestation_ok": bool(args.verdict in ("PASS", "FAIL", "UNCERTAIN") and nonce and nonce in report_text),
        "human_override": args.human_override or "",
    }
    write_json(verdict_path(d, task_id), record)
    pending["status"] = "done" if args.verdict in ("PASS", "SKIPPED") else "fixing"
    pending["round"] = record["round"]
    pending["last_verdict"] = args.verdict
    if args.human_override:
        pending["human_override"] = args.human_override
    write_json(os.path.join(d, PENDING), pending)
    print(json.dumps({
        "ok": True,
        "task_id": task_id,
        "verdict": args.verdict,
        "verdict_path": verdict_path(d, task_id),
        "pending_status": pending["status"],
    }, ensure_ascii=False))
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    d = state_dir(create=False)
    p = os.path.join(d, PENDING)
    pending = read_json(p)
    verdicts = []
    if os.path.isdir(d):
        for name in sorted(os.listdir(d)):
            if name.endswith(".verdict.json"):
                v = read_json(os.path.join(d, name))
                if v:
                    verdicts.append({
                        "task_id": v.get("task_id"),
                        "verdict": v.get("verdict"),
                        "finished_at": v.get("finished_at"),
                        "verifier": v.get("verifier"),
                    })
    out = {
        "state_dir": d,
        "pending_exists": bool(pending),
        "pending": pending,
        "expired": bool(pending and expired(pending)),
        "verdicts": verdicts[-10:],
    }
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    if not pending:
        print("状态：无 active 任务")
    else:
        print("任务：%s" % pending.get("task"))
        print("任务 ID：%s" % pending.get("task_id"))
        print("级别/类型：%s" % pending.get("kind"))
        print("状态：%s%s" % (pending.get("status"), "（已过期）" if expired(pending) else ""))
        print("判据：%s" % (pending.get("criteria") or "").replace("\n", " / ")[:300])
    if verdicts:
        print("最近验收：")
        for v in verdicts[-5:]:
            print("  - %s  %s  %s" % (v["task_id"], v["verdict"], v["finished_at"]))
    return 0


def cmd_cancel(args: argparse.Namespace) -> int:
    d = state_dir(create=False)
    p = os.path.join(d, PENDING)
    pending = read_json(p)
    if not pending:
        print(json.dumps({"ok": False, "error": "NO_PENDING_TASK"}, ensure_ascii=False))
        return 2
    pending["status"] = "cancelled"
    pending["cancelled_at"] = iso(now())
    pending["cancel_reason"] = args.reason or ""
    write_json(p, pending)
    print(json.dumps({
        "ok": True,
        "task_id": pending.get("task_id"),
        "status": "cancelled",
        "reason": args.reason or "",
    }, ensure_ascii=False))
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    d = state_dir(create=False)
    rows = []
    if os.path.isdir(d):
        for name in sorted(os.listdir(d)):
            if name.endswith(".verdict.json"):
                v = read_json(os.path.join(d, name)) or {}
                rows.append({
                    "task_id": v.get("task_id"),
                    "verdict": v.get("verdict"),
                    "verifier": v.get("verifier"),
                    "finished_at": v.get("finished_at"),
                    "fallback_reason": v.get("fallback_reason"),
                })
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
    else:
        for r in rows:
            print("%s\t%s\t%s\t%s" % (r["task_id"], r["verdict"], r["verifier"], r["finished_at"]))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="双模型验收状态机")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("start", help="开工登记（预注册判据）")
    s.add_argument("--task", required=True)
    s.add_argument("--kind", default="general", choices=["general", "visual", "audio", "visual+audio"])
    s.add_argument("--criteria", default="")
    s.add_argument("--criteria-file", default="")
    s.add_argument("--ttl-hours", type=float, default=8.0)
    s.add_argument("--force", action="store_true")
    s.set_defaults(func=cmd_start)

    f = sub.add_parser("finish", help="完工验收收口")
    f.add_argument("--task-id", default="")
    f.add_argument("--verdict", required=True, choices=["PASS", "FAIL", "UNCERTAIN", "SKIPPED"])
    f.add_argument("--report", default="")
    f.add_argument("--notes", default="")
    f.add_argument("--verifier", default="deepseek-flash")
    f.add_argument("--fallback-reason", default="")
    f.add_argument("--human-override", default="",
                   help="2 轮未通过后，用户明确要求继续时的授权原话；agent 不得自行填写")
    f.set_defaults(func=cmd_finish)

    st = sub.add_parser("status", help="查看当前任务与最近验收")
    st.add_argument("--json", action="store_true")
    st.set_defaults(func=cmd_status)

    c = sub.add_parser("cancel", help="取消当前任务")
    c.add_argument("--reason", default="")
    c.set_defaults(func=cmd_cancel)

    ls = sub.add_parser("list", help="列出历史验收")
    ls.add_argument("--json", action="store_true")
    ls.set_defaults(func=cmd_list)
    return p


def main(argv: list[str] | None = None) -> int:
    _utf8_stdout()
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except Exception as e:  # 状态机自身失败时也要给出可读错误
        print(json.dumps({"ok": False, "error": "UNEXPECTED", "detail": repr(e)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
