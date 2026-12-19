---
name: cross-session-coordination
description: 跨会话资源协商与协作流程——两个会话争用独占总线/设备资源（MSI GPU/Qwen4 生产队列、独占锁、端口）或需要另一会话配合（暂停/恢复/切模型）时：查现状→写协商文档（窗口 A/B+恢复条件+lease）→SendToSession 短指针→获确认后执行→结束后恢复生产并验收。触发：与另一个对话协商、跨会话协商、资源让渡、MSI 独占测试、恢复生产任务、会话间协作、lease。
---

# 跨会话资源协商（2026-12-19 固化）

来源：2026-12-17 MSI 资源协商（WU 测试会话 ↔ 06:40 <local-llm>批量会话，协商文档 `draft-bd9d7efd...\llm_bench_20261206\MSI资源协商_WU_20261217.md`）、2026-12-18 00:17 防 OOM 会话与算力调度会话协作、`night-dispatcher` 统一调度。

## 一、何时用

- 两个会话可能同时占用**同一独占资源**：MSI GPU（Qwen4 serve 约 11.4GB/12GB）、MSI 生产队列、单实例服务、串口/设备、大块 WU 内存。
- 需要**另一会话配合动作**：暂停/恢复 Qwen4 serve、切换定时任务模型、让出夜间窗口、恢复被中断的批量。

## 二、流程（硬性顺序）

1. **查现状（只读）**
   - 资源实测：MSI `nvidia-smi`（GPU%/显存/功率）、`unified_ledger.jsonl` 最后行、计划任务（`WP_AutoBoot_Weekday` 06:40、`Qwen_HourlyOps`）、端口/进程。
   - 对方会话：`ListSessions` 找到目标（如绑定 06:40 开机/<local-llm>的会话），轻量 `ReadSession` 看最近状态/账本；不打断不加戏。
2. **写协商文档**（放双方可达 workspace，例如发起方 workspace 并给对方路径）。必含：
   - 发起方/对象会话（id+标题+工作区）
   - 现状实测（数字+时间）
   - 需求：资源量、时长、是否需独占、失败回退方案
   - 窗口二选一/多选（A 今晚 xx–xx / B 明早 xx–xx），说明各自如何暂停/恢复
   - 恢复条件与验收命令（例：GPU 0%、serve `/health` 200、ledger 续写、首卡恢复）
   - 协作约定：lease 文件 `<home>\bin\logs\msi_lease.json`（字段 owner/purpose/start/end/status）、不越界改对方文件/队列
   - 联系/确认方式（SendToSession）
3. **送达**：`SendToSession` 发**短指针**（≤2k token：一句话+文档路径+请求确认窗口）；不要贴长文；对方是 automation 绑定长会话时也只发这一条，计费与打断要克制。
4. **等确认**：明确得到窗口同意后才动手；未获确认不得假定让渡、不得静默抢占；若超时未回，按计划任务的固有窗口（如 06:40 开机前不占）保守安排。
5. **执行**：只在获准窗口使用；走既定闸门（MSI 用 `msi_heavytask.py`；WU 夜间经 `night-dispatcher`/`dispatch.py`）；开工记基线+本任务 PID。
6. **恢复验收（不可省）**：结束立即检查资源空闲（GPU 0% 或降到基线、serve 起来、队列恢复、ledger 续写/首卡产出），通知对方「已恢复，请继续」并等回执；把结果写回协商文档/账本。
7. **记录**：结果与教训写入协商文档末尾 + 相关 skill/memory；跨会话消息留 requestId/时间。

## 三、红线与坑

- **不静默抢占**：不得先跑再商量；违反=破坏对方批量/生产。
- **恢复是硬条件**：用户原话「测试完毕后必须恢复<local-llm>正常生产任务，例行检查」——不恢复不算完成。
- **夜间 MSI 默认关机**：非开机日/非窗口别改排期；开机日历 `boot_calendar.json`；禁开机窗口 23:00–06:40。
- **对方是长会话**：SendToSession 短消息会打断其 token 流；发前确认不会打断在飞关键步骤；优先让对方在收口节点让渡（方案 A）。
- **lease 文件**：谁持有、何时到期写清楚；到期必须释放并通知。
- **自动化会话的模型**：CLI 不能改会话模型（需 UI 点击）；协商别答应改对方模型。
- **不要在对方 workspace 写文件**：只读对方账本/日志；协商文档放自己侧并在消息里给路径。
- **night-dispatcher 优先**：23:00–01:00 新任务先交 `night-dispatcher` 统一排程；它与总控台外派不替代本协商（独占资源仍需对端确认）。

## 四、模板

```
【WU→<对象会话> · <资源> 协商】
发起：<sid>（<标题>，委托：<目的>）
现状（<时间> 实测）：<GPU%/显存/ledger 最后行/计划任务>
需求：<资源> × <时长>，独占，<风险/回退>
窗口：A) <时间> 你暂停 <服务> 让出 N 分钟，结束我通知你恢复；B) <时间> 先不起 serve 让我 N 分钟
恢复验收：<命令与期望>；lease：<home>\bin\logs\msi_lease.json
请回复确认窗口（A/B/其他），未确认我不动手。协商文档：<路径>
```

## 五、关联
`zongkongtai-console`（外派 dispatch）、`night-task-stagger`（夜间调度）、`night-cpu-quiet-mode`、`remote-wake-control`（MSI 电源/开机日历）、`qwen4-local-dispatcher`、`offpeak-relay`
