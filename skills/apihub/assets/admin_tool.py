#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""admin_tool.py — apihub 后台 API 的命令行小助手（本机/内网用，等价于 /admin 网页）。

用法: python3 admin_tool.py <list|revoke-name <name>|channels|log> [--base URL]
口令读 <cred-dir>/apihub-admin，不落任何记录。
"""
import argparse
import json
import pathlib
import sys
import urllib.error
import urllib.request

BASE_DEFAULT = "http://<lan-ip>:8096"


class Admin:
    def __init__(self, base):
        self.base = base
        self.cookie = None
        pwf = pathlib.Path.home() / ".config/wky/apihub-admin"
        self.pw = pwf.read_text().strip() if pwf.exists() else ""

    def req(self, method, path, data=None):
        u = urllib.request.Request(self.base + path, method=method)
        if self.cookie:
            u.add_header("Cookie", self.cookie)
        body = None
        if data is not None:
            body = json.dumps(data).encode()
            u.add_header("Content-Type", "application/json")
        hdrs = None
        try:
            r = urllib.request.urlopen(u, body, timeout=30)
            b, hdrs = r.read(), r.headers
        except urllib.error.HTTPError as e:
            b, hdrs = e.read(), e.headers
        ck = hdrs.get("Set-Cookie") if hdrs else None
        if ck:
            self.cookie = ck.split(";")[0]
        try:
            return json.loads(b.decode("utf-8"))
        except ValueError:
            return {"_raw": b.decode("utf-8", "replace")[:300]}

    def login(self):
        return self.req("POST", "/api/admin/login", {"password": self.pw})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["list", "revoke-name", "channels", "log"])
    ap.add_argument("arg", nargs="?", default="")
    ap.add_argument("--base", default=BASE_DEFAULT)
    a = ap.parse_args()
    ad = Admin(a.base)
    if ad.login().get("ok") is not True:
        sys.exit("admin login failed")
    if a.cmd == "list":
        for k in ad.req("GET", "/api/admin/keys").get("keys", []):
            print("%s | %s | %s | %s | roots=%s | exp=%s | ok=%s denied=%s" % (
                k["id"], k["name"], k["state"], k["perm"], k["roots"],
                k["expires_at"], k["stats"]["req_ok"], k["stats"]["denied"]))
    elif a.cmd == "revoke-name":
        ks = ad.req("GET", "/api/admin/keys").get("keys", [])
        hit = [k for k in ks if k["name"] == a.arg]
        for k in hit:
            print(ad.req("POST", "/api/admin/keys/revoke", {"id": k["id"]}))
        if not hit:
            print("no key named %s" % a.arg)
    elif a.cmd == "channels":
        print(json.dumps(ad.req("GET", "/api/admin/channels"), ensure_ascii=False, indent=1))
    elif a.cmd == "log":
        for l in ad.req("GET", "/api/admin/log?n=40").get("lines", []):
            print(l.rstrip())


if __name__ == "__main__":
    main()
