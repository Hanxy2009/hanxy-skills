---
id: my-flow
name: 新流程模板
description: 复制本文件为 <id>.md 后填写；同一 SOP 重复 ≥2 次才固化进 flows/
triggers: 触发词1, 触发词2
---

# 新流程模板（复制后改名，不要把本文件当 flow 使用）

## 流程表

| 步骤ID | 步骤 | 负责角色 | 子代理 | 交付物 | 依赖 | 人工门 |
|---|---|---|---|---|---|---|
| plan | 拆解与判据 | product | consult-glm54/主会话 | plan.md | - | no |
| work | 执行 | dev | dev-flash/qwen4-local | result.md | plan | no |
| verify | 独立验收 | test | verifier-deepseek | verdict.md | work | no |

规则：步骤 id 唯一；依赖用逗号分隔；交付物为 `-` 表示无需文件；人工门写 `yes` 且 owner 写 `user`。
