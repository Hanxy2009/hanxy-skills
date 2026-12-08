#!/usr/bin/env python3
"""RTS kit 完整性校验: 按 manifest.json 重算 sha256"""
import hashlib, json, os, sys
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
m = json.load(open(os.path.join(root, "_rts-kit", "manifest.json")))
bad = miss = 0
for rel, h in m["files"].items():
    p = os.path.join(root, rel.replace("/", os.sep))
    if not os.path.exists(p):
        print("缺失", rel); miss += 1; continue
    if hashlib.sha256(open(p,"rb").read()).hexdigest() != h:
        print("改动", rel); bad += 1
n = len(m["files"])
print(f"{n-miss-bad}/{n} PASS" + ("" if not miss and not bad else f"（缺失{miss} 改动{bad}）"))
sys.exit(1 if (miss or bad) else 0)
