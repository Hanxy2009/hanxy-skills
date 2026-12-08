#!/bin/bash
# 技术原理取证：Turnip 来源、Mesa 组件、proot、pipewire tiny 模块、/opt/tiny 结构
out=/mnt/sdcard/tc_tech.txt
{
echo "===== Turnip / Vulkan ICD 来源 ====="
ls -la /usr/share/vulkan/icd.d/ 2>/dev/null
cat /usr/share/vulkan/icd.d/*.json 2>/dev/null | head -20
echo "--- ICD 指向的库 ---"
ls -la /usr/lib/aarch64-linux-gnu/libvulkan_freedreno.so* 2>/dev/null
dpkg -S /usr/lib/aarch64-linux-gnu/libvulkan_freedreno.so 2>&1 | head -2
echo "--- 包信息 ---"
dpkg -l 2>/dev/null | grep -iE 'mesa|vulkan' | awk '{print $2, $3}'
echo
echo "===== libGL / zink ====="
ls -la /usr/lib/aarch64-linux-gnu/libGL.so.1 /usr/lib/aarch64-linux-gnu/dri/ 2>/dev/null | head -20
echo "--- 驱动列表 ---"
ls /usr/lib/aarch64-linux-gnu/dri/*.so 2>/dev/null | xargs -n1 basename | head -20
echo
echo "===== proot ====="
ls -la /proc/self/exe 2>/dev/null
cat /proc/1/comm 2>/dev/null; cat /proc/1/cmdline 2>/dev/null | tr '\0' ' ' | head -c 400; echo
echo
echo "===== 音频 tiny 模块 ====="
ls -la /usr/lib/aarch64-linux-gnu/pipewire-0.3/ 2>/dev/null | grep -i tiny
ls -la /etc/pipewire/pipewire.conf.d/ 2>/dev/null
echo
echo "===== /opt/tiny（应用与容器约定的目录）====="
ls -la /opt/tiny/ 2>/dev/null
ls -la /opt/tiny/extra/ 2>/dev/null | head -15
echo
echo "===== 启动命令里挂载/绑定的关键路径 ====="
echo "PUBLIC_DIR -> /home/tiny/公共 :"; ls /home/tiny/公共 2>/dev/null | head -3
echo "/mnt/sdcard 类型:"; stat -f -c '%T' /mnt/sdcard 2>/dev/null
echo "SELinux:"; getenforce 2>/dev/null || echo "(无)"
echo
echo "===== 容器内 init/服务模型 ====="
echo "PID 1:"; ps -p 1 -o comm= 2>/dev/null
echo "systemd?"; command -v systemctl >/dev/null && systemctl --version 2>/dev/null | head -1 || echo "无 systemd"
echo "进程数:"; ps -e | wc -l
echo "===== done ====="
} >"$out" 2>&1
echo "written $out"
