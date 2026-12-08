#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ZCode 工具面档位切换（L0）

按任务场景开关 MCP server 与官方插件，直接改 ~/.zcode/cli/config.json。
只改 `enabled` 布尔位，不删配置；每次写入前自动备份，可随时切回。

用法：
    python zcode_mcp_profile.py --status
    python zcode_mcp_profile.py general     # 默认：关 reaper / remotion / soundcraft
    python zcode_mcp_profile.py music       # 音乐：开 reaper + soundcraft
    python zcode_mcp_profile.py media       # 视频：开 remotion
    python zcode_mcp_profile.py full        # 全开

注意：桌面端需要重启（或在 Settings 里刷新）才会按新配置重连 MCP。
"""
import argparse
import io
import json
import os
import shutil
import sys
import time

CONFIG = os.path.join(os.path.expanduser("~"), ".zcode", "cli", "config.json")

# name -> enabled
SERVER_PROFILES = {
    "general": {"reaper": False, "remotion": False, "chrome-devtools": False},
    "music": {"reaper": True, "remotion": False, "chrome-devtools": False},
    "media": {"reaper": False, "remotion": True, "chrome-devtools": False},
    "full": {"reaper": True, "remotion": True, "chrome-devtools": False},
}

PLUGIN_PROFILES = {
    "general": {"soundcraft@zcode-plugins-official": False},
    "music": {"soundcraft@zcode-plugins-official": True},
    "media": {"soundcraft@zcode-plugins-official": False},
    "full": {"soundcraft@zcode-plugins-official": True},
}


def load():
    with io.open(CONFIG, "r", encoding="utf-8") as fh:
        return json.load(fh)


def save(cfg):
    backup = CONFIG + ".bak-profile-" + time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(CONFIG, backup)
    tmp = CONFIG + ".tmp"
    with io.open(tmp, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    os.replace(tmp, CONFIG)
    return backup


def status(cfg):
    servers = (cfg.get("mcp") or {}).get("servers") or {}
    plugins = (cfg.get("plugins") or {}).get("enabledPlugins") or {}
    print("MCP servers:")
    for name, val in servers.items():
        on = val.get("enabled", True) if isinstance(val, dict) else True
        print("  {:18s} {}".format(name, "ON" if on else "off"))
    if "chrome-devtools" not in servers:
        print("  {:18s} {}".format("chrome-devtools", "(not configured)"))
    print("Plugins:")
    for name, on in plugins.items():
        if "soundcraft" in name:
            print("  {:36s} {}".format(name, "ON" if on else "off"))


def apply_profile(cfg, profile):
    changed = []
    servers = cfg.setdefault("mcp", {}).setdefault("servers", {})
    for name, want in SERVER_PROFILES[profile].items():
        entry = servers.get(name)
        if not isinstance(entry, dict):
            continue
        cur = entry.get("enabled", True)
        if cur != want:
            entry["enabled"] = want
            changed.append("mcp:{} {}->{}".format(name, cur, want))
    plugins = cfg.setdefault("plugins", {}).setdefault("enabledPlugins", {})
    for name, want in PLUGIN_PROFILES[profile].items():
        if name not in plugins:
            continue
        cur = bool(plugins[name])
        if cur != want:
            plugins[name] = want
            changed.append("plugin:{} {}->{}".format(name, cur, want))
    return changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("profile", nargs="?", default="", choices=["", "general", "music", "media", "full"])
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if not os.path.isfile(CONFIG):
        print("找不到配置: " + CONFIG)
        return 2

    cfg = load()
    if args.status or not args.profile:
        status(cfg)
        return 0

    changed = apply_profile(cfg, args.profile)
    if not changed:
        print("已是 {} 档位，无需改动。".format(args.profile))
        status(cfg)
        return 0
    if args.dry_run:
        print("[dry-run] 将改动：")
        for c in changed:
            print("  " + c)
        return 0

    backup = save(cfg)
    print("已切换到 {} 档位：".format(args.profile))
    for c in changed:
        print("  " + c)
    print("备份: " + backup)
    print("桌面端请重启（或 Settings 里刷新 MCP）后生效。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
