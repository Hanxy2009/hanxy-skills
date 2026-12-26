---
id: qwen4-dispatch
name: MSI 本地 Qwen4 任务分配（单槽）
description: 把待办任务在「本地 Qwen4（单槽）vs 云端 DSF/GLM」之间分诊、执行、校验与落账；严格遵守单槽与 128K 上下文纪律，不重复派发
triggers: Qwen4 任务分配, MSI 本地千问, qwen4 调度, 本地模型派单, 双轨调度
---

# MSI 本地 Qwen4 任务分配流（qwen4-dispatch）

> 启动前先读 profile：`teamflow.py profile qwen4`。本地 Qwen4 = MSI Strata `qwen4-35b-a3b-ud-iq4_xs`，**单槽**；网关 :18805 / frontdoor :18807 / tasks :18806；批量生产队列 = `WP_本地工作站_RunnerD_5min` + `runner_dual_wu.py --loop --lanes 1`。

## 流程表

| 步骤ID | 步骤 | 负责角色 | 子代理 | 交付物 | 依赖 | 人工门 |
|---|---|---|---|---|---|---|
| intake | 收集待办与队列/健康快照 | product | qwen4-runner/主会话 | queue-snapshot.json | - | no |
| triage | 分诊（local fast/deep vs cloud）+ 单槽资源声明 | product | 主会话/qwen4_route.py | triage.md | intake | no |
| local_exec | 本地 Qwen 单槽执行 | dev | qwen4-local/qwen4-runner | local-results.md | triage | no |
| cloud_overflow | 云端溢出/兜底（无则 skipped） | dev | dev-flash/主会话 | cloud-results.md | local_exec | no |
| verify | 产物校验 | test | qwen4-runner/verifier-deepseek | verify-report.md | cloud_overflow | no |
| report | 更新台账/告警/上云 | ops | 主会话 | dispatch-report.md | verify | no |

## 调度口径

- **intake**：看 `GET :18805/health`（upstream_up/queue_busy/queue_depth）、`runner_dual_wu.log` 尾部、`unified_ledger.jsonl` 最后 N 行、`quarantine_cards.json` 与 `qwen4tasks` tasks.db；记录 MSI 电源/时钟/窗口（23:00–06:40 禁 WOL）。
- **triage**：按 `qwen4_route.py` 规则逐项标注：
  - `fast` → `qwen4-runner`（命令/读文件/取输出）
  - `deep` → `qwen4-local`（按清单施工/批量改写/摘要）
  - `cloud` → DSF/GLM（判断/视觉/联网/严格 JSON/上下文 >90K/凭据/不可逆/终审）
  - 任一触发即 cloud：queue_busy 或前台排队 ≥2、MSI 离线、上下文超 80K（子代理 prompt 上限）。
- **资源声明**：`local_exec` 同一时刻只允许 1 个本地 Qwen 步骤在跑；若已有 `runner_dual` 生产批占槽（队列不空），本地新任务转入 `cloud_overflow` 或等待，不并发抢槽。
- **预算**：前台 ≤8 步、后台 ≤30 步；Qwen 返回 `BLOCKED`、同调用失败 2 次、超预算 → `STATUS: ESCALATE` 交回 Super Agent 升级云端。
- **local_exec**：任务书自包含、给出产物路径；不贴大文件（让子代理 Read 分段/grep）；结束后校验 artifact 存在再 advance。
- **cloud_overflow**：仅处理 triage 标记 cloud 或 local 失败升级项；可 `--status skipped`（无溢出时）。
- **verify/report**：校验产物/格式/关键数字；报告写清本地完成数/云端溢出数/失败隔离项；不杀 `serve`/用户进程；上云并留证。
- 人工门策略：无常规人工门；**涉及 MSI 开机/关机、改计划任务、停止生产 runner 或删除队列数据**必须停下发决策卡等用户 `--by user`。
