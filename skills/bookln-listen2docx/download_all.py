# -*- coding: utf-8 -*-
"""书链听力音频批量下载：完整音频 + Text 分段 + LRC 字幕
用法: python download_all.py  (可重复运行, 已下载且大小正确的文件自动跳过)
"""
import json, os, sys, time, urllib.request, random

WORK = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(WORK)
AUDIO = os.path.join(ROOT, "audio")
LRC = os.path.join(ROOT, "lrc")
os.makedirs(AUDIO, exist_ok=True)
os.makedirs(LRC, exist_ok=True)

BASE = "https://mp.zhizhuma.com"
REFERER = "https://mp.zhizhuma.com/qr.html?crcode=1216MDWC6D0&sh=sh"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"

def fetch(url, dst, expect=None, retries=3):
    if os.path.exists(dst):
        if expect is None or abs(os.path.getsize(dst) - expect) < 4096:
            return "skip"
        os.remove(dst)
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": REFERER})
            with urllib.request.urlopen(req, timeout=120) as resp, open(dst + ".part", "wb") as f:
                while True:
                    chunk = resp.read(1 << 16)
                    if not chunk:
                        break
                    f.write(chunk)
            got = os.path.getsize(dst + ".part")
            if expect is None or abs(got - expect) < 4096:
                os.replace(dst + ".part", dst)
                return "ok"
            os.remove(dst + ".part")
        except Exception as e:
            if os.path.exists(dst + ".part"):
                os.remove(dst + ".part")
            if attempt == retries:
                return f"FAIL {e}"
            time.sleep(2 * attempt)
    return "FAIL size-mismatch"

def main():
    cat = json.load(open(os.path.join(WORK, "catalog_merged.json"), encoding="utf-8"))
    keys = sorted(cat.keys(), key=int)
    ok = skip = fail = 0
    for n in keys:
        v = cat[n]
        nn = int(n)
        full = v[0]
        url = BASE + f"/mediaresourceservice/mediaplay.do?resId={full['resId']}&resIdSign={full['sign']}&mediaType=3"
        dst = os.path.join(AUDIO, f"{nn:02d}_full.mp3")
        r = fetch(url, dst, full["len"])
        print(f"[{nn:02d}] full: {r}", flush=True)
        if r.startswith("FAIL"): fail += 1
        elif r == "skip": skip += 1
        else: ok += 1
        for seg in v[1:]:
            t = seg["t"].replace(" ", "")
            url = BASE + f"/mediaresourceservice/mediaplay.do?resId={seg['resId']}&resIdSign={seg['sign']}&mediaType=3"
            dst = os.path.join(AUDIO, f"{nn:02d}_{t}.mp3")
            r = fetch(url, dst, seg["len"])
            if r.startswith("FAIL"): fail += 1
            elif r == "skip": skip += 1
            else: ok += 1
        for seg in v:
            if seg.get("lrc"):
                base = os.path.basename(seg["lrc"])
                dst = os.path.join(LRC, f"{nn:02d}_{base}")
                r = fetch(seg["lrc"], dst)
                if r.startswith("FAIL"): fail += 1
        time.sleep(0.3 + random.random() * 0.4)
    print(f"DONE ok={ok} skip={skip} fail={fail}", flush=True)

if __name__ == "__main__":
    main()
