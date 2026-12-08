#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_apihub.py — apihub 断言矩阵（纯标准库 urllib，可在 Windows / 玩客云本机跑）。

用法:
  python3 verify_apihub.py --base http://127.0.0.1:18096 --pw <管理口令> [--root <文件库根>]
  # --root 给出且存在时追加文件系统级断言（回收站落盘）；测试目录 _apihub_test 自动创建/清理。
退出码：0=全过，1=有失败。共约 60 项断言，跑完清场（删测试目录 + 撤销测试 key）。
注意：J 段坏 key 洪泛会占用该源 IP 的 429 计数 60s——同机重跑请间隔 >60s 或换源地址。
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = None
PW = None
ROOT = None
PASS = 0
FAIL = 0
DETAILS = []


class C:
    def __init__(self):
        self.cookie = None

    def req(self, method, path, headers=None, data=None, timeout=30):
        u = urllib.request.Request(BASE + path, data=data, method=method)
        if self.cookie:
            u.add_header("Cookie", self.cookie)
        for k, v in (headers or {}).items():
            u.add_header(k, v)
        try:
            r = urllib.request.urlopen(u, timeout=timeout)
            body = r.read()
            ck = r.headers.get("Set-Cookie")
            if ck:
                self.cookie = ck.split(";")[0]
            return r.status, body, dict(r.headers)
        except urllib.error.HTTPError as e:
            body = e.read()
            ck = e.headers.get("Set-Cookie")
            if ck:
                self.cookie = ck.split(";")[0]
            return e.code, body, dict(e.headers)

    def j(self, method, path, headers=None, data=None, timeout=30):
        s, b, h = self.req(method, path, headers, data, timeout)
        try:
            return s, json.loads(b.decode("utf-8", "replace")) if b else None, h
        except ValueError:
            return s, {"_raw": b.decode("utf-8", "replace")[:200]}, h

    def jsonpost(self, path, obj, headers=None):
        hh = {"Content-Type": "application/json"}
        hh.update(headers or {})
        return self.j("POST", path, hh, json.dumps(obj).encode())


def keyhdr(k):
    return {"Authorization": "Bearer " + k}


def check(name, cond, info=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  PASS %s" % name)
    else:
        FAIL += 1
        DETAILS.append(name + " :: " + str(info)[:220])
        print("  FAIL %s  %s" % (name, str(info)[:220]))


def ts(offset_s=0.0):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() + offset_s))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--pw", required=True)
    ap.add_argument("--root", default=None, help="文件库根（文件系统级断言）")
    a = ap.parse_args()
    global BASE, PW, ROOT
    BASE = a.base.rstrip("/")
    PW = a.pw
    ROOT = a.root

    admin = C()
    owned = []       # created key ids
    created = []     # logical test paths for cleanup
    T = "/_apihub_test"
    if ROOT and os.path.isdir(ROOT):  # 预清场，避免上次崩溃残留干扰断言
        shutil.rmtree(os.path.join(ROOT, T.lstrip("/")), ignore_errors=True)
        shutil.rmtree(os.path.join(ROOT, ".trash", time.strftime("%Y%m%d"),
                                   "_apihub_test"), ignore_errors=True)

    print("== A. 免认证端点 ==")
    s, b, _ = admin.j("GET", "/healthz")
    check("healthz 200", s == 200 and b.get("ok"), b)
    s, b, _ = admin.j("GET", "/api/v1/ping")
    check("ping 200", s == 200 and b.get("name") == "apihub", b)
    s, b, _ = admin.j("GET", "/api/v1/endpoint.json")
    check("endpoint.json 通道列表", s == 200 and isinstance(b.get("channels"), list), b)
    s, b, _ = admin.j("GET", "/api/v1/help.txt")
    check("help.txt 200", s == 200 and "Bearer" in str(b), b)
    s, b, _ = admin.j("GET", "/api/v1")
    check("api 索引 200", s == 200 and "endpoints" in b, b)

    print("== B. 认证矩阵 ==")
    s, b, _ = admin.j("GET", "/api/v1/whoami")
    check("无 key -> 401", s == 401, b)
    s, b, _ = admin.j("GET", "/api/v1/whoami", {"Authorization": "Bearer ocapi_bogus"})
    check("坏 key -> 401", s == 401, b)
    s, b, _ = admin.j("GET", "/api/v1/whoami", {"X-API-Key": "ocapi_bogus2"})
    check("X-API-Key 头也被解析(401)", s == 401, b)

    print("== C. 后台登录与基础查询 ==")
    s, b, _ = admin.j("GET", "/api/admin/session")
    check("session 探测", s == 200 and b.get("trusted") and b.get("has_pw"), b)
    if not b.get("authed"):
        s, b, _ = admin.jsonpost("/api/admin/login", {"password": PW})
        check("login 成功", s == 200 and b.get("ok"), b)
    for k in (admin.j("GET", "/api/admin/keys")[1] or {}).get("keys", []):
        if str(k.get("name", "")).startswith("vf-"):   # 清掉上次残留测试 key
            admin.jsonpost("/api/admin/keys/revoke", {"id": k["id"]})
    s, b, _ = admin.j("GET", "/api/admin/keys")
    check("keys 列表(会话)", s == 200 and isinstance(b.get("keys"), list), b)
    s, b, _ = admin.j("GET", "/api/admin/roots")
    check("roots 列表", s == 200 and "dirs" in b, b)
    s, b, _ = admin.j("GET", "/api/admin/channels")
    check("channels", s == 200 and isinstance(b.get("channels"), list), b)

    print("== D. 后台公网隔离（模拟反代 XFF）==")
    # XFF 判定只在「loopback 反代」（本机 tailscale serve/funnel）下生效；
    # 非 loopback base（LAN/tailnet 直连）时可信源已定，公网模拟退化为会话门槛。
    host = urllib.parse.urlparse(BASE).hostname or ""
    loop = host in ("127.0.0.1", "::1", "localhost")
    anon = C()
    s, _, _ = anon.j("GET", "/api/admin/keys", {"X-Forwarded-For": "203.0.113.9"})
    if loop:
        check("公网 XFF -> /api/admin/keys 403", s == 403, s)
        s, b, _ = anon.req("GET", "/admin/", {"X-Forwarded-For": "203.0.113.9"})
        check("公网 XFF -> /admin/ 403", s == 403, s)
        s, b, _ = anon.req("GET", "/admin/", {"X-Forwarded-For": "<ts-ip>"})
        check("tailnet XFF -> /admin/ 200(html)", s == 200 and b"apihub" in b, s)
    else:
        check("可信基: 公网 XFF 不影响数据门槛(401会话)", s == 401, s)
        s, b, _ = anon.req("GET", "/admin/", {"X-Forwarded-For": "203.0.113.9"})
        check("可信基: /admin 仅登录壳无 key 数据(200壳)",
              s == 200 and b"apihub" in b and b"key_hash" not in b, s)
        print("     （403 硬隔离请在玩客云本机 loopback 或真实 funnel 通道复跑）")

    print("== E. 建 key + 范围/权限 ==")
    s, b, _ = admin.jsonpost("/api/admin/keys/create",
                             {"name": "vf-rw", "roots": [T], "perm": "rw", "valid_days": 7,
                              "max_upload_mb": 2})
    check("创建 rw key", s == 200 and str(b.get("key", "")).startswith("ocapi_"), b)
    K_RW = b["key"]; owned.append(b["id"])
    s, b, _ = admin.jsonpost("/api/admin/keys/create",
                             {"name": "vf-ro", "roots": [T], "perm": "ro", "valid_days": 1})
    K_RO = b["key"]; owned.append(b["id"])
    s, b, _ = admin.jsonpost("/api/admin/keys/create",
                             {"name": "vf-expired", "roots": [T], "perm": "ro",
                              "expires_at": ts(-3600)})
    K_EXP = b["key"]; owned.append(b["id"])
    s, b, _ = admin.jsonpost("/api/admin/keys/create",
                             {"name": "vf-future", "roots": [T], "perm": "rw",
                              "valid_from": ts(7200)})
    K_FUT = b["key"]; owned.append(b["id"])
    s, b, _ = admin.jsonpost("/api/admin/keys/create",
                             {"name": "vf-ipallow", "roots": [T], "perm": "rw",
                              "valid_days": 1, "ip_allow": ["203.0.113.9"]})
    K_IP = b["key"]; owned.append(b["id"])
    s, b, _ = admin.jsonpost("/api/admin/keys/create",
                             {"name": "vf-rate", "roots": [T], "perm": "ro",
                              "valid_days": 1, "rate_limit": 5})
    K_RATE = b["key"]; owned.append(b["id"])

    dev = C()
    s, b, _ = dev.j("GET", "/api/v1/whoami", keyhdr(K_RW))
    check("whoami 字段", s == 200 and b.get("perm") == "rw" and b.get("roots") == [T], b)
    s, b, _ = dev.j("GET", "/api/v1/list?path=" + T, keyhdr(K_RW))
    check("越界访问(目录未建) 404/403 非 500", s in (403, 404), b)

    s, b, _ = dev.j("GET", "/api/v1/list?path=/agent-cloud", keyhdr(K_RW))
    check("范围外 path -> 403", s == 403 and "scope" in str(b), b)
    s, b, _ = dev.j("GET", "/api/v1/list?path=/../../etc", keyhdr(K_RW))
    check("路径穿越 -> 400", s == 400, b)
    s, b, _ = dev.j("GET", "/api/v1/get?path=" + T + "/x/../../y", keyhdr(K_RW))
    check("get 穿越 -> 400", s in (400, 403), b)

    s, b, _ = dev.j("GET", "/api/v1/whoami", keyhdr(K_EXP))
    check("过期 key -> 403 expired", s == 403 and "expired" in str(b), b)
    s, b, _ = dev.j("GET", "/api/v1/whoami", keyhdr(K_FUT))
    check("未生效 key -> 403 not yet", s == 403 and "not yet" in str(b), b)
    s, b, _ = dev.j("GET", "/api/v1/whoami", keyhdr(K_IP))
    check("IP 白名单外 -> 403", s == 403 and "allowlist" in str(b), b)

    print("== F. 读写数据面 ==")
    s, b, _ = dev.j("POST", "/api/v1/mkdir?path=" + T, keyhdr(K_RW))
    check("mkdir", s == 200 and b.get("ok"), b)
    s, b, _ = dev.j("POST", "/api/v1/mkdir?path=" + T, keyhdr(K_RO))
    check("ro key mkdir -> 403", s == 403, b)
    s, b, _ = dev.j("POST", "/api/v1/mkdir?path=" + T + "/sub", keyhdr(K_RW))
    check("mkdir 子目录", s == 200, b)

    payload = ("apihub-verify-%s-" % time.time() + "A" * 4096).encode()
    sha = hashlib.sha256(payload).hexdigest()
    s, b, _ = dev.j("PUT", "/api/v1/put?path=" + T + "/a.bin", keyhdr(K_RW), payload)
    check("put 200", s == 200 and b.get("size") == len(payload), b)
    created.append(T + "/a.bin")
    s, b, _ = dev.req("PUT", "/api/v1/put?path=" + T + "/a.bin&overwrite=0", keyhdr(K_RW), payload)
    check("overwrite=0 已存在 -> 409", s == 409, b)
    s, b, _ = dev.j("GET", "/api/v1/stat?path=" + T + "/a.bin", keyhdr(K_RW))
    check("stat size 匹配", s == 200 and b.get("size") == len(payload), b)

    s, body, h = dev.req("GET", "/api/v1/get?path=" + T + "/a.bin", keyhdr(K_RW))
    check("get 全量 sha256", s == 200 and hashlib.sha256(body).hexdigest() == sha, s)
    s, body, h = dev.req("GET", "/api/v1/get?path=" + T + "/a.bin",
                         dict(keyhdr(K_RW), Range="bytes=8-15"))
    check("Range 206 长度", s == 206 and len(body) == 8, (s, len(body)))
    check("Range 内容正确", body == payload[8:16], body[:10])
    check("Content-Range 头", h.get("Content-Range") == "bytes 8-15/%d" % len(payload), h.get("Content-Range"))
    s, body, h = dev.req("GET", "/api/v1/get?path=" + T + "/a.bin",
                         dict(keyhdr(K_RW), Range="bytes=999999-"))
    check("坏 Range -> 416", s == 416, s)
    s, b, _ = dev.req("PUT", "/api/v1/put?path=" + T + "/b.bin", keyhdr(K_RO), b"x")
    check("ro key put -> 403", s == 403, b)
    big_ok = False
    try:
        s, b, _ = dev.req("PUT", "/api/v1/put?path=" + T + "/big.bin", keyhdr(K_RW),
                          b"\0" * (2 * 1024 * 1024 + 1024))
        big_ok = (s == 413)
    except OSError:  # 服务器拒绝后关连接，客户端灌体中断 => 同样算拒绝
        big_ok = True
    check("超 max_upload_mb -> 413/拒绝", big_ok, "")
    s, b, _ = dev.j("GET", "/api/v1/stat?path=" + T + "/big.bin", keyhdr(K_RW))
    check("超限上传未落盘", s == 404, b)

    s, b, _ = dev.j("GET", "/api/v1/list?path=" + T + "&depth=2", keyhdr(K_RW))
    paths = [e["path"] for e in (b or {}).get("entries", [])]
    check("list depth2 含 a.bin/sub", s == 200 and T + "/a.bin" in paths and T + "/sub" in paths, paths[:8])
    check("list 不泄露 .trash", not any(".trash" in p for p in paths), paths[:8])

    s, b, _ = dev.j("POST", "/api/v1/move?from=" + T + "/a.bin&to=" + T + "/sub/a2.bin", keyhdr(K_RW))
    check("move", s == 200 and b.get("ok"), b)
    created.append(T + "/sub/a2.bin")
    s, b, _ = dev.j("GET", "/api/v1/stat?path=" + T + "/sub/a2.bin", keyhdr(K_RW))
    check("move 后 stat 200", s == 200, b)
    s, b, _ = dev.j("POST", "/api/v1/move?from=" + T + "/sub&to=" + T + "/sub/inner", keyhdr(K_RW))
    check("move 进自身 -> 400", s == 400, b)

    s, b, _ = dev.j("POST", "/api/v1/delete?path=" + T + "/sub/a2.bin", keyhdr(K_RW))
    check("delete 软删", s == 200 and b.get("mode") == "trashed", b)
    s, b, _ = dev.j("GET", "/api/v1/stat?path=" + T + "/sub/a2.bin", keyhdr(K_RW))
    check("软删后原路径 404", s == 404, b)
    if ROOT and os.path.isdir(ROOT):
        trashf = os.path.join(ROOT, ".trash", time.strftime("%Y%m%d"), "_apihub_test", "sub", "a2.bin")
        check("回收站落盘(文件系统)", os.path.isfile(trashf), trashf)
        if os.path.isdir(trashf):
            pass

    print("== G. 换发 / 停用 / 撤销 / 编辑 ==")
    s, b, _ = admin.jsonpost("/api/admin/keys/rotate", {"id": owned[1]})
    K_RO2 = (b or {}).get("key")
    check("rotate 返回新 key", s == 200 and K_RO2, b)
    s, b, _ = dev.j("GET", "/api/v1/whoami", keyhdr(K_RO))
    check("旧 key 立即失效 401", s == 401, b)
    s, b, _ = dev.j("GET", "/api/v1/whoami", keyhdr(K_RO2))
    check("新 key 可用", s == 200, b)

    s, b, _ = admin.jsonpost("/api/admin/keys/update", {"id": owned[0], "enabled": False})
    check("update disabled", s == 200, b)
    s, b, _ = dev.j("GET", "/api/v1/whoami", keyhdr(K_RW))
    check("停用后 -> 403 disabled", s == 403 and "disabled" in str(b), b)
    admin.jsonpost("/api/admin/keys/update", {"id": owned[0], "enabled": True})

    s, b, _ = admin.jsonpost("/api/admin/keys/update",
                             {"id": owned[0], "roots": [T + "/sub"], "expires_at": ""})
    check("update 收窄 roots", s == 200, b)
    s, b, _ = dev.j("GET", "/api/v1/list?path=" + T, keyhdr(K_RW))
    check("收窄后父目录 403", s == 403, b)
    admin.jsonpost("/api/admin/keys/update", {"id": owned[0], "roots": [T]})

    s, b, _ = admin.jsonpost("/api/admin/keys/revoke", {"id": owned[3]})
    check("revoke", s == 200, b)
    s, b, _ = dev.j("GET", "/api/v1/whoami", keyhdr(K_FUT))
    check("撤销后 401", s == 401, b)

    print("== H. 限流 ==")
    codes = [dev.j("GET", "/api/v1/whoami", keyhdr(K_RATE))[0] for _ in range(8)]
    check("rate_limit 触发 429", 429 in codes, codes)

    print("== I. 日志留痕 ==")
    s, b, _ = admin.j("GET", "/api/admin/log?n=50")
    lines = (b or {}).get("lines") or []
    joined = "".join(lines)
    check("日志含 login/create/PUT 痕迹",
          "ADMIN login" in joined and "ADMIN create" in joined and " PUT " in joined, lines[-3:])

    print("== J. 坏 key 洪泛(放最后，触发全局 429) ==")
    bad = C()
    codes = [bad.j("GET", "/api/v1/whoami", {"Authorization": "Bearer ocapi_bad%d" % i})[0]
             for i in range(35)]
    check("错 key 洪泛 -> 429", 429 in codes, codes[-3:])

    # 清场（先删目录——此时 K_RW 还有效且是有效 key 不受洪泛 429 计数影响；再撤销全部测试 key）
    print("== 清场 ==")
    s, b, _ = admin.j("POST", "/api/v1/delete?path=" + T + "&perm=1", keyhdr(K_RW))
    check("测试目录 hard-delete", s == 200 and not os.path.isdir((ROOT or "") + T), b)
    for kid in owned:
        admin.jsonpost("/api/admin/keys/revoke", {"id": kid})
    if ROOT and os.path.isdir(ROOT):
        tdir = os.path.join(ROOT, ".trash", time.strftime("%Y%m%d"))
        p = os.path.join(tdir, "_apihub_test")
        if os.path.isdir(p):
            shutil.rmtree(p, ignore_errors=True)
        # a2.bin 在 trash 里
        shutil.rmtree(os.path.join(tdir, "_apihub_test"), ignore_errors=True)

    print("\nVERIFY: %d passed, %d failed" % (PASS, FAIL))
    for d in DETAILS:
        print("  - " + d)
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == "__main__":
    main()
