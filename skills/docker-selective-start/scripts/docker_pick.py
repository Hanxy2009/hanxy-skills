#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
docker_pick.py — Docker 容器选择性启动器（零依赖，仅 Python 标准库 + docker CLI）

用法:
    python docker_pick.py list                  全部容器一览（组/策略/状态）
    python docker_pick.py groups                列出分组
    python docker_pick.py status                仅看运行中的容器
    python docker_pick.py start immich [duix]   按组或按容器启动（依赖序），等待 healthy
    python docker_pick.py stop  immich [duix]   停止（自动倒序）
    python docker_pick.py restart duix          先停后起

分组定义: 内置 BUILTIN_GROUPS；同目录 groups.json 存在时按组名覆盖/追加（免改代码）。
配套前提: 所有容器 restart 策略为 no（见 SKILL.md），这样 Docker 引擎启动时不会自动拉起任何容器。
"""
import argparse
import json
import os
import subprocess
import sys
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# 顺序即启动顺序（依赖在前），停止时自动倒序
BUILTIN_GROUPS = {
    "immich": ["immich_postgres", "immich_redis", "immich_machine_learning", "immich_server"],
    "duix": ["duix-avatar-gen-video"],
}

GROUPS_JSON = os.path.join(SCRIPT_DIR, "groups.json")


def load_groups():
    groups = dict(BUILTIN_GROUPS)
    if os.path.exists(GROUPS_JSON):
        try:
            with open(GROUPS_JSON, encoding="utf-8") as f:
                groups.update(json.load(f))
        except (OSError, ValueError) as e:
            print("[WARN] groups.json 解析失败，仅用内置分组: %s" % e)
    return groups


def docker(*args, timeout=120, check=False):
    """执行 docker CLI，返回 (rc, stdout, stderr)"""
    try:
        p = subprocess.run(["docker", *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        return p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()
    except FileNotFoundError:
        sys.exit("[FATAL] 找不到 docker 命令，请确认 Docker Desktop 已安装并在 PATH 中")
    except subprocess.TimeoutExpired:
        return 124, "", "docker 命令超时: %s" % " ".join(args)


def engine_hint(err):
    if "error during connect" in err or "Cannot connect" in err or "pipe" in err.lower():
        return "（Docker Desktop 未启动？先手动启动 Docker Desktop，或: start \"\" \"C:\\Program Files\\Docker\\Docker\\Docker Desktop.exe\"）"
    return ""


def all_containers():
    """返回 [(name, state, status, policy)]；state: running/exited/..."""
    rc, out, err = docker("ps", "-a", "--format",
                          "{{.Names}}\t{{.State}}\t{{.Status}}\t{{.Label \"com.docker.compose.project\"}}")
    if rc != 0:
        sys.exit("[FATAL] docker ps 失败: %s %s" % (err, engine_hint(err)))
    rows = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) >= 3:
            rows.append((parts[0], parts[1], parts[2], parts[3] if len(parts) > 3 else ""))
    return rows


def container_exists(name, rows):
    return any(r[0] == name for r in rows)


def resolve_targets(targets, groups, rows):
    """把组名/容器名解析为有序容器列表（去重、保序）"""
    c2g = {}
    for g, names in groups.items():
        for n in names:
            c2g.setdefault(n, []).append(g)
    ordered = []
    for t in targets:
        if t in groups:
            for n in groups[t]:
                if n not in ordered:
                    ordered.append(n)
        elif container_exists(t, rows):
            if t not in ordered:
                ordered.append(t)
        else:
            print("[ERR] 目标 '%s' 不是组也不是容器。" % t)
            print("  可用组: %s" % ", ".join(sorted(groups)))
            print("  可用容器: %s" % ", ".join(sorted(r[0] for r in rows)))
            sys.exit(1)
    return ordered, c2g


def has_healthcheck(name):
    rc, out, _ = docker("inspect", "-f", "{{.State.Health.Status}}", name)
    return rc == 0 and out.strip() in ("starting", "healthy", "unhealthy")


def wait_ready(names, wait_s, c2g):
    """轮询直到 healthy（有健康检查）或 running（无健康检查）；返回未就绪列表"""
    pending = set(names)
    deadline = time.time() + wait_s
    while pending and time.time() < deadline:
        for n in sorted(pending):
            if has_healthcheck(n):
                _, out, _ = docker("inspect", "-f", "{{.State.Health.Status}}", n)
                st = out.strip()
                if st == "healthy":
                    print("  [OK]   %-28s healthy%s" % (n, tag_of(n, c2g)))
                    pending.discard(n)
            else:
                _, out, _ = docker("inspect", "-f", "{{.State.Status}}", n)
                if out.strip() == "running":
                    print("  [OK]   %-28s running%s" % (n, tag_of(n, c2g)))
                    pending.discard(n)
        if pending:
            time.sleep(2)
    return sorted(pending)


def tag_of(name, c2g):
    g = c2g.get(name)
    return "  <%s>" % ",".join(g) if g else ""


def cmd_start(args, groups):
    rows = all_containers()
    ordered, c2g = resolve_targets(args.targets, groups, rows)
    print("== 启动 %s ==" % ", ".join(args.targets))
    started = []
    for n in ordered:
        state = next(r[1] for r in rows if r[0] == n)
        if state == "running":
            print("  [SKIP] %-28s 已在运行%s" % (n, tag_of(n, c2g)))
            continue
        rc, _, err = docker("start", n)
        if rc != 0:
            print("  [FAIL] %-28s %s" % (n, err))
            return 1
        print("  [UP]   %-28s docker start 已发出%s" % (n, tag_of(n, c2g)))
        started.append(n)
    if started:
        leftover = wait_ready(started, args.wait, c2g)
        if leftover:
            print("[WARN] %d 个容器 %ds 内未就绪: %s（可用 status 继续观察）" % (len(leftover), args.wait, ", ".join(leftover)))
            return 2
    rows = all_containers()
    running = [r[0] for r in rows if r[1] == "running"]
    print("== 完成：运行中 %d/%d ==" % (len(running), len(rows)))
    return 0


def cmd_stop(args, groups):
    rows = all_containers()
    ordered, c2g = resolve_targets(args.targets, groups, rows)
    ordered = list(reversed(ordered))  # 倒序停，先停上层服务
    print("== 停止 %s（倒序） ==" % ", ".join(args.targets))
    rc_all = 0
    for n in ordered:
        state = next(r[1] for r in rows if r[0] == n)
        if state != "running":
            print("  [SKIP] %-28s 本就未运行%s" % (n, tag_of(n, c2g)))
            continue
        # GPU 容器等满优雅期后 SIGKILL + 释放显存可能远超 -t 值，给足裕量
        rc, _, err = docker("stop", "-t", str(args.timeout), n,
                            timeout=args.timeout + 240)
        if rc != 0:
            print("  [FAIL] %-28s %s" % (n, err))
            rc_all = 1
        else:
            print("  [DOWN] %-28s 已停止%s" % (n, tag_of(n, c2g)))
    return rc_all


def cmd_list(args, groups):
    rows = all_containers()
    c2g = {}
    for g, names in groups.items():
        for n in names:
            c2g.setdefault(n, []).append(g)
    print("%-30s %-8s %-16s %-10s %s" % ("NAME", "STATE", "POLICY", "GROUP", "STATUS"))
    for name, state, status, _ in rows:
        rc, out, _ = docker("inspect", "-f", "{{.HostConfig.RestartPolicy.Name}}", name)
        policy = out.strip() if rc == 0 else "?"
        print("%-30s %-8s %-16s %-10s %s" % (name, state, policy, ",".join(c2g.get(name, ["-"])), status))
    running = sum(1 for r in rows if r[1] == "running")
    print("\n共 %d 个容器，运行中 %d" % (len(rows), running))
    return 0


def cmd_groups(args, groups):
    rows = all_containers()
    running = {r[0] for r in rows if r[1] == "running"}
    for g in sorted(groups):
        marks = " ".join(("[x]" if n in running else "[ ]") + n for n in groups[g])
        print("%-10s %s" % (g, marks))
    print("\n[ ] = 未运行  [x] = 运行中")
    return 0


def cmd_status(args, groups):
    rows = all_containers()
    running = [r for r in rows if r[1] == "running"]
    if not running:
        print("运行中 0/%d（全部停止）" % len(rows))
        return 0
    print("运行中 %d/%d:" % (len(running), len(rows)))
    for name, _, status, _ in running:
        print("  %-30s %s" % (name, status))
    return 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    ap = argparse.ArgumentParser(prog="docker_pick.py",
                                 description="Docker 容器选择性启动器：按组/按容器启停，替代 restart=always 全量自启")
    ap.add_argument("--wait", type=int, default=180,
                    help="start 后等待 healthy 的秒数（默认 180）")
    ap.add_argument("--timeout", type=int, default=60,
                    help="stop 时单个容器的优雅停止秒数（默认 60）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", aliases=["ls"], help="全部容器一览（组/策略/状态）")
    sub.add_parser("groups", help="列出分组及运行标记")
    sub.add_parser("status", help="仅显示运行中的容器")
    p_start = sub.add_parser("start", help="启动组或容器（依赖序）")
    p_start.add_argument("targets", nargs="+", metavar="组|容器")
    p_stop = sub.add_parser("stop", help="停止组或容器（倒序）")
    p_stop.add_argument("targets", nargs="+", metavar="组|容器")
    p_restart = sub.add_parser("restart", help="先停后起")
    p_restart.add_argument("targets", nargs="+", metavar="组|容器")

    args = ap.parse_args()
    groups = load_groups()
    cmd = {"ls": "list"}.get(args.cmd, args.cmd)

    if cmd == "list":
        sys.exit(cmd_list(args, groups))
    if cmd == "groups":
        sys.exit(cmd_groups(args, groups))
    if cmd == "status":
        sys.exit(cmd_status(args, groups))
    if cmd == "start":
        sys.exit(cmd_start(args, groups))
    if cmd == "stop":
        sys.exit(cmd_stop(args, groups))
    if cmd == "restart":
        rc = cmd_stop(args, groups)
        sys.exit(cmd_start(args, groups) or rc)


if __name__ == "__main__":
    main()
