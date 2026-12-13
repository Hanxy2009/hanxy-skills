import json, os, glob, collections

ROOT = r"<home>\.zcode\cli\rollout"
files = sorted(glob.glob(os.path.join(ROOT, "model-io-*.jsonl")))
recs = []
for f in files:
    with open(f, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            body = (r.get("request") or {}).get("body") or {}
            if "system" in body:
                recs.append(r)

recs.sort(key=lambda r: r.get("completedAt", ""))
r = recs[-1]
body = r["request"]["body"]
print("model:", r["model"], "completedAt", r.get("completedAt"))
print("body keys:", list(body.keys()))
print("params:", {k: v for k, v in body.items() if k not in ("system", "messages", "tools")})

sysarr = body["system"]
print("\n=== system messages ===")
for i, blk in enumerate(sysarr):
    t = blk.get("text", "") if isinstance(blk, dict) else str(blk)
    print(f"[{i}] chars={len(t):6d}  head={t[:60]!r}")
    # split into blocks by double newline
    parts = [p for p in t.split("\n\n") if p.strip()]
    for p in parts:
        first = p.strip().split("\n")[0][:70]
        print(f"      - {len(p):6d}  {first!r}")

tools = body.get("tools") or []
tj = json.dumps(tools, ensure_ascii=False)
print(f"\n=== tools: {len(tools)}  json_chars={len(tj)} ===")
sizes = []
for t in tools:
    fn = t.get("function") or t
    nm = fn.get("name", "?")
    sizes.append((len(json.dumps(t, ensure_ascii=False)), nm))
sizes.sort(reverse=True)
for s, nm in sizes[:15]:
    print(f"  {s:6d}  {nm}")
print("  tools total chars:", sum(s for s, _ in sizes))

msgs = body.get("messages") or []
print(f"\n=== messages: {len(msgs)} ===")
for m in msgs[-3:]:
    c = m.get("content")
    if isinstance(c, list):
        c = " ".join(x.get("text", "") if isinstance(x, dict) else str(x) for x in c)
    c = c or ""
    print(f"  role={m.get('role')} chars={len(c)} head={c[:90]!r}")

tot_sys = sum(len(b.get("text", "")) for b in sysarr if isinstance(b, dict))
print("\nTOTAL system chars:", tot_sys)
print("TOTAL tools chars:", len(tj))
