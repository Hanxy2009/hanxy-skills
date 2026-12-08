#!/bin/bash
# 第二批：读容器配置/启动命令、修 DNS、装验证工具、查 GPU 与输入法
out=/mnt/sdcard/tc_setup1.txt
{
echo "===== yaml 60-135（图形前端 + 启动命令）====="
sed -n '60,135p' /.tiny.yaml
echo
echo "===== quick_commands 名称清单 ====="
sed -n '116,400p' /.tiny.yaml | grep -E "name:|type:" | head -50
echo
echo "===== resolv.conf 属性 ====="
ls -la /etc/resolv.conf; readlink -f /etc/resolv.conf
echo "===== apt 源 ====="
cat /etc/apt/sources.list 2>/dev/null | grep -v '^#' | head -5
cat /etc/apt/sources.list.d/*.sources 2>/dev/null | grep -E '^URIs' | head -5
echo
echo "===== fcitx5 输入法可用性 ====="
ls /usr/share/fcitx5/inputmethod/ 2>/dev/null | head -20
echo "--- 用户配置 ---"
ls -la ~/.config/fcitx5/ 2>/dev/null; cat ~/.config/fcitx5/profile 2>/dev/null | head -20
echo "--- 环境变量 ---"
env | grep -iE 'IM_MODULE|XMODIFIERS|LANG|LC_' | sort
echo
echo "===== 安装验证工具（mesa-utils/vulkan-tools）====="
sudo apt-get update -qq 2>&1 | tail -3
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y mesa-utils vulkan-tools 2>&1 | tail -6
echo
echo "===== glxinfo (display :6) ====="
DISPLAY=:6 glxinfo -B 2>&1 | head -16
echo "===== vulkaninfo 摘要 ====="
DISPLAY=:6 vulkaninfo --summary 2>&1 | grep -iE 'deviceName|driverName|driverInfo|apiVersion|deviceID|GPU id' | head -12
echo "===== done ====="
} >"$out" 2>&1
echo "written $out"
