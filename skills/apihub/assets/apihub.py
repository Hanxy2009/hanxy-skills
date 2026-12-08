#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apihub — 玩客云文件库 API Key 网关（纯标准库，armv7 友好）.

设备接入：请求头 `Authorization: Bearer <API Key>`（或 `X-API-Key`）。公网设备只需
「网址 + API Key」即可读写文件库；key 的生效时间窗 / 目录范围 / 只读写 / 限额
由 /admin/ 后台管理。

后台边界：/admin/ 与 /api/admin/ 仅限可信源（RFC1918、Tailnet 100.64/10、loopback、
fe80/fc00）且口令会话；公网经 tailscale funnel 反代到达时来源表现为 loopback，
此时读取 X-Forwarded-For 判定真实来源，非可信即 403。

数据源 = config.root 直读（缺省 /mnt/usb）。删除默认进 /.trash/<日期>/（同 filehub
约定）。所有路径先做逻辑归一（防 ../ 逃逸），再过 disk_path 的 realpath 锚定；
deny_roots 前缀（.trash/.snapshots）任何 key 不可见。

用法: python3 apihub.py [HOME_DIR]   # HOME_DIR 缺省脚本所在目录
HOME_DIR 下应有 config.json / admin.html；keys.json / access.log 自动生成（600）。
"""
VERSION = "1.0.0 (2026-11-18)"

import hashlib
import hmac
import ipaddress
import json
import mimetypes
import os
import re
import secrets
import shutil
import socket
import ssl
import sys
import threading
import time
import urllib.parse
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_JSON_BODY = 1 << 16
CHUNK = 256 * 1024
MAX_LOG_BYTES = 5 * 1024 * 1024
LOG_TAIL_KEEP = 2000
MAX_LIST_ENTRIES = 5000
LIST_DEPTH_MAX = 5
SESSION_TTL_S = 12 * 3600
LOGIN_MAX_FAILS = 8
LOGIN_WINDOW_S = 600
BADKEY_MAX = 30
BADKEY_WINDOW_S = 60
RATE_KEEP_S = 900
FLUSH_EVERY_S = 60

BASE = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE, "config.json")
KEYS_PATH = os.path.join(BASE, "keys.json")
LOG_PATH = os.path.join(BASE, "access.log")
ADMIN_HTML_PATH = os.path.join(BASE, "admin.html")

DEFAULT_CONFIG = {
    "port": 8096,
    "root": "/mnt/usb",
    "admin_pw_sha256": "",            # 空=未初始化，首次可信源访问 /admin 引导设口令
    "trusted_nets": ["127.0.0.0/8", "::1/128", "<lan-ip>/16", "172.16.0.0/12",
                     "<lan-ip>/8", "<ts-ip>/10", "fe80::/10", "fc00::/7"],
    "deny_roots": ["/.trash", "/.snapshots"],
    "rate_limit_default": 120,        # req/min
    "max_upload_mb_default": 256,
    "upload_hard_cap_mb": 2048,
    "funnel_url": "https://onecloud.taildd411c.ts.net:10000",
    "fast_channel_note": "v6 直达速度快（大文件）；funnel 域名固定（脚本/管理）",
    # TLS 高速公网通道（2026-11-20）：自签证书，客户端 pinned pubkey 校验（pin 非机密可公开分发）
    "tls_port": 8443,
    "tls_cert": "/opt/apihub/tls/api.pem",
    "tls_key": "/opt/apihub/tls/api.key",
    "tls_pin": "",
}

CONFIG = {}
ROOT_PATH = None          # Path
ROOT_R = None            # resolved
DENY_PREFIXES = []
KEYS = {}                # id -> dict
KEY_INDEX = {}           # key_hash -> id
_sessions = {}           # token -> expiry（内存，重启失效）
_buckets = {}            # key_id -> [tokens, last_ts]
_badkey = {}             # ip -> [count, first_ts]
_login_fail = {}         # ip -> [count, first_ts]
_keys_lock = threading.Lock()
_stats_dirty = threading.Event()
_log_lock = threading.Lock()
_gua_cache = {"t": 0.0, "v": ""}
_start_ts = time.time()


# ---------- 配置 / 存储 ----------

def load_config():
    global CONFIG, ROOT_PATH, ROOT_R, DENY_PREFIXES
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    except (OSError, ValueError):
        cfg = {}
    if not isinstance(cfg, dict):
        cfg = {}
    for k, v in DEFAULT_CONFIG.items():
        cfg.setdefault(k, v)
    CONFIG = cfg
    ROOT_PATH = os.path.abspath(str(cfg.get("root") or "/mnt/usb"))
    ROOT_R = os.path.realpath(ROOT_PATH)
    DENY_PREFIXES = [norm_logical(str(r)) for r in cfg.get("deny_roots") or []]


def atomic_write(path, data, mode=0o600):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)
    try:
        os.chmod(path, mode)
    except OSError:
        pass


def load_keys():
    global KEYS, KEY_INDEX
    try:
        with open(KEYS_PATH, "r", encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError):
        doc = {}
    lst = doc.get("keys") if isinstance(doc, dict) else None
    KEYS = {}
    KEY_INDEX = {}
    for k in lst or []:
        if isinstance(k, dict) and k.get("key_hash"):
            KEYS[k.get("id") or ("k_" + secrets.token_hex(4))] = k
            KEY_INDEX[k["key_hash"]] = k.get("id")
    save_keys()


def save_keys():
    with _keys_lock:
        doc = {"keys": [KEYS[k] for k in sorted(KEYS)]}
        atomic_write(KEYS_PATH, json.dumps(doc, ensure_ascii=False, indent=1))


def iso_now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def parse_time(s):
    """ISO/`Y-m-d H:M[:S]` -> epoch（本机时区）。空/None -> None。解析失败 -> None。"""
    if not s:
        return None
    s = str(s).strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return time.mktime(datetime.strptime(s, fmt).timetuple())
        except ValueError:
            continue
    return None


# ---------- 日志 ----------

def log_line(src, action, status, nbytes):
    line = "%s | %-24s | %-46s | %s | %s\n" % (
        time.strftime("%Y-%m-%d %H:%M:%S"), src[:24], action[:46], status, nbytes)
    with _log_lock:
        try:
            if os.path.isfile(LOG_PATH) and os.path.getsize(LOG_PATH) > MAX_LOG_BYTES:
                with open(LOG_PATH, "r", encoding="utf-8", errors="replace") as f:
                    tail = f.readlines()[-LOG_TAIL_KEEP:]
                tmp = LOG_PATH + ".tmp"
                with open(tmp, "w", encoding="utf-8", errors="replace") as f:
                    f.writelines(tail)
                os.replace(tmp, LOG_PATH)
            with open(LOG_PATH, "a", encoding="utf-8", errors="replace") as f:
                f.write(line)
        except OSError:
            pass


def log_tail(n=200):
    try:
        with open(LOG_PATH, "r", encoding="utf-8", errors="replace") as f:
            return f.readlines()[-int(n):]
    except OSError:
        return []


# ---------- IP / 信任 ----------

def normalize_ip(raw):
    try:
        ip = ipaddress.ip_address(raw)
    except ValueError:
        return None
    mapped = getattr(ip, "ipv4_mapped", None)
    return mapped if mapped is not None else ip


def is_loopback(ip):
    return ip is not None and ip.is_loopback


def ip_in_nets(ip, nets):
    if ip is None:
        return False
    for n in nets:
        try:
            net = ipaddress.ip_network(str(n), strict=False)
        except ValueError:
            continue
        try:
            if ip.version == net.version and ip in net:
                return True
        except TypeError:
            continue
    return False


def parse_xff(xff):
    """返回首个可解析条目；无效返回 None。"""
    if not xff:
        return None
    for part in str(xff).split(","):
        ip = normalize_ip(part.strip())
        if ip:
            return ip
    return None


# ---------- 路径安全 ----------

def norm_logical(q):
    """逻辑路径归一：必须 / 开头；折叠重复斜杠；手工解析 . 与 ..，不触文件系统。
    越出根（../ 出 /）直接抛 ValueError。"""
    if not isinstance(q, str):
        raise ValueError("path required")
    if not q.startswith("/"):
        raise ValueError("path must start with /")
    parts = []
    for seg in q.split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            if not parts:
                raise ValueError("path escapes root")
            parts.pop()
            continue
        parts.append(seg)
    return "/" + "/".join(parts)


def disk_path(logical):
    """逻辑路径 -> 真实路径；realpath 锚定 root，越界抛 ValueError（同 filehub）。"""
    if not logical.startswith("/"):
        raise ValueError("path must start with /")
    p = os.path.realpath(os.path.join(ROOT_R, logical.lstrip("/")))
    if p != ROOT_R and not p.startswith(ROOT_R + os.sep):
        raise ValueError("path outside root")
    return p


def denied_norm(n):
    for d in DENY_PREFIXES:
        if n == d or n.startswith(d + "/"):
            return True
    return False


def norm_root_prefix(r):
    r = norm_logical(r)
    return r if r == "/" else r.rstrip("/")


def in_scope(n, roots):
    """n（归一逻辑路径）是否落在 key.roots 任一前缀内。"""
    if denied_norm(n):
        return False
    for r in roots or []:
        try:
            rp = norm_root_prefix(r)
        except ValueError:
            continue
        if rp == "/" or n == rp or n.startswith(rp + "/"):
            return True
    return False




# ---------- Key 校验（鉴权中间件） ----------

def extract_key(headers):
    a = headers.get("Authorization") or ""
    m = re.match(r"^\s*[Bb]earer\s+(\S+)\s*$", a)
    if m:
        return m.group(1)
    k = headers.get("X-API-Key")
    if k:
        return k.strip()
    return None


def badkey_hit(ip):
    now = time.time()
    rec = _badkey.get(ip)
    if not rec or now - rec[1] > BADKEY_WINDOW_S:
        _badkey[ip] = [1, now]
        return False
    rec[0] += 1
    return rec[0] > BADKEY_MAX


def rate_ok(key_id, limit):
    now = time.time()
    b = _buckets.get(key_id)
    if not b or now - b[1] > RATE_KEEP_S:
        _buckets[key_id] = [limit - 1, now]
        return True
    b[0] = min(limit, b[0] + (now - b[1]) * limit / 60.0)
    b[1] = now
    if b[0] >= 1:
        b[0] -= 1
        return True
    return False


def touch_stats(key, src, ok):
    st = key.setdefault("stats", {})
    st["req_ok"] = st.get("req_ok", 0) + (1 if ok else 0)
    st["denied"] = st.get("denied", 0) + (0 if ok else 1)
    st["last_used"] = iso_now()
    st["last_ip"] = src
    _stats_dirty.set()


def check_key(raw, eff_ip, peer_ip, via_proxy):
    """返回 (key, None) 或 (None, (http_status, error_text))。"""
    if not raw:
        return None, (401, "missing API key (Authorization: Bearer <key>)")
    kh = hashlib.sha256(raw.encode("utf-8", "surrogateescape")).hexdigest()
    kid = KEY_INDEX.get(kh)
    key = KEYS.get(kid) if kid else None
    if key is None:
        if badkey_hit(str(eff_ip or peer_ip or "-")):
            return None, (429, "too many invalid keys, try later")
        return None, (401, "invalid api key")
    if not key.get("enabled", True):
        return key, (403, "key disabled/revoked")
    vf = parse_time(key.get("valid_from"))
    ex = parse_time(key.get("expires_at"))
    now = time.time()
    if vf is not None and now < vf:
        return key, (403, "key not yet valid (from %s)" % key.get("valid_from"))
    if ex is not None and now > ex:
        return key, (403, "key expired at %s" % key.get("expires_at"))
    allow = key.get("ip_allow") or []
    if allow and not ip_in_nets(eff_ip if (via_proxy and eff_ip) else peer_ip, allow):
        return key, (403, "source ip not in key allowlist")
    if not rate_ok(key["id"], int(key.get("rate_limit") or CONFIG["rate_limit_default"])):
        return key, (429, "rate limit exceeded")
    return key, None


# ---------- 通道探测 ----------

def detect_gua():
    """当前公网 GUA。逻辑与 entry-gateway 运行时探测一致（该机实测验证）：
    跳过容器/隧道网卡，取 2xxx/3xxx 公网段，排除文档段/6to4/CF 段；缓存 5 分钟。"""
    now = time.time()
    if now - _gua_cache["t"] < 300:
        return _gua_cache["v"]
    gua = ""
    try:
        with open("/proc/net/if_inet6") as f:
            for line in f:
                fl = line.split()
                if len(fl) < 6:
                    continue
                raw, ifname = fl[0], fl[5]
                if ifname in ("lo", "tailscale0", "docker0") or \
                        ifname.startswith(("veth", "br-", "docker")):
                    continue
                try:
                    ip = ipaddress.IPv6Address(":".join(
                        raw[i:i + 4] for i in range(0, 32, 4)))
                except ValueError:
                    continue
                s = str(ip)
                if s.startswith(("2", "3")) and not s.startswith(
                        ("2001:db8", "2002:", "2a00:dd80", "2606:4700")):
                    gua = s
                    break
    except OSError:
        pass
    _gua_cache["t"] = now
    _gua_cache["v"] = gua
    return gua


def channels_info():
    port = int(CONFIG["port"])
    gua = detect_gua()
    lan = ""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        lan = s.getsockname()[0]
        s.close()
    except OSError:
        pass
    tp = int(CONFIG.get("tls_port") or 0)
    tls_on = bool(tp) and os.path.isfile(str(CONFIG.get("tls_cert") or "")) \
        and os.path.isfile(str(CONFIG.get("tls_key") or ""))
    chans = [
        {"id": "funnel", "url": CONFIG.get("funnel_url") or "", "kind": "fixed",
         "tls": "standard", "note": "域名固定，任何网络可用；带宽小（管理/小文件）"},
    ]
    if tls_on and gua:
        chans.append({"id": "ipv6-tls", "url": "https://[%s]:%d" % (gua, tp), "kind": "fast",
                      "tls": "pinned-pubkey", "pin": CONFIG.get("tls_pin") or "",
                      "note": "公网 v6 直达+TLS，速度快；前缀约 3 天一变（以本端点为准）"})
    elif gua:
        chans.append({"id": "ipv6", "url": "http://[%s]:%d" % (gua, port), "kind": "fast",
                      "tls": "none", "note": "公网 v6 直达（明文，仅应急）；前缀约 3 天一变"})
    chans.append({"id": "lan", "url": ("http://%s:%d" % (lan, port)) if lan else "",
                  "kind": "lan", "tls": "none", "note": "内网直连（LAN 信任边界）"})
    return chans


# ---------- HTTP ----------

def guess_type(fp):
    t, _ = mimetypes.guess_type(fp)
    if t is None:
        return "application/octet-stream"
    if t.startswith("text/") or t in ("application/json", "application/javascript"):
        return t + "; charset=utf-8"
    if t.startswith("video/") or t in ("application/pdf",):
        return t
    return t


class Hub(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "apihub/1.0"

    # ---- 基础 ----

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Authorization, X-API-Key, Content-Type, Range")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, OPTIONS")
        self.send_header("Access-Control-Max-Age", "86400")

    def _src(self):
        peer = self.client_address[0] if self.client_address else "-"
        peer_ip = normalize_ip(peer)
        xff = self.headers.get("X-Forwarded-For")
        via = bool(xff) and is_loopback(peer_ip)
        eff = parse_xff(xff) if via else None
        shown = str(eff) if eff else str(peer_ip or peer)
        return shown, peer_ip, eff, via

    def _json(self, obj, status=200, cors=False):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        if cors:
            self._cors()
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass
        return len(body)

    def _err(self, status, msg, cors=False):
        return self._json({"ok": False, "error": msg}, status, cors)

    def _read_qs(self):
        return urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)

    def _route(self):
        return urllib.parse.urlsplit(self.path).path

    # ---- 鉴权辅助 ----

    def _authed(self, write=False):
        """校验 key 并返回 key；失败已发响应并记日志，返回 None。"""
        shown, peer_ip, eff, via = self._src()
        key, err = check_key(extract_key(self.headers), eff, peer_ip, via)
        if err:
            if key is not None:
                touch_stats(key, shown, ok=False)
            if self.command in ("POST", "PUT"):
                self.close_connection = True  # 不让未读的请求体串到下个请求
            self._err(err[0], err[1], cors=True)
            log_line(shown, "AUTH %s" % (key.get("name") if key else "?"), err[0], 0)
            return None
        if write and key.get("perm") != "rw":
            touch_stats(key, shown, ok=False)
            if self.command in ("POST", "PUT"):
                self.close_connection = True
            self._err(403, "read-only key", cors=True)
            log_line(shown, "AUTH %s (ro)" % key.get("name"), 403, 0)
            return None
        return (key, shown, peer_ip, eff, via)

    def _qpath(self, qs, field, default=None):
        """query 里的路径参数 -> 归一逻辑路径；非法/越界已发响应并返回 (None, False/True)。
        返回 (n, ok)。"""
        v = (qs.get(field) or [""])[0]
        if not v and default is not None:
            v = default
        try:
            n = norm_logical(v)
        except ValueError:
            self._err(400, "bad path", cors=True)
            return None, False
        return n, True

    # ---- GET ----

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        try:
            self._get()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:  # 兜底：不留半截响应
            try:
                self._err(500, "internal: %s" % e.__class__.__name__)
            except Exception:
                pass

    def _get(self):
        r = self._route()
        shown = self._src()[0]

        if r == "/healthz" or r == "/api/v1/ping":
            return self._json({"ok": True, "name": "apihub", "version": VERSION,
                               "time": iso_now()}, 200, cors=True)
        if r == "/api/v1":
            return self._json({"ok": True, "name": "apihub", "version": VERSION,
                               "auth": "Authorization: Bearer <API Key>（或 X-API-Key）",
                               "endpoints": ["/api/v1/ping", "/api/v1/whoami", "/api/v1/list?path=&depth=",
                                             "/api/v1/stat?path=", "/api/v1/get?path=[&dl=1]",
                                             "/api/v1/put?path=[&overwrite=0]（PUT/POST raw body）",
                                             "/api/v1/mkdir?path=", "/api/v1/delete?path=[&perm=1]",
                                             "/api/v1/move?from=&to=", "/api/v1/endpoint.json",
                                             "/api/v1/help.txt"],
                               "channels": channels_info()}, 200, cors=True)
        if r == "/api/v1/help.txt":
            body = HELP_TXT.replace("__VERSION__", VERSION).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self._cors()
            self.end_headers()
            self.wfile.write(body)
            return
        if r == "/api/v1/endpoint.json":
            return self._json({"ok": True, "channels": channels_info(),
                               "auth": "bearer-or-x-api-key"}, 200, cors=True)

        if r.startswith("/api/v1/"):
            res = self._authed(write=False)
            if res is None:
                return
            key, shown, peer_ip, eff, via = res
            qs = self._read_qs()

            if r == "/api/v1/whoami":
                ex = parse_time(key.get("expires_at"))
                return self._json({"ok": True, "name": key.get("name"), "id": key["id"],
                                   "perm": key.get("perm"), "roots": key.get("roots"),
                                   "valid_from": key.get("valid_from"),
                                   "expires_at": key.get("expires_at"),
                                   "expires_in_days": round((ex - time.time()) / 86400, 1) if ex else None,
                                   "rate_limit": key.get("rate_limit"),
                                   "max_upload_mb": key.get("max_upload_mb"),
                                   "ip_allow": key.get("ip_allow") or []}, 200, cors=True)

            if r == "/api/v1/list":
                n, ok = self._qpath(qs, "path", "/")
                if not ok:
                    return
                if not in_scope(n, key.get("roots") or []):
                    touch_stats(key, shown, False)
                    return self._err(403, "out-of-scope", cors=True)
                fp = disk_path(n)
                if not fp or not os.path.exists(fp):
                    return self._err(404, "not found", cors=True)
                if os.path.isfile(fp):
                    st = os.stat(fp)
                    return self._json({"ok": True, "path": n, "dir": False, "size": st.st_size,
                                       "mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(st.st_mtime))},
                                      200, cors=True)
                try:
                    depth = max(1, min(LIST_DEPTH_MAX, int((qs.get("depth") or ["1"])[0])))
                except ValueError:
                    depth = 1
                out = []
                truncated = [False]

                def walk(d, rel, lv):
                    if lv > depth or len(out) >= MAX_LIST_ENTRIES:
                        if len(out) >= MAX_LIST_ENTRIES:
                            truncated[0] = True
                        return
                    try:
                        entries = sorted(os.scandir(d), key=lambda e: (not e.is_dir(follow_symlinks=False), e.name))
                    except OSError:
                        return
                    for e in entries:
                        if len(out) >= MAX_LIST_ENTRIES:
                            truncated[0] = True
                            return
                        rp = rel + "/" + e.name
                        if denied_norm(norm_logical(rp)):
                            continue
                        try:
                            isd = e.is_dir(follow_symlinks=False)
                            sz = 0 if isd else e.stat(follow_symlinks=False).st_size
                            mt = e.stat(follow_symlinks=False).st_mtime
                        except OSError:
                            continue
                        out.append({"name": e.name, "path": rp, "dir": isd, "size": sz,
                                    "mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(mt))})
                        if isd:
                            walk(e.path, rp, lv + 1)

                if not os.path.isdir(fp):
                    return self._err(404, "not found", cors=True)
                walk(fp, n.rstrip("/") if n != "/" else "", 1)
                touch_stats(key, shown, True)
                log_line(shown, "%s LIST %s" % (key.get("name"), n), 200, len(out))
                return self._json({"ok": True, "path": n, "depth": depth, "count": len(out),
                                   "truncated": truncated[0], "entries": out}, 200, cors=True)

            if r == "/api/v1/stat":
                n, ok = self._qpath(qs, "path", "/")
                if not ok:
                    return
                if not in_scope(n, key.get("roots") or []):
                    touch_stats(key, shown, False)
                    return self._err(403, "out-of-scope", cors=True)
                fp = disk_path(n)
                if not os.path.exists(fp):
                    return self._err(404, "not found", cors=True)
                st = os.stat(fp)
                touch_stats(key, shown, True)
                return self._json({"ok": True, "path": n, "dir": os.path.isdir(fp),
                                   "size": st.st_size,
                                   "mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(st.st_mtime))},
                                  200, cors=True)

            if r == "/api/v1/get":
                n, ok = self._qpath(qs, "path")
                if not ok:
                    return
                if not in_scope(n, key.get("roots") or []):
                    touch_stats(key, shown, False)
                    return self._err(403, "out-of-scope", cors=True)
                fp = disk_path(n)
                if not os.path.isfile(fp):
                    return self._err(404, "not a file", cors=True)
                return self._stream(fp, n, key, shown)

            return self._err(404, "unknown endpoint", cors=True)

        if r.startswith("/api/admin/"):
            res = self._admin_guard()
            if res is False:
                return
            qs = self._read_qs()
            if r == "/api/admin/session":
                return self._json({"ok": True, "trusted": True,
                                   "has_pw": bool(CONFIG.get("admin_pw_sha256")),
                                   "authed": self._sess_ok()}, 200)
            if r == "/api/admin/keys":
                return self._json({"ok": True, "keys": self._key_views()}, 200)
            if r == "/api/admin/channels":
                return self._json({"ok": True, "channels": channels_info(),
                                   "port": CONFIG["port"], "note": CONFIG.get("fast_channel_note", "")}, 200)
            if r == "/api/admin/roots":
                try:
                    dirs = sorted([e.name for e in os.scandir(ROOT_R) if e.is_dir(follow_symlinks=False)
                                   and not e.name.startswith(".") and e.name != "lost+found"])
                except OSError:
                    dirs = []
                return self._json({"ok": True, "root": ROOT_R, "dirs": dirs,
                                   "deny": DENY_PREFIXES}, 200)
            if r == "/api/admin/log":
                n = (qs.get("n") or ["200"])[0]
                try:
                    n = max(1, min(2000, int(n)))
                except ValueError:
                    n = 200
                return self._json({"ok": True, "lines": log_tail(n)}, 200)
            return self._err(404, "unknown admin endpoint")

        if r == "/admin" or r.startswith("/admin/"):
            return self._serve_admin()

        return self._err(404, "not found")

    # ---- 文件流 ----

    def _stream(self, fp, n, key, shown):
        size = os.path.getsize(fp)
        rng = self.headers.get("Range")
        start, end = 0, size - 1
        status = 200
        if rng:
            m = re.match(r"^bytes=(\d*)-(\d*)$", rng.strip())
            if m:
                a, b = m.group(1), m.group(2)
                if a == "" and b == "":
                    rng = None
                elif a == "":
                    start = max(0, size - int(b))
                    status = 206
                elif b == "":
                    start = int(a)
                    end = size - 1
                    status = 206
                else:
                    start, end = int(a), min(size - 1, int(b))
                    status = 206
                if start >= size or start > end:
                    self.send_response(416)
                    self.send_header("Content-Range", "bytes */%d" % size)
                    self.send_header("Content-Length", "0")
                    self._cors()
                    self.end_headers()
                    touch_stats(key, shown, False)
                    log_line(shown, "%s GET %s (bad range)" % (key.get("name"), n), 416, 0)
                    return
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", guess_type(n))
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        if status == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        dl = (self._read_qs().get("dl") or [""])[0] in ("1", "true")
        if dl:
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''%s" %
                             urllib.parse.quote(os.path.basename(n)))
        self._cors()
        self.end_headers()
        sent = 0
        try:
            with open(fp, "rb") as f:
                f.seek(start)
                left = length
                while left > 0:
                    chunk = f.read(min(CHUNK, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    sent += len(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass
        touch_stats(key, shown, True)
        log_line(shown, "%s GET %s%s" % (key.get("name"), n, " rng" if status == 206 else ""), status, sent)

    # ---- PUT / POST ----

    def do_PUT(self):
        self._write("PUT")

    def do_POST(self):
        r = self._route()
        if r.startswith("/api/admin/"):
            return self._admin_post(r)
        self._write("POST")

    def _write(self, method):
        try:
            r = self._route()
            shown = self._src()[0]

            if r.startswith("/api/admin/"):
                return self._err(405, "use POST for admin ops")

            if not r.startswith("/api/v1/"):
                return self._err(404, "not found")
            qs = self._read_qs()

            if r == "/api/v1/put":
                res = self._authed(write=True)
                if res is None:
                    return
                key, shown, peer_ip, eff, via = res
                return self._put(key, shown, qs)
            if r == "/api/v1/mkdir":
                res = self._authed(write=True)
                if res is None:
                    return
                key, shown, _, _, _ = res
                n, ok = self._qpath(qs, "path")
                if not ok:
                    return
                if not in_scope(n, key.get("roots") or []):
                    touch_stats(key, shown, False)
                    return self._err(403, "out-of-scope", cors=True)
                fp = disk_path(n)
                try:
                    os.makedirs(fp, exist_ok=True)
                except OSError as e:
                    return self._err(400, str(e), cors=True)
                touch_stats(key, shown, True)
                log_line(shown, "%s MKDIR %s" % (key.get("name"), n), 200, 0)
                return self._json({"ok": True, "path": n}, 200, cors=True)
            if r == "/api/v1/delete":
                res = self._authed(write=True)
                if res is None:
                    return
                key, shown, _, _, _ = res
                n, ok = self._qpath(qs, "path")
                if not ok:
                    return
                if n == "/" or not in_scope(n, key.get("roots") or []):
                    touch_stats(key, shown, False)
                    return self._err(403, "out-of-scope", cors=True)
                fp = disk_path(n)
                if not os.path.exists(fp):
                    return self._err(404, "not found", cors=True)
                perm = (qs.get("perm") or [""])[0] in ("1", "true")
                if perm:
                    if os.path.isdir(fp):
                        shutil.rmtree(fp)
                    else:
                        os.unlink(fp)
                    where = "perm-deleted"
                else:
                    tdir = os.path.join(ROOT_R, ".trash", time.strftime("%Y%m%d"))
                    os.makedirs(tdir, exist_ok=True)
                    tgt = os.path.join(tdir, os.path.relpath(fp, ROOT_R))
                    os.makedirs(os.path.dirname(tgt), exist_ok=True)
                    i = 1
                    base_t = tgt
                    while os.path.exists(tgt):
                        stem, extp = os.path.splitext(os.path.basename(base_t))
                        tgt = os.path.join(os.path.dirname(base_t), "%s-%d%s" % (stem, i, extp))
                        i += 1
                    os.rename(fp, tgt)
                    where = "trashed"
                touch_stats(key, shown, True)
                log_line(shown, "%s DEL %s (%s)" % (key.get("name"), n, where), 200, 0)
                return self._json({"ok": True, "path": n, "mode": where}, 200, cors=True)
            if r == "/api/v1/move":
                res = self._authed(write=True)
                if res is None:
                    return
                key, shown, _, _, _ = res
                src, ok1 = self._qpath(qs, "from")
                dst, ok2 = self._qpath(qs, "to")
                if not ok1 or not ok2:
                    return
                if src == "/" or dst == "/":
                    return self._err(400, "need from&to", cors=True)
                roots = key.get("roots") or []
                if not in_scope(src, roots) or not in_scope(dst, roots):
                    touch_stats(key, shown, False)
                    return self._err(403, "out-of-scope", cors=True)
                if dst == src or dst.startswith(src + "/"):
                    return self._err(400, "cannot move into itself", cors=True)
                sfp, dfp = disk_path(src), disk_path(dst)
                if not os.path.exists(sfp):
                    return self._err(404, "source not found", cors=True)
                if os.path.exists(dfp):
                    if os.path.isdir(dfp) and os.listdir(dfp):
                        return self._err(409, "target not empty", cors=True)
                try:
                    os.makedirs(os.path.dirname(dfp), exist_ok=True)
                    os.replace(sfp, dfp)
                except OSError as e:
                    return self._err(400, str(e), cors=True)
                touch_stats(key, shown, True)
                log_line(shown, "%s MOVE %s->%s" % (key.get("name"), src, dst), 200, 0)
                return self._json({"ok": True, "from": src, "to": dst}, 200, cors=True)
            return self._err(404, "unknown endpoint", cors=True)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            try:
                self._err(500, "internal: %s" % e.__class__.__name__)
            except Exception:
                pass

    def _put(self, key, shown, qs):
        n, ok = self._qpath(qs, "path")
        if not ok:
            return
        if n == "/" or not in_scope(n, key.get("roots") or []):
            touch_stats(key, shown, False)
            return self._err(403, "out-of-scope", cors=True)
        fp = disk_path(n)
        cap = min(int(key.get("max_upload_mb") or CONFIG["max_upload_mb_default"]),
                  int(CONFIG.get("upload_hard_cap_mb", 2048))) * 1024 * 1024
        cl = self.headers.get("Content-Length")
        if cl is None:
            self.close_connection = True
            return self._err(411, "Content-Length required (curl -T works)", cors=True)
        try:
            total = int(cl)
        except ValueError:
            self.close_connection = True
            return self._err(400, "bad Content-Length", cors=True)
        if total > cap:
            touch_stats(key, shown, False)
            self.close_connection = True
            return self._err(413, "too large (limit %dMB)" % (cap // (1024 * 1024)), cors=True)
        if (qs.get("overwrite") or ["1"])[0] in ("0", "false") and os.path.exists(fp):
            self.close_connection = True
            return self._err(409, "exists", cors=True)
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        part = os.path.join(os.path.dirname(fp), ".upart-%s" % secrets.token_hex(4))
        received = 0
        try:
            with open(part, "wb") as f:
                left = total
                while left > 0:
                    chunk = self.rfile.read(min(CHUNK, left))
                    if not chunk:
                        break
                    received += len(chunk)
                    if received > cap:
                        raise ValueError("over cap")
                    f.write(chunk)
                    left -= len(chunk)
            if received != total:
                raise ValueError("incomplete body")
            os.replace(part, fp)
        except Exception as e:
            try:
                if os.path.exists(part):
                    os.unlink(part)
            except OSError:
                pass
            touch_stats(key, shown, False)
            log_line(shown, "%s PUT %s fail" % (key.get("name"), n), 400, received)
            return self._err(400, "upload failed: %s" % e.__class__.__name__, cors=True)
        touch_stats(key, shown, True)
        log_line(shown, "%s PUT %s" % (key.get("name"), n), 200, received)
        return self._json({"ok": True, "path": n, "size": received}, 200, cors=True)

    # ---- 后台 ----

    def _admin_trusted(self):
        """可信源判定。经本机反代（tailscale serve/funnel：源表现为 loopback）时
        **只认 X-Forwarded-For 的真实来源**：公网 funnel 流量 eff=公网 IP → 不可信；
        tailnet serve 流量 eff=100.x → 可信。无 XFF 的 loopback 直连（本机/SSH 隧道）可信。"""
        shown, peer_ip, eff, via = self._src()
        if via:
            return (eff is not None and ip_in_nets(eff, CONFIG["trusted_nets"])), shown
        if is_loopback(peer_ip) or ip_in_nets(peer_ip, CONFIG["trusted_nets"]):
            return True, shown
        return False, shown

    def _sess_ok(self):
        tok = self._cookie("ah_sess")
        if not tok:
            return False
        exp = _sessions.get(tok)
        if exp is None:
            return False
        if exp < time.time():
            _sessions.pop(tok, None)
            return False
        return True

    def _cookie(self, name):
        ck = self.headers.get("Cookie") or ""
        for part in ck.split(";"):
            k, _, v = part.strip().partition("=")
            if k == name:
                return v
        return None

    def _admin_guard(self):
        """返回 True/False；False 已发响应。可信源检查在口令会话前。"""
        trusted, shown = self._admin_trusted()
        if not trusted:
            log_line(shown, "ADMIN blocked (untrusted)", 403, 0)
            self._err(403, "admin reachable only from LAN/Tailnet/SSH tunnel")
            return False
        if not self._sess_ok() and not self._route().endswith("/session"):
            # session 查询允许未登录（前端探测）；其余需会话
            self._err(401, "admin session required")
            return False
        return True

    def _serve_admin(self):
        trusted, shown = self._admin_trusted()
        if not trusted:
            log_line(shown, "GET /admin (untrusted)", 403, 0)
            return self._err(403, "admin reachable only from LAN/Tailnet/SSH tunnel")
        try:
            with open(ADMIN_HTML_PATH, "rb") as f:
                html = f.read()
        except OSError:
            html = b"<h1>admin.html missing</h1>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(html)))
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(html)
        return len(html)

    def _key_views(self):
        out = []
        now = time.time()
        for k in KEYS.values():
            ex = parse_time(k.get("expires_at"))
            vf = parse_time(k.get("valid_from"))
            if not k.get("enabled", True):
                state = "disabled"
            elif vf and now < vf:
                state = "pending"
            elif ex and now > ex:
                state = "expired"
            else:
                state = "active"
            v = {x: k.get(x) for x in ("id", "name", "prefix", "roots", "perm",
                                       "valid_from", "expires_at", "enabled", "ip_allow",
                                       "rate_limit", "max_upload_mb", "created_at", "note", "stats")}
            v["state"] = state
            v["expires_in_days"] = round((ex - now) / 86400, 1) if ex else None
            out.append(v)
        return sorted(out, key=lambda x: (x["state"] != "active", x["name"]))

    def _admin_post(self, r):
        shown, peer_ip, eff, via = self._src()
        trusted, _ = self._admin_trusted()
        if not trusted:
            log_line(shown, "POST %s blocked" % r, 403, 0)
            self.close_connection = True
            return self._err(403, "admin reachable only from LAN/Tailnet/SSH tunnel")

        body = self._json_body()
        if body is None:
            return

        if r == "/api/admin/setup":
            if CONFIG.get("admin_pw_sha256"):
                return self._err(409, "password already set")
            pw = str(body.get("password") or "")
            if len(pw) < 8:
                return self._err(400, "password too short (>=8)")
            CONFIG["admin_pw_sha256"] = hashlib.sha256(pw.encode()).hexdigest()
            atomic_write(CONFIG_PATH, json.dumps(CONFIG, ensure_ascii=False, indent=1), 0o600)
            log_line(shown, "ADMIN setup-pw", 200, 0)
            return self._json({"ok": True})

        if r == "/api/admin/login":
            fails = _login_fail.get(shown)
            if fails and fails[0] >= LOGIN_MAX_FAILS and time.time() - fails[1] < LOGIN_WINDOW_S:
                return self._err(429, "too many failures, wait 10 min")
            stored = CONFIG.get("admin_pw_sha256") or ""
            if not stored:
                return self._err(409, "no password yet, use /api/admin/setup")
            pw = str(body.get("password") or "")
            if hmac.compare_digest(hashlib.sha256(pw.encode()).hexdigest(), stored):
                _login_fail.pop(shown, None)
                tok = secrets.token_urlsafe(24)
                _sessions[tok] = time.time() + SESSION_TTL_S
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                b = json.dumps({"ok": True}).encode()
                self.send_header("Content-Length", str(len(b)))
                self.send_header("Set-Cookie",
                                 "ah_sess=%s; Path=/; HttpOnly; SameSite=Strict; Max-Age=%d" % (tok, SESSION_TTL_S))
                self.end_headers()
                self.wfile.write(b)
                log_line(shown, "ADMIN login ok", 200, 0)
                return
            rec = _login_fail.get(shown)
            if not rec or time.time() - rec[1] > LOGIN_WINDOW_S:
                _login_fail[shown] = [1, time.time()]
            else:
                rec[0] += 1
            log_line(shown, "ADMIN login fail", 401, 0)
            return self._err(401, "wrong password")

        if r == "/api/admin/logout":
            tok = self._cookie("ah_sess")
            if tok:
                _sessions.pop(tok, None)
            log_line(shown, "ADMIN logout", 200, 0)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", "11")
            self.send_header("Set-Cookie", "ah_sess=; Path=/; HttpOnly; Max-Age=0")
            self.end_headers()
            self.wfile.write(b'{"ok":true}')
            return

        # 以下需已登录
        if not self._sess_ok():
            return self._err(401, "admin session required")

        if r == "/api/admin/keys/create":
            name = str(body.get("name") or "").strip()
            if not name:
                return self._err(400, "name required")
            roots = body.get("roots") or []
            if not isinstance(roots, list) or not roots:
                return self._err(400, "roots required")
            try:
                roots = [norm_logical(str(x)) for x in roots]
            except ValueError:
                return self._err(400, "bad root path")
            for x in roots:
                if denied_norm(x):
                    return self._err(400, "root not allowed: %s" % x)
            perm = "rw" if body.get("perm") == "rw" else "ro"
            raw = "ocapi_" + secrets.token_urlsafe(32)
            key = {
                "id": "k_" + secrets.token_hex(5),
                "name": name[:60],
                "key_hash": hashlib.sha256(raw.encode()).hexdigest(),
                "prefix": raw[:14],
                "roots": roots,
                "perm": perm,
                "valid_from": str(body.get("valid_from") or "").strip() or iso_now(),
                "expires_at": self._calc_expiry(body),
                "enabled": True,
                "ip_allow": [str(x) for x in (body.get("ip_allow") or []) if str(x).strip()],
                "rate_limit": int(body.get("rate_limit") or CONFIG["rate_limit_default"]),
                "max_upload_mb": int(body.get("max_upload_mb") or CONFIG["max_upload_mb_default"]),
                "created_at": iso_now(),
                "note": str(body.get("note") or "")[:200],
                "stats": {"req_ok": 0, "denied": 0, "last_used": "", "last_ip": ""},
            }
            KEYS[key["id"]] = key
            KEY_INDEX[key["key_hash"]] = key["id"]
            save_keys()
            log_line(shown, "ADMIN create %s(%s)" % (name, perm), 200, 0)
            return self._json({"ok": True, "key": raw, "id": key["id"]})

        if r == "/api/admin/keys/update":
            kid = body.get("id")
            key = KEYS.get(kid)
            if not key:
                return self._err(404, "no such key")
            for f in ("name", "note"):
                if f in body:
                    key[f] = str(body[f])[:60 if f == "name" else 200]
            if "roots" in body:
                try:
                    key["roots"] = [norm_logical(str(x)) for x in body["roots"]]
                except (ValueError, TypeError):
                    return self._err(400, "bad roots")
                for x in key["roots"]:
                    if denied_norm(x):
                        return self._err(400, "root not allowed: %s" % x)
            if "perm" in body:
                key["perm"] = "rw" if body["perm"] == "rw" else "ro"
            if "enabled" in body:
                key["enabled"] = bool(body["enabled"])
            if "ip_allow" in body:
                key["ip_allow"] = [str(x) for x in (body.get("ip_allow") or []) if str(x).strip()]
            if "rate_limit" in body:
                key["rate_limit"] = int(body["rate_limit"])
            if "max_upload_mb" in body:
                key["max_upload_mb"] = int(body["max_upload_mb"])
            if "valid_from" in body:
                key["valid_from"] = str(body["valid_from"]).strip()
            if "expires_at" in body or "valid_days" in body:
                key["expires_at"] = self._calc_expiry(body)
            save_keys()
            log_line(shown, "ADMIN update %s" % key.get("name"), 200, 0)
            return self._json({"ok": True})

        if r == "/api/admin/keys/revoke":
            kid = body.get("id")
            key = KEYS.pop(kid, None)
            if not key:
                return self._err(404, "no such key")
            KEY_INDEX.pop(key.get("key_hash"), None)
            _buckets.pop(kid, None)
            save_keys()
            log_line(shown, "ADMIN revoke %s" % key.get("name"), 200, 0)
            return self._json({"ok": True})

        if r == "/api/admin/keys/rotate":
            kid = body.get("id")
            key = KEYS.get(kid)
            if not key:
                return self._err(404, "no such key")
            KEY_INDEX.pop(key.get("key_hash"), None)
            raw = "ocapi_" + secrets.token_urlsafe(32)
            key["key_hash"] = hashlib.sha256(raw.encode()).hexdigest()
            key["prefix"] = raw[:14]
            KEY_INDEX[key["key_hash"]] = kid
            save_keys()
            log_line(shown, "ADMIN rotate %s" % key.get("name"), 200, 0)
            return self._json({"ok": True, "key": raw})

        return self._err(404, "unknown admin op")

    def _calc_expiry(self, body):
        if "expires_at" in body and str(body.get("expires_at") or "").strip() not in ("", "null", "none"):
            s = str(body["expires_at"]).strip()
            if parse_time(s) is None:
                return None
            return s
        vd = body.get("valid_days")
        if vd is not None and str(vd).strip() not in ("", "0", "null"):
            try:
                return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() + float(vd) * 86400))
            except (ValueError, OverflowError):
                return None
        if "expires_at" in body:
            return None  # 显式清空 => 永久
        return None

    def _json_body(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._err(400, "bad length")
        if n <= 0:
            return {}
        if n > MAX_JSON_BODY:
            self.close_connection = True
            return self._err(413, "body too large")
        raw = self.rfile.read(n)
        try:
            body = json.loads(raw.decode("utf-8"))
            return body if isinstance(body, dict) else {}
        except ValueError:
            self._err(400, "bad json")
            return None

    def log_message(self, fmt, *args):  # 走自己的 access.log
        pass


HELP_TXT = """apihub — 玩客云文件库 API（__VERSION__）

接入方式：只需「网址 + API Key」。两种头任选：
  Authorization: Bearer <API Key>
  X-API-Key: <API Key>

通道选择（GET /api/v1/endpoint.json 可自动获取）：
  - funnel 固定域名：任何网络可用，带宽小，适合脚本/管理/小文件
  - 公网 IPv6 直达：速度快，适合大文件（前缀约 3 天一变）

curl 示例（BASE 换成你的通道网址）：
  curl -s -H "Authorization: Bearer $KEY" "$BASE/api/v1/whoami"
  curl -s -H "Authorization: Bearer $KEY" "$BASE/api/v1/list?path=/devices"
  curl -s -H "Authorization: Bearer $KEY" "$BASE/api/v1/get?path=/devices/手机/a.md" -o a.md
  curl -s -H "Authorization: Bearer $KEY" -T big.zip "$BASE/api/v1/put?path=/devices/手机/big.zip"
  curl -s -X POST -H "Authorization: Bearer $KEY" "$BASE/api/v1/delete?path=/devices/手机/old.txt"
  # 断点续传：
  curl -s -C - -H "Authorization: Bearer $KEY" "$BASE/api/v1/get?path=/downloads/x.bin" -o x.bin

Python 示例：
  import requests
  H = {"Authorization": "Bearer <KEY>"}
  r = requests.get(BASE + "/api/v1/list?path=/", headers=H).json()
  open("x.bin", "wb").write(requests.get(BASE + "/api/v1/get?path=/downloads/x.bin", headers=H).content)

端点：ping / endpoint.json / help.txt / whoami / list?path=&depth= / stat?path= /
      get?path=[&dl=1]（支持 Range）/ put?path=[&overwrite=0]（raw body）/
      mkdir?path= / delete?path=[&perm=1] / move?from=&to=
错误：401 缺/错 key；403 过期/未生效/越界/只读/停用/非白名单 IP；413 超限额；429 限流。
"""


class Server6(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    address_family = socket.AF_INET6

    def server_bind(self):
        try:
            self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
        except (AttributeError, OSError):
            pass
        super().server_bind()


def maintenance():
    while True:
        time.sleep(30)
        try:
            now = time.time()
            if _stats_dirty.is_set() and now - getattr(maintenance, "_last_flush", 0) >= FLUSH_EVERY_S:
                maintenance._last_flush = now
                _stats_dirty.clear()
                save_keys()
            for t in [k for k, v in _sessions.items() if v < now]:
                _sessions.pop(t, None)
            for d in (_badkey, _login_fail, _buckets):
                for k in list(d.keys()):
                    if now - d[k][1] > max(LOGIN_WINDOW_S, BADKEY_WINDOW_S, RATE_KEEP_S):
                        d.pop(k, None)
        except Exception:
            pass


def _make_server(port, ssl_ctx=None):
    class Srv(ThreadingHTTPServer):
        daemon_threads = True
        allow_reuse_address = True
        address_family = socket.AF_INET6

        def server_bind(self):
            try:
                self.socket.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)
            except (AttributeError, OSError):
                pass
            super().server_bind()
            if ssl_ctx is not None:
                self.socket = ssl_ctx.wrap_socket(self.socket, server_side=True)
    try:
        return Srv(("::", port), Hub)
    except OSError:
        return ThreadingHTTPServer(("0.0.0.0", port), Hub)


def main():
    load_config()
    load_keys()
    threading.Thread(target=maintenance, daemon=True).start()
    port = int(CONFIG["port"])
    srv = _make_server(port)
    print("apihub %s listening :%d root=%s" % (VERSION, port, ROOT_R), flush=True)
    tp = int(CONFIG.get("tls_port") or 0)
    cert, key = str(CONFIG.get("tls_cert") or ""), str(CONFIG.get("tls_key") or "")
    if tp and os.path.isfile(cert) and os.path.isfile(key):
        try:
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.minimum_version = ssl.TLSVersion.TLSv1_2
            ctx.load_cert_chain(cert, key)
            tsrv = _make_server(tp, ctx)
            threading.Thread(target=tsrv.serve_forever, daemon=True).start()
            print("apihub TLS listening :%d" % tp, flush=True)
        except Exception as exc:  # noqa: BLE001
            print("TLS listener fail (plain HTTP still up): %s" % exc, flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
