#!/usr/bin/env python3
"""多镜像分片下载器：并行拉取 GitHub Release 资产（绕开国内单线程限速）。

用法: python dl.py <github_url> <outfile> [threads] [chunk_mb]
断点续传：进度记录在 <outfile>.state.json
"""
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request

MIRRORS = [
    "https://gh-proxy.com/",
    "https://ghproxy.net/",
    "https://ghfast.top/",
    "https://gh.xxooo.cf/",
    "",  # 直连兜底
]

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}


def probe(url):
    """返回支持 Range 的镜像基址列表。"""
    ok = []
    for m in MIRRORS:
        full = m + url
        req = urllib.request.Request(full, headers={**UA, "Range": "bytes=0-1023"})
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                code = r.status
                data = r.read()
                if code in (206, 200) and len(data) > 0:
                    ok.append(m)
                    print(f"  [probe] OK  {code} {m or '(direct)'}", flush=True)
                else:
                    print(f"  [probe] BAD {code} {m or '(direct)'}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"  [probe] FAIL {m or '(direct)'}: {type(e).__name__}", flush=True)
    return ok


def total_size(url, mirrors):
    for m in mirrors:
        req = urllib.request.Request(m + url, headers={**UA, "Range": "bytes=0-0"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                cr = r.headers.get("Content-Range")
                if cr and "/" in cr:
                    return int(cr.split("/")[1])
        except Exception:  # noqa: BLE001
            continue
    raise RuntimeError("无法获取文件大小")


class Downloader:
    def __init__(self, url, out, mirrors, threads, chunk):
        self.url = url
        self.out = out
        self.mirrors = mirrors
        self.threads = threads
        self.chunk = chunk
        self.size = total_size(url, mirrors)
        self.nchunks = (self.size + chunk - 1) // chunk
        self.state_path = out + ".state.json"
        self.done = set()
        self.lock = threading.Lock()
        self.bytes_done = 0
        self.start = time.time()
        self.last_t = time.time()
        self.last_b = 0
        self.stop = False
        self.load_state()

    def load_state(self):
        if os.path.exists(self.state_path) and os.path.exists(self.out):
            try:
                with open(self.state_path) as f:
                    st = json.load(f)
                if st.get("size") == self.size:
                    self.done = set(st.get("done", []))
                    self.bytes_done = sum(
                        min(self.chunk, self.size - i * self.chunk) for i in self.done
                    )
                    print(f"  [resume] 已完成 {len(self.done)}/{self.nchunks} 片", flush=True)
            except Exception:  # noqa: BLE001
                self.done = set()

    def save_state(self):
        tmp = self.state_path + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"size": self.size, "done": sorted(self.done)}, f)
        os.replace(tmp, self.state_path)

    def fetch_chunk(self, idx):
        start = idx * self.chunk
        end = min(start + self.chunk, self.size) - 1
        errs = 0
        while not self.stop:
            m = self.mirrors[(idx + errs) % len(self.mirrors)]
            req = urllib.request.Request(
                m + self.url, headers={**UA, "Range": f"bytes={start}-{end}"}
            )
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    data = r.read()
                if len(data) != end - start + 1:
                    raise IOError(f"short read {len(data)}")
                with self.lock:
                    with open(self.out, "r+b") as f:
                        f.seek(start)
                        f.write(data)
                    self.done.add(idx)
                    self.bytes_done += len(data)
                    if len(self.done) % 8 == 0:
                        self.save_state()
                return
            except Exception as e:  # noqa: BLE001
                errs += 1
                if errs % 3 == 0:
                    print(f"  [warn] chunk {idx} 失败 {errs} 次: {type(e).__name__}", flush=True)
                if errs > 60:
                    print(f"  [err] chunk {idx} 放弃", flush=True)
                    return
                time.sleep(min(2 + errs, 10))

    def progress(self):
        while not self.stop:
            time.sleep(5)
            with self.lock:
                b, d = self.bytes_done, len(self.done)
            now = time.time()
            dt = now - self.last_t
            spd = (b - self.last_b) / dt if dt > 0 else 0
            self.last_t, self.last_b = now, b
            eta = (self.size - b) / spd if spd > 0 else 0
            avg = b / (now - self.start)
            print(
                f"  {b/1048576:8.1f}/{self.size/1048576:.1f} MB "
                f"({100*b/self.size:5.1f}%) {d}/{self.nchunks}片 "
                f"now={spd/1048576:5.2f}MB/s avg={avg/1048576:5.2f}MB/s "
                f"ETA={eta/60:4.1f}min",
                flush=True,
            )

    def run(self):
        # 预分配文件
        if not os.path.exists(self.out) or os.path.getsize(self.out) != self.size:
            print(f"  [init] 预分配 {self.size/1048576:.1f} MB", flush=True)
            with open(self.out, "wb") as f:
                f.truncate(self.size)
            self.done = set()
            self.bytes_done = 0
        todo = [i for i in range(self.nchunks) if i not in self.done]
        print(f"  [run] {self.threads} 线程, {len(todo)} 片待下载", flush=True)
        pt = threading.Thread(target=self.progress, daemon=True)
        pt.start()
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=self.threads) as ex:
            list(ex.map(self.fetch_chunk, todo))
        self.stop = True
        self.save_state()
        if len(self.done) == self.nchunks:
            print(f"  [done] {self.out} 全部分片完成", flush=True)
            return True
        print(f"  [part] 完成 {len(self.done)}/{self.nchunks} 片，可重跑续传", flush=True)
        return False


def main():
    url, out = sys.argv[1], sys.argv[2]
    threads = int(sys.argv[3]) if len(sys.argv) > 3 else 12
    chunk = (int(sys.argv[4]) if len(sys.argv) > 4 else 4) * 1048576
    print(f"[probe] 探测镜像可用性 ...", flush=True)
    mirrors = probe(url)
    if not mirrors:
        print("没有可用镜像", file=sys.stderr)
        return 1
    print(f"[probe] 可用镜像 {len(mirrors)} 个", flush=True)
    d = Downloader(url, out, mirrors, threads, chunk)
    return 0 if d.run() else 2


if __name__ == "__main__":
    sys.exit(main())
