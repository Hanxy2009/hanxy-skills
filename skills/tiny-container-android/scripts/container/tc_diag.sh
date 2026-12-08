#!/bin/bash
# 小小容器（Tiny Container）内部环境诊断 —— 输出写入 /mnt/sdcard/tc_diag.txt 供 adb pull
out=/mnt/sdcard/tc_diag.txt
{
echo "===== id ====="; id
echo "===== uname ====="; uname -a
echo "===== os-release ====="; head -4 /etc/os-release
echo "===== date/timezone ====="; date; cat /etc/timezone 2>/dev/null; readlink -f /etc/localtime
echo "===== tiny.yaml 顶层 ====="; head -40 /.tiny.yaml 2>/dev/null
echo "===== tiny.yaml 结构键 ====="; grep -nE '^[a-z_]+:|^  - type:' /.tiny.yaml 2>/dev/null | head -40
echo "===== 启动相关 ====="; grep -nE 'Xtigervnc|x11|vnc|boot_command' /.tiny.yaml 2>/dev/null | head -20
echo "===== 已安装应用 desktop ====="; ls /usr/share/applications/*.desktop 2>/dev/null | xargs -n1 basename | head -60
echo "===== 关键程序 ====="; for p in wps et cajviewer onlyoffice krita octave kdenlive code firefox-esr chromium google-chrome-stable fcitx5 tmoe; do command -v $p >/dev/null 2>&1 && echo "  有: $p"; done
echo "===== dpkg 包数 ====="; dpkg -l 2>/dev/null | wc -l
echo "===== 磁盘 ====="; df -h / /home /usr 2>/dev/null | head -6
echo "===== 内存 ====="; free -h
echo "===== 显示环境 ====="; echo "DISPLAY=$DISPLAY"; ls -la /tmp/.X11-unix/ 2>/dev/null; DISPLAY=:6 xdpyinfo 2>/dev/null | grep -E 'dimensions|depth of root|number of screens'
echo "===== glxinfo (:6) ====="; DISPLAY=:6 glxinfo -B 2>&1 | head -14
echo "===== vulkan ICD ====="; ls /usr/share/vulkan/icd.d/ 2>/dev/null; DISPLAY=:6 vulkaninfo --summary 2>&1 | grep -A6 -iE 'GPU id|deviceName|driverName' | head -20
echo "===== 环境变量(图形相关) ====="; env | grep -iE 'mesa|gallium|vk_|libgl|gl_|zink|turnip|proot' | sort
echo "===== /mnt 挂载 ====="; ls /mnt 2>/dev/null; mount 2>/dev/null | grep -E '/mnt|sdcard|cache/proot' | head -12
echo "===== 网络 ====="; cat /etc/resolv.conf 2>/dev/null | head -5; curl -s -o /dev/null -w 'baidu=%{http_code} time=%{time_total}s\n' -m 15 https://www.baidu.com; ip -4 addr show 2>/dev/null | grep -E 'inet ' | head -5
echo "===== 音频 ====="; ls -la /tmp/runtime-tiny/ 2>/dev/null | head; pgrep -a pipewire | head -3; pgrep -a wireplumber | head -2
echo "===== 进程概览 ====="; ps -eo comm,pcpu,pmem --sort=-pcpu 2>/dev/null | head -12
echo "===== x11 socket / vnc ====="; ls -la /tmp/.tiny.vnc /tmp/.X11-unix 2>/dev/null; pgrep -a Xtigervnc | head -2
echo "===== done ====="
} >"$out" 2>&1
echo "written: $out"
