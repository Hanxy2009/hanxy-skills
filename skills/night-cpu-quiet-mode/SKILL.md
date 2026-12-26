---
name: night-cpu-quiet-mode
description: 夜间分时段 CPU 限频模式（23:00-00:20 固定 100%，00:20-06:40 固定 50%，06:40 恢复；2026-12-16 用户调整，phases 由 power_policy.json 定义）；LHM/PawnIO 温度与 USB 麦克风风扇档位仅记录不降档，ZCode 子进程 BelowNormal/EcoQoS；含实测标定数据、计划任务与全部踩坑。触发：用户要求夜间降频/风扇静音/CPU 温度限制/夜间低负载规则/用麦克风测风扇噪声。
metadata:
  type: project
---

# night-cpu-quiet-mode

## 效果与适用

- 机器：本地工作站（Intel i3-9100T，Macmini8,1/Hackintosh，Windows 11；风扇 6 档）
- 窗口：每天 23:00–06:40（跨零点；**分时段**，2026-12-16 用户调整）
- 目标：**23:00–00:20 固定 100%（全速不降频）；00:20–06:40 固定 50%**；06:40 恢复 100%。温度/风扇仅记录不降档。实测 4 线程满载：50%≈49.9–51°C、100%≈71.8–72°C。
- **⚠️ 本地 ASR/whisper 全天禁令（2026-12-16 新增）**：限频不替代禁令——本地 faster-whisper/FunASR/whisper.cpp 在 50% 下仍会爆 8GB 内存、夜间风扇噪音大甚至重启 ZCode，**全时段禁止在 本地工作站运行**；语音转写一律云端 `bl speech recognize`。详见 `AGENTS.md`「本地工作站本地高算力禁令与云端卸载」。
- 2026-11-19 凌晨 4 线程满载实测：

| PROCTHROTTLEMAX | 平均温度 | 最高温度 | 实际频率 |
|---|---|---|---|
| 20% | 51.7* | 53* | 25.8% |
| 25% | 48.3 | 49 | 25.8% |
| 30% | 46.8 | 47 | 29% |
| 35% | 46.7 | 47 | 35.5% |
| 40% | 47.7 | 48 | 38.7% |
| 45% | 48.0 | 49 | 45.2% |
| 50% | 49.9 | 51 | 51.6% |
| 100%（默认） | 71.8 | 72 | 110.7% |

\* 20% 那档是标定第一步，机器仍带着上一轮 70°C 余热，数值偏高；稳定后约 46–47°C。

## 系统组成（真实文件路径）

1. **温度读取**：`<home>\bin\nightmode\vendor\lhm\LibreHardwareMonitorLib.dll`（LHM 0.9.6）+ **PawnIO** 已签名内核驱动。
   - WinRing0 已被 Windows 驱动黑名单拦截，LHM 无 PawnIO 时只枚举传感器对象、值为空。
2. **调频**：`powercfg /setacvalueindex SCHEME_CURRENT SUB_PROCESSOR PROCTHROTTLEMAX N` + `/setdcvalueindex` + `/setactive`。
3. **控制器**：`<home>\bin\nightmode\night_cpu_ctl.ps1`（-Action start/stop/status/auto/install/uninstall）。
4. **计划任务**（本地工作站 用户、Interactive、Highest）：
   - `_NightCpu_Start` 每天 23:00 → start（进入 23:00–00:20 100% 阶段）
   - `_NightCpu_Phase2` 每天 00:20 → start（安全网：若主控制器已跑则 mutex 退出；否则以 00:20–06:40 50% 阶段启动）
   - `_NightCpu_Stop` 每天 06:40 → stop（恢复原始 cap）
   - `_NightCpu_BootCheck` 登录时 → auto（夜里重启后按当前时段自动恢复/恢复 100%）
5. **进程规则**：每 60 秒枚举 ZCode.exe 后代中的 `node.exe`、`zcode-runtime-host.exe`、`python.exe`、`pythonw.exe`、`rg.exe`、`ugrep.exe`，设为 BelowNormal + EcoQoS（Power Throttling EXECUTION_SPEED）；06:40 恢复 Normal/关闭 EcoQoS。
6. **配置唯一事实源**：`<home>\bin\power_policy.json` 的 `cpu_night` 段。改窗口/温度只改 JSON。

## 常用命令

```powershell
# 状态（非提权也能看 cap/频率；温度需提权）
powershell -ExecutionPolicy Bypass -File <home>\bin\nightmode\night_cpu_ctl.ps1 -Action status

# 立即进入夜间模式（窗口内）
powershell -ExecutionPolicy Bypass -File <home>\bin\nightmode\night_cpu_ctl.ps1 -Action start

# 恢复全速（停止 watcher + 恢复原始 cap + 恢复进程优先级）
powershell -ExecutionPolicy Bypass -File <home>\bin\nightmode\night_cpu_ctl.ps1 -Action stop

# 重新注册/卸载计划任务（需提权）
... -Action install / -Action uninstall

# 手动触发已注册任务
Start-ScheduledTask -TaskName _NightCpu_Start
```

日志：`<home>\bin\nightmode\logs\night-YYYY-MM-DD.jsonl`（每 20 秒一行，含 temp/temp_avg/perf/load/cap/action/throttled/fallback）与 `night-latest.log`。

## 控制算法

- **2026-12-16 起为分时段固定封顶**：`power_policy.json` 的 `cpu_night.phases = [{23:00-00:20, cap=100}, {00:20-06:40, cap=50}]`；`Get-PhaseCap` 每次循环读取 policy 文件，控制器 loop 内到点自动 `phase switch -> cap 50%`（20 秒内切换）。
- 阶段内为固定封顶：`initial_cap=min_cap=max_cap=fallback_cap=当前 phase cap`（100 或 50）；温度/风扇闭环代码保留但退化为**只记录不降档**（`cap -gt min_cap` / `cap -lt max_cap` 钳死，action 基本恒为 hold）；每 20 秒采样温度、每 60 秒刷进程规则、每 300 秒无条件重放当前 cap。
- 温度传感器不可用时的开环 fallback 也取当前 phase cap。
- 想恢复旧闭环：删除/清空 `phases` 并按需改 initial/min/max/fallback；标定表见上文。

## 麦克风风扇档位判定（2026-11-19 新增）

### 为什么用麦克风

温度只是风扇的代理；麦克风可以直接听风扇。但必须处理三类干扰：空调/交流低频、低频人声、音乐。算法只接受“稳定”的噪声。

### 设备与前置设置（关键）

- 设备：`麦克风 (USB PnP Sound Device)`，WASAPI，48 kHz，关闭音效后为 1 声道。
- **必须在 设置 > 系统 > 声音 > 麦克风 > 音频增强 = 关**。原为 `Voice Clarity`，它把安静风扇当噪声门掉，录音会出现 -150 dBFS 数字静音，只偶尔“开闸”1 秒。关闭后底噪稳定在 band -62 dB / RMS -49 dBFS。
- 麦克风采集音量原为 **0.0**（不是静音，是 scalar=0），录音只有 -79 dBFS；已调到 100。重装/换口后先查音量和音效。
- 工具：`<home>\bin\nightmode\fan_noise.py`；依赖 numpy/scipy/sounddevice（已装 user site）。

### 算法

1. 48 kHz 单声道，1 秒窗口。
2. 4 阶 120 Hz 高通：去掉 50/100 Hz 交流与低频隆隆声。
3. 200–2000 Hz 风扇带，计算 band dB、low/mid/high、频谱平坦度。
4. **稳定性门限**（最近 10 秒）：band 标准差 ≤1.2 dB、频谱通量 ≤1.5、2–8 Hz 包络调制 ≤0.8。人声/音乐/敲击会同时抬高方差、通量与调制，被拒绝。
5. 主特征 `centroid_hi` = 300–2000 Hz 频谱质心；它随 RPM 上升比总声压更线性，且避开空调低频。
6. 6 档分类：对 `centroid_hi` 做 1D k-means(k=6)，阈值取中心中点。

### 标定结果（2026-11-19 白天，45s 怠速 + 6min 满载 + 2min 冷却）

| 档位 | centroid_hi 中心 | 场景 |
|---|---|---|
| 1 | 570.6 Hz | 冷却/最低 |
| 2 | 656.0 Hz | 暖机怠速（当前） |
| 3 | 1072.3 Hz | 负载中 |
| 4 | 1092.6 Hz | 负载中高 |
| 5 | 1114.2 Hz | 负载高 |
| 6 | 1365.6 Hz | 峰值 |

阈值：613.3 / 864.1 / 1082.5 / 1103.4 / 1239.9 Hz。

- 实测：怠速 level=2（centroid 653–754，置信度 0.5–0.7，暖机偏移时用最近中心距离归一化），45 秒 4 线程负载 level=3（948），高转速 level=6（1365）。
- **局限**：3/4/5 只差 20–21 Hz，且风扇在恒温点会在相邻档间摆动；这台风扇/这个麦克风位置只能稳定区分约 4 个声学平台。对“夜间 ≤3 档”的目标足够；不要把 4/5/6 的细分当成精确 RPM。
- `band_db` 在高档会饱和（-48.3 / -48.0 / -47.5 只差 0.3 dB），不要用 band 单独分 6 档。

### 工具命令

```powershell
cd <home>\bin\nightmode
python fan_noise.py list
python fan_noise.py level --seconds 20
python fan_noise.py monitor --duration 60 --interval 5
python fan_noise.py record --seconds 15
python fan_noise.py calibrate --idle-before 45 --load-minutes 6 --idle-after 120
python fan_noise.py fit --csv mic\fan_calibration_XXXX.csv --levels 6 --feature centroid_hi
```

输出：`state/fan_calibration.json`、`state/fan_level.json`、`mic/fan_monitor_YYYYMMDD.jsonl`、`mic/fan_calibration_*.csv`。

### 与夜间控制器集成

- `_NightCpu_Start` 启动时用 `python.exe fan_noise.py monitor` 作为隐藏子进程（`state/mic.pid`），06:40 / stop 时杀掉。
- 控制器每 20 秒读 `state/fan_level.json`，写入 `night-*.jsonl` 的 `fan_level/fan_centroid/fan_reason`。
- **风扇守卫**：连续 2 次（约 40 秒）`level ≥ 4` → cap 再降 5%（最低 20%），动作记为 `fan_guard`。
- 人声/音乐/空调导致 `stationary=false` 时 `level=null`，守卫不触发；温度闭环继续工作。
- 麦克风监视器以当前用户运行（非 SYSTEM），需要能打开录音端点；`logs/mic-monitor.err.txt` 留错误。

### 麦克风相关坑

1. **Voice Clarity 噪声门**：不开“音频增强=关”时，安静风扇被压成 -150 dBFS 数字静音，只有偶发 1 秒 -73 dB 的“开闸”脉冲。先关音效再谈算法。
2. **采集音量为 0**：设备未静音但 scalar=0，录音只有 -79 dBFS；用 pycaw 或设置页拉到 100。
3. **声道数会变**：关闭音效后端点默认格式变为 1 通道；代码必须 `channels=min(2,max_input_channels)`，不能写死 2。
4. **历史不足 5 秒时 stationarity 返回 None**：`classify` 里格式化 `None:.1f` 会崩；已改为字符串拼接。
5. **麦克风不能被 SYSTEM 会话独占**：计划任务用 Interactive + Highest（本地工作站 用户），mic 子进程随 watcher 同会话。
6. **标定前必须 stop 夜间模式**：否则两边抢 `PROCTHROTTLEMAX`；`calibrate` 检测到 `state/power_original.json` 会直接退出。
7. **空调/人声/音乐**：120 Hz 高通 + 10 秒稳定性 + 2–8 Hz 调制门限；若空调本身是稳定宽带且接近机箱，仍可能抬高底噪，建议标定时保持空调状态与夜间一致。
8. **不要用总声压分高档**：高档 band 饱和；用 `centroid_hi`。

## 关键坑（全实测）

1. **PS 5.1 脚本编码**：无 BOM 的 UTF-8 `.ps1` 会被按 GBK 解码，中文字符可能吞掉后面的引号导致“字符串缺少终止符”。所有 `.ps1` 一律写纯 ASCII；中文只放 JSON/Markdown。
2. **WinRing0 被拦**：`VulnerableDriverBlocklistEnable=1` 时 LHM 的 CPU 温度全为 null（传感器对象存在）。装 PawnIO 后恢复。
3. **PawnIO 安装参数**：正确是 `PawnIO_setup.exe -install -silent`；`/quiet`、`/S` 会报 `Unknown argument` 并弹 GUI。安装器是提权进程，非提权的 ZCode/UI Automation 会被 UIPI 挡住。
4. **powercfg 解析**：平衡方案的 `HKLM:\...\PowerSchemes\<GUID>\54533251...` 子键可能不存在；不要读注册表。用 `powercfg /q` 输出中最后两个 `0x...` 值作为当前 AC/DC。
5. **任务主体**：计划任务必须是 `-LogonType Interactive -RunLevel Highest`（本地工作站 用户在管理员组），否则 LHM/PawnIO 读不到温度、也改不了电源设置。`AtStartup` 对 Interactive 任务不可靠，用 `AtLogOn`。
6. **风扇 RPM 读不到**：Macmini8,1 的 SMC 在 Windows 下无风扇传感器；只能用 CPU 温度代理。用户听觉 6 档，实测 47–48°C 对应 ≤3 档。
7. **频率不是线性**：cap=20% 时实际 `% Processor Performance` 约 25.8%（约 800MHz 最低频率下限），cap=25% 也是 25.8%；不要用 cap 值直接估算功耗。
8. **手动结束任务不会恢复**：必须走 `-Action stop`；06:40 的 `_NightCpu_Stop` 是兜底。若 watcher 被强杀，stop 动作会读 state 文件恢复。
9. **状态命令的温度**：非提权 `status` 读不到温度（PawnIO 需要管理员），会打印 `n/a`，属正常；watcher 自身是提权任务，日志里的温度有效。
10. **首次标定顺序**：从低到高或从高到低都要先等余热散掉；20% 首档 51.7°C 是余热假象。
11. **phases 热读，其它字段需重启**：`Get-PhaseCap` 每次循环重新读取 `power_policy.json`，窗口内改 `phases` 会在下一次循环（≤20 秒）触发 `phase switch`；但 `window_start/window_end/target_temp` 等字段在 watcher 启动时只读一次，改了要重启：`schtasks /Run /TN _NightCpu_Stop` 等 ~1 分钟（watcher 20 秒轮询 stop.flag，stop 任务最多等 35 秒）→ `schtasks /Run /TN _NightCpu_Start`。

## 验证清单

- [ ] `powercfg /q SCHEME_CURRENT SUB_PROCESSOR PROCTHROTTLEMAX` 最后两个 0x 值：23:00–00:20 应为 0x64（=100），00:20–06:40 应为 0x32（=50），06:40 后恢复 0x64。
- [ ] JSONL 每 20 秒有记录，`cap` 随 phase 切换（00:00 前后 100 → 00:20 后 50）；`night-latest.log` 有 `phase switch -> cap 50%`。
- [ ] `Get-Process node | Select PriorityClass` 多数为 BelowNormal。
- [ ] `Get-ScheduledTask _NightCpu_Start / _NightCpu_Phase2 / _NightCpu_Stop` 均为 Highest、Ready/Running 正常。
- [ ] 06:40 后 cap 恢复 100，JSONL 最后有 `window end reached`，`night-latest.log` 有 `restore power cap`。

## 维护

- 改窗口/目标温度：只改 `power_policy.json` 的 `cpu_night`，无需改脚本；重启任务生效。
- 换机器：复制 `<home>\bin\nightmode` 整个目录 + 安装 PawnIO + 以提权运行 `-Action install`；先跑 `calibrate.ps1` 重新标定。
- **白天标定前必须先 `-Action stop`**：否则标定脚本与夜间控制器会互相覆盖 `PROCTHROTTLEMAX`，数据作废。`calibrate.ps1` 已加检测，发现 `state/power_original.json` 存在会直接退出。
- 设备驱动黑名单变化时，优先升级 LHM/PawnIO，不要退回 WinRing0。
- 与 `power_policy.json` 的 WOL 窗口相互独立：WOL 仍是 23:00–06:40；CPU 夜间窗口也是 23:00–06:40，但分时段（23:00–00:20 100%、00:20–06:40 50%）。
