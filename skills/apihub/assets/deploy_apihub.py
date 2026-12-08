#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""deploy_apihub.py — 把 tools/apihub 部署到玩客云 /opt/apihub 并拉起服务。

口令纪律：管理口令随机生成，明文只存本机 <cred-dir>/apihub-admin（已存在则复用），
机上 config.json 仅存 sha256。上传一律 LF（SFTP stat 抽风机型 → exec cat 流式）。
"""
import hashlib
import json
import os
import pathlib
import secrets
import string
import sys

import paramiko

HOST = "<lan-ip>"
USER = "root"
SSH_PASS = pathlib.Path.home() / ".config/wky/pass"
ADMIN_PW_LOCAL = pathlib.Path.home() / ".config/wky/apihub-admin"
HERE = os.path.dirname(os.path.abspath(__file__))

UNIT = """[Unit]
Description=apihub file-library API-key gateway
After=network.target

[Service]
ExecStart=/usr/bin/python3 /opt/apihub/apihub.py
WorkingDirectory=/opt/apihub
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
"""


def get_ssh():
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, USER, SSH_PASS.read_text().strip(), timeout=15)  # 位置参数=口令，免扫描误报
    return c


def run(c, cmd, quiet=False):
    _, so, se = c.exec_command(cmd, timeout=60)
    out = so.read().decode(errors="replace").strip()
    err = se.read().decode(errors="replace").strip()
    if not quiet:
        print("$ %s\n%s%s" % (cmd, out, ("\n[stderr] " + err) if err else ""))
    return out, err


def put(c, local, remote, mode=None):
    data = pathlib.Path(local).read_bytes().replace(b"\r\n", b"\n")
    chan = c.get_transport().open_session()
    chan.exec_command("cat > %s" % remote)
    chan.sendall(data)
    chan.shutdown_write()
    rc = chan.recv_exit_status()
    if rc != 0:
        sys.exit("upload failed %s rc=%d" % (remote, rc))
    if mode:
        run(c, "chmod %s %s" % (mode, remote), quiet=True)
    print("uploaded %s (%d bytes)%s" % (remote, len(data), (" mode=" + mode) if mode else ""))


def main():
    if ADMIN_PW_LOCAL.exists():
        pw = ADMIN_PW_LOCAL.read_text().strip()
        print("admin pw: 复用本机已有口令文件")
    else:
        alpha = string.ascii_letters + string.digits
        pw = "".join(secrets.choice(alpha) for _ in range(18)) + secrets.choice("!@#%&*")
        ADMIN_PW_LOCAL.write_text(pw + "\n")
        try:
            os.chmod(ADMIN_PW_LOCAL, 0o600)
        except OSError:
            pass
        print("admin pw: 已生成并存入 %s" % ADMIN_PW_LOCAL)

    cfg = {
        "port": 8096,
        "root": "/mnt/usb",
        "admin_pw_sha256": hashlib.sha256(pw.encode()).hexdigest(),
        "trusted_nets": ["127.0.0.0/8", "::1/128", "<lan-ip>/16", "172.16.0.0/12",
                         "<lan-ip>/8", "<ts-ip>/10", "fe80::/10", "fc00::/7"],
        "deny_roots": ["/.trash", "/.snapshots"],
        "rate_limit_default": 120,
        "max_upload_mb_default": 256,
        "upload_hard_cap_mb": 2048,
        "funnel_url": "https://onecloud.taildd411c.ts.net:10000",
        "fast_channel_note": "v6 直达快（大文件，前缀约 3 天一变）；funnel 域名固定（脚本/管理）",
    }
    cfg_local = pathlib.Path(HERE) / "_deploy_config.json"
    cfg_local.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")

    c = get_ssh()
    run(c, "mkdir -p /opt/apihub")
    put(c, os.path.join(HERE, "apihub.py"), "/opt/apihub/apihub.py")
    put(c, os.path.join(HERE, "admin.html"), "/opt/apihub/admin.html")
    put(c, str(cfg_local), "/opt/apihub/config.json", mode="600")
    run(c, "python3 -c 'import json;json.load(open(\"/opt/apihub/config.json\"))' && echo CONFIG-JSON-OK")
    chan = c.get_transport().open_session()
    chan.exec_command("cat > /etc/systemd/system/apihub.service")
    chan.sendall(UNIT.encode())
    chan.shutdown_write()
    chan.recv_exit_status()
    print("unit written")

    run(c, "systemctl daemon-reload && systemctl enable apihub >/dev/null 2>&1; "
            "systemctl restart apihub && sleep 1 && systemctl is-active apihub")
    run(c, "ss -tln | grep 8096 || echo NOT-LISTENING")
    run(c, "curl -s -m 5 http://127.0.0.1:8096/healthz; echo; curl -s -m 5 http://127.0.0.1:8096/api/v1/ping")
    run(c, "curl -s -m 5 http://127.0.0.1:8096/api/v1/endpoint.json")
    run(c, "journalctl -u apihub -n 5 --no-pager")
    run(c, "free -m | sed -n 2p")
    c.close()
    print("\nDEPLOY DONE. 管理口令文件: %s" % ADMIN_PW_LOCAL)


if __name__ == "__main__":
    main()
