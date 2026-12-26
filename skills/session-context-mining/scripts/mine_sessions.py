#!/usr/bin/env python3
"""mine_sessions.py — 会话上下文增量挖掘器（2026-12-16 建）

用途：只读扫描 ZCode 本机会话库，抽取「真实用户消息」，统计用户高频强调的
事项/agent、常见不满意信号，产出增量摘要 MD/JSON，供周巡检与规则/skill 固化使用。
不修改会话库；不读取 system prompt 进摘要（只做过滤与统计）。

用法：
  python mine_sessions.py --since-days 7 --out-md digest.md --out-json digest.json
  python mine_sessions.py --since 2026-12-09 --until 2026-12-16
  python mine_sessions.py --no-state --since-days 3        # 不读写 checkpoint
默认 checkpoint: ../state/checkpoint.json（增量：上次扫到的最后时间戳）。
退出码：0 成功；2 参数错；3 DB 不可读。
"""
import argparse
import json
import re
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
DB = Path.home() / ".zcode" / "cli" / "db" / "db.sqlite"
AGENTS = Path.home() / ".zcode" / "AGENTS.md"
DEFAULT_STATE = HERE.parent / "state" / "checkpoint.json"

NOISE_SUBSTR = [
    "The following skills are available for use",
    "Available agent types for the Agent tool",
    "Codebase and user instructions are shown below",
    "# Environment",
    "You are powered by the model named",
    "Today's date is",
    "The date has changed.",
    "The user hasn't heard from you in a while",
    "The TodoWrite tool hasn't been used",
    "<task-notification>",
    "<system-reminder>",
    "tool_use_error",
    "Wasted call",
    "This session is being continued from a previous conversation",
    "<model_patch",
    "Caveat: The messages below",
    "<total_tokens>",
    "Called the ",
    "SessionStart hook additional context",
    "UserPromptSubmit hook additional context",
    "Available skills for the Skill tool",
    "The following skills are available",
    "未通过验收闸门",
    "dual-model-acceptance §3",
    "Stop hook additional context",
    "The user doesn't want to proceed",
    "Instruction files were re-read",
    "AGENTS.md (user's private global instructions",
]
TRIVIAL = {"继续", "继续任务", "continue", "ok", "OK", "好", "好的", "嗯", "是的", "可以"}

CONSTRAINT_WORDS = ["必须", "不要", "禁止", "严禁", "不得", "优先", "默认", "每次", "务必", "记得", "切记", "别"]
AGENT_PATTERNS = {
    "混元/WorkBuddy": ["混元", "workbuddy", "wb-hunyuan", "hy4"],
    "Qwen4/千问4": ["千问4", "qwen4", "qwen 4"],
    "DSF/DeepSeek": ["dsf", "deepseek"],
    "opus5.5": ["opus"],
    "GLM": ["glm"],
    "氢/gemini": ["氢", "hydrogen", "gemini"],
    "M4/MiniMax": ["m4", "minimax"],
    "fable5.2": ["fable"],
    "omni": ["omni"],
    "验收/verifier": ["verifier", "验收员", "独立验收"],
    "子代理": ["子代理", "subagent"],
    "Agent Team": ["agent team", "agentteam", "agent-team"],
    "Codex": ["codex"],
    "Pi/<phone>/玩客云": ["k40", "<pi-node>", "树莓派", "玩客云"],
    "MSI": ["msi"],
}
THEME_WORDS = ["验收", "复盘", "总结", "上云", "记忆", "memory", "skill", "规则", "成本", "token", "闲时", "重启", "备份", "存储", "磁盘", "硬件", "OCR", "乱码", "验证", "拆分", "超时", "错峰", "提示词", "上下文", "证据", "跳过", "重复"]

CORRECTION_RE = re.compile(r"吸取|教训|不允许|擅自|为什么|没完成|没有完成|漏|乱码|假|错误|返工|重做|又|注意|切记|必须|不要|禁止|不准|别再|说好的|明明")


def parse_ts(s, is_end=False):
    """支持 'YYYY-MM-DD[ HH:MM]' 或数字毫秒；返回 ms。"""
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return int(s)
    s = s.strip()
    if s.isdigit():
        return int(s)
    fmt = "%Y-%m-%d %H:%M" if " " in s else "%Y-%m-%d"
    dt = datetime.strptime(s, fmt)
    if is_end and " " not in s:
        dt = dt + timedelta(days=1) - timedelta(milliseconds=1)
    return int(dt.timestamp() * 1000)


def load_user_messages(since_ms, until_ms):
    if not DB.exists():
        return None, []
    try:
        con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=30)
    except sqlite3.Error:
        return None, []
    cur = con.cursor()
    # 会话表很小，先筛出窗口内活跃会话；跳过子代理会话（噪音源）
    sessions = cur.execute(
        "select id, coalesce(title,''), coalesce(directory,'') from session "
        "where time_updated>=? and (time_deleted is null or time_deleted=0)",
        (since_ms,),
    ).fetchall()
    out = []
    stats = {"sessions_total": len(sessions), "sessions_skipped_subagent": 0}
    for sid, title, directory in sessions:
        if sid.startswith("sess_subagent_"):
            stats["sessions_skipped_subagent"] += 1
            continue
        rows = cur.execute(
            "select m.time_created, m.data, p.data, m.id from message m "
            "join part p on p.message_id=m.id "
            "where m.session_id=? and m.time_created>=? and m.time_created<=? "
            "order by m.sequence, p.sequence",
            (sid, since_ms, until_ms),
        ).fetchall()
        for t, md, pd, mid in rows:
            try:
                if json.loads(md).get("role") != "user":
                    continue
                pj = json.loads(pd)
            except Exception:
                continue
            if pj.get("type") != "text":
                continue
            txt = (pj.get("text") or "").strip()
            if not txt or len(txt) > 6000:
                continue
            if txt in TRIVIAL:
                continue
            if any(s in txt for s in NOISE_SUBSTR):
                continue
            out.append({"session_id": sid, "session_title": title, "msg_id": mid, "ts": t, "text": txt})
    con.close()
    return stats, out


def analyze(msgs, agents_text):
    joined = "\n".join(m["text"] for m in msgs)
    res = {
        "messages": len(msgs),
        "sessions": len({m["session_id"] for m in msgs}),
        "constraint_counts": {w: joined.count(w) for w in CONSTRAINT_WORDS},
        "agent_counts": {k: sum(joined.lower().count(p.lower()) for p in pats) for k, pats in AGENT_PATTERNS.items()},
        "theme_counts": {w: joined.lower().count(w.lower()) for w in THEME_WORDS},
    }
    res["agent_counts"] = dict(sorted(res["agent_counts"].items(), key=lambda x: -x[1]))
    res["theme_counts"] = dict(sorted(res["theme_counts"].items(), key=lambda x: -x[1]))
    # 重复短语（中文 4-gram，跨消息去重后才计数，降低长文单条反复刷高）
    c = Counter()
    for m in msgs:
        t = re.sub(r"[^一-鿿]+", "", m["text"])
        seen = set()
        for i in range(len(t) - 3):
            g = t[i : i + 4]
            if g not in seen:
                seen.add(g)
                c[g] += 1
    res["top_ngrams"] = [{"phrase": p, "msgs": n} for p, n in c.most_common(60) if n >= 2][:20]
    # 不满/纠正信号短消息
    hits = []
    for m in msgs:
        t = m["text"]
        if len(t) <= 320 and CORRECTION_RE.search(t):
            hits.append({"ts": m["ts"], "session": m["session_title"][:40], "text": t.replace("\n", " ")[:220]})
    res["correction_samples"] = hits[-25:]
    # AGENTS 覆盖检查（仅做存在性统计，不自动改规则）
    res["agents_missing"] = [
        k for k, v in res["theme_counts"].items() if v > 0 and k.lower() not in agents_text.lower()
    ]
    res["agent_missing_in_agents"] = [
        k for k, v in res["agent_counts"].items() if v > 0 and k.split("/")[0].lower() not in agents_text.lower()
    ]
    return res


def render_md(res, since_dt, until_dt, stats):
    L = []
    L.append(f"# 会话上下文增量摘要 {since_dt:%Y-%m-%d %H:%M} ~ {until_dt:%Y-%m-%d %H:%M}")
    L.append("")
    L.append(f"- 扫描会话：{stats.get('sessions_total')}（跳过子代理会话 {stats.get('sessions_skipped_subagent')}）")
    L.append(f"- 真实用户消息：{res['messages']} 条，覆盖 {res['sessions']} 个会话")
    L.append("")
    L.append("## 1. 约束词频（用户高频强调）")
    L.append("| 词 | 次数 |\n|---|---|")
    for k, v in sorted(res["constraint_counts"].items(), key=lambda x: -x[1]):
        L.append(f"| {k} | {v} |")
    L.append("")
    L.append("## 2. 高频提及 Agent/模型")
    L.append("| 对象 | 次数 |\n|---|---|")
    for k, v in res["agent_counts"].items():
        L.append(f"| {k} | {v} |")
    L.append("")
    L.append("## 3. 高频主题")
    L.append("| 主题 | 次数 |\n|---|---|")
    for k, v in res["theme_counts"].items():
        L.append(f"| {k} | {v} |")
    L.append("")
    L.append("## 4. 重复短语（跨消息 4-gram）")
    for g in res["top_ngrams"]:
        L.append(f"- `{g['phrase']}` × {g['msgs']}")
    L.append("")
    L.append("## 5. 不满/纠正信号（短消息样本，倒序）")
    for h in res["correction_samples"]:
        ts = datetime.fromtimestamp(h["ts"] / 1000).strftime("%m-%d %H:%M")
        L.append(f"- [{ts}] ({h['session']}) {h['text']}")
    L.append("")
    L.append("## 6. AGENTS 覆盖缺口（仅存在性统计）")
    L.append(f"- 主题词未在 AGENTS.md 出现：{res['agents_missing'] or '无'}")
    L.append(f"- Agent 关键词未在 AGENTS.md 出现：{res['agent_missing_in_agents'] or '无'}")
    L.append("")
    L.append("> 用法：对照 AGENTS.md / skill 现有条款，判断哪些高频重复要求尚未固化；只提候选，改动规则前须备份并走验收。")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default=None, help="起始时间 YYYY-MM-DD[ HH:MM] 或毫秒")
    ap.add_argument("--until", default=None, help="结束时间（默认现在）")
    ap.add_argument("--since-days", type=int, default=None, help="起始=现在-N天（无 checkpoint 时默认 7）")
    ap.add_argument("--state", default=str(DEFAULT_STATE))
    ap.add_argument("--no-state", action="store_true")
    ap.add_argument("--out-md", default=None)
    ap.add_argument("--out-json", default=None)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    now_ms = int(datetime.now().timestamp() * 1000)
    until_ms = parse_ts(args.until, is_end=True) if args.until else now_ms
    since_ms = parse_ts(args.since) if args.since else None

    state_path = Path(args.state)
    if since_ms is None and not args.no_state and state_path.exists():
        try:
            since_ms = int(json.loads(state_path.read_text(encoding="utf-8")).get("last_ts", 0)) + 1
        except Exception:
            since_ms = None
    if since_ms is None:
        days = args.since_days or 7
        since_ms = now_ms - days * 86400 * 1000
    if since_ms >= until_ms:
        print("nothing to scan (since >= until)", file=sys.stderr)
        return 0

    stats, msgs = load_user_messages(since_ms, until_ms)
    if stats is None:
        print(f"DB unreadable: {DB}", file=sys.stderr)
        return 3
    agents_text = AGENTS.read_text(encoding="utf-8", errors="ignore") if AGENTS.exists() else ""
    res = analyze(msgs, agents_text)
    since_dt = datetime.fromtimestamp(since_ms / 1000)
    until_dt = datetime.fromtimestamp(until_ms / 1000)
    md = render_md(res, since_dt, until_dt, stats)
    payload = {"since": since_dt.isoformat(), "until": until_dt.isoformat(), "stats": stats, "result": res}

    if args.out_md:
        Path(args.out_md).write_text(md, encoding="utf-8")
        print("MD ->", args.out_md)
    if args.out_json:
        Path(args.out_json).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print("JSON ->", args.out_json)
    if not args.dry_run and not args.no_state:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps({"last_ts": until_ms, "last_run": datetime.now().isoformat(timespec="seconds")}, ensure_ascii=False), encoding="utf-8")
        print("state ->", state_path)
    print(md[:1200])
    return 0


if __name__ == "__main__":
    sys.exit(main())
