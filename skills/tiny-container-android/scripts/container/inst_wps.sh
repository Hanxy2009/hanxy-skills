#!/bin/bash
# 在容器内后台安装 WPS Office（arm64）——日志 /mnt/sdcard/wps_install.log
nohup bash -c '
set -x
URL="https://gh-proxy.com/https://github.com/tiny-computer/third-party-archives/releases/download/archives/wps-office_11.1.0.11720_arm64.deb"
echo "=== 开始下载 WPS ==="; date
wget -q -O /tmp/wps.deb "$URL" || wget -O /tmp/wps.deb "$URL"
ls -la /tmp/wps.deb
echo "=== 下载完成，开始安装 ==="; date
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -o Dpkg::Options::="--force-confdef" -o Dpkg::Options::="--force-confold" /tmp/wps.deb
echo "=== 补中文字体（WPS 常用字体）==="
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y fonts-wqy-zenhei fonts-wqy-microhei 2>&1 | tail -3
rm -f /tmp/wps.deb
echo "=== 验证 ==="
command -v wps && dpkg -l | grep -i wps | head -3
ls /usr/share/applications/ | grep -i wps
echo "WPS_INSTALL_DONE"; date
' > /mnt/sdcard/wps_install.log 2>&1 &
echo "已在后台启动 WPS 安装，日志：/mnt/sdcard/wps_install.log"
