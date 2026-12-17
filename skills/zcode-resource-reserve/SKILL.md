---
name: zcode-resource-reserve
description: 本地工作站（4C/4T + 8GB）ZCode 资源预留守护——末核专属 ZCode + 高优先级 + 内存保底修剪/ commit 扩容，含压测数据与全部踩坑
metadata:
  type: project
---

# zcode-resource-reserve：ZCode 资源预留守护（本地工作站）

**已投产** 2026-12-14：`<home>\bin\zguard`（`zguard.py` + `config.json`）。
目标：系统 CPU 打满时 ZCode/agent 仍能正常运行；内存紧张时优先保 ZCode，降低 OOM。

## 什么时候用

- 本地工作站（i3-9100T，4 核 4 线程，8GB）跑多 agent / 浏览器批次 / 编译，CPU 或内存吃紧时
- ZCode 出现卡顿、子进程被挤掉、系统 commit 逼近上限（前几天多次 OOM）
- 新机器/换硬件后要重新校准阈值时（先改 `config.json`，再 `stop`/`ensure`）

## 命令

```bat
<home>\bin\zguard\zguard.cmd status
<home>\bin\zguard\zguard.cmd once --dry-run
<home>\bin\zguard\zguard.cmd stop
<home>\bin\zguard\zguard.cmd ensure
<home>\bin\zguard\zguard.cmd install     :: 非管理员：KeepAlive 任务 + Startup vbs
<home>\bin\zguard\zguard.cmd uninstall
```

提权部分（管理员 PowerShell，改页面文件 20GB + 最高权限 ONLOGON 任务，重启生效）：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File <home>\bin\zguard\install-elevated.ps1
# 回滚
powershell ... -File install-elevated.ps1 -Rollback
```

> 2026-12-14 已执行提权安装：`AutomaticManagedPagefile=False`、
> `Win32_PageFileSetting=20480/20480`，但 `AllocatedBaseSize` 仍是 13312MB，
> **需下次重启**（每天 09:00 自动重启）才实际分配，commit 上限 21211→约 28379MB。
> 重启前 `status.json` 的 `commit_limit_mb` 仍显示 21211，属正常。
> 非管理员 `zguard.py install` 只能建 `ZGuard_KeepAlive` + Startup VBS，
> `ZGuard_Logon` 由提权脚本用 `Register-ScheduledTask -RunLevel Highest` 创建。

## 设计（为什么这么做）

- **Windows 没有“给进程保留一个核”的开关**。可行组合：ZCode 树保持全核亲和性 +
  `HIGH`（主进程/runtime-host/MCP node）/`ABOVE_NORMAL`（渲染器）；其它进程连续 2 tick
  （10s）单核 CPU ≥8% 就限制到 `[0,1,2]`，空闲 60s 还原。预留核事实上只跑 ZCode。
- **Windows 没有“内存硬预留”**。三层组合：
  1. 页面文件固定 20GB（commit 上限 21GB→28GB，防 commit 耗尽）；
  2. 可用 <900MB 或 commit ≥85% 时修剪非 ZCode 进程工作集（`EmptyWorkingSet`，不杀进程）；
     可用 <500MB 或 commit ≥92% 时降低阈值并清 standby（需管理员）；
  3. ZCode 最大进程 `SetProcessWorkingSetSizeEx` 硬最小 **768MB**（2026-12-16 从 256MB 上调，
     保护 `shared-local-tasks` 运行时）+ 其它大进程内存优先级降 LOW；crit 时允许裁剪
     非 agent 的 ZCode 渲染器（`trim_zcode_renderers_at_crit`），agent 永不裁剪。
- **ZCode 树边界**：只认 `ZCode.exe` / `zcode-runtime-host.exe`，以及父进程是它们的
  `node.exe`（MCP/插件）。Bash 工具跑出来的 node 脚本算任务负载，可被限制——否则一个
  失控 node 构建能绕过预留核。

## 实测数据（2026-12-14，本机）

| 项目 | 结果 |
|---|---|
| 进程快照 | `NtQuerySystemInformation` 一次拿 358 进程 **7.7ms**（psutil 逐进程 9s） |
| 守护每轮 | 空闲 15–31ms，忙时 436ms；内存约 22MB |
| CPU 限制 | chrome 39%/96%、soffice 36%、测试 hog 74–90% → 均变 `[0,1,2]` |
| 空闲还原 | 3 tick（测试配置）后恢复 `[0,1,2,3]` |
| 内存修剪 | 一次 warn 修剪 2–3 个进程，回收 **516–1092MB**；available 744→1405MB |
| WS 预留 | 最大 ZCode 进程 `min=768MB, flags=0x9`（MIN_ENABLE|MAX_DISABLE）确认生效（2026-12-16 起） |
| 自愈 | `stop` 后 `ensure` 能拉起；KeepAlive 每 5 分钟一次 |

## 2026-12-16 事故：ZCode 共享运行时 watchdog_recycle（任务集体中断）

- **现象**：00:06:00–00:06:18 `zcode_procs` 69→14、commit 19.9→10.7GB，所有任务一起中断。
- **直接原因**：`shared-local-tasks` 运行时（单进程内含 11 个会话、heapUsed 923MB）在
  午夜 7→8 个 running 会话 + 8GB/4C/夜间 70% 限频 + avail 123–500MB 下，重 RPC 已需
  129s；00:03:00 的 `v4/conversation/plans` 在 00:06:00 满 **180s** 超时，宿主执行
  `ZCode agent request timed out; disposing stale protocol client` →
  `watchdog_recycle`（`terminationReason=request-timeout`）杀掉整个运行时并重建。
- **不是**：Windows OOM（无 Resource-Exhaustion 2004）、不是磁盘掉盘、不是 zguard 杀进程。
- **已做**：zguard WS floor 256→768MB、crit 裁剪非 agent ZCode 渲染器、crit 冷却 30→20s、
  新增 `event=zcode_runtime_drop` 日志；ZCode 4.2.1 更新包已下载待重启安装。
- **教训**：ZCode 4.1.2 的 `shared-local-tasks` 对无项目工作区的任务是一对多（一个运行时
  连坐所有任务），且客户端硬超时 180s 写在 app.asar（`ef=3*6e4`），无用户配置项。
  8GB 机上同时运行会话应 ≤4–5 个、午夜错峰；根本解是加内存/升级 ZCode。

## 坑（都踩过）

1. **psutil 逐进程快照太慢**：4 核机上 350 进程 ~9s/轮，守护自己成为负载。
   改用 `NtQuerySystemInformation(SystemProcessInformation=5)`；x64 偏移：
   `UserTime=0x28, KernelTime=0x30, ImageName=0x38, PID=0x50, PPID=0x58,
   WorkingSetSize=0x90`（不是文档常见的 0x98；`HandleCount/SessionId` 是 ULONG）。
   单位：100ns；创建时间 FILETIME 需减 `11644473600` 转 epoch。
2. **还原逻辑自杀**：在循环开头用“亲和性已不含预留核 → continue”，会把**自己刚限制**
   的进程也跳过，导致永不还原。必须加 `rec is None` 条件，只跳过外部限制的进程。
3. **ONLOGON 计划任务需要管理员**：非管理员 `schtasks /SC ONLOGON` 报“拒绝访问”；
   退回到 Startup 目录 VBS（`WScript.Shell.Run ...,0,False`）静默自启，另加每 5 分钟
   `ensure` 任务兜底。
4. **中文 .ps1 必须 UTF-8 BOM**：PowerShell 5.1 按 ANSI 读无 BOM 文件，中文注释/字符串
   被打乱后引号错配，`Parser::ParseFile` 报“字符串缺少终止符”。`install-elevated.ps1`
   已用 `utf-8-sig` 保存。
5. **`log_event(level=...)` 与形参冲突**：字段叫 `level` 会 `TypeError: got multiple
   values`；日志字段一律用 `tier`。
6. **4C/4T 预留 1 核 = 25% 峰值算力**：需要满核渲染/编译时把 `reserved_cpu_count`
   改 0 并重启守护；平时 ZCode 并不会被钉在单核（全核亲和性），只是别人不进 CPU3。
7. **页面文件不能放 D/E/F**：本机 D/E/F 都是 USB 盘（aigo/KESU），只有 C 是 NVMe；
   固定 20GB 页面文件必须留 C。
8. **D 盘是 U 盘**这个事实会影响所有“把大产物放非系统盘”的判断：E/F 也是 USB，
   写大文件前先 `Get-PhysicalDisk` 看 MediaType/BusType。
9. **PS 5.1 调 schtasks /TR 会剥引号**：`/TR '"C:\Program Files\...pythonw.exe" "...\zguard.py" run'`
   被拆成多参数，返回 `exit=-2147467259`（E_FAIL）且错误只写 stderr；改用
   `Register-ScheduledTask -Action (New-ScheduledTaskAction ...) -RunLevel Highest`。
10. **UTF-8 BOM 文件二次保存会双 BOM**：`open(...encoding='utf-8')` 读会把 BOM 留在字符串里，
    再 `utf-8-sig` 写就变成两个 BOM，PowerShell 把第二个 BOM 后的 `#requires` 当命令执行
    （“无法将 #requires 项识别为 cmdlet”）。重写时必须 `encoding='utf-8-sig'` 读。
11. **`Start-Process -Verb RunAs -Wait` 会等守护子进程**：安装脚本最后拉起的 pythonw 守护
    是其后代，`-Wait` 永不返回（实测挂 180s+）。提权调用不要加 `-Wait`，或让脚本自己写
    `EXIT_OK` 日志后由外部轮询。
12. **“任务集体中断”先查 ZCode 宿主日志，不要先怀疑 OOM/磁盘**：
    `~/.zcode/v2/logs/YYYY-MM-DD.log` 搜 `request timed out; disposing stale protocol client`
    与 `watchdog_recycle`；`~/.zcode/cli/log/zcode-YYYY-MM-DD.jsonl` 是 UTC 时间；
    `~/.zcode/cli/memory-diagnostics/memory-*.jsonl` 有每个运行时的 pid/sessions/heap；
    zguard 日志看 `zcode_procs` 骤降与 `zcode_runtime_drop`。

## 验收清单

```powershell
Get-Content <home>\bin\zguard\state\status.json -Raw   # tick_ms/available/commit/confined
Get-Content <home>\bin\zguard\logs\zguard.log -Tail 30 # confine/restore/trim/heartbeat
Get-ScheduledTask -TaskName 'ZGuard_*' | ft TaskName,State
(Get-Process <重载进程>).ProcessorAffinity                   # 应为 7 (0-2)
```

预期：`confined` 随负载出现；`trim_freed_mb` 在低内存时有值；ZCode 进程 affinity
始终 `[0,1,2,3]`、主进程 priority=128、渲染器=32768。

## 相关

- [[hardware-status]]（本机硬件基线）
- skill `night-cpu-quiet-mode`（夜间 70% 全局限频，和本守护叠加）
- skill `resource-watchdog`（MSI 侧任务后清理）
- skill `zcode-mcp-process-hygiene`（MCP 僵尸进程）
