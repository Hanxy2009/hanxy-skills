---
id: qwen4-ops-team
name: Qwen4 生产链 AgentTeam 重构与接管
description: 用 Super Agent + 角色子代理接管 MSI/WU Qwen4 生产、巡检、恢复与内容任务；默认机械任务走免费混元 4 Flash
triggers: AgentTeam重构, qwen4生产接管, Qwen4自动运行, 队列接力, 生产链维护
---

# Qwen4 生产链 AgentTeam 重构与接管（qwen4-ops-team）

> 启动前读 `teamflow.py profile qwen4`。Super Agent 只做拆解/裁决/集成；子代理产物走文件路径，不灌主会话历史。

| 步骤ID | 步骤 | 负责角色 | 子代理 | 交付物 | 依赖 | 人工门 |
|---|---|---|---|---|---|---|
| intake | 读最近对话/记忆/队列/健康快照 | product | 主会话/wb-hunyuan | queue-snapshot.json | - | no |
| design | 角色/路由/flow/Hunyuan 默认调用 | product | consult-glm54/consult-opus55 | design.md | intake | no |
| fix | 持久 runner + HUD priority + 自动恢复 + 新卡 | dev | dev-flash/qwen4-runner | fix-report.md | design | no |
| verify | 独立验收（真实卡/队列/入口） | test | verifier-deepseek | verify-report.md | fix | no |
| report | 使用方案/用户动作/上云 | ops | 主会话/wb-hunyuan | user-guide.md | verify | no |

## 口径

- **默认免费**：日志摘要/巡检/卡片/格式转换优先 `wb-hunyuan`（hy4flash-free，0 credits）；失败 2 次回退本地/主会话。
- **本地单槽**：Qwen4 只允许一个本地请求；生产 runner 优先，考试/咨询让路或串行。
- **HUD 启动**：B2 卡只写 `priority_card.txt`，由常驻 runner 接力，不单 spawn agent_loop2。
- **自动恢复**：06:40 MSI 开机；06:45/07:00 WU 恢复任务清锁、启用 runner、起 HUD；09:00 WU 重启后由 Startup/5min 任务恢复。
- **人工门**：关机/删除/凭据/跨域发布/<phone> 物理动作才停下问用户；其余自动。
- **验收**：真实卡跑通 + 队列接力 + 云端报告；未验证项必须列出。
