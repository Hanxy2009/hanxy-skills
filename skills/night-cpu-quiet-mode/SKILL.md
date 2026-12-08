---
name: night-cpu-quiet-mode
description: 夜间（23:30-06:40）CPU 限频模式：PROCTHROTTLEMAX 固定 70% 封顶（2026-11-19 由 40% 自适应降档改为 70% 固定，性能优先不影响夜间开发；LHM/PawnIO 温度与 USB 麦克风风扇档位仅记录不降档），ZCode 子进程 BelowNormal/EcoQoS；含实测标定数据、计划任务与全部踩坑。触发：用户要求夜间降频/风扇静音/CPU 温度限制/夜间低负载规则/用麦克风测风扇噪声。
metadata:
  type: project
---

# night-cpu-quiet-mode

## 效果与适用

- 机器：本地工作站（Intel i3-9100T，Macmini8,1/Hackintosh，Windows 11；风扇 6 档）
- 窗口：每天 23:30–06:40（跨零点）
- 目标（2026-11-19 调整）：性能优先，**cap 固定 70%**，不再追求 ≤50°C/≤3 档；温度/风扇仅记录不降档。70% 下 4 线程满载线性插值约 57–59°C（50%=49.9°C、100%=71.8°C）。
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

1. **温度读取**：`C:\Users\WU\bin\nightmode\vendor\lhm\LibreHardwareMonitorLib.dll`（LHM 0.9.6）+ **PawnIO** 已签名内核驱动。
   - WinRing0 已被 Windows 驱动黑名单拦截，LHM 无 PawnIO 时只枚举传感器对象、值为空。
2. **调频**：`powercfg /setacvalueindex SCHEME_CURRENT SUB_PROCESSOR PROCTHROTTLEMAX N` + `/setdcvalueindex` + `/setactive`。
3. **控制器**：`C:\Users\WU\bin\nightmode\night_cpu_ctl.ps1`（-Action start/stop/status/auto/install/uninstall）。
4. **计划任务**（WU 用户、Interactive、Highest）：
   - `_NightCpu_Start` 每天 23:30 → start
   - `_NightCpu_Stop` 每天 06:40 → stop
   - `_NightCpu_BootCheck` 登录时 → auto（夜里重启后自动恢复夜间模式）
5. **进程规则**：每 60 秒枚举 ZCode.exe 后代中的 `node.exe`、`zcode-runtime-host.exe`、`python.exe`、`pythonw.exe`、`rg.exe`、`ugrep.exe`，设为 BelowNormal + EcoQoS（Power Throttling EXECUTION_SPEED）；06:40 恢复 Normal/关闭 EcoQoS。
6. **配置唯一事实源**：`C:\Users\WU\bin\power_policy.json` 的 `cpu_night` 段。改窗口/温度只改 JSON。

## 常用命令

```powershell
# 状态（非提权也能看 cap/频率；温度需提权）
powershell -ExecutionPolicy Bypass -File C:\Users\WU\bin\nightmode\night_cpu_ctl.ps1 -Action status

# 立即进入夜间模式（窗口内）
powershell -ExecutionPolicy Bypass -File C:\Users\WU\bin\nightmode\night_cpu_ctl.ps1 -Action start

# 恢复全速（停止 watcher + 恢复原始 cap + 恢复进程优先级）
powershell -ExecutionPolicy Bypass -File C:\Users\WU\bin\nightmode\night_cpu_ctl.ps1 -Action stop

# 重新注册/卸载计划任务（需提权）
... -Action install / -Action uninstall

# 手动触发已注册任务
Start-ScheduledTask -TaskName _NightCpu_Start
```

日志：`C:\Users\WU\bin\nightmode\logs\night-YYYY-MM-DD.jsonl`（每 20 秒一行，含 temp/temp_avg/perf/load/cap/action/throttled/fallback）与 `night-latest.log`。

## 控制算法

- **2026-11-19 起改为固定 70% 封顶**（用户要求：降到 70% 即可，不影响夜间正常开发）：`initial_cap=min_cap=max_cap=fallback_cap=70`。
- 温度/风扇闭环代码保留但退化为**只记录不降档**：cap 恒在地板 70%，drop/drop_hard/raise/fan_guard 分支全部被 `cap -gt min_cap` / `cap -lt max_cap` 钳死，action 基本恒为 hold；每 20 秒仍采样温度、每 60 秒仍刷进程规则、每 300 秒无条件重放 70%（防止用户切换电源方案导致失效）。
- 温度传感器不可用时的开环 fallback 也用 70%（旧值 35% 会把夜间开发拖慢近一半，已同步改掉）。
- 想恢复旧的「静音优先」闭环：JSON 改回 initial 40 / min 20 / max 45 / target 48 / hard 50 / fallback 35，脚本无需动；标定表见上文。

## 麦克风风扇档位判定（2026-11-19 新增）

### 为什么用麦克风

温度只是风扇的代理；麦克风可以直接听风扇。但必须处理三类干扰：空调/交流低频、低频人声、音乐。算法只接受“稳定”的噪声。

### 设备与前置设置（关键）

- 设备：`麦克风 (USB PnP Sound Device)`，WASAPI，48 kHz，关闭音效后为 1 声道。
- **必须在 设置 > 系统 > 声音 > 麦克风 > 音频增强 = 关**。原为 `Voice Clarity`，它把安静风扇当噪声门掉，录音会出现 -150 dBFS 数字静音，只偶尔“开闸”1 秒。关闭后底噪稳定在 band -62 dB / RMS -49 dBFS。
- 麦克风采集音量原为 **0.0**（不是静音，是 scalar=0），录音只有 -79 dBFS；已调到 100。重装/换口后先查音量和音效。
- 工具：`C:\Users\WU\bin\nightmode\fan_noise.py`；依赖 numpy/scipy/sounddevice（已装 user site）。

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
cd C:\Users\WU\bin\nightmode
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
5. **麦克风不能被 SYSTEM 会话独占**：计划任务用 Interactive + Highest（WU 用户），mic 子进程随 watcher 同会话。
6. **标定前必须 stop 夜间模式**：否则两边抢 `PROCTHROTTLEMAX`；`calibrate` 检测到 `state/power_original.json` 会直接退出。
7. **空调/人声/音乐**：120 Hz 高通 + 10 秒稳定性 + 2–8 Hz 调制门限；若空调本身是稳定宽带且接近机箱，仍可能抬高底噪，建议标定时保持空调状态与夜间一致。
8. **不要用总声压分高档**：高档 band 饱和；用 `centroid_hi`。

## 关键坑（全实测）

1. **PS 5.1 脚本编码**：无 BOM 的 UTF-8 `.ps1` 会被按 GBK 解码，中文字符可能吞掉后面的引号导致“字符串缺少终止符”。所有 `.ps1` 一律写纯 ASCII；中文只放 JSON/Markdown。
2. **WinRing0 被拦**：`VulnerableDriverBlocklistEnable=1` 时 LHM 的 CPU 温度全为 null（传感器对象存在）。装 PawnIO 后恢复。
3. **PawnIO 安装参数**：正确是 `PawnIO_setup.exe -install -silent`；`/quiet`、`/S` 会报 `Unknown argument` 并弹 GUI。安装器是提权进程，非提权的 ZCode/UI Automation 会被 UIPI 挡住。
4. **powercfg 解析**：平衡方案的 `HKLM:\...\PowerSchemes\<GUID>\54533251...` 子键可能不存在；不要读注册表。用 `powercfg /q` 输出中最后两个 `0x...` 值作为当前 AC/DC。
5. **任务主体**：计划任务必须是 `-LogonType Interactive -RunLevel Highest`（WU 用户在管理员组），否则 LHM/PawnIO 读不到温度、也改不了电源设置。`AtStartup` 对 Interactive 任务不可靠，用 `AtLogOn`。
6. **风扇 RPM 读不到**：Macmini8,1 的 SMC 在 Windows 下无风扇传感器；只能用 CPU 温度代理。用户听觉 6 档，实测 47–48°C 对应 ≤3 档。
7. **频率不是线性**：cap=20% 时实际 `% Processor Performance` 约 25.8%（约 800MHz 最低频率下限），cap=25% 也是 25.8%；不要用 cap 值直接估算功耗。
8. **手动结束任务不会恢复**：必须走 `-Action stop`；06:40 的 `_NightCpu_Stop` 是兜底。若 watcher 被强杀，stop 动作会读 state 文件恢复。
9. **状态命令的温度**：非提权 `status` 读不到温度（PawnIO 需要管理员），会打印 `n/a`，属正常；watcher 自身是提权任务，日志里的温度有效。
10. **首次标定顺序**：从低到高或从高到低都要先等余热散掉；20% 首档 51.7°C 是余热假象。
11. **watcher 只在启动时读一次 JSON**：窗口内改 `power_policy.json` 不会热生效，正在跑的 watcher 仍用旧配置。必须重启：`schtasks /Run /TN _NightCpu_Stop` 等 ~1 分钟（watcher 20 秒一轮询 stop.flag，stop 任务最多等 35 秒）→ `schtasks /Run /TN _NightCpu_Start`，再 `status` 确认 cap 变了。

## 验证清单

- [ ] `powercfg /q SCHEME_CURRENT SUB_PROCESSOR PROCTHROTTLEMAX` 最后两个 0x 值为 0x46（=70）。
- [ ] JSONL 每 20 秒有记录，`temp` 非空，`cap` 恒为 70。
- [ ] `Get-Process node | Select PriorityClass` 多数为 BelowNormal。
- [ ] `Get-ScheduledTask _NightCpu_Start` 状态 Running（窗口内）。
- [ ] 06:40 后 cap 恢复 100，JSONL 最后有 `window end reached`，`night-latest.log` 有 `restore power cap`。

## 维护

- 改窗口/目标温度：只改 `power_policy.json` 的 `cpu_night`，无需改脚本；重启任务生效。
- 换机器：复制 `C:\Users\WU\bin\nightmode` 整个目录 + 安装 PawnIO + 以提权运行 `-Action install`；先跑 `calibrate.ps1` 重新标定。
- **白天标定前必须先 `-Action stop`**：否则标定脚本与夜间控制器会互相覆盖 `PROCTHROTTLEMAX`，数据作废。`calibrate.ps1` 已加检测，发现 `state/power_original.json` 存在会直接退出。
- 设备驱动黑名单变化时，优先升级 LHM/PawnIO，不要退回 WinRing0。
- 与 `power_policy.json` 的 WOL 窗口相互独立：WOL 仍是 23:00–06:40，CPU 静音是 23:30–06:40。
