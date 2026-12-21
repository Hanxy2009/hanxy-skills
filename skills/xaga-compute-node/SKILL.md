---
name: xaga-compute-node
description: 11T(xaga)锁机算力节点派发与控制规则——高峰期(23:00-01:00)heavy/compute任务直派`dispatch.py --target xaga`免夜间排队；视频转码(ffmpeg 1080p 2×实时)/CPU批处理/Rust编译/定时任务场景；job脚本铁律(sh语法/无交互stdin/timeout≤600分片/stdout≤4KB/禁reboot等)；涉及"派11T/算力节点/转码外派/高峰重任务/战争风云测试算力"时加载
---

# xaga 算力节点派发规则（红米 Note 11T Pro 锁机 Termux 节点）

## 何时用本节点
- **高峰期(23:00-01:00) heavy/compute 任务**：不必顺延 01:00，直接外派 11T（用户 2026-12-19 指令）
- ✅ 适合：视频转码（ffmpeg 9.1，1080p x264 medium ≈2×实时、720p ≈3-6×实时）、CPU 批处理/压测/日志清洗、Rust 编译运行（rust 需先 `pkg install rust`）、定时轮询/爬虫、小 Web 服务
- ❌ 不适合：GPU/图形、大内存任务（>2GB，整机内存紧张时可用仅 ~1-2GB）、本地 ASR/STT（慢且违禁）、x86-only 二进制、交互式 stdin 程序

## 直派标准动作
```bash
# 1) 写 job 脚本（POSIX sh 语法；Termux 环境非 root、家目录=~/）
cat > /<data-drive>/flash/xaga/node/jobs/<名字>.sh <<'EOF'
echo "运行在 $(hostname) $(date)"
ffmpeg -y -i input.mp4 -vf scale=1280:720 -c:v libx264 -preset fast out.mp4
EOF
# 2) 派发（run=提交+等待；submit=只提交）
python <home>\bin\zongkongtai\dispatch.py run --target xaga --title "标题" --script-file /<data-drive>/flash/xaga/node/jobs/<名字>.sh --wait 90
# 3) 直查健康
bash /<data-drive>/flash/xaga/node/xaga_ctl.sh status
```

## job 脚本铁律
1. POSIX sh（非 bash 专属语法）；无交互 stdin（一切参数脚本内给全）
2. `timeout_s ≤ 600`（hub 上限）；超长任务分片多次派发，中间态落 `~/node_jobs/` 文件续作
3. stdout 会截断 4000 字符——长输出写文件后 `tail` 摘要
4. **禁** reboot/poweroff/shutdown/fastboot（hub 与 worker 双层正则拒绝，exit 126）
5. 产物留在手机 `~/` 时用 `xaga_ctl.sh cmd "cat 文件"` 取回，或走 ssh scp
6. 大输入文件传输：WU `adb push` 到 `/sdcard/Download/` → 手机侧 `cp` 到 Termux 家目录（/sdcard 与 Termux 家隔离）

## 直接控制（SSH）
```bash
bash /<data-drive>/flash/xaga/node/xaga_ctl.sh status        # sshd/crond/负载/电量温度
bash /<data-drive>/flash/xaga/node/xaga_ctl.sh cmd "命令"     # 免密远程执行
ssh -i /<data-drive>/flash/xaga/node/xaga_node_key -p 8022 xaga@<lan-ip>
```

## 遥测与保活（已自动化，勿重复配置）
- 桥接 worker（WU 常驻 `xaga_bridge_worker.py`）每 10s：领单 + 采集手机 CPU%/内存/热区温度/磁盘 → ingest 归入总控台（samples 表 device=xaga）
- MIUI 保活：省电策略=无限制、自启动白名单(Termux+Termux:Boot)、锁屏清理=从不、wakelock
- **看门狗 XagaNodeWatchdog**（schtasks 每 5 分钟）：8022 断+USB 在 → 自动解锁+拉 Termux+敲 sshd/crond/wakelock；重启后 1-10 分钟内自愈属正常
- 红线：严禁 reboot/poweroff/fastboot（双层拒绝）；<phone> 零接触

## 故障速查
- 派单 400 bad target → hub 未重启加载白名单（app.py:656 已含 xaga，重启 hub 即可）
- claim 无人领 → `xaga_ctl.sh status` 查 sshd；看门狗日志 `D:\flash\xaga\node\watchdog.log`
- 任务超时 124 → 分片；手机负载高（uptime>15）时延后
- adb 列表出现 <ts-ip>:5555（ares=<phone>）→ **那是 <phone>，零接触**
