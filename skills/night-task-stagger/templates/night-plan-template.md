# 夜间任务错峰账本（YYYY-MM-DD 夜）

- 排程生成：`python <home>\bin\nightstagger\stagger.py --tasks tasks.json --out NIGHT-PLAN-YYYYMMDD.md`
- 硬约束：并发 ≤3；00:00–01:00 不新起会话；23:30/23:45 各 1 个；01:00 起每 30 分钟 1 个；08:50 硬停
- 当前 zguard：available_mb=____ / zcode_procs=____（填 `stagger.py --admit` 输出）

## 任务表

| 序号 | 得分 | 类 | I | U | 预估min | 计划开始 | 计划结束 | 实际开始 | 状态 | 任务 | 断点/产出 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 |  |  |  |  |  |  |  |  | 待启动 |  |  |
| 2 |  |  |  |  |  |  |  |  | 待启动 |  |  |

状态：待启动 / 运行中 / 完成 / deferred（原因） / 顺延到 HH:MM

## 启动日志（每次启动前 --admit 记录）

| 时间 | 槽位 | admit 结果 | available_mb | zcode_procs | 动作 |
|---|---|---|---|---|---|
|  |  |  |  |  |  |

## 启动/结束内存纪律（每个任务都要做）

| 任务 | 启动 `reclaim.py --start` 结果(释放MB) | 本任务 PID/进程名 | 结束 `--cleanup-own` 时间 | 残留检查 |
|---|---|---|---|---|
|  |  |  |  |  |

## 收口（08:30–08:50）

- [ ] 全部任务写断点/落账本
- [ ] 09:00 重启前无未保存内容
- [ ] 报告/上云：`wkycloud context save` + `output push`
