#!/bin/bash
# 第五批：Termux:X11 + DRI3 Turnip 验证
out=/mnt/sdcard/tc_verify2.txt
{
echo "===== env ====="
env | grep -iE 'mesa|gallium|vk_|zink|dri|display|proot' | sort
echo
echo "===== X server 进程 ====="
pgrep -a Xlorie | head -3; pgrep -a Xtigervnc | head -2
echo
echo "===== glxinfo -B ====="
DISPLAY=:0 glxinfo -B 2>&1 | head -20
echo "--- 也试 :6 ---"
DISPLAY=:6 glxinfo -B 2>&1 | head -8
echo
echo "===== glxgears 帧率（5 秒）====="
DISPLAY=${DISPLAY:-:0} timeout 12 glxgears -info 2>&1 | tail -4
echo
echo "===== vulkaninfo ====="
DISPLAY=:0 vulkaninfo --summary 2>&1 | grep -iE 'deviceName|driverName|driverInfo' | head -6
echo
echo "===== 显示尺寸 ====="
for d in :0 :6; do echo "--- $d ---"; DISPLAY=$d xdpyinfo 2>/dev/null | grep -E 'dimensions' ; done
echo
echo "===== 桌面进程 ====="
pgrep -a xfce4-session | head -1; pgrep -a xfwm4 | head -1; pgrep -a xfce4-panel | head -1
echo
echo "===== 输入法 ====="
pgrep -a fcitx5 | head -2; DISPLAY=:0 fcitx5-remote -n 2>/dev/null
echo
echo "===== done ====="
} >"$out" 2>&1
echo "written $out"
