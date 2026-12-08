#!/bin/bash
# 第四批：重启后验证（GPU/网络/输入法/存储）
out=/mnt/sdcard/tc_verify.txt
{
echo "===== 环境变量（图形）====="
env | grep -iE 'mesa|gallium|vk_|libgl|dri|zink|turnip|proot|display' | sort
echo
echo "===== glxinfo -B ====="
DISPLAY=:6 glxinfo -B 2>&1 | head -18
echo
echo "===== vulkaninfo ====="
DISPLAY=:6 vulkaninfo --summary 2>&1 | grep -iE 'deviceName|driverName|driverInfo|apiVersion|GPU id|deviceID' | head -10
echo
echo "===== 显示尺寸 ====="
DISPLAY=:6 xdpyinfo 2>/dev/null | grep -E 'dimensions|number of screens'
pgrep -a Xtigervnc | head -2
echo
echo "===== gai.conf IPv4 优先 ====="
grep -n 'precedence' /etc/gai.conf | tail -5
echo "--- resolv.conf ---"; cat /etc/resolv.conf
echo "--- 连通性 ---"
curl -s -o /dev/null -w 'baidu=%{http_code} %{time_total}s\n' -m 8 https://www.baidu.com
curl -s -o /dev/null -w 'aliyun=%{http_code} %{time_total}s\n' -m 8 http://mirrors.aliyun.com/
echo
echo "===== 输入法状态 ====="
pgrep -a fcitx5 | head -3
DISPLAY=:6 fcitx5-remote -n 2>/dev/null || echo "(fcitx5-remote 无响应)"
timeout 5 env DISPLAY=:6 fcitx5-remote -o 2>/dev/null && echo "(已激活 fcitx5)"
echo
echo "===== 存储/共享目录 ====="
ls /mnt/ 2>/dev/null
ls /mnt/sdcard/ 2>/dev/null | head -8
ls /home/tiny/ 2>/dev/null
echo "--- 公共目录 ---"
ls -d /home/tiny/公共 2>/dev/null && ls /home/tiny/公共 | head -5
echo
echo "===== 桌面进程 ====="
pgrep -a xfce4-session | head -2; pgrep -a xfwm4 | head -1; pgrep -a xfce4-panel | head -1
echo
echo "===== 磁盘/内存 ====="
df -h / | tail -1
free -h | head -3
echo "===== done ====="
} >"$out" 2>&1
echo "written $out"
