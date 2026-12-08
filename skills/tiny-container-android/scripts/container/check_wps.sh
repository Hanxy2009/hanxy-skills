#!/bin/bash
# 诊断 WPS 为何未启动
out=/mnt/sdcard/check_wps.txt
{
echo "=== 进程 ==="
pgrep -a wps | head -5
echo "(以上为空则未运行)"
echo
echo "=== /tmp/wps_run.log ==="
cat /tmp/wps_run.log 2>/dev/null | head -30 || echo "(无日志)"
echo
echo "=== 前台试跑（8 秒）==="
timeout 10 /usr/bin/wps 2>&1 | head -25
echo "(退出码 $?)"
echo
echo "=== 依赖检查 ==="
ldd /usr/bin/wps 2>&1 | grep -i "not found" | head -10 || echo "ldd 无缺失"
ldd /opt/kingsoft/wps-office/office6/wps 2>&1 | grep -i "not found" | head -20 || echo "主程序无缺失"
echo
echo "=== 桌面项 ==="
head -20 /usr/share/applications/wps-office-wps.desktop
echo
echo "=== 动态库搜索路径 ==="
echo "LD_LIBRARY_PATH=$LD_LIBRARY_PATH"
echo "=== done ==="
} >"$out" 2>&1
echo "written $out"
