#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TurboOCR 本地接口的最小命令行客户端（仅用标准库，无第三方依赖）。

用法:
    python ocr_client.py health
    python ocr_client.py image <图片路径> [--parser multi_para]
    python ocr_client.py pdf   <PDF路径>
    python ocr_client.py qrcode <图片路径>
    python ocr_client.py batch <目录或文件...> [--parser multi_para] [--json 输出.jsonl]

公共选项:
    --host 127.0.0.1   --port 19527   --timeout 300   --raw(打印 raw_text)

约定:
    - 服务必须先启动（见 SKILL.md 第 1 步），本脚本不会自动拉起应用。
    - 单张失败不会中断批量，错误会记录并继续。
    - 退出码: 0 全部成功; 1 有失败; 2 参数错误。
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".tif"}


def _request(url, data=None, timeout=300):
    """发一次请求，返回 (status, body_dict)。连接级失败包装成 status=0。"""
    req = urllib.request.Request(url, data=data, method="POST" if data is not None else "GET")
    if data is not None:
        req.add_header("Content-Type", "application/octet-stream")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(raw)
        except ValueError:
            return e.code, {"error": raw.strip() or "unknown"}
    except Exception as e:  # 连接被断开/超时/端口未监听
        return 0, {"error": "%s: %s" % (type(e).__name__, e)}


class Client(object):
    def __init__(self, host="127.0.0.1", port=19527, timeout=300):
        self.base = "http://%s:%d" % (host, port)
        self.timeout = timeout

    def health(self):
        return _request(self.base + "/api/health", timeout=min(self.timeout, 15))

    def image(self, path, parser=None):
        url = self.base + "/api/ocr/image"
        if parser:
            url += "?parser=" + parser
        return self._post(url, path)

    def pdf(self, path):
        return self._post(self.base + "/api/ocr/pdf", path)

    def qrcode(self, path):
        return self._post(self.base + "/api/ocr/qrcode", path)

    def _post(self, url, path):
        """读文件并 POST。本地文件缺失/不可读时返回 status=0 的错误，不抛异常。"""
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError as e:
            return 0, {"error": "cannot read local file: %s" % e}
        return _request(url, data=data, timeout=self.timeout)


def collect(paths):
    """展开目录，返回待处理文件列表。"""
    out = []
    for p in paths:
        if os.path.isdir(p):
            for name in sorted(os.listdir(p)):
                full = os.path.join(p, name)
                if os.path.isfile(full) and os.path.splitext(name)[1].lower() in IMAGE_EXTS:
                    out.append(full)
        elif os.path.isfile(p):
            out.append(p)
    return out


def main():
    ap = argparse.ArgumentParser(description="TurboOCR 本地接口客户端")
    ap.add_argument("command", choices=["health", "image", "pdf", "qrcode", "batch"])
    ap.add_argument("paths", nargs="*", help="图片/PDF 路径，或目录（batch 可多个）")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=19527)
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--parser", default=None, help="none/single_para/single_line/"
                                                  "single_none/single_code/multi_para/multi_line/multi_none")
    ap.add_argument("--raw", action="store_true", help="打印 raw_text 而不是 text")
    ap.add_argument("--json", default=None, help="batch 模式下把逐条结果写入该 JSONL 文件")
    args = ap.parse_args()

    cli = Client(args.host, args.port, args.timeout)
    key = "raw_text" if args.raw else "text"

    if args.command == "health":
        st, body = cli.health()
        print(json.dumps(body, ensure_ascii=False))
        return 0 if st == 200 else 1

    if not args.paths:
        ap.error("该命令需要至少一个文件路径")

    if args.command in ("image", "qrcode"):
        st, body = (cli.image(args.paths[0], args.parser) if args.command == "image"
                    else cli.qrcode(args.paths[0]))
        if st != 200:
            print("ERROR http=%s %s" % (st, json.dumps(body, ensure_ascii=False)), file=sys.stderr)
            return 1
        if args.command == "qrcode":
            for item in body.get("qrcodes", []):
                print(item)
        else:
            print(body.get(key, ""))
            print("--- count=%s parser=%s total_ms=%s" % (
                body.get("count"), body.get("parser"), body.get("total_ms")), file=sys.stderr)
        return 0

    if args.command == "pdf":
        st, body = cli.pdf(args.paths[0])
        if st != 200:
            print("ERROR http=%s %s" % (st, json.dumps(body, ensure_ascii=False)), file=sys.stderr)
            return 1
        for page in body.get("pages", []):
            print("===== page %s =====" % page.get("page"))
            print(page.get(key, ""))
        print("--- total_pages=%s" % body.get("total_pages"), file=sys.stderr)
        return 0

    files = collect(args.paths)
    if not files:
        print("没有找到可处理的文件", file=sys.stderr)
        return 1

    sink = open(args.json, "w", encoding="utf-8") if args.json else None
    failed = 0
    try:
        for i, path in enumerate(files, 1):
            st, body = cli.image(path, args.parser)
            if st != 200:
                failed += 1
                print("[%d/%d] FAIL %s -> http=%s %s" % (
                    i, len(files), os.path.basename(path), st,
                    json.dumps(body, ensure_ascii=False)), file=sys.stderr)
                if sink:
                    sink.write(json.dumps({"file": path, "ok": False, "http": st,
                                           "error": body.get("error", "")}, ensure_ascii=False) + "\n")
                continue
            print("[%d/%d] OK %s count=%s ms=%s" % (
                i, len(files), os.path.basename(path), body.get("count"), body.get("total_ms")),
                file=sys.stderr)
            print("===== %s =====" % path)
            print(body.get(key, ""))
            if sink:
                sink.write(json.dumps({"file": path, "ok": True, "count": body.get("count"),
                                       "total_ms": body.get("total_ms"),
                                       "text": body.get("text", ""),
                                       "raw_text": body.get("raw_text", "")},
                                      ensure_ascii=False) + "\n")
    finally:
        if sink:
            sink.close()
    print("完成: %d 个文件, %d 个失败" % (len(files), failed), file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
