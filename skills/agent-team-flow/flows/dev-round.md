---
id: dev-round
name: 开发轮（计划→实现→回归→验收→账本）
description: 适用于 warfront/行健风云等项目的单轮开发：读账本定段→实现→回归→独立验收→账本与上云
triggers: 开发轮, 夜航, 闲时接力, 修 bug, 迭代功能, warfront 开发
---

# 开发轮流（dev-round）

## 流程表

| 步骤ID | 步骤 | 负责角色 | 子代理 | 交付物 | 依赖 | 人工门 |
|---|---|---|---|---|---|---|
| plan | 读账本定段与判据 | product | consult-glm54/主会话 | plan.md | - | no |
| impl | 实现与自测 | dev | dev-flash/qwen4-local | impl-report.md | plan | no |
| regress | 回归测试（跑项目既有检查） | dev | dev-flash/qwen4-runner | test-report.md | impl | no |
| verify | 独立验收（P0/P1 + nonce） | test | verifier-deepseek | verdict.md | regress | no |
| ledger | 账本勾选与上云 | ops | 主会话 | ledger-update.txt | verify | no |

## 调度口径

- `plan`：先读项目账本/任务书（如 `offpeak-relay` 的 ledger.md、warfront `v5/cloud/v520/R37-ledger.md`），只取第一个 `[ ]` 段；写清改动范围、测试命令、验收判据。
- `impl`：优先派对应项目的套餐/本地子代理（路由见 `glm53-trial-quota-routing`、`qwen4-local-dispatcher`）；任务书自包含，要求每小步落盘；禁止改测试迁就实现。
- `regress`：跑项目既有检查/回归命令，输出命令+关键日志，禁止只写「测试通过」。
- `verify`：验收员只读；FAIL 修复最多 2 轮；两轮不过交用户裁决。
- `ledger`：项目账本勾选 + 关键数字 + `wkycloud context save`（tags 含 `offpeak` 时按闲时标记规范）；物理层红线（MSI/<phone> 电源）不碰。

## 判据建议

- 所有 P0 有可复核证据（命令输出/file:line/计数器读数）；
- 回归测试通过且不劣化基线指标；
- 账本与云端记录可追溯。
