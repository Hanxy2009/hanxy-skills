import json, os, glob, collections, re

ROOT = r"<home>\.zcode\cli\rollout"
recs = []
for f in glob.glob(os.path.join(ROOT, "model-io-*.jsonl")):
    for line in open(f, encoding="utf-8", errors="replace"):
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except Exception:
            continue
        b = (r.get("request") or {}).get("body") or {}
        if b.get("tools"):
            recs.append(r)
recs.sort(key=lambda r: r.get("completedAt", ""))
r = recs[-1]
body = r["request"]["body"]
tools = body["tools"]

groups = collections.Counter()
cnt = collections.Counter()
for t in tools:
    fn = t.get("function") or t
    nm = fn.get("name", "?")
    size = len(json.dumps(t, ensure_ascii=False))
    if nm.startswith("mcp__"):
        parts = nm.split("__")
        g = "mcp__" + (parts[1] if len(parts) > 1 else "?")
    else:
        g = "builtin"
    groups[g] += size
    cnt[g] += 1

print("=== tool schema size by group (chars / tokens~chars/4) ===")
tot = sum(groups.values())
for g, s in groups.most_common():
    print(f"{s:8d}  {s/4:7.0f}t  n={cnt[g]:4d}  {g}   {100*s/tot:5.1f}%")
print(f"{tot:8d}  total tools, n={len(tools)}")

# system text full
sysarr = body["system"]
print("\n=== FULL SYSTEM TEXT ===")
for i, blk in enumerate(sysarr):
    print(f"--- sys[{i}] ({len(blk.get('text',''))} chars) ---")
    print(blk.get("text", ""))
