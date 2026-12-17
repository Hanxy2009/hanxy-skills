---
id: release
name: 发版与更新日志
description: 适用于标准化发布：回归测试→版本号/构建→更新日志→人工上线确认→部署→通知→反馈跟进
triggers: 发版, 发布, 更新日志, release, 部署上线, 版本更新
---

# 发版与更新日志流（release）

## 流程表

| 步骤ID | 步骤 | 负责角色 | 子代理 | 交付物 | 依赖 | 人工门 |
|---|---|---|---|---|---|---|
| test | 回归测试与基线核对 | test | verifier-deepseek/dev-flash | test-report.md | - | no |
| version | 版本号与构建 | dev | dev-flash/主会话 | version.txt | test | no |
| changelog | 整理更新日志 | product | dev-flash/主会话 | changelog.md | version | no |
| gate_deploy | 上线确认（人工门） | user | 用户 | approval.md | changelog | yes |
| deploy | 部署/发布 | ops | 主会话 | deploy-log.txt | gate_deploy | no |
| notify | 同步用户群/频道 | ops | 主会话 | notify-log.txt | deploy | no |
| feedback | 跟进后续反馈并结构化 | ops | 主会话 | feedback.md | notify | no |

## 调度口径

- 对应文章里的「发版 Agent Flow」范式：测试、线上更新、更新日志、通知、反馈。
- `gate_deploy` 是**唯一人工门**：必须 `--by user`，把版本号、变更摘要、回滚方式放在决策卡里，用户确认后再推进。
- 回归测试以项目既有检查为准（例如 warfront testlab），命令与关键输出进 `test-report.md`。
- 部署前确认红线：不触碰凭证/电源策略；部署脚本与日志路径写进 `deploy-log.txt`。
- `notify`/`feedback` 若本机无对应 IM 通道，产物落盘并在卡片注明「通道未接入」，不要假装已发送。

## 判据建议

- 回归测试全绿或差异已说明；
- 更新日志逐条对应实际 commit/变更；
- 人工确认记录在 `approval.md`；
- 部署后冒烟/健康检查有命令与输出。
