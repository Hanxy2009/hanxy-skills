import json, os, glob, collections, statistics

ROOT = r"<home>\.zcode\cli\rollout"
files = glob.glob(os.path.join(ROOT, "model-io-*.jsonl"))
print("files:", len(files))

by_model = collections.defaultdict(list)
bad = 0
for f in files:
    try:
        with open(f, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except Exception:
                    bad += 1
                    continue
                m = rec.get("model") or {}
                key = f"{m.get('providerId')}/{m.get('modelId')}"
                body = (rec.get("request") or {}).get("body") or {}
                if "system" in body or "tools" in body:
                    by_model[key].append((rec.get("completedAt", ""), body))
    except Exception as e:
        print("ERR", f, e)

print("bad jsonl lines:", bad)
print("\n=== models seen (n requests) ===")
for k, v in sorted(by_model.items(), key=lambda x: -len(x[1])):
    print(f"{len(v):5d}  {k}")
