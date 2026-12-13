# -*- coding: utf-8 -*-
"""张宏强工作室 话题页全量枚举（免登录）。
首页: GET mp/homepage?__biz=&hid=&f=json -> data.data(JSON str).appmsg_list 前6条
翻页: POST mp/homepage?__biz=&hid=&tid=&action=appmsg_list&f=json&begin=6&count=50 -> appmsg_list
连续空页/无 aid 即停。产出 urls/homepage_manifest.jsonl（sn 永久直链+标题+摘要+日期）。"""
import requests, re, json, time, html, datetime, sys

UA = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 MicroMessenger/8.0.50"
BIZ = "MzU3NTg0MzYzOQ=="
BASE = r"<home>\.zcode\workspace\1795620260764-e59d672c-baf7-4430-b278-e987abe7be94\zhanghongqiang"
OUT = BASE + r"\urls\homepage_manifest.jsonl"

s = requests.Session()
s.headers.update({"User-Agent": UA})

def norm(link):
    link = html.unescape(link).replace("&amp;", "&").replace("http://", "https://")
    link = link.split("#")[0]
    link = re.sub(r"[&?]scene=\d+", "", link)
    return link

def rec(it, hid):
    link = norm(it.get("link", ""))
    m = re.search(r"sn=([0-9a-f]+)", link)
    sn = m.group(1) if m else ""
    st = it.get("sendtime") or 0
    date = datetime.datetime.fromtimestamp(st).strftime("%Y-%m-%d") if st else ""
    return {"key": it.get("aid") or sn, "sn": sn, "mid": it.get("appmsgid"), "idx": it.get("itemidx"),
            "title": (it.get("title") or "").strip(), "digest": (it.get("digest") or "").strip(),
            "date": date, "url": link, "hid": hid}

seen = {}
empty_streak = 0
for hid in range(1, 40):
    referer = "https://mp.weixin.qq.com/mp/homepage?__biz=%s&hid=%d" % (BIZ.replace("=", "%3D"), hid)
    s.headers["Referer"] = referer
    try:
        r = s.get("https://mp.weixin.qq.com/mp/homepage", params={"__biz": BIZ, "hid": hid, "f": "json"}, timeout=20)
        d = r.json().get("data") or {}
        inner = d.get("data")
        first = json.loads(inner).get("appmsg_list", []) if isinstance(inner, str) else []
        hp = d.get("homepage") or {}
        tid = hp.get("tid", 1)
        cnt = d.get("appmsg_cnt")
    except Exception as e:
        print("hid", hid, "FIRST ERR", e, flush=True); break
    if not first:
        empty_streak += 1
        print("hid", hid, "EMPTY (streak %d)" % empty_streak, flush=True)
        if empty_streak >= 3: break
        time.sleep(1.5); continue
    empty_streak = 0
    got = {it.get("aid"): rec(it, hid) for it in first if it.get("aid")}
    begin = len(first)
    while True:  # POST 翻页
        time.sleep(2.2)
        try:
            p = s.post("https://mp.weixin.qq.com/mp/homepage",
                       params={"__biz": BIZ, "hid": hid, "tid": tid, "action": "appmsg_list",
                               "f": "json", "begin": begin, "count": 50, "r": str(int(time.time())), "appmsg_token": ""},
                       timeout=20)
            lst = p.json().get("appmsg_list") or []
        except Exception as e:
            print("hid", hid, "PAGE ERR", e, flush=True); break
        if not lst: break
        for it in lst:
            if it.get("aid") and it["aid"] not in got: got[it["aid"]] = rec(it, hid)
        begin += len(lst)
        if len(lst) < 50: break
    newn = 0
    for k, v in got.items():
        if k not in seen: seen[k] = v; newn += 1
    print("hid", hid, "cnt=%s got=%d new=%d total=%d" % (cnt, len(got), newn, len(seen)), flush=True)
    time.sleep(2.5)

with open(OUT, "w", encoding="utf-8") as f:
    for v in sorted(seen.values(), key=lambda x: x.get("date") or ""):
        f.write(json.dumps(v, ensure_ascii=False) + "\n")
print("DONE total", len(seen), "->", OUT)
