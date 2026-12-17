---
id: game-dev-round
name: 游戏开发轮（战争风云 / 行健风云）
description: 面向 warfront(战争风云) 与 xjfy(行健风云) 的单轮开发：读账本对账→实现→回归→独立验收→部署公网验证→账本/哨兵/上云；项目差异走 profiles/<project>.json
triggers: 战争风云开发, warfront 开发轮, 行健风云开发, xjfy 开发, 原神季, 游戏开发轮
---

# 游戏开发轮流（game-dev-round）

> 启动前先读对应项目 profile：`teamflow.py profile warfront` 或 `teamflow.py profile xjfy`。profile 里写明工程根、账本、任务书、测试命令、模型路由、红线。

## 流程表

| 步骤ID | 步骤 | 负责角色 | 子代理 | 交付物 | 依赖 | 人工门 |
|---|---|---|---|---|---|---|
| recon | 读账本/哨兵对账并定本轮判据 | product | consult-glm54/主会话 | recon.md | - | no |
| impl | 按任务书实现（可按段拆后台） | dev | dev-flash（按 profile） | impl-report.md | recon | no |
| regress | 回归/等价/公网验证 | dev | dev-flash/qwen4-runner | test-report.md | impl | no |
| verify | 独立验收（P0/P1 + nonce） | test | verifier-deepseek | verdict.md | regress | no |
| deploy | 部署与公网冒烟（按 profile 常设授权） | ops | 主会话 | deploy-report.md | verify | no |
| ledger | 账本/哨兵/上云 | ops | 主会话 | ledger-update.txt | deploy | no |

## 按 profile 的差异

- **warfront**：账本 `v5/cloud/v520/R37-ledger.md`（滚动到 R43b）；**头部“待开工”与哨兵 `R37 done=false` 已与文末不一致**，recon 必须对账并只认最新一段；专属会话 `sess_223b64a4…` 正在跑，Agent Team 只作为编排/看板包装，**不抢占、不双派**；08:50 收口；部署脚本 `deploy_r4x_remote.sh`。
- **xjfy**：账本 `GENSHIN-LEDGER.md`（SEG-9 无限复测）与 `GENSHIN-PART2-TASKBOOK.md`（未开工，等用户口令）；**硬约束：本轮绝不用 MSI Qwen4/任何本地大模型、贵通道不入票**；新逻辑必须 flag 隔离且其余四季逐字节等价；08:50 收口。
- 人工门策略：两个项目已有用户常设“完成即自动部署+公网验证”授权（`auto_deploy=true`）；**仅当需要停用专属会话、改红线、回滚部署或跨项目改动时**，Super Agent 必须发决策卡并等 `--by user` 放行。

## 调度口径

- `recon`：先读 profile → 读账本最后 150 行与任务书 → 核对哨兵/上轮验收；将本轮判据、改动范围、测试命令、回滚点写入 `recon.md`。
- `impl`：任务书自包含，禁止灌主会话历史；单轮只取账本第一个未完成段；子代理每小步落盘；失败 2 次 `STATUS: ESCALATE`。
- `regress`：必须跑账本/任务书要求的测试与等价检查，输出命令+关键数字（禁止只写“通过”）。
- `verify`：`verifier-deepseek` 只读验收，PASS 才进入 deploy；FAIL 修复最多 2 轮。
- `deploy`：按 profile.auto_deploy 与既有脚本执行；留命令与公网冒烟证据。
- `ledger`：更新项目账本（不是改写历史）+ 哨兵（若与账本不一致一并纠正）+ `wkycloud context save`（tags 按项目）。
