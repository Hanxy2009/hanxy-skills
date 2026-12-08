#!/bin/bash
# 补 WPS 缺失依赖并重试启动
out=/mnt/sdcard/check_wps3.txt
{
echo "=== 安装缺失依赖 ==="
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y libxslt1.1 libnuma1 libxcb-cursor0 2>&1 | tail -4
echo
echo "=== 再次启动 WPS（后台，等 20 秒）==="
rm -f /tmp/wps_dbg2.log
setsid /usr/bin/wps >/tmp/wps_dbg2.log 2>&1 &
sleep 20
echo "--- pgrep wps ---"; pgrep -a wps | head -6; echo "(空=仍未运行)"
echo "--- 输出日志 ---"; cat /tmp/wps_dbg2.log 2>/dev/null | head -40
echo
echo "=== 若仍失败，直接跑主程序看 dlopen 报错 ==="
timeout 12 /opt/kingsoft/wps-office/office6/wps 2>&1 | head -25
echo "(退出码 $?)"
echo
echo "=== 字体 ==="
fc-list 2>/dev/null | grep -icE 'wqy|noto' ; dpkg -l 2>/dev/null | grep -cE 'fonts-wqy|fonts-noto-cjk'
echo "=== done ==="
} >"$out" 2>&1
echo "written $out"
