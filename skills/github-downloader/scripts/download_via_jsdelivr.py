#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通过 jsdelivr CDN 下载 GitHub 仓库到本地目录（国内可访问，速度较快）

用法: python download_via_jsdelivr.py <owner/repo> [target_dir] [branch]

参数:
  repo_full_name  必填，如 "Panniantong/Agent-Reach"
  target_dir      可选，输出目录，默认取 repo 名
  branch          可选，分支名，默认 main（注意：部分仓库默认分支是 master）

特性:
  - 16 线程并行下载，国内可达
  - 已存在的文件自动跳过，可反复重跑补齐缺失文件（解决超时/断连问题）
  - 仅依赖 Python 标准库（urllib），无需 pip 安装

限制:
  - jsdelivr 文件树 API 忽略 .github/ .claude/ 等点目录，缺失时需用
    GitHub API (git/trees?recursive=1) 确认真实路径后 curl 补齐
  - 404 的文件可能是仓库最新版已删除（jsdelivr 缓存旧文件树），用 API 确认后忽略

示例:
  python download_via_jsdelivr.py anthropics/skills ./skills main
  python download_via_jsdelivr.py PleasePrompto/notebooklm-skill ./nb master
"""
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

DATA_API = "https://data.jsdelivr.com/v1/packages/gh/{repo}@{branch}"
CDN_API = "https://cdn.jsdelivr.net/gh/{repo}@{branch}/{path}"


def get_tree(repo, branch):
    url = DATA_API.format(repo=repo, branch=branch)
    with urllib.request.urlopen(url, timeout=60) as r:
        data = json.loads(r.read().decode("utf-8"))
    files = []
    def walk(items, prefix=""):
        for it in items:
            if it["type"] == "file":
                files.append(prefix + it["name"])
            else:
                walk(it.get("files", []), prefix + it["name"] + "/")
    walk(data.get("files", []))
    return files


def download_one(repo, branch, path, target_dir):
    url = CDN_API.format(repo=repo, branch=branch, path=path)
    dest = os.path.join(target_dir, path.replace("/", os.sep))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return path, "skip"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=120) as r:
            content = r.read()
        with open(dest, "wb") as f:
            f.write(content)
        return path, f"ok({len(content)})"
    except Exception as e:
        return path, f"FAIL:{e}"


def main():
    repo = sys.argv[1]
    target = sys.argv[2] if len(sys.argv) > 2 else repo.split("/")[-1]
    branch = sys.argv[3] if len(sys.argv) > 3 else "main"
    print(f"[*] 仓库: {repo} @ {branch} -> {target}")
    files = get_tree(repo, branch)
    print(f"[*] 共 {len(files)} 个文件")
    os.makedirs(target, exist_ok=True)
    ok, fail = 0, []
    with ThreadPoolExecutor(max_workers=16) as ex:
        futs = {ex.submit(download_one, repo, branch, f, target): f for f in files}
        for fut in as_completed(futs):
            path, status = fut.result()
            if status.startswith("FAIL"):
                fail.append((path, status))
                print(f"    [!] {path}: {status}")
            elif status == "skip":
                pass
            else:
                ok += 1
    print(f"[*] 完成: 成功 {ok}, 失败 {len(fail)}")
    for p, s in fail:
        print(f"    FAIL {p}: {s}")


if __name__ == "__main__":
    main()
