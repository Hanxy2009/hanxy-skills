import json, glob, os

rows = []
for f in glob.glob(r"<home>\.zcode\cli\rollout\model-io-*.jsonl"):
    for line in open(f, encoding="utf-8", errors="replace"):
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        b = (r.get("request") or {}).get("body") or {}
        u = (r.get("response") or {}).get("usage") or {}
        if "inputTokens" not in u:
            continue
        sysarr = b.get("system") or []
        schars = sum(len(x.get("text", "")) for x in sysarr if isinstance(x, dict))
        tchars = len(json.dumps(b.get("tools") or [], ensure_ascii=False))
        ntools = len(b.get("tools") or [])
        rows.append({
            "t": r.get("completedAt", ""),
            "model": f"{r['model'].get('providerId')}/{r['model'].get('modelId')}",
            "src": r.get("querySource"), "ntools": ntools, "tchars": tchars, "schars": schars,
            "in": u.get("inputTokens"), "cache": u.get("cacheReadTokens"), "out": u.get("outputTokens"),
        })

rows.sort(key=lambda x: x["t"])
print(f"{'model':38s} {'src':9s} {'ntools':>6s} {'tchars':>8s} {'schars':>7s} {'in':>7s} {'cached':>7s} {'out':>6s} {'chars/tok':>9s}")
for r in rows[-18:]:
    ftot = r["tchars"] + r["schars"]
    ratio = ftot / r["in"] if r["in"] else 0
    print(f"{r['model']:38s} {str(r['src']):9s} {r['ntools']:6d} {r['tchars']:8d} {r['schars']:7d} {r['in']:7d} {r['cache'] or 0:7d} {r['out'] or 0:6d} {ratio:9.2f}")
