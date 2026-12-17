---
id: maintenance
name: 定期维护（基础设施 + 知识库，去重既有维护员）
description: 统一定期维护编排：收集既有 daily_check/agent_check/WP 报告→分诊→按既有唯一维护员修复基础设施→知识库/skill/开源/专题维护→验收→上云；不重复启动第二个维护员
triggers: 定期维护, 日常巡检, 维护轮, skill 巡检, 每周维护, 巡检分诊
---

# 定期维护流（maintenance）

> 启动前先读 profile：`teamflow.py profile maintenance`。
> 既有后台维护员（**保留、不重复**）：`WP_DailyCheck_0645/0800/1000`（daily_check.py 确定性自愈）+ `WP_AgentCheck_0800/1000`（agent_check.py：仅 WARN/smoke FAIL 且开机窗允许才启动 headless zcode 维护员）；另有 WP_Supervisor_5min / WP_Watch_15min / WP_Check_* 等确定性看护。本 flow 只**消费**它们的输出，不另起第二套日常检查/第二个 headless 维护员。

## 流程表

| 步骤ID | 步骤 | 负责角色 | 子代理 | 交付物 | 依赖 | 人工门 |
|---|---|---|---|---|---|---|
| collect | 收集已有巡检/维护报告 | ops | qwen4-runner/主会话 | maintenance-input.md | - | no |
| triage | 分诊 WARN/重复项/待办（去重） | product | 主会话 | triage.md | collect | no |
| infra_fix | 基础设施修复（沿用唯一维护员） | ops | 主会话 | infra-report.md | triage | no |
| knowledge | 知识库/skill 巡检/开源/专题（可后台并行） | harness | dev-flash/qwen4-local(若允许) | knowledge-report.md | triage | no |
| verify | 独立验收 | test | verifier-deepseek | verdict.md | infra_fix, knowledge | no |
| report | 汇总与上云 | ops | 主会话 | maintenance-report.md | verify | no |

## 去重规则（硬性）

1. `collect` 只读：`daily_check_YYYYMMDD_*.json`、`agent_check_*.md`、`daily_check.log`、`agent_check.log`、WP 任务状态、`quarantine_cards.json`、各项目哨兵。
2. **若 daily_check 无 WARN 且 smoke != FAIL**：triage 记 `无需基础设施动作`；`infra_fix` 用 `--status skipped`，禁止再启动 headless 维护员。
3. 若同一 slot 的 `agent_check` 已启动/正在跑：flow 不重复派单，只在 report 中引用其输出。
4. 知识维护类（skill 巡检 automation-d8c6c709、周一/四开源更新、周三/周日知识专题）首轮**并行观察**：旧会话照常跑，flow 只对其产物做汇总；连续 2 周对照无重复/无空白后，再提请用户批准把旧触发切到 flow。
5. **任何停用/删除计划任务、改电源或会话配置的动作 = 人工门**：先发决策卡，收到 `--by user` 才能做；不得自行停用既有 DSF 维护员。

## 调度口径

- `collect`：产物只列摘要与路径，不粘贴长日志；按「WARN/FAIL/待办/重复」四类标注。
- `triage`：输出下一步动作表（谁做/交付物/是否需要模型/是否与其他维护员重叠）；重复项明确写「交给已有维护员/会话」。
- `infra_fix`：只执行 profile 允许的确定性修复（缺服务拉起、runner 空载触发等既有 runbook）；不改生产代码/不重启设备。
- `knowledge`：按需并行派后台（skill 巡检、开源更新、专题调研），结果落路径；单任务 SKILL.md ≤3 个。
- `verify`：抽样复核报告中的关键数字/文件存在性；失败最多 2 轮。
- `report`：汇总「做了什么/没做什么（及原因）/待用户拍板」；`wkycloud` 上云；失败重试一次。
