---
name: night-task-stagger
description: 午夜任务错峰排程（本地工作站 8GB）——23:00-24:00 分配/预约的夜间任务按重要性优先、紧急性次之排序，错峰到整夜时段；硬门=并发≤3、00:00-01:00 启动静默、23:30/23:45 仅各 1 个（非高算力）、高算力任务 ≥01:00、01:00 起每 30 分钟 1 个、08:50 硬停；含启动内存修剪/结束进程清理工具 reclaim.py、stagger.py 排程/准入脚本与账本模板
metadata:
  type: project
---

# night-task-stagger：午夜任务错峰（本地工作站）

**投产** 2026-12-16（00:06 ZCode `shared-local-tasks` 运行时因 7–8 个午夜会话并发、RPC 180s
超时被 watchdog 整树回收后制定）。触发：用户说「今晚任务/23 点任务/午夜任务/夜间批次」，
或 23:00–24:00 需要把多项任务排到夜间跑。

## 一、硬门（不可越过）

| 参数 | 本地工作站 8GB（4C/4T） | 说明 |
|---|---|---|
| 同时运行 ZCode 会话 | **≤3** | 事故复盘：7–8 个会话把共享运行时压到 RPC 129–180s 后被杀 |
| 午夜前启动 | **23:30、23:45 各 1 个（≤2 个）** | 只给排序最高的非高算力任务；heavy 任务不得占午夜前槽 |
| 启动静默区 | **00:00–01:00 不新起会话** | 已启动的 ≤2 个可以继续跑；这是“12 点到 1 点”高峰期保护 |
| 高算力任务 | **最早 01:00 启动**（`heavy:true` / `compute:"high"`） | 避免午夜高峰抢占资源；此条由 stagger.py 强制 |
| 午夜后节拍 | 01:00–07:30 每 **30 分钟最多放行 1 个** | 槽位 01:00/01:30/02:00/…/07:30 |
| 硬停止 | **08:50 前全部收口**（09:00 自动重启） | 07:30 后启动只能在 08:50 前跑完 |
| 准入检查 | 启动前 `--admit` 必须返回 0 | `available_mb ≥ 600` 且 `zcode_procs ≤ 72`，且 `status.json` 新鲜（≤90s） |
| 夜间 CPU 分时段 | **23:00–00:20 100%；00:20–06:40 50%；06:40 后 100%** | 由 `power_policy.json` 的 `cpu_night.phases` 控制；本地重算力仍全天禁止 |
| 启动/结束内存纪律 | 启动 `reclaim.py --start`；结束 `reclaim.py --cleanup-own` | 只修剪别人工作集；结束必须杀本任务进程树 |

> 参数真源：`<home>\bin\nightstagger\policy.json`（改硬件配置就改这里；脚本与 skill 引用同一份）。

## 二、重要性 / 紧急性排序

给每项任务打两个分（1–5）：

- **重要性 I**：5=核心交付/阻塞其他任务/用户明确 deadline；4=重要主功能；3=常规；2=整理类；1=可做可不做。
- **紧急性 U**：5=必须今晚/明早前完成；4=有时效；3=本周内；2=可顺延；1=长期。

排序公式：**score = I × 10 + U**（重要性优先，紧急性次之）；同分按 I、U、预估时长短优先。

| 类别 | 条件 | 排程位置 |
|---|---|---|
| P0 重要且紧急 | I≥4 且 U≥4 | 最优先；非高算力可吃 23:30/23:45 午夜前槽，`heavy:true` 则最早 01:00 |
| P1 重要不紧急 | I≥4 且 U<4 | 01:00 后第一批（保持连续性） |
| P2 紧急不重要 | I<4 且 U≥4 | 与 P1 交错，按 score 排 |
| P3 不重要不紧急 | I<4 且 U<4 | 填缝隙；排不下就顺延 09:05 后 |

## 三、执行流程（23:00–24:00 分配任务时）

1. **23:00–23:30 盘点/排程（不启动重任务）**：列出所有夜间任务，给 I/U/est_min（预估分钟），
   高算力任务再加 `"heavy": true`（或 `compute:"high"`），写 `tasks.json`（模板
   `templates/tasks.example.json`），然后运行：

   ```bash
   python <home>\bin\nightstagger\stagger.py --tasks tasks.json \
          --out NIGHT-PLAN-YYYYMMDD.md --json-out NIGHT-PLAN-YYYYMMDD.json
   ```

   脚本输出排程表（含峰值并发、静默区启动数=0、deferred 原因）与 JSON；`heavy` 任务会被
   强制排到 **01:00 之后**（23:30/23:45 槽只给非 heavy 任务）。
   CPU 时段：23:00–00:20 全速 100%（适合 P0 非高算力任务）；00:20–06:40 限 50%；06:40 后 100%。
2. **落账本**：把排程表写入 workspace `NIGHT-PLAN-<日期>.md`（模板 `templates/night-plan-template.md`），
   并 `wkycloud context save`；运行中逐项勾账本。
3. **按槽启动 + 启动自修剪内存**：每个槽位启动前先跑：

   ```bash
   python <home>\bin\nightstagger\stagger.py --admit
   ```

   返回 0（GO）才启动该槽任务；返回 2（WAIT）看原因（静默区/内存<600MB/zcode_procs>72/状态过期），
   等到下一个 30 分钟槽位再复查。**不要一次点开多个会话**；如需自动化，用 ZCode 自动化/Cron
   一次性任务按各槽开始时间触发（绑定任务不要 busy）。闲时票按槽位分批建，别同时占多个绑定会话。
   任务开工时执行 `python <home>\bin\nightstagger\reclaim.py --start`：
   用户空闲 ≥5 分钟时 `EmptyWorkingSet` 修剪桌面浏览器进程，并修剪孤儿开发/脚本进程
   （父进程已死、无可见窗口、≥15 分钟；监听端口服务、ZCode/zguard、自身永不触碰；只修剪不杀）。
   先在账本记录本任务将拉起的 PID/进程名。
4. **超时顺延**：某任务实际耗时超过预估时，后续槽位整体顺延到下一个 30 分钟；同时保证任意时刻
   zguard 里 `zcode_procs` 合理、不新开第 4 个会话。
5. **任务结束必清理本任务进程**（每个任务结束时，不只在 08:50）：用开始记录的 PID 列表执行
   `python <home>\bin\nightstagger\reclaim.py --cleanup-own "<pid1,pid2>"`（终止本任务
   进程树，跳过系统/ZCode 主运行时/自身），复核无残留并勾账本——避免进程积累。
6. **08:30–08:50 收口**：所有任务写断点/落账本；09:00 定时重启会收割一切；未完成的排到 09:05 后
   （重启后是当日最优内存窗口）。

## 四、命令速查

```bash
python <home>\bin\nightstagger\stagger.py --example           # 打印示例 tasks.json
python <home>\bin\nightstagger\stagger.py --tasks tasks.json --now "2026-12-16 23:00"
python <home>\bin\nightstagger\stagger.py --admit            # exit 0=GO, 2=WAIT
python <home>\bin\nightstagger\test_stagger.py               # 排程回归测试
python <home>\bin\nightstagger\reclaim.py --list             # 看空闲/浏览器窗口/孤儿候选
python <home>\bin\nightstagger\reclaim.py --start [--dry-run] # 任务启动时修剪别人内存
python <home>\bin\nightstagger\reclaim.py --cleanup-own "1234,5678" # 任务结束清理本任务进程树
python <home>\bin\nightstagger\test_reclaim.py               # 修剪/清理回归测试
python <home>\bin\zguard\zguard.py status                    # 看 available_mb/zcode_procs
```

任务 JSON 字段：`id, title, importance(1-5), urgency(1-5), est_min, heavy?(true/false), deadline?("HH:MM"), notes?`。

## 五、启动/结束内存纪律（2026-12-16；2026-12-18 强制化）

### 统一调度：night-dispatcher（2026-12-18 v2，用户指令：取消 block 改统一调度）
- 高峰期 **23:00–01:00** 所有会话的新任务先经专职调度子代理 **`night-dispatcher`**（主会话用
  Agent 工具 `subagent_type: night-dispatcher`）统一排程，不再由 hook 直接 block：
  1. 调度员读实时状态（zguard status + `stagger.py --admit` + 会话数）；
  2. 确定性决策：资源不足/超并发 → 本机不启动转外派或排队；heavy → ≥01:00；23:00–00:20
     （CPU 100%）P0 非 heavy 可立即跑；00:20 后（CPU 50%）只批轻任务；
  3. 可外派任务走 `dispatch.py run --target any|pi|msi`；本地工作站 只留编排；
  4. 分配槽位与内存预算（reclaim --start / 结束 --cleanup-own）并落 NIGHT-PLAN 账本；
  5. 回执 ≤12 行（DISPATCH/REASON/BUDGET/NEXT）。
- hook `night_gate.py` 改为 **advisory**：高峰期自动注入「先交 night-dispatcher 调度」指引与
  实时资源状态，不再 block；01:00–08:50 仅提醒 cleanup；`night_gate.off` 可禁用；审计
  `night_gate.jsonl`（decision=advise）。
- zguard 内存防线（trim/WS floor/优先级）保留；night-dispatcher 不跑任务本体，只调度记账。
### ~~强制闸门 night_gate（2026-12-18 v1，已废弃→见上「统一调度」v2 advisory）~~

### 启动时：修剪别人，给自己腾地方
- 任务开工执行 `python <home>\bin\nightstagger\reclaim.py --start`（可先 `--list` 看候选、`--dry-run` 演练）。
- 行为：
  1. 用户空闲 ≥ `browser_idle_min`（默认 5 分钟）且存在可见浏览器窗口时，对 Chrome/Edge/Firefox/Brave/Opera/Vivaldi 进程家族执行 `EmptyWorkingSet` 修剪工作集（桌面没人用的浏览器窗口重点）；
  2. 孤儿进程：名字在 `orphan_names`（node/python/pythonw/bash/sh/cmd/powershell/pwsh/rg/esbuild）、父进程已不存在、无可见窗口、年龄 ≥ `orphan_min_age_min`（15 分钟）——**只修剪工作集，不杀**；
  3. 例外：监听端口的常驻服务、ZCode / ZCode-runtime-host / cmdline 含 zcode、zguard、nightstagger、脚本自身树，一律不碰。
- 结果写 `logs/reclaim-YYYYMMDD.jsonl` 并输出 JSON。

### 结束时：必清理本任务内存进程
- 任务开始就在账本记录本任务拉起的进程 PID/名称（templates/night-plan-template.md 有列）；
- 结束时执行 `python <home>\bin\nightstagger\reclaim.py --cleanup-own "<pid1,pid2>"`，终止本任务进程树（跳过系统/ZCode 主运行时/自身），确认无残留并勾账本；
- **每个任务结束时都要执行**（不是只在 08:50 总收口），避免进程积累；与 AGENTS「资源与桌面巡检」的进程释放要求一致。

## 六、坑与边界

- **共享运行时连坐**：ZCode 4.1.2 的 `shared-local-tasks` 一个运行时承载所有无项目工作区会话，
  回收即全部任务中断；所以并发控制是硬门，不是建议。7–8 个会话已实证会触发 180s 超时。
- **静默区只限制“新启动”**：23:30/23:45 起的任务可以继续跑进 00:00–01:00，但绝不新起会话。
- **盘符无关**：本 skill 不涉及存储；产物落盘遵循 `storage-routing`（大文件不写 C 盘）。
- **03:30 `BackupLocalZCode` 写 E:\clouddisk\backup**：如任务有大量本地磁盘 I/O 尽量避开该
  时间点或放云端 API 类任务。
- **超长任务**：`est_min > 240` 脚本会提醒拆分；>560min 在 23:30 起点也无法在 08:50 前跑完，
  会被标 deferred——请拆成 ≤120min 段并各自设 id/优先级。
- **准入阈值基于 zguard 状态**：若 zguard 未运行/状态过期，`--admit` 会 WAIT；先
  `zguard.cmd ensure` 再启动。
- 夜间 CPU 时段：23:00–00:20 100%、00:20–06:40 50%、06:40 后 100%（`power_policy.json` `cpu_night.phases`）；`heavy` 任务强制 01:00 后才可启动；本地高算力（whisper/LLM/转码/批量 OCR）仍全天禁止，夜间任务优先云端 API/混元。
- **12-18 事故复盘**：错峰规则书面存在但无强制点——夜间 11 个会话（offpeak 票 23:42 放行 + automation 20:00 会话 + 手动），commit 94%、每 20s trim 1GB 仍不够，00:19:58 再次 watchdog_recycle（RPC 发起 00:17）。且 perfhub 面板 manual override 在 23:38/23:46/00:10 把 cap 从 100 压到 60–70%，放大超时。修复：night_gate hook 强制闸门（上）+ perfhub 夜间锁（23:00–06:40 面板调参不得低于当前 phase cap；解锁文件 `nightmode\state\manual_lock.off`）+ 外派联动。**教训：靠会话自觉执行的规则必然失效，必须有机器强制点。**

## 七、相关

- `zcode-resource-reserve`（zguard 资源预留）；`night-cpu-quiet-mode`（23:00–00:20 100% / 00:20–06:40 50% 分时段限频）；
  `storage-routing`（落盘位置）；`night-quota-dev-flow`（夜航额度流程）；
  `rule-decision-criteria` 决策卡 `R22_night_stagger`。
- 事实源：`<home>\bin\nightstagger\policy.json`、`hardware-status.md`。
