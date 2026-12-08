#!/bin/bash
# 深入排查 WPS 启动失败
out=/mnt/sdcard/check_wps2.txt
{
echo "=== 目录结构 ==="
ls /opt/kingsoft/wps-office/ 2>/dev/null
ls -la /opt/kingsoft/wps-office/office6/wps 2>/dev/null
echo
echo "=== 用 setsid 后台启动，等 15 秒 ==="
rm -f /tmp/wps_dbg.log
setsid /usr/bin/wps >/tmp/wps_dbg.log 2>&1 &
sleep 15
echo "--- pgrep ---"; pgrep -a wps | head -5; echo "(空=未运行)"
echo "--- /tmp/wps_dbg.log ---"; cat /tmp/wps_dbg.log 2>/dev/null | head -40
echo
echo "=== Kingsoft 日志 ==="
find ~/.config/Kingsoft -name '*.log' -newermt '-10 minutes' 2>/dev/null | head -5
for f in $(find ~/.config/Kingsoft -name '*.log' -newermt '-10 minutes' 2>/dev/null | head -2); do echo "--- $f ---"; tail -30 "$f"; done
echo
echo "=== 用户目录 ==="
ls -la ~/.config/Kingsoft/ 2>/dev/null | head
echo
echo "=== 直接跑主程序（10 秒）==="
timeout 10 /opt/kingsoft/wps-office/office6/wps 2>&1 | head -30
echo "(退出码 $?)"
echo
echo "=== /dev/shm ==="
ls -la /dev/shm 2>/dev/null | head -5; df -h /dev/shm 2>/dev/null | tail -1
echo "=== done ==="
} >"$out" 2>&1
echo "written $out"
