#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本期模型占比审计（只读 db.sqlite model_usage, status='completed'）。

窗口：2026-12-14 22:00:00 ~ 生成时刻（UTC+8）。
输出：model_usage_summary.json / model_by_day.csv / model_by_agent.csv / model_by_session.csv / model_shares.csv
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import sqlite3
from collections import defaultdict
from pathlib import Path

DB = r"<home>\.zcode\cli\db\db.sqlite"
OUT = Path(__file__).resolve().parent
TZ = dt.timezone(dt.timedelta(hours=8))
START = dt.datetime(2026, 12, 14, 22, 0, tzinfo=TZ)
START_MS = int(START.timestamp() * 1000)
SWITCH_MS = int(dt.datetime(2026, 12, 18, 0, 0, tzinfo=TZ).timestamp() * 1000)


def main() -> int:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    cur = con.cursor()
    rows = cur.execute(
        """select session_id, provider_id, model_id, agent, query_source, started_at,
                  input_tokens, cache_read_input_tokens, output_tokens, computed_total_tokens
           from model_usage where status='completed' and started_at>=?""",
        (START_MS,),
    ).fetchall()
    sessions = {r["id"]: r for r in cur.execute("select id, title from session")}
    con.close()

    n = len(rows)
    tot_tokens = sum(r["computed_total_tokens"] or 0 for r in rows)

    def gap_stats(subset):
        s = sum(r["computed_total_tokens"] or 0 for r in subset)
        out = defaultdict(lambda: [0, 0, 0, 0])  # req, in, out, total
        for r in subset:
            k = f'{r["provider_id"]} / {r["model_id"]}'
            a = out[k]
            a[0] += 1
            a[1] += r["input_tokens"] or 0
            a[2] += r["output_tokens"] or 0
            a[3] += r["computed_total_tokens"] or 0
        res = []
        for k, a in sorted(out.items(), key=lambda kv: -kv[1][3]):
            res.append({
                "provider_model": k,
                "requests": a[0],
                "input_tokens": a[1],
                "output_tokens": a[2],
                "total_tokens": a[3],
                "token_share_pct": round(a[3] / max(1, s) * 100, 2),
                "request_share_pct": round(a[0] / max(1, len(subset)) * 100, 2),
            })
        return res

    # by day x model
    day_model = defaultdict(lambda: defaultdict(int))
    day_tot = defaultdict(int)
    for r in rows:
        d = dt.datetime.fromtimestamp(r["started_at"] / 1000, TZ).strftime("%Y-%m-%d")
        k = f'{r["provider_id"]} / {r["model_id"]}'
        day_model[d][k] += r["computed_total_tokens"] or 0
        day_tot[d] += r["computed_total_tokens"] or 0

    # by agent x model
    ag_model = defaultdict(lambda: defaultdict(int))
    ag_req = defaultdict(int)
    for r in rows:
        a = r["agent"] or "(none)"
        k = f'{r["provider_id"]} / {r["model_id"]}'
        ag_model[a][k] += r["computed_total_tokens"] or 0
        ag_req[a] += 1

    # by query_source
    qs = defaultdict(lambda: [0, 0])
    for r in rows:
        q = r["query_source"] or "(none)"
        qs[q][0] += 1
        qs[q][1] += r["computed_total_tokens"] or 0

    # by session (top 20)
    sess = defaultdict(lambda: defaultdict(int))
    for r in rows:
        k = f'{r["provider_id"]} / {r["model_id"]}'
        sess[r["session_id"]][k] += r["computed_total_tokens"] or 0
    top_sessions = sorted(sess.items(), key=lambda kv: -sum(kv[1].values()))[:20]

    summary = {
        "generated_at": dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S"),
        "window": {"start": START.strftime("%Y-%m-%d %H:%M:%S"), "end": dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M:%S")},
        "totals": {"requests": n, "total_tokens": tot_tokens},
        "overall_shares": gap_stats(rows),
        "split_before_after_1218": {
            "before_2026-12-18": {"requests": sum(1 for r in rows if r["started_at"] < SWITCH_MS), "shares": gap_stats([r for r in rows if r["started_at"] < SWITCH_MS])},
            "from_2026-12-18": {"requests": sum(1 for r in rows if r["started_at"] >= SWITCH_MS), "shares": gap_stats([r for r in rows if r["started_at"] >= SWITCH_MS])},
        },
        "by_day": [
            {
                "date": d,
                "total_tokens": day_tot[d],
                "models": [{"provider_model": k, "total_tokens": v, "share_pct": round(v / max(1, day_tot[d]) * 100, 2)} for k, v in sorted(day_model[d].items(), key=lambda kv: -kv[1])],
            }
            for d in sorted(day_tot)
        ],
        "by_query_source": [
            {"query_source": q, "requests": v[0], "total_tokens": v[1], "token_share_pct": round(v[1] / max(1, tot_tokens) * 100, 2)}
            for q, v in sorted(qs.items(), key=lambda kv: -kv[1][1])
        ],
        "by_agent": [
            {"agent": a, "requests": ag_req[a], "total_tokens": sum(ag_model[a].values()),
             "token_share_pct": round(sum(ag_model[a].values()) / max(1, tot_tokens) * 100, 2),
             "models": [{"provider_model": k, "total_tokens": v, "share_of_agent_pct": round(v / max(1, sum(ag_model[a].values())) * 100, 2)} for k, v in sorted(ag_model[a].items(), key=lambda kv: -kv[1])[:5]]}
            for a in sorted(ag_model, key=lambda a: -sum(ag_model[a].values()))[:20]
        ],
        "top_sessions": [
            {"session_id": sid, "title": (sessions.get(sid, {})["title"] if sid in sessions else "") or "",
             "total_tokens": sum(m.values()),
             "models": [{"provider_model": k, "total_tokens": v, "share_pct": round(v / max(1, sum(m.values())) * 100, 2)} for k, v in sorted(m.items(), key=lambda kv: -kv[1])[:4]]}
            for sid, m in top_sessions
        ],
    }
    (OUT / "model_usage_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    with (OUT / "model_shares.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["provider_model", "requests", "request_share_pct", "input_tokens", "output_tokens", "total_tokens", "token_share_pct"])
        for x in summary["overall_shares"]:
            w.writerow([x["provider_model"], x["requests"], x["request_share_pct"], x["input_tokens"], x["output_tokens"], x["total_tokens"], x["token_share_pct"]])
    with (OUT / "model_by_day.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "provider_model", "total_tokens", "share_pct", "date_total_tokens"])
        for d in summary["by_day"]:
            for m in d["models"]:
                w.writerow([d["date"], m["provider_model"], m["total_tokens"], m["share_pct"], d["total_tokens"]])
    with (OUT / "model_by_agent.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["agent", "requests", "total_tokens", "token_share_pct", "top_models"])
        for x in summary["by_agent"]:
            w.writerow([x["agent"], x["requests"], x["total_tokens"], x["token_share_pct"], "; ".join(f"{m['provider_model']}={m['share_of_agent_pct']}%" for m in x["models"])])
    with (OUT / "model_by_session.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["session_id", "title", "total_tokens", "top_models"])
        for x in summary["top_sessions"]:
            w.writerow([x["session_id"], x["title"], x["total_tokens"], "; ".join(f"{m['provider_model']}={m['share_pct']}%" for m in x["models"])])

    print(f"window {summary['window']['start']} ~ {summary['window']['end']}: {n} requests / {tot_tokens/1e9:.3f}B tokens")
    for x in summary["overall_shares"][:10]:
        print(f"  {x['provider_model']}: req={x['requests']} ({x['request_share_pct']}%) tok={x['total_tokens']/1e9:.3f}B ({x['token_share_pct']}%)")
    for label in ("before_2026-12-18", "from_2026-12-18"):
        s = summary["split_before_after_1218"][label]
        print(f"-- {label}: req={s['requests']} top:")
        for x in s["shares"][:4]:
            print(f"   {x['provider_model']}: {x['token_share_pct']}% ({x['total_tokens']/1e9:.2f}B)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
