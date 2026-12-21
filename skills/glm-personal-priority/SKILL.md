---
name: glm-personal-priority
description: "GLM-5.4 / GLM-5.3-Flash 个人套餐优先路由（2026-12-20 硬性）：默认主力 GLM-5.3-Flash 个人套餐、GLM-5.4 门控小 turn 升级、免费溢出→付费兜底的回退顺序、角色矩阵、周度模型占比审计。触发词：模型优先级、GLM 个人套餐、个人套餐优先、GLM-5.4 门控、模型占比审计、模型路由回退、换芯。"
---

# GLM 个人套餐优先路由（2026-12-20）

> 真源：`<home>\.zcode\AGENTS.md`「模型优先级：GLM 个人套餐优先」节。改路由/子代理分工前先咨询 GLM-5.4（或 opus-5.5）并记录 consult.json。

## 阶梯（按序命中）

1. **GLM-5.3-Flash 个人套餐**（`account:bigmodel-individual-coding-plan/GLM-5.3-Flash`）——**默认主力**：新会话 `defaultModelSelection`、主代理、常规子代理、实施/改写/摘要/回归/验收。
2. **GLM-5.4 个人套餐**（同通道）——**仅门控小 turn 升级**：架构/方案裁决、复杂根因、路由类咨询、同调用败 2 次 ESCALATE、关键评审（执行者=个人 Flash 且命中 P0/不可逆/凭据/首轮 FAIL 复验/OCR 教材类 → `verifier-glm54`）。
3. **免费溢出**：start-plan 同模型（`glm54-trial*`）→ WorkBuddy 混元 `hy4flash-free→hy4flash→hy4std`（`wb-hunyuan` 桥）→ 本地 Qwen4（仅机械活/单槽）。
4. **付费兜底**：DSF 官方按量 `deepseek/deepseek-flash`（仅个人套餐额度耗尽/限流或交互不能等时）；`zai-standard-api/GLM-5.4` 只作 GLM-5.4 备胎；第三方中转不进主链。

**权威例外（不进阶梯）**：视觉审美/高难取舍→opus-5.5；音频/视觉感知→氢/omni；长文/跨源比对→M4；本地 Qwen4 门户前置保持 DSF 不动。

## GLM-5.4 门控（省额度）

- 只用于只读小 turn（`consult-glm54` / `verifier-glm54` / `ai-architect-glm54` / `scorer-glm54zai`）。
- 输入 ≤60K token（超则先用 GLM-5.3-Flash 压缩）；effort 默认 low，仅架构决策 high，max 须明示。
- ≤30 次/天、token 占比 ≤5%/天；**禁止**批量实施、批量评分、夜跑。
- 同开放任务实测 5.4 消耗可达 5.3 的 5–17×；不得当默认。

## 回退（仅 429/额度错才降级，回传承注 MODEL 行，禁静默）

- Flash 档 → `start-plan GLM-5.3-Flash` → 混元 `hy4flash-free→hy4flash→hy4std` → 本地 Qwen4（仅机械）→ DSF。
- GLM-5.4 档 → `start-plan GLM-5.4` → `zai-standard-api/GLM-5.4` → 降 `个人 GLM-5.3-Flash high`。
- 非紧急可排 offpeak（须用户授权）或等窗口（5h 额度恢复为推测，按实测）。
- 配置层无自动 fallback（provider_config 无 fallback/retry/quota 键），靠规则执行。

## 角色矩阵（2026-12-20 已落地）

| 角色/agent | 模型 |
|---|---|
| 新会话主代理 / 主调度 | `account:bigmodel-individual-coding-plan/GLM-5.3-Flash`（defaultModelSelection） |
| consult-glm54 / ai-architect-glm54 / scorer-glm54zai / verifier-glm54 | `account:bigmodel-individual-coding-plan/GLM-5.4` |
| dev-flash / playtest-flash / dev-qwen38 / research-mm31 / verifier-deepseek / wb-hunyuan 前置 / bench-glm53f | `account:bigmodel-individual-coding-plan/GLM-5.3-Flash` |
| glm54-trial / glm54-trial-curator | `account:bigmodel-start-plan/GLM-5.4`（可选免费溢出；到期前 3 天评估） |
| opus-5.5 系 / 氢 / omni / M4 / qwen4-local/runner | 专精保留，不随阶梯切换 |
| ui-critic-qwen38 / verifier-multimodal / video-designer-gemini | 待图像输入探针后再定是否切个人套餐（当前保留） |

## 生效与审计

- 换芯按 skill `agent-model-swap`：model + thoughtLevel（个人套餐 levels=low/high/max）+ description + body 自述；**改动对新会话才生效**，长会话仍走旧模型。
- 周度审计（脚本 `scripts/model_usage_audit.py`，只读 `db.sqlite model_usage`）：按模型/日/角色/任务输出占比。
- 7 天验收目标：个人套餐 token ≥85%；付费第三方（DSF/<upstream>/zai/minimax）合计 ≤3%；GLM-5.4 ≤5%；限流中断 0；`dev-qwen38` 换芯按预注册 ≥10 例 A/B 通过率不降。
- 回退开关：把本次改动的 4 个 agent `model:` 与 AGENTS 相关节改回备份（`.bak-20261220-glm-priority`）。
