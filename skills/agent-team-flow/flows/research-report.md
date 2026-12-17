---
id: research-report
name: 调研报告交付
description: 多源调研→并行取证→汇总成稿→独立验收→上云归档；适用于技术选型、平台评估、行业调研、方案对比
triggers: 调研, 评估, 技术选型, 研究报告, 对比分析, 平台评估
---

# 调研报告交付流（research-report）

## 流程表

| 步骤ID | 步骤 | 负责角色 | 子代理 | 交付物 | 依赖 | 人工门 |
|---|---|---|---|---|---|---|
| plan | 拆解问题与预注册判据 | product | consult-glm54/主会话 | plan.md | - | no |
| research_a | 并行调研·角度A（证据与来源） | dev | research-mm31 | research-a.md | plan | no |
| research_b | 并行调研·角度B（本机现状/反例） | dev | research-mm31 | research-b.md | plan | no |
| synth | 汇总成稿与来源标注 | product | 主会话/dev-flash | report.md | research_a, research_b | no |
| verify | 独立验收（P0/P1 + nonce） | test | verifier-deepseek | verdict.md | synth | no |
| publish | 上云与归档 | ops | 主会话 | publish.log | verify | no |

## 调度口径

- `plan`：主会话先咨询强模型（GLM-5.4 架构/成本、opus-5.5 产品/体验，按双模型验收路由），把问题、判据、产物路径写入 `plan.md`。
- `research_a/research_b`：两条**并行**后台子代理，任务书只给 `plan.md` 路径 + 产物路径 + 角色技能包；不要在主对话粘贴长文，回传只给状态与路径。
- `synth`：只基于 `plan.md` 与两份研究文件成稿，保留来源/日期/口径；主会话落盘 `report.md`。
- `verify`：`verifier-deepseek` 只读验收，JSON 必须带 nonce；主会话把返回落盘为 `verdict.md` 后再 `advance --status done`。
- `publish`：`wkycloud output push` / `context save`，密钥不入库。

## 判据建议

- 每个结论有来源（URL/文件:行）或本机实测证据；
- 成本/价格必须标日期与口径；
- 未验证项显式列出，不得用推测填满。
