---
name: resource-watchdog
description: 任务后触发的 Windows 资源看门狗——大内存任务（模型推理/Immich/ComfyUI/TTS/转写）跑完自动静默清理残留进程，含三种接入方式、静默保证与全部实测坑
metadata:
  type: project
---

# resource-watchdog：任务后触发的资源看门狗

**已投产**(2026-10-18，触发模型从"常驻轮询"改为"大任务后触发")：`I:\AI\files\resource-watchdog`
用途：大内存任务（模型推理、Immich 批量调用、ComfyUI、TTS、whisper 转写、批量下载）跑完后，
定位残留的僵尸进程并静默清理，同时报告显存/内存回收量。**非常驻、无窗口、无弹窗。**

## 什么时候用它（触发时机）

- 长任务（>15 分钟，如批量推理/批量识别/转写）结束后
- 大任务把显存吃满、任务已退出但 `nvidia-smi` 显示显存没释放时
- 怀疑有"跑完没退"的 python/ffmpeg/whisper/ComfyUI 残留时

不要用它监控常驻服务（监听端口的进程一律豁免，杀了也不会杀）。

## 三种接入方式（按场景选）

| 场景 | 用法 |
|---|---|
| 能包住命令 | `run_task_watched.bat <命令...>` —— 任务跑完自动静默扫描（不阻塞，扫描约 8-10s） |
| 任务已在跑，不想改启动方式 | `pythonw watchdog.py --wait-pid <PID> --post-task --quiet` —— 等该进程退出再扫 |
| 任务写在别的 bat 里 | 在脚本末尾加一行 `call I:\AI\files\resource-watchdog\scan_now.bat` |
| 手工补扫 / 双击 | 双击 `scan_now.vbs`（零窗口）或 `scan_now.bat`（无输出） |

示例：
```bat
:: 模型推理（Qwen3-TTS）
run_task_watched.bat I:\AI\Qwen3-TTS\venv\Scripts\python.exe I:\AI\Qwen3-TTS\qwen_tts_cli.py -t "文本" -o out.wav

:: 任意 python 批量任务
run_task_watched.bat python I:\AI\files\batch_job.py --all

:: Immich 批量调用脚本（其客户端/批处理进程跑完后扫宿主残留）
run_task_watched.bat python I:\AI\files\immich_batch.py
```

前置 Python 依赖：`psutil`、`pynvml`（缺 pynvml 时总量回落 nvidia-smi，仍可用）。

## 它报告什么

每次任务后扫描在 `logs/events.jsonl` 落一条 `post_task` 事件：
`seconds`（扫描耗时）· `killed`（清理数）· `freed_gpu_mb` / `freed_mem_mb`（回收量）· `gpu_after_mb` · `mem_after_gb` · `victims`。
人工看详细报表：`python watchdog.py --post-task`（前台带报表）。

## 判定规则（分层启发式，Windows 无 POSIX zombie）

| 层级 | 条件 | 处置 |
|---|---|---|
| 强信号 | psutil 状态=zombie | 直接清理 |
| 脚本残留 | 名字命中残留名单(python/ffmpeg/whisper/vibevoice/sovits/comfyui…) + **孤儿** + 空闲 + **无 socket** | 清理 |
| 大资源户 | **孤儿** + 空闲 + 无 socket + (显存≥500MB 或 内存≥2GB) | 清理 |
| 仅观察 | 其余嫌疑（含父进程还活着的空闲 python、一切带 socket 的服务） | 只记录 |

共同前提：进程存活 ≥ `--min-age-min`（默认 15 分钟）且近期平均 CPU < 1%。
注意：长任务的 worker 进程创建得早、任务结束时已远超 15 分钟，能在当轮被清；短任务的残留要等下一次扫描或手动 `--min-age-min 3`。

## 安全红线（任何模式都不碰）

- 非当前用户的进程、`%SystemRoot%` 下的进程、内置保护名单
- **有 TCP 连接(LISTENING/ESTABLISHED)的进程 = 常驻服务**（实测救下监听 :19527、占 10.4GB 显存的 TurboOCR）
- **父进程还活着的空闲 python 不杀**——只观察（2026-10-18 A/B 实测：真孤儿被清，有父进程的 idle python 保留）
- 看门狗自身及祖先进程链；exe 读不到的进程（读不到=不杀）
- 自定义豁免：`configs/keep.txt`（每行一个进程名）或 `--keep a.exe,b.exe`

## 静默保证（"不要有任何弹窗"的实现与验证）

1. 入口一律 `pythonw.exe`（GUI 子系统，无控制台）+ `--quiet`
2. `scan_now.vbs` 用 `WScript.Shell.Run ..., 0, True`：窗口样式 0 + 不弹 UI
3. 脚本内全部 5 处 `subprocess.run` 都带 `CREATE_NO_WINDOW`——pythonw 下唯一会闪窗的来源
4. 验证法：`Get-Process -Id <pid> | Select MainWindowHandle` 必须为 `0`；`grep -c creationflags=PS_CREATE_NO_WINDOW` 应等于 `grep -c "subprocess.run"`

## 复用坑表（全部本机实测）

1. **单次扫描必须预热 CPU 基线**：`psutil.cpu_percent(None)` 首轮恒为 0，直接采会把活跃进程误判成空闲僵尸。先全量调一次 → 等 `--warmup`（默认 3s，勿设 0）→ 再采。
2. **详情字段要懒加载**：`ppid/status/cmdline/exe` 全量取要 ~6s；先按 name/age/cpu 廉价过滤，只对候选取详情（`_detail()`），单次扫描从 18.7s 降到 9.7s。
3. **任务后扫描不能写/删常驻 pidfile**：`post_mode` 跳过单实例锁，`finally` 里也绝不能删 pidfile（否则会删掉常驻实例的锁）。
4. **非孤儿不杀**：残留名单 + 空闲不够，必须叠加孤儿（父进程已死）。否则会误杀 MCP/常驻子进程（已实测误杀两个）。此条同时修掉了 2026-10-05 记录的「长管线 python 被残留规则杀掉」问题——那些进程的父 bash 循环还活着。
5. **GBK 解码**：本机 Python 默认 UTF-8，netstat/PowerShell 输出 GBK——subprocess 必须 `encoding="mbcs", errors="replace"`，否则静默拿到空输出。
6. **WDDM 按进程显存**：nvidia-smi 只给 `[N/A]`；用性能计数器 `\GPU Process Memory(*)\Dedicated Usage`，实例名 `pid_N_luid_..._phys_N` 正则提取；中文系统计数器名本地化，需英文直试→本地化扫描两级探测。
7. **bat 生成 VBS 的括号坑**：`( )` 块内 `echo` 文本含未转义 `)` 会提前闭合块、静默截断文件（自启 VBS 曾只剩注释行）。逐行 `>>` 追加 + `findstr` 自校验。
8. `--once` 要换算成 cycles=1（0 是无限哨兵）；pythonw 下 `sys.stdout` 为 None，print 前判空。
9. **长管线仍建议「每段一个短进程」**：即便有孤儿保护，批处理脚本自身的父进程若退出、子进程残留，仍会被按残留清理；分段跑（`--seg <段>` + bash 循环）最稳。

## 自测清单（改动后必跑）

```bat
python watchdog.py --post-task --dry-run --warmup 2   :: 只报告不杀，看报表
wscript //B scan_now.vbs                              :: 静默入口，查 events.jsonl 是否新增 post_task
run_task_watched.bat python some_task.py              :: 验证输出透传 + 退出码透传 + 任务后自动扫描
```
孤儿清理回归：造一个父进程已退的 sleeper + 一个父进程存活的空闲 sleeper，应只清前者。

## 日志

- `logs/watchdog.log`（滚动 5MB×3，UTF-8）
- `logs/events.jsonl`：`post_task` / `alert` / `watch` / `kill` / `kill_failed` / `candidate`

## 备注：Immich 边界

Immich 本体/ML 跑在 Docker 里，其容器内进程不在 Windows 进程表；看门狗清的是**宿主侧客户端/批处理残留**（调用 Immich API 的 python、批量导入脚本等）。容器资源问题应查 `docker stats`，不要指望本工具。

## 常驻模式（已停用，保留能力）

周期轮询仍在代码里（`--interval N`，默认 300s），但**已停止常驻与开机自启**（2026-10-18 按用户要求改为任务后触发）。
需要临时常驻：`start "" pythonw.exe watchdog.py --quiet --interval 300`；恢复开机自启：`install_autostart.bat`。
