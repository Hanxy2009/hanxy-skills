# -*- coding: utf-8 -*-
"""单遍流程: 搜索页->解析->同会话解析跳转链->抓全文 (curl子进程, 共享cookie jar)"""
import json, os, re, subprocess, sys, time, html as htmllib

TMP = os.path.dirname(os.path.abspath(__file__))
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
OUT = r"I:\AI\files\张宏强工作室_作文纵向阅读\articles"
JAR = os.path.join(TMP, "jar2.txt")

QUERIES = [
    ('"%E5%86%99%E6%B7%B1%E5%86%99%E9%80%8F%22+%E5%BC%A0%E5%AE%8F%E5%BC%BA', 3),
    ('%E5%BC%A0%E5%AE%8F%E5%BC%BA%E5%B7%A5%E4%BD%9C%E5%AE%A4', 10),
]
WANT = None  # None=全部; 或标题关键词列表

def curl(url, referer=None, tries=3):
    cmd = ["curl", "-s", "-b", JAR, "-c", JAR, "-A", UA,
           "--compressed", "--max-time", "40"]
    if referer:
        cmd += ["-e", referer]
    cmd.append(url)
    for i in range(tries):
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=60)
            if r.returncode == 0 and r.stdout:
                return r.stdout.decode("utf-8", "ignore")
        except Exception as e:
            print("  curl retry", e)
        time.sleep(2)
    return ""

def strip_tags(s):
    s = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", "", s)
    s = re.sub(r"(?i)<br\s*/?>", "\n", s)
    s = re.sub(r"(?i)</(p|div|section|h\d|li|tr)>", "\n", s)
    s = re.sub(r"<[^>]+>", "", s)
    s = htmllib.unescape(s)
    s = re.sub(r"[ \t\u3000]+", " ", s)
    s = re.sub(r"\n\s*\n+", "\n", s)
    return s.strip()

def parse_list(page_html):
    items = []
    blocks = re.split(r'<div class="txt-box">', page_html)[1:]
    for b in blocks:
        m_t = re.search(r'>([^<>]{4,120})</a>', b)
        m_l = re.search(r'href="(/link\?url=[^"]+)"', b)
        if not (m_t and m_l):
            continue
        title = strip_tags(m_t.group(1))
        link = m_l.group(1).replace("&amp;", "&").replace(" ", "%20")
        items.append({"title": title, "link": link})
    return items

def resolve(link, referer):
    page = curl("https://weixin.sogou.com" + link, referer)
    frags = re.findall(r"url \+= '([^']*)'", page)
    return "".join(frags) if frags else ""

def article(page_html):
    t = re.search(r'property="og:title" content="([^"]*)"', page_html) or \
        re.search(r'<h1[^>]*>(.*?)</h1>', page_html, re.S)
    title = strip_tags(t.group(1)) if t else ""
    acc = re.search(r'id="js_name"[^>]*>\s*(.*?)\s*</', page_html, re.S)
    pt = re.search(r"var createTime = '([^']*)'", page_html) or \
         re.search(r'id="publish_time"[^>]*>([^<]*)<', page_html)
    c = ""
    m = re.search(r'id="js_content"[^>]*>(.*?)<script', page_html, re.S)
    if m:
        c = strip_tags(m.group(1))
    return title, (acc.group(1).strip() if acc else ""), (pt.group(1) if pt else ""), c

def main():
    if os.path.exists(JAR):
        os.remove(JAR)
    curl("https://weixin.sogou.com/")
    done, skip = set(), set()
    if os.path.exists(OUT):
        skip = {f[:-4] for f in os.listdir(OUT) if f.endswith(".txt")}
    stat = {"ok": 0, "fail": 0, "skip": 0}
    for q, pages in QUERIES:
        for p in range(1, pages + 1):
            surl = f"https://weixin.sogou.com/weixin?type=2&query={q}&page={p}"
            html = curl(surl, "https://weixin.sogou.com/")
            if "antispider" in html or "验证码" in html:
                print(f"CAPTCHA q={q[:16]} p={p}"); continue
            items = parse_list(html)
            print(f"--- q p{p}: {len(items)} items")
            for it in items:
                if it["title"] in done:
                    continue
                done.add(it["title"])
                if WANT and not any(w in it["title"] for w in WANT):
                    continue
                safe = re.sub(r'[\\/:*?"<>| ]', "_", it["title"])[:60]
                if safe in skip:
                    stat["skip"] += 1; continue
                real = resolve(it["link"], surl)
                if not real.startswith("http"):
                    print(f"  FAIL {it['title']}"); stat["fail"] += 1; time.sleep(1.5); continue
                page = curl(real, "https://weixin.sogou.com/")
                t, acc, pt, c = article(page)
                if len(c) < 300:
                    print(f"  EMPTY {it['title']} -> {t} len={len(c)}"); stat["fail"] += 1
                    time.sleep(1.5); continue
                with open(os.path.join(OUT, safe + ".txt"), "w", encoding="utf-8") as f:
                    f.write(f"标题: {t}\n公众号: {acc}\n时间: {pt}\nURL: {real}\n\n{c}\n")
                print(f"  OK {t} | {pt} | {len(c)}字")
                stat["ok"] += 1
                time.sleep(2)
            time.sleep(1.5)
    print("DONE", stat)

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    if len(sys.argv) > 1:
        WANT = sys.argv[1:]
    main()
