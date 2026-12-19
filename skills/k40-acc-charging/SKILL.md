---
name: k40-acc-charging
description: <phone>游戏版(ares/MTK天玑1200) ACC充电保护运维——状态巡检、失效排查、修复与验证的机器级手册
---

# <phone> (ares) ACC 充电保护运维手册

机型：Redmi <phone> 游戏增强版（ares，MT6893，Magisk 31.1 root，MIUI 12.5）。ACC v2023.10.16。
目标：长期插电驻留 55-60%（充电到 60 停、掉到 55 恢复），acc 路径 `/data/adb/vr25/acc/`，数据 `/data/adb/vr25/acc-data/`。

> 2026-12-11 <site-b>常驻档：`capacity=(15 50 50 60 false false)`（到 60 停、掉到 50 复充）。改档必须双写 `config.txt` 与 `/data/local/tmp/acclogs/.config` 后重启 accd；详见 skill `k40-bhouse-node`。

## 快速巡检（1 分钟判定健康度）

```bash
ADB="<home>/bin/platform-tools/adb.exe"
"$ADB" shell su -c "ps -A -o pid,ppid,args | grep -e accd.sh -e acc-watchdog | grep -v grep"
# 预期两行：accd.sh 和 acc-watchdog.sh 都存在且 PPID=1
"$ADB" shell su -c "cat /data/local/tmp/acclogs/watchdog.log | tail -5"
# 预期：心跳 lvl 在 55-60 区间（初装后从 100 下降期除外），curr≈0、pp=1 为驻留态
"$ADB" shell su -c "cat /proc/mtk_battery_cmd/en_power_path"
# pp=1 旁路驻留 / pp=0 强制放电（>60% 时）——这是决胜节点
```

**判定三件套**（永远以此为准，不信 status 字符串）：
`charge_counter`（µAh，充电增/放电减）+ `voltage_now` + `current_now`。本机 `dischargePolarity=+`（正=放电）。status 的 Full/Charging 只是「充电器在位」语义。

## 已知失效模式与对策

| 症状 | 根因 | 修复 |
|---|---|---|
| 停充写入 rc=1 Permission denied，无 AVC | MIUI per-domain SELinux（Permissive 下也拦） | `magiskpolicy --live "allow magisk proc_battery_cmd file { open read write append getattr map lock ioctl }"`；持久化靠模块 `/data/adb/modules/acc_sep/sepolicy.rule` |
| accd 进程消失（PPID 非 1） | 从 adb 会话直启陪葬 | `setsid sh /data/adb/vr25/acc/service.sh </dev/null >/dev/null 2>&1 &` 后验证 PPID=1 |
| 电量死锁 100% 不降 | 满电 Full→is_charging=false→放电分支不可达 | 手工 `echo 0 > /proc/mtk_battery_cmd/en_power_path`（root+sepolicy 就绪时）打破死锁 |
| 电量悄悄回 100% | 守护死亡 + 内核安全定时器复充 | watchdog 压 `en_safety_timer=0`（每 60s）+ 自动重启 accd |

## 守护架构（2026-11-16 定稿）

- **accd**：由 Magisk 模块 acc 的 service.sh 开机拉起；config 关键项 `chargingSwitch=(/proc/mtk_battery_cmd/current_cmd 0::0 0::1 /proc/mtk_battery_cmd/en_power_path 1 0)`、`capacity=(15 50 55 60)`、`maxChargingCurrent=(500)`、`allowIdleAbovePcap=false`、`dischargePolarity=+`、`temperature=(35 45 40 55)`
- **watchdog v2**：`/data/adb/service.d/acc-watchdog.sh` 开机自启——60s 巡检重启 accd + 压安全定时器；10min 心跳到 `/data/local/tmp/acclogs/watchdog.log`（PID 文件同目录 watchdog.pid）；日志 >400KB 自动截断
- **SELinux**：`/data/adb/modules/acc_sep/`（module.prop + sepolicy.rule，放行 magisk→proc_battery_cmd 与 sysfs_battery_supply）

## 操作铁律（全部实测踩坑）

1. 写节点后必须 `echo rc=$?` + 回读节点值双确认；Permissive + cat 正常 ≠ 能写。
2. 从 adb 起的长命进程必须 setsid + 验 PPID=1；`$!` 在 setsid fork 后是包装进程 PID（假阴性探针）。
3. `pgrep -f <词>` 会匹配外层 su -c 命令行本身（假阳性）；用 ps 两段 grep。
4. 复杂命令一律脚本文件 push 到 /data/local/tmp 再 `su -c sh`（引号链会碎参数：grep 管道符、magiskpolicy 多词参数）。
5. Git Bash 下 adb push/wkycloud pull 路径会被 MSYS 改写：`MSYS2_ARG_CONV_EXCL='<前缀>'`。
6. toybox grep 禁 `-E` `-F` 同用。
7. `/data/adb/service.d/` 可新建不可覆盖/删除/chown；原位覆写用 `cat 新文件 > 旧文件`。
8. 满电（status=Full）别跑带验证的 acc 命令（acc -t / -s tswitch 必挂）；杀本地 adb 不杀设备侧残留，先 `ps -A | grep acc` 清场。
9. 双 accd 实例=锁竞争全挂起；重启守护只用 service.sh（内部 start-stop-daemon 有 flock）。
10. `current_cmd` 是命令信箱会被内核写回，别拿它当状态；排障首选日志 `/data/local/tmp/acclogs/acc-ares.log` 与 `acc -l`（报错打包在 `/sdcard/Download/acc-logs-<dev>.tgz`）。

## 常用命令

```bash
# 临时充满一次
"$ADB" shell su -c "acc -f 100"
# 查实时日志
"$ADB" shell su -c "tail -30 /dev/.vr25/acc/acc-ares.log"
# 改驻留区间（例 80/75 随拿随用档）→ sed 写 config.txt 守护每轮自动重读
"$ADB" shell su -c "sed -i 's/^capacity=.*/capacity=(15 50 75 80 false false)/' /data/adb/vr25/acc-data/config.txt"
# 回滚整个方案
"$ADB" shell su -c "acc --uninstall; rm -rf /data/adb/modules/acc_sep /data/adb/service.d/acc-watchdog.sh"
```
