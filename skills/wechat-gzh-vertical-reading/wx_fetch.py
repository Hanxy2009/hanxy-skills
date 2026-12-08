# -*- coding: utf-8 -*-
"""微信公众号抓取工具 v2（2026-10 反爬机制实证版）

机制结论（本机对照实验，详见 <work-drive>:/AI/files/wechat_gzh_research/微信反爬机制调研报告.md）：
  1) 第一道闸 = UA 白名单。默认工具 UA（curl/x、python-requests/x）必被 302 到
     /mp/wappoc_appmsgcaptcha（"环境异常，完成验证"）；浏览器 UA 放行；
     MicroMessenger（微信内置浏览器）UA 是最稳档位，且不污染 IP。
  2) 第二道闸 = 频率/行为。高频才升级到滑块验证码乃至 IP 封禁。
  3) 偶发 "未知错误"（约 2KB 空页）= 网关软封，等待后可恢复，不是指纹问题。

因此本工具不做指纹伪装，只做行为层治理：
  真实浏览器 UA + 会话 cookie 预热 + 令牌桶限速 + 抖动 + 软封退避 +
  验证页立即停手 + 冷却状态跨会话持久化 + 断点续传。

用法:
  python wx_fetch.py probe                      # 抓取前健康检查（1 次请求）
  python wx_fetch.py info  <url> [--json]       # 只看元数据，不落盘
  python wx_fetch.py article <url> [url...] [--out DIR] [--images]
  python wx_fetch.py article --urls-file list.txt --out DIR
  python wx_fetch.py album <合集URL | biz:album_id> [--all] [--filter 词...] [--out DIR]

关键参数:
  --ua wx|chrome|wxios|auto   默认 wx（MicroMessenger，最稳档位）
  --min-interval 4.0 --jitter 2.0   请求间隔（秒）+ 随机抖动
  --max-retries 2 --retry-wait 45   软封重试次数与基准等待
  --ignore-cooldown            忽略已持久化的冷却（确认已恢复时手动用）
  --proxy http://127.0.0.1:7890     或环境变量 WX_PROXY
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import random
import re
import sys
import time
import urllib.parse
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass

# ---------------------------------------------------------------- 常量

UA = {
    'wx': ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) '
           'Chrome/116.0.0.0 Safari/537.36 NetType/WIFI MicroMessenger/7.0.20.1781(0x6700143B) '
           'WindowsWechat(0x63090a1b) XWEB/9515 Flue'),
    'wxios': ('Mozilla/5.0 (iPhone; CPU iPhone OS 17_5_1 like Mac OS X) AppleWebKit/605.1.15 '
              '(KHTML, like Gecko) Mobile/15E148 MicroMessenger/8.0.49(0x18003128) '
              'NetType/WIFI Language/zh_CN'),
    'chrome': ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
               '(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'),
}

HEADERS = {
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
    'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
    'Accept-Encoding': 'gzip, deflate, br',
    'Upgrade-Insecure-Requests': '1',
}

HOME = 'https://mp.weixin.qq.com/'
PROBE_URL = 'https://mp.weixin.qq.com/s/6lr4zJzS-5TLp3CuiVJKwg'

CACHE = Path(os.environ.get('WX_FETCH_CACHE') or (Path.home() / '.cache' / 'wechat_gzh'))
STATE_FILE = CACHE / 'state.json'
COOKIE_FILE = CACHE / 'cookies.json'
LOG_FILE = CACHE / 'fetch.log'

# 结论取值
OK, ENV_VERIFY, SOFT_BLOCK, DELETED, WX_ONLY, NOT_FOUND, OTHER, LONG_BLOCKED = (
    'OK', 'ENV_VERIFY', 'SOFT_BLOCK', 'DELETED', 'WX_ONLY', 'NOT_FOUND', 'OTHER',
    'LONG_BLOCKED')


def is_long_link(u: str) -> bool:
    return bool(re.search(r'/s\?.*__biz=', u or ''))


def is_short_link(u: str) -> bool:
    return bool(re.search(r'/s/[A-Za-z0-9_-]{10,}', u or ''))


def is_signature_link(u: str) -> bool:
    return 'signature=' in (u or '') and 'src=11' in (u or '')


class CooldownError(RuntimeError):
    pass


# ---------------------------------------------------------------- 状态与日志

def _load_json(p: Path, default):
    try:
        return json.loads(p.read_text(encoding='utf-8'))
    except Exception:
        return default


def _save_json(p: Path, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding='utf-8')


def log(msg: str, quiet: bool = False):
    line = f'[{_dt.datetime.now():%Y-%m-%d %H:%M:%S}] {msg}'
    try:
        CACHE.mkdir(parents=True, exist_ok=True)
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:
        pass
    if not quiet:
        print(msg, flush=True)


# ---------------------------------------------------------------- 限速器

class Governor:
    """令牌桶式节流 + 冷却持久化（跨会话生效）。"""

    def __init__(self, min_interval=4.0, jitter=2.0, ignore_cooldown=False, quiet=False,
                 max_daily=400):
        self.min_interval = max(0.0, min_interval)
        self.jitter = max(0.0, jitter)
        self.quiet = quiet
        self.max_daily = max_daily
        self.state = _load_json(STATE_FILE, {})
        self.last = 0.0
        self.ignore_cooldown = ignore_cooldown
        self.count = 0

    def check_cooldown(self):
        until = float(self.state.get('cooldown_until', 0) or 0)
        remain = until - time.time()
        if remain > 0 and not self.ignore_cooldown:
            reason = self.state.get('cooldown_reason', '')
            raise CooldownError(
                f'处于冷却期，还需 {int(remain)}s（原因: {reason}）。'
                f'确认微信侧已恢复可加 --ignore-cooldown，或删 {STATE_FILE}')
        if remain <= 0 and until:
            self.state['cooldown_until'] = 0
            self.state['cooldown_reason'] = ''
            _save_json(STATE_FILE, self.state)

    def wait(self):
        target = self.last + self.min_interval + random.uniform(0, self.jitter)
        delay = target - time.time()
        if delay > 0:
            time.sleep(delay)
        self.last = time.time()
        self.count += 1
        self._consume_daily()

    def _consume_daily(self):
        """每日请求预算：防脚本失控批量抓取。"""
        today = time.strftime('%Y-%m-%d')
        d = self.state.get('daily') or {}
        if d.get('date') != today:
            d = {'date': today, 'count': 0}
        d['count'] = int(d.get('count', 0)) + 1
        self.state['daily'] = d
        _save_json(STATE_FILE, self.state)
        if self.max_daily and d['count'] > self.max_daily:
            raise CooldownError(
                f'已达每日请求上限 {self.max_daily}（今日第 {d["count"]} 次）。'
                f'请明日再试，或调大 --max-daily。')

    @property
    def long_block_until(self):
        return float(self.state.get('long_block_until', 0) or 0)

    def set_long_block(self, seconds: int, reason: str):
        """长链模式封锁（实测：长链被验证页拦时，短链/搜狗签名链仍放行）。"""
        self.state['long_block_until'] = time.time() + seconds
        self.state['long_block_reason'] = reason
        _save_json(STATE_FILE, self.state)
        log(f'!! 长链模式封锁 {seconds}s（{reason}）。短链/签名链不受影响。', self.quiet)

    def clear_long_block(self):
        self.state['long_block_until'] = 0
        self.state['long_block_reason'] = ''
        _save_json(STATE_FILE, self.state)

    @property
    def daily_count(self):
        d = self.state.get('daily') or {}
        return int(d.get('count', 0)) if d.get('date') == time.strftime('%Y-%m-%d') else 0

    def set_cooldown(self, seconds: int, reason: str):
        self.state['cooldown_until'] = time.time() + seconds
        self.state['cooldown_reason'] = reason
        self.state['cooldown_at'] = time.strftime('%Y-%m-%d %H:%M:%S')
        _save_json(STATE_FILE, self.state)
        log(f'!! 已进入冷却 {seconds}s（{reason}）。恢复前请勿再请求。', self.quiet)

    @property
    def warmup_at(self):
        return float(self.state.get('warmup_at', 0) or 0)

    def mark_warmup(self):
        self.state['warmup_at'] = time.time()
        _save_json(STATE_FILE, self.state)


# ---------------------------------------------------------------- 传输层

class Transport:
    """requests 主传输，curl_cffi 降级；同一份 cookie。

    实测（2026-10）：requests 连续 10+ 次零失败；curl_cffi chrome131 搭配微信 UA
    偶发 curl:(56) Connection reset（疑似 HTTP/2/TLS 组合被重置），故不作首选。
    """

    KINDS = ('requests', 'cffi')

    def __init__(self, kind='requests', ua_key='wx', proxy=None, quiet=False):
        self.kind = kind
        self.ua = UA.get(ua_key, UA['wx'])
        self.quiet = quiet
        self.proxy = proxy
        self.impersonate = None
        self.s = None
        self._build()
        self._load_cookies()

    def _build(self):
        if self.kind == 'cffi':
            try:
                from curl_cffi import requests as cr
                kw = {'impersonate': None}
                for imp in ('chrome131', 'chrome124', 'chrome'):
                    try:
                        self.s = cr.Session(impersonate=imp, proxies=self._proxies())
                        self.impersonate = imp
                        break
                    except TypeError:
                        self.s = cr.Session(impersonate=imp)
                        self.impersonate = imp
                        break
                    except Exception:
                        continue
                if self.s is None:
                    raise RuntimeError('no impersonate profile')
            except Exception as e:
                log(f'curl_cffi 不可用（{e}），回退 requests', self.quiet)
                self.kind = 'requests'
        hdrs = dict(HEADERS)
        if self.kind == 'requests':
            import requests
            self.s = requests.Session()
            if self.proxy:
                self.s.proxies.update({'http': self.proxy, 'https': self.proxy})
            # 没有 brotli 解码器时不能声明 br
            try:
                import brotli  # noqa: F401
            except Exception:
                hdrs['Accept-Encoding'] = 'gzip, deflate'
        self.s.headers.update({'User-Agent': self.ua, **hdrs})

    def _proxies(self):
        return {'http': self.proxy, 'https': self.proxy} if self.proxy else None

    # cookies -----------------------------------------------------
    def _load_cookies(self):
        d = _load_json(COOKIE_FILE, {})
        for k, v in d.items():
            try:
                self.s.cookies.set(k, v, domain='.weixin.qq.com')
            except Exception:
                pass

    def save_cookies(self):
        try:
            if self.kind == 'cffi':
                d = self.s.cookies.get_dict()
            else:
                import requests
                d = requests.utils.dict_from_cookiejar(self.s.cookies)
            if d:
                _save_json(COOKIE_FILE, d)
        except Exception:
            pass

    # request -----------------------------------------------------
    def get(self, url, timeout=25, allow_redirects=True):
        return self.s.get(url, timeout=timeout, allow_redirects=allow_redirects)

    def rotate(self):
        nxt = 'cffi' if self.kind == 'requests' else 'requests'
        log(f'传输层切换: {self.kind} -> {nxt}', self.quiet)
        try:
            self.s.close()
        except Exception:
            pass
        self.kind = nxt
        self._build()
        self._load_cookies()


# ---------------------------------------------------------------- 风控页判定

def classify(resp) -> str:
    url = str(getattr(resp, 'url', '') or '')
    text = getattr(resp, 'text', '') or ''
    # 合集 JSON 接口
    head = text.lstrip()[:400]
    if head.startswith('{') and '"base_resp"' in head:
        return OK
    # 跳转链里出现验证页入口
    try:
        for h in getattr(resp, 'history', []) or []:
            loc = ''
            try:
                loc = h.headers.get('Location', '') or ''
            except Exception:
                pass
            if 'wappoc_appmsgcaptcha' in loc or 'wappoc_appmsgcaptcha' in str(h.url):
                return ENV_VERIFY
    except Exception:
        pass
    if 'wappoc_appmsgcaptcha' in url:
        return ENV_VERIFY
    if 'js_content' in text:
        return OK
    if ('环境异常' in text or '完成验证后即可继续访问' in text
            or '拖动下方滑块' in text or 'wappoc_appmsgcaptcha' in text):
        return ENV_VERIFY
    if '该内容已被发布者删除' in text or '此内容因违规无法查看' in text or '内容已被删除' in text:
        return DELETED
    if '该公众号已迁移' in text or '账号已迁移' in text:
        return DELETED
    if '请在微信客户端打开链接' in text:
        return WX_ONLY
    if '未知错误' in text or '系统繁忙' in text:
        return SOFT_BLOCK
    if len(text) < 8000:
        return SOFT_BLOCK if len(text) < 4000 else OTHER
    return OTHER


def _history_locs(resp):
    out = []
    try:
        for h in getattr(resp, 'history', []) or []:
            try:
                out.append(h.headers.get('Location', ''))
            except Exception:
                pass
    except Exception:
        pass
    return [x for x in out if x]


# ---------------------------------------------------------------- 解析

def _var(html: str, name: str) -> str:
    m = re.search(r'var\s+%s\s*=\s*[\'"]([^\'"]*)[\'"]' % name, html)
    return m.group(1).strip() if m else ''


def _meta(soup, prop: str) -> str:
    t = soup.find('meta', attrs={'property': prop})
    return (t.get('content') or '').strip() if t else ''


def parse_article(html: str, url: str) -> dict:
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'lxml')

    js_name = soup.find(id='js_name')
    nm = re.search(r'var\s+nickname\s*=\s*htmlDecode\(["\']([^"\']*)["\']\)', html)
    account = ((js_name.get_text(strip=True) if js_name else '')
               or (nm.group(1) if nm else '') or _var(html, 'nickname'))

    ct = _var(html, 'ct')
    try:
        pub_dt = _dt.datetime.fromtimestamp(int(ct))
    except Exception:
        pub_dt = None

    body = soup.find(id='js_content')
    text = ''
    images = []
    if body:
        for bad in body.find_all(['script', 'style']):
            bad.decompose()
        text = body.get_text('\n', strip=True)
        for img in body.find_all('img'):
            src = (img.get('data-src') or img.get('src') or '').strip()
            if src and not src.startswith('data:'):
                images.append(src)

    albums = []
    for m in re.finditer(r'appmsgalbum\?[^"\'<>\s]*album_id=\d+', html):
        u = 'https://mp.weixin.qq.com/mp/' + m.group(0).replace('&amp;', '&')
        if u not in albums:
            albums.append(u)

    return {
        'url': url,
        'canonical': _var(html, 'msg_link') or url,
        'title': _var(html, 'msg_title') or _meta(soup, 'og:title'),
        'account': account,
        'author': _var(html, 'author'),
        'pub_time': pub_dt.strftime('%Y-%m-%d %H:%M') if pub_dt else '',
        'pub_ts': int(ct) if ct.isdigit() else 0,
        'digest': _meta(soup, 'og:description'),
        'biz': _var(html, 'biz'),
        'mid': _var(html, 'mid'),
        'idx': _var(html, 'idx'),
        'sn': _var(html, 'sn'),
        'user_name': _var(html, 'user_name'),
        'text': text,
        'chars': len(text),
        'images': images,
        'album_refs': albums,
        'deleted': ('该内容已被发布者删除' in html or '此内容因违规无法查看' in html),
    }


def _safe_name(s: str, maxlen=60) -> str:
    return re.sub(r'[\\/:*?"<>|\r\n]+', '_', s or '').strip()[:maxlen] or 'untitled'


def _norm_url(u: str) -> str:
    """续传索引键归一化：去掉 nwr_flag 归一化参数、锚点与空查询。"""
    u = (u or '').strip()
    u = re.sub(r'[?&]nwr_flag=\d+', '', u)
    u = u.split('#')[0]
    return re.sub(r'[?&]+$', '', u)


def load_index(out: Path) -> dict:
    """断点续传索引：归一化 url -> {file,...}，已抓过的不再发请求。"""
    p = out / '_index.jsonl'
    d = {}
    if p.exists():
        for line in p.read_text(encoding='utf-8').splitlines():
            try:
                e = json.loads(line)
                if e.get('url'):
                    d[_norm_url(e['url'])] = e
            except Exception:
                pass
    return d


def append_index(out: Path, entry: dict):
    try:
        out.mkdir(parents=True, exist_ok=True)
        with open(out / '_index.jsonl', 'a', encoding='utf-8') as f:
            f.write(json.dumps(entry, ensure_ascii=False) + '\n')
    except Exception:
        pass


# ---------------------------------------------------------------- 抓取核心

class Fetcher:
    def __init__(self, ua_key='wx', min_interval=12.0, jitter=6.0, max_retries=2,
                 retry_wait=45, cooldown_env=1800, cooldown_soft=600,
                 cooldown_long=7200, ignore_cooldown=False, proxy=None, quiet=False,
                 warmup=True, max_daily=200):
        self.quiet = quiet
        self.gov = Governor(min_interval, jitter, ignore_cooldown, quiet, max_daily)
        self.cooldown_long = cooldown_long
        self.transport = Transport('requests', ua_key, proxy, quiet)
        self.max_retries = max_retries
        self.retry_wait = retry_wait
        self.cooldown_env = cooldown_env
        self.cooldown_soft = cooldown_soft
        self.warmup = warmup
        self.ua_key = ua_key

    # 预热：普通访客会先打开首页，拿 wxtokenkey 等 cookie
    def _ensure_warmup(self):
        if not self.warmup:
            return
        if time.time() - self.gov.warmup_at < 1200:
            return
        try:
            self.gov.check_cooldown()
            self.gov.wait()
            t0 = time.time()
            r = self.transport.get(HOME, timeout=20)
            v = classify(r)
            self.transport.save_cookies()
            if v == ENV_VERIFY:
                self.gov.set_cooldown(self.cooldown_env, 'ENV_VERIFY(首页预热即被拦)')
                raise CooldownError('首页预热即触发验证页，IP/环境已被标记；请人工验证或稍后再试')
            if v == SOFT_BLOCK:
                log(f'预热异常: {v}（继续尝试）', self.quiet)
            else:
                self.gov.mark_warmup()
                log(f'会话预热完成 ({time.time()-t0:.1f}s)', self.quiet)
        except CooldownError:
            raise
        except Exception as e:
            log(f'预热失败（忽略）: {e}', self.quiet)

    def request(self, url, expect='html'):
        """带策略的请求；返回 (resp, verdict)。验证页立即停手，软封退避重试。"""
        self.gov.check_cooldown()
        # 已知长链模式封锁：直接跳过，不发请求（短链仍可跑）
        if (is_long_link(url) and self.gov.long_block_until > time.time()
                and not self.gov.ignore_cooldown):
            log(f'LONG_BLOCKED 跳过（长链封锁中）: {url[:90]}', self.quiet)
            return None, LONG_BLOCKED
        self._ensure_warmup()
        last_resp, last_v = None, OTHER
        net_err = False
        for attempt in range(self.max_retries + 1):
            self.gov.wait()
            t0 = time.time()
            net_err = False
            try:
                resp = self.transport.get(url)
            except Exception as e:
                net_err = True
                last_resp, last_v = None, OTHER
                log(f'网络异常({type(e).__name__}): {str(e)[:90]}', self.quiet)
            else:
                v = classify(resp)
                last_resp, last_v = resp, v
                log(f'{v:10} {resp.status_code} {len(resp.text or ""):>8}B '
                    f'{time.time()-t0:4.1f}s  {url[:90]}', self.quiet)
                self.transport.save_cookies()
                if v in (OK, DELETED, WX_ONLY, NOT_FOUND):
                    return resp, v
                if v == ENV_VERIFY:
                    if is_long_link(url):
                        # 实测：长链模式被拦后，短链/搜狗签名链仍放行 → 只封长链
                        self.gov.set_long_block(self.cooldown_long, '长链模式验证页')
                        return resp, LONG_BLOCKED
                    self.gov.set_cooldown(self.cooldown_env,
                                          'ENV_VERIFY(滑块/环境异常)')
                    return resp, v
            if attempt < self.max_retries:
                if net_err:
                    # 连接重置多为单条连接问题：立即换传输层，短等待
                    wait = random.uniform(1.5, 3.5)
                    log(f'  网络重试 {attempt+1}/{self.max_retries}: {wait:.1f}s 后换传输层',
                        self.quiet)
                    time.sleep(wait)
                    self.transport.rotate()
                else:
                    wait = self.retry_wait * (attempt + 1) + random.uniform(0, 15)
                    log(f'  软封重试 {attempt+1}/{self.max_retries}: 等待 {int(wait)}s',
                        self.quiet)
                    time.sleep(wait)
                    self.transport.rotate()
        if last_v == SOFT_BLOCK:
            self.gov.set_cooldown(self.cooldown_soft, 'SOFT_BLOCK(未知错误持续)')
        return last_resp, last_v

    # ---------------- 单篇
    def fetch_article(self, url):
        resp, v = self.request(url)
        if v != OK:
            return {'ok': False, 'url': url, 'verdict': v,
                    'error': {
                        ENV_VERIFY: '触发环境验证（滑块）。请用浏览器打开该文人工完成验证后再试；不要自动化破解。',
                        LONG_BLOCKED: '长链模式被验证页封锁（短链/搜狗签名链仍可用）；用 wx_rescue.py 按标题救援。',
                        SOFT_BLOCK: '网关软封（未知错误）。已进入冷却，稍后重试。',
                        DELETED: '文章已删除/违规不可见',
                        WX_ONLY: '该文仅限微信客户端打开',
                    }.get(v, f'未取到正文（{v}）')}
        data = parse_article(resp.text, str(resp.url))
        data['ok'] = bool(data['text'])
        if not data['ok']:
            data['verdict'] = SOFT_BLOCK
            data['error'] = '正文为空（可能是付费/受限文章）'
        else:
            data['verdict'] = OK
        return data


# ---------------------------------------------------------------- 落盘

def save_article(res: dict, out_dir: Path, images=False, quiet=False):
    out_dir.mkdir(parents=True, exist_ok=True)
    fn = out_dir / (_safe_name(res['title']) + '.txt')
    if fn.exists():
        i = 2
        while True:
            alt = out_dir / f"{_safe_name(res['title'])}_{i}.txt"
            if not alt.exists():
                fn = alt
                break
            i += 1
    lines = [
        f"标题: {res['title']}",
        f"公众号: {res['account']}",
        f"作者: {res.get('author', '')}",
        f"时间: {res.get('pub_time', '')}",
        f"URL: {res['url']}",
    ]
    if res.get('digest'):
        lines.append(f"摘要: {res['digest']}")
    if res.get('album_refs'):
        lines.append(f"合集: {' '.join(res['album_refs'][:3])}")
    lines.append('')
    lines.append(res['text'])
    fn.write_text('\n'.join(lines) + '\n', encoding='utf-8')

    if images and res.get('images'):
        img_dir = out_dir / (_safe_name(res['title']) + '_files')
        img_dir.mkdir(exist_ok=True)
        import requests as _rq
        ua = UA['wx']
        ok = 0
        for i, src in enumerate(res['images'], 1):
            try:
                r = _rq.get(src, headers={'User-Agent': ua, 'Referer': 'https://mp.weixin.qq.com/'},
                            timeout=20)
                if r.status_code == 200 and len(r.content) > 512:
                    ext = 'png' if 'png' in r.headers.get('Content-Type', '') else 'jpg'
                    (img_dir / f'{i:02d}.{ext}').write_bytes(r.content)
                    ok += 1
            except Exception:
                pass
        log(f'  图片 {ok}/{len(res["images"])} -> {img_dir.name}', quiet)
    append_index(out_dir, {'url': _norm_url(res['url']), 'file': str(fn), 'title': res['title'],
                           'account': res.get('account', ''), 'pub_time': res.get('pub_time', ''),
                           'chars': res.get('chars', 0),
                           'fetched_at': _dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')})
    return fn


# ---------------------------------------------------------------- 合集

def parse_album_ref(ref: str):
    ref = ref.strip()
    m = re.search(r'__biz=([A-Za-z0-9=%_\-]+).*?album_id=(\d+)', ref)
    if not m:
        m = re.search(r'album_id=(\d+).*?__biz=([A-Za-z0-9=%_\-]+)', ref)
        if m:
            return urllib.parse.unquote(m.group(2)), m.group(1)
    if m:
        return urllib.parse.unquote(m.group(1)), m.group(2)
    if ':' in ref:
        biz, aid = ref.rsplit(':', 1)
        return urllib.parse.unquote(biz.strip()), aid.strip()
    raise ValueError(f'无法解析合集引用: {ref}')


def list_album(fetcher: Fetcher, biz: str, album_id: str, max_pages=50, reverse=True):
    items, seen, total = [], set(), None
    msgid = itemidx = ''
    for page in range(max_pages):
        url = ('https://mp.weixin.qq.com/mp/appmsgalbum?action=getalbum'
               f'&__biz={urllib.parse.quote(biz, safe="")}&album_id={album_id}'
               f'&f=json&count=20&is_reverse={1 if reverse else 0}'
               f'&begin_msgid={msgid}&begin_itemidx={itemidx}')
        resp, v = fetcher.request(url, expect='json')
        if v != OK or resp is None:
            return {'ok': False, 'error': f'合集枚举失败: {v}', 'items': items,
                    'total': total, 'verdict': v}
        try:
            d = resp.json()
        except Exception:
            return {'ok': False, 'error': '合集返回非 JSON（可能被风控页替换）',
                    'items': items, 'total': total, 'verdict': OTHER}
        br = d.get('base_resp', {})
        if br.get('ret') != 0:
            return {'ok': False, 'error': f"ret={br.get('ret')} {br.get('errmsg', '')}",
                    'items': items, 'total': total, 'verdict': OTHER}
        r = d.get('getalbum_resp', {})
        bi = r.get('base_info') or {}
        if bi.get('article_count'):
            total = bi['article_count']
        for it in r.get('article_list', []):
            u = (it.get('url') or '').strip()
            if not u or u in seen:
                continue
            seen.add(u)
            ts = int(it.get('create_time') or 0)
            items.append({
                'title': it.get('title', ''),
                'url': u.replace('http://', 'https://').split('#')[0],
                'ts': ts,
                'time': _dt.datetime.fromtimestamp(ts).strftime('%Y-%m-%d %H:%M') if ts else '',
                'msgid': it.get('msgid', ''),
                'itemidx': it.get('itemidx', ''),
            })
        if str(r.get('continue_flag')) != '1' or not r.get('article_list'):
            break
        last = r['article_list'][-1]
        msgid, itemidx = last.get('msgid', ''), last.get('itemidx', '')
    if total and int(total) > len(items):
        log(f'注意: 枚举到 {len(items)}/{total} 篇（可能触发翻页上限）', fetcher.quiet)
    return {'ok': True, 'items': items, 'total': total, 'verdict': OK}


# ---------------------------------------------------------------- CLI

def _print_json(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=1))


def _make_fetcher(args) -> Fetcher:
    return Fetcher(ua_key=args.ua, min_interval=args.min_interval, jitter=args.jitter,
                   max_retries=args.max_retries, retry_wait=args.retry_wait,
                   cooldown_env=args.cooldown_env, cooldown_soft=args.cooldown_soft,
                   cooldown_long=args.cooldown_long,
                   ignore_cooldown=args.ignore_cooldown,
                   proxy=args.proxy or os.environ.get('WX_PROXY'),
                   quiet=args.quiet, warmup=not args.no_warmup,
                   max_daily=args.max_daily)


def main():
    ap = argparse.ArgumentParser(description='微信公众号抓取 v2（免登录，行为层治理）')
    ap.add_argument('mode', choices=['probe', 'info', 'article', 'album'])
    ap.add_argument('target', nargs='*', help='URL / url 列表 / 合集引用')
    ap.add_argument('--out', default='wx_out')
    ap.add_argument('--urls-file', help='从文件读 URL（每行一个，# 开头忽略）')
    ap.add_argument('--ua', default='wx', choices=['wx', 'wxios', 'chrome', 'auto'])
    ap.add_argument('--min-interval', type=float, default=12.0,
                    help='请求最小间隔（秒）；批量建议 15-25')
    ap.add_argument('--jitter', type=float, default=6.0, help='间隔随机抖动（秒）')
    ap.add_argument('--max-retries', type=int, default=2)
    ap.add_argument('--retry-wait', type=float, default=45)
    ap.add_argument('--cooldown-env', type=int, default=1800)
    ap.add_argument('--cooldown-soft', type=int, default=600)
    ap.add_argument('--cooldown-long', type=int, default=7200,
                    help='长链模式封锁时长（短链不受影响）')
    ap.add_argument('--reset-blocks', action='store_true', help='清除长链封锁与冷却状态')
    ap.add_argument('--max-daily', type=int, default=200, help='每日请求预算（防失控）')
    ap.add_argument('--ignore-cooldown', action='store_true')
    ap.add_argument('--proxy', help='http://127.0.0.1:7890 或 socks5://...')
    ap.add_argument('--no-warmup', action='store_true')
    ap.add_argument('--images', action='store_true', help='同时下载正文图片')
    ap.add_argument('--all', action='store_true', help='album 枚举后逐篇抓正文')
    ap.add_argument('--overwrite', action='store_true', help='忽略续传索引，强制重抓')
    ap.add_argument('--filter', nargs='*', default=[], help='album --all 按标题关键词筛选')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--quiet', action='store_true')
    args = ap.parse_args()

    if args.ua == 'auto':
        args.ua = 'wx'
    out = Path(args.out)

    if args.reset_blocks:
        st = _load_json(STATE_FILE, {})
        st['cooldown_until'] = 0
        st['long_block_until'] = 0
        st['cooldown_reason'] = ''
        st['long_block_reason'] = ''
        _save_json(STATE_FILE, st)
        print('已清除冷却与长链封锁状态')

    urls = list(args.target)
    if args.urls_file:
        for line in Path(args.urls_file).read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if line and not line.startswith('#'):
                urls.append(line)
    if args.limit:
        urls = urls[:args.limit]

    try:
        fetcher = _make_fetcher(args)
    except CooldownError as e:
        print(f'[REFUSED] {e}', file=sys.stderr)
        sys.exit(3)

    # ---------------- probe
    if args.mode == 'probe':
        try:
            resp, v = fetcher.request(urls[0] if urls else PROBE_URL)
            res = {'ok': v == OK, 'verdict': v, 'transport': fetcher.transport.kind,
                   'impersonate': fetcher.transport.impersonate, 'ua': args.ua,
                   'status': getattr(resp, 'status_code', None),
                   'bytes': len(getattr(resp, 'text', '') or ''),
                   'cooldown_until': fetcher.gov.state.get('cooldown_until', 0),
                   'long_block_until': fetcher.gov.state.get('long_block_until', 0),
                   'daily_count': fetcher.gov.daily_count}
            if args.json:
                _print_json(res)
            else:
                print(f"probe: {v} | transport={res['transport']}({res['impersonate']}) "
                      f"ua={args.ua} status={res['status']} bytes={res['bytes']}")
                if v == ENV_VERIFY:
                    print('提示: 请用浏览器打开目标文章人工完成滑块验证，再运行；本工具不自动破解验证码。')
            sys.exit(0 if v == OK else 1)
        except CooldownError as e:
            print(f'[REFUSED] {e}', file=sys.stderr)
            sys.exit(3)

    # ---------------- info
    if args.mode == 'info':
        if not urls:
            ap.error('info 需要至少一个 URL')
        out_res = []
        for u in urls:
            r = fetcher.fetch_article(u)
            out_res.append({k: r.get(k) for k in
                            ('ok', 'verdict', 'title', 'account', 'author', 'pub_time',
                             'digest', 'chars', 'biz', 'mid', 'idx', 'sn', 'url')} | {
                                'images': len(r.get('images', [])),
                                'album_refs': r.get('album_refs', [])})
        _print_json(out_res if len(out_res) > 1 else out_res[0])
        sys.exit(0 if all(x['ok'] for x in out_res) else 2)

    # ---------------- article
    if args.mode == 'article':
        if not urls:
            ap.error('article 需要 URL（或 --urls-file）')
        results, ok, skipped = [], 0, 0
        idx = load_index(out)
        for i, u in enumerate(urls, 1):
            if not args.overwrite and _norm_url(u) in idx and Path(idx[_norm_url(u)].get('file', '')).exists():
                skipped += 1
                log(f'[{i}/{len(urls)}] SKIP 已在索引中: {idx[_norm_url(u)].get("title", "")[:40]}', args.quiet)
                results.append({'ok': True, 'skipped': True, 'url': u,
                                'file': idx[_norm_url(u)].get('file')})
                continue
            log(f'[{i}/{len(urls)}] {u[:100]}', args.quiet)
            try:
                r = fetcher.fetch_article(u)
            except CooldownError as e:
                print(f'[STOP] {e}', file=sys.stderr)
                break
            if r.get('ok'):
                fn = save_article(r, out, images=args.images, quiet=args.quiet)
                ok += 1
                log(f'  OK {r["title"][:40]} | {r["account"]} | {r["pub_time"]} -> {fn.name}',
                    args.quiet)
                results.append({'ok': True, 'title': r['title'], 'account': r['account'],
                                'pub_time': r['pub_time'], 'url': u, 'file': str(fn),
                                'chars': r['chars'], 'images': len(r['images'])})
            else:
                log(f'  FAIL {r.get("error")}', args.quiet)
                results.append({'ok': False, 'url': u, 'verdict': r.get('verdict'),
                                'error': r.get('error')})
                if r.get('verdict') == ENV_VERIFY:
                    print('[STOP] 触发验证页，已停手并写入冷却。', file=sys.stderr)
                    break
                if r.get('verdict') == LONG_BLOCKED:
                    log('  长链模式被封锁，跳过该条（短链/签名链仍可用）', args.quiet)
                    continue
        if args.json:
            _print_json({'ok': ok, 'failed': len(results) - ok - skipped,
                         'skipped': skipped, 'results': results})
        else:
            print(f'done: {ok} ok, {skipped} skipped, '
                  f'{len(results)-ok-skipped} failed -> {out.resolve()}')
        sys.exit(0 if ok + skipped and ok + skipped == len(results) else (2 if ok + skipped else 1))

    # ---------------- album
    if args.mode == 'album':
        if not urls:
            ap.error('album 需要合集 URL 或 biz:album_id')
        biz, aid = parse_album_ref(' '.join(urls))
        res = list_album(fetcher, biz, aid)
        if not res['ok']:
            print(f"[FAIL] {res['error']}", file=sys.stderr)
            sys.exit(1)
        out.mkdir(parents=True, exist_ok=True)
        manifest = out / f'album_{_safe_name(aid)}_manifest.json'
        manifest.write_text(json.dumps({'biz': biz, 'album_id': aid, 'total': res.get('total'),
                                        'enumerated': len(res['items']),
                                        'items': res['items']},
                                       ensure_ascii=False, indent=1), encoding='utf-8')
        log(f"枚举 {len(res['items'])}/{res.get('total')} 篇 -> {manifest.name}", args.quiet)
        for it in res['items']:
            log(f"  {it['time']}  {it['title'][:56]}", args.quiet)
        fetched = skipped = 0
        blocked = []
        if args.all:
            todo = [it for it in res['items']
                    if not args.filter or any(k in it['title'] for k in args.filter)]
            if args.limit:
                todo = todo[:args.limit]
            idx = load_index(out)
            log(f'抓正文: {len(todo)} 篇（filter={args.filter or "无"}）', args.quiet)
            for i, it in enumerate(todo, 1):
                if not args.overwrite and _norm_url(it['url']) in idx and Path(idx[_norm_url(it['url'])].get('file', '')).exists():
                    skipped += 1
                    log(f'  [{i}/{len(todo)}] SKIP 已抓过', args.quiet)
                    continue
                try:
                    r = fetcher.fetch_article(it['url'])
                except CooldownError as e:
                    print(f'[STOP] {e}', file=sys.stderr)
                    break
                if r.get('ok'):
                    save_article(r, out, images=args.images, quiet=args.quiet)
                    fetched += 1
                    log(f'  [{i}/{len(todo)}] OK {r["title"][:40]}', args.quiet)
                else:
                    log(f'  [{i}/{len(todo)}] FAIL {r.get("error")}', args.quiet)
                    if r.get('verdict') == LONG_BLOCKED:
                        # 只封长链：记下来，继续跑（短链/签名链仍可用）
                        blocked.append({'title': it['title'], 'time': it['time'], 'url': it['url']})
                        continue
                    if r.get('verdict') == ENV_VERIFY:
                        print('[STOP] 触发验证页，已停手。', file=sys.stderr)
                        break
        blocked_file = None
        if blocked:
            blocked_file = out / f'blocked_{_safe_name(aid)}.json'
            blocked_file.write_text(json.dumps(
                {'count': len(blocked), 'items': blocked,
                 'note': '长链模式被验证页封锁；用 wx_rescue.py 按标题从搜狗取签名链救援'},
                ensure_ascii=False, indent=1), encoding='utf-8')
            log(f'长链封锁 {len(blocked)} 篇 -> {blocked_file.name}（用 wx_rescue.py 救援）',
                args.quiet)
        if args.json:
            _print_json({'ok': True, 'total': res.get('total'),
                         'enumerated': len(res['items']), 'fetched': fetched,
                         'skipped': skipped, 'blocked': len(blocked),
                         'blocked_file': str(blocked_file) if blocked_file else None,
                         'manifest': str(manifest)})
        sys.exit(0)


if __name__ == '__main__':
    main()
