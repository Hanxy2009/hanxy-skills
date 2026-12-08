# -*- coding: utf-8 -*-
"""搜狗签名链救援：为"长链模式被验证页封锁"的文章取一条当次可用的签名直链。

背景（2026-10-17 实证）：批量抓取触发 wappoc 滑块后，`/s?__biz=` 长链会被持久封锁
（短链 `/s/xxx` 与搜狗签名链 `?src=11&timestamp=..&signature=..` 仍放行）。
本脚本按标题回搜狗 → 同会话解析 /link → 立刻用 requests 抓正文。

用法:
  python wx_rescue.py --blocked DIR/blocked_xxx.json --out DIR [--limit 3]
  python wx_rescue.py --titles list.txt --out DIR
  python wx_rescue.py --title "文章标题" --account "公众号名" --out DIR [--dry-run]

限制（务必遵守）:
  - 搜狗每会话只放行约 10-14 次 /link 解析；本脚本默认 --limit 3、间隔 25-40s。
  - /link token 几分钟过期且绑会话：解析后必须立刻抓，不能缓存。
  - 触发搜狗验证码（antispider）即停手，换时段再来。
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
try:
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

import wx_fetch as W

UA = W.UA['chrome']
SEARCH = 'https://weixin.sogou.com/weixin?type=2&query={q}'
HOME = 'https://weixin.sogou.com/'


def _norm_title(t: str) -> str:
    t = re.sub(r'<[^>]+>', '', t or '')
    t = re.sub(r'[\s\u3000·—\-—_|｜:：,，.。!！?？“”"\'‘’《》<>()（）\[\]【】]', '', t)
    return t.lower()


def new_session():
    import requests
    s = requests.Session()
    s.headers.update({
        'User-Agent': UA,
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
    })
    try:
        s.get(HOME, timeout=20)
    except Exception:
        pass
    return s


def sogou_search(sess, query: str):
    url = SEARCH.format(q=urllib.parse.quote_plus(query))
    r = sess.get(url, headers={'Referer': HOME}, timeout=25)
    html = r.text or ''
    if ('antispider' in html or '/antispider/' in str(r.url)
            or '请输入验证码' in html):
        return None, 'SOGOU_CAPTCHA'
    return html, 'OK'


def parse_results(html: str):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'lxml')
    out = []
    for box in soup.select('div.txt-box'):
        a = box.find('a', href=re.compile(r'^/link\?url='))
        if not a:
            continue
        title = (box.select_one('h3').get_text(' ', strip=True) if box.select_one('h3')
                 else a.get_text(' ', strip=True))
        acc_el = box.select_one('a.account') or box.select_one('span.account')
        acc = acc_el.get_text(strip=True) if acc_el else ''
        link = a['href'].replace('&amp;', '&')
        out.append({'title': title, 'account': acc, 'link': link})
    return out


def pick(results, title: str, account: str = ''):
    nt = _norm_title(title)
    best = None
    for r in results:
        nrt = _norm_title(r['title'])
        if not nrt:
            continue
        if nrt == nt:
            score = 1.0
        elif nt in nrt or nrt in nt:
            score = min(len(nt), len(nrt)) / max(len(nt), len(nrt))
        else:
            continue
        if account and r['account']:
            na = _norm_title(account)
            if na and na not in _norm_title(r['account']) and _norm_title(r['account']) not in na:
                score -= 0.3
        if best is None or score > best[0]:
            best = (score, r)
    return best[1] if best and best[0] >= 0.75 else None


def resolve_link(sess, link: str, referer: str) -> str:
    r = sess.get('https://weixin.sogou.com' + link, headers={'Referer': referer}, timeout=25)
    frags = re.findall(r"url \+= '([^']*)'", r.text or '')
    if not frags:
        return ''
    u = ''.join(frags).replace('&amp;', '&')
    return u.replace('http://', 'https://')


def fetch_signature(sess, url: str):
    r = sess.get(url, headers={'User-Agent': UA, 'Accept-Language': 'zh-CN,zh;q=0.9'},
                 timeout=25)
    v = W.classify(r)
    if v != W.OK:
        return {'ok': False, 'verdict': v}
    d = W.parse_article(r.text, url)
    d['ok'] = bool(d['text'])
    d['verdict'] = W.OK if d['ok'] else W.SOFT_BLOCK
    return d


def load_items(args):
    items = []
    if args.blocked:
        d = json.loads(Path(args.blocked).read_text(encoding='utf-8'))
        items += [{'title': x['title'], 'account': x.get('account', '')}
                  for x in d.get('items', []) if x.get('title')]
    if args.titles:
        for line in Path(args.titles).read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            if '||' in line:
                t, a = line.split('||', 1)
                items.append({'title': t.strip(), 'account': a.strip()})
            else:
                items.append({'title': line, 'account': ''})
    for t in args.title or []:
        items.append({'title': t, 'account': args.account or ''})
    # 去重
    seen, out = set(), []
    for it in items:
        k = _norm_title(it['title'])
        if k and k not in seen:
            seen.add(k)
            out.append(it)
    return out


def main():
    ap = argparse.ArgumentParser(description='搜狗签名链救援（长链被封锁时用）')
    ap.add_argument('--blocked', help='wx_fetch.py album 产出的 blocked_*.json')
    ap.add_argument('--titles', help='文本文件，每行 标题 或 标题||公众号')
    ap.add_argument('--title', action='append', help='直接指定标题（可多次）')
    ap.add_argument('--account', default='', help='配合 --title 的公众号名')
    ap.add_argument('--out', default='wx_out')
    ap.add_argument('--limit', type=int, default=3, help='本次最多救援几篇（保护搜狗额度）')
    ap.add_argument('--min-interval', type=float, default=25.0, help='篇间间隔基准秒')
    ap.add_argument('--jitter', type=float, default=10.0)
    ap.add_argument('--dry-run', action='store_true', help='只搜索匹配，不解析 /link、不抓正文')
    args = ap.parse_args()

    items = load_items(args)
    if not items:
        ap.error('没有待救援条目：用 --blocked / --titles / --title 指定')
    items = items[:max(1, args.limit)]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    sess = new_session()
    ok = fail = 0
    used = 0
    for i, it in enumerate(items, 1):
        if i > 1:
            time.sleep(args.min_interval + random.uniform(0, args.jitter))
        title, account = it['title'], it.get('account', '')
        print(f"[{i}/{len(items)}] 搜索: {title[:60]}")
        queries = [f'"{title}"']
        if account:
            queries[0] += f' {account}'
        queries.append(title + (f' {account}' if account else ''))
        html, status = '', 'NO_RESULT'
        results = []
        for q in queries:
            if used:
                time.sleep(2.0)
            html, status = sogou_search(sess, q)
            used += 1
            if status == 'SOGOU_CAPTCHA':
                print('  !! 搜狗验证码，停手（换时段再试）', file=sys.stderr)
                print(f'done: {ok} ok, {fail} failed', file=sys.stderr)
                sys.exit(3)
            results = parse_results(html)
            if results:
                break
        hit = pick(results, title, account)
        if not hit:
            print(f'  MISS（搜狗 {len(results)} 条结果，无可靠匹配）')
            fail += 1
            continue
        print(f"  匹配: {hit['title'][:50]} | {hit['account']}")
        if args.dry_run:
            ok += 1
            continue
        real = resolve_link(sess, hit['link'], HOME)
        if not real.startswith('http'):
            print('  RESOLVE-FAIL（/link 失效或额度用尽）')
            fail += 1
            continue
        time.sleep(2.0)
        res = fetch_signature(sess, real)
        if not res.get('ok'):
            print(f"  FETCH-FAIL {res.get('verdict')}")
            fail += 1
            continue
        fn = W.save_article(res, out, quiet=True)
        ok += 1
        print(f"  OK {res['title'][:44]} | {res['pub_time']} -> {fn.name}")

    print(f'done: {ok} ok, {fail} failed -> {out.resolve()}')
    sys.exit(0 if ok and not fail else (2 if ok else 1))


if __name__ == '__main__':
    main()
