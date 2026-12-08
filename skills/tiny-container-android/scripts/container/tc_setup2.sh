#!/bin/bash
# 第三批：导出完整 yaml、核查中文输入法数据、修 DNS/IPv4 优先
out=/mnt/sdcard/tc_setup2.txt
cp /.tiny.yaml /mnt/sdcard/tiny.yaml 2>/dev/null
{
echo "===== rime / fcitx5 数据 ====="
ls /usr/share/rime-data/ 2>/dev/null | head -15 || echo "无 /usr/share/rime-data"
echo "--- 用户 rime 目录 ---"
ls ~/.local/share/fcitx5/rime/ 2>/dev/null | head -10 || echo "无用户 rime 目录"
echo "--- 已装相关包 ---"
dpkg -l 2>/dev/null | grep -iE 'rime|fcitx5' | awk '{print $2, $3}'
echo
echo "===== 网络现状 ====="
cat /etc/resolv.conf
ip route 2>/dev/null | head -5
echo
echo "===== 应用 DNS/IPv4 优先 ====="
sudo cp -n /etc/resolv.conf /etc/resolv.conf.bak 2>/dev/null
printf 'nameserver 223.5.5.5\nnameserver 119.29.29.29\nnameserver <lan-ip>\noptions timeout:1 attempts:3 rotate\n' | sudo tee /etc/resolv.conf > /dev/null
grep -q 'precedence ::ffff:0:0/96' /etc/gai.conf 2>/dev/null || echo 'precedence ::ffff:0:0/96  100' | sudo tee -a /etc/gai.conf > /dev/null
echo "--- 新 resolv.conf ---"; cat /etc/resolv.conf
echo "--- gai.conf 尾部 ---"; tail -2 /etc/gai.conf
echo
echo "===== 解析/连通测试 ====="
for h in www.baidu.com github.com deb.debian.org mirrors.aliyun.com; do printf "%-24s " "$h"; (getent hosts "$h" | head -1) 2>/dev/null || echo "(无 A 记录)"; done
curl -s -o /dev/null -w 'baidu   =%{http_code} %{time_total}s\n' -m 10 https://www.baidu.com
curl -s -o /dev/null -w 'github  =%{http_code} %{time_total}s\n' -m 10 https://github.com
curl -s -o /dev/null -w 'debian  =%{http_code} %{time_total}s\n' -m 10 http://ftp.cn.debian.org/debian/
echo
echo "===== 已导出 yaml 到 /mnt/sdcard/tiny.yaml ====="
ls -la /mnt/sdcard/tiny.yaml /mnt/sdcard/tc_diag.txt 2>/dev/null
echo "===== done ====="
} >"$out" 2>&1
echo "written $out"
