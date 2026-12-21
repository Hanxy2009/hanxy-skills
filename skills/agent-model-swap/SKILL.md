---
name: agent-model-swap
description: 子代理换芯标准四件套——把子代理核心模型换成另一模型时改 frontmatter model/thoughtLevel/description/body 自述并 grep 验证；含档位兼容、账号套餐≠API key、改名断引用、生效时机等坑。触发：换子代理模型、子代理换芯、切 GLM-5.3-Flash、agent model、子代理用的什么模型、模型替换。
---

# 子代理模型切换（agent-model-swap，2026-12-19 固化）

来源：2026-12-17 定时任务切 GLM-5.3-Flash（UI 路径，见 skill `local-cron-system` 模型切换 SOP）+ 2026-12-19 子代理换芯轮（draft-6b8345a0 复盘）。

## 流程

1. **清点**：`ls ~/.zcode/agents` + `grep -H '^model:' ~/.zcode/agents/*.md`（内置 Explore/general-purpose 不可改）。**查 frontmatter，不看 description**——包装层模型（如 wb-hunyuan 前置 DSF）只在 frontmatter。
2. **核对目标通道**：`ListModels` 看目标 provider/model 的 `reasoningLevels`（如 `account:bigmodel-individual-coding-plan/GLM-5.3-Flash` = low/high/max；minimax 通道 = disabled/enabled）。**档位字段不兼容必须同改 `thoughtLevel`**，否则静默或启动异常。
3. **备份**：改前 `cp <file> <file>.bak-<日期>-<标签>`（目录惯例）。
4. **换芯四件套**（每个目标文件）：
   - frontmatter `model:` → 新 provider/model
   - frontmatter `thoughtLevel:` → 按 #2 核对的 levels 选（enabled→high 之类）
   - description 中模型自述 → 新模型
   - body 首句/责任描述中的模型自述 → 新模型
5. **验证**：`grep -H '^model:' ~/.zcode/agents/*.md` 逐个确认；描述残留旧模型名也要 grep 清。
6. **生效时机**：agents 定义在会话启动时快照——**改动对新建会话才生效**；验证要开新会话或看下一次派发。
7. **未拍板项保守**：通道存疑（如 <upstream> 视觉/音乐系）保持原通道，列清单交用户。

## 红线与坑

- **账号型套餐 ≠ API key**：个人套餐是 OAuth 账号通道，无独立 key；qwen4api/frontdoor 等外部网关/脚本**不能**把前置换成个人套餐通道。
- **改名断引用**：AGENTS.md/skill/脚本可能按名引用（如 verifier-deepseek）；改名前全库 grep 引用，断链风险高时**宁可名字失真+描述注明**。
- **CronUpdate 不能改 model**：定时任务的模型走桌面 UI 编辑页（`local-cron-system` 模型切换 SOP）；动态重建型任务的模型由建单方继承。
- **免费池不动**：闲时任务 Tab/混元免费池不切到付费通道。
- **保留权威矩阵**：评审团/咨询/验收的贵模型子代理（m4/GLM-5.4/opus-5.5/氢/omni）按分工保留，不随"省钱"批量换芯。

## 保留通道参考（2026-12-20 个人套餐优先定版）

- 默认主力：`GLM-5.3-Flash` 个人套餐（主代理/常规子代理/实施/验收；含 `dev-flash`、`playtest-flash`、`dev-qwen38`、`research-mm31`、`verifier-deepseek`、`wb-hunyuan` 前置、`bench-glm53f`）
- 门控升级：`GLM-5.4` 个人套餐——`consult-glm54`、`ai-architect-glm54`、`scorer-glm54zai`、`verifier-glm54`（高 stakes 验收），只读小 turn/只喂 diff+判据
- 权威/专精保留：m4 长文、opus-5.5 审美/音乐、氢/omni 音频视觉感知、qwen4-local/runner（MSI Strata，单槽）——不进默认阶梯
- 免费溢出：`glm54-trial*`（start-plan 体验池）、`wb-hunyuan` 生成侧（hy4flash-free）——仅个人套餐不可用/限流或明确免费场景
- 付费兜底：DSF（deepseek/deepseek-flash）仅个人套餐耗尽/不可用；zai 仅 GLM-5.4 备胎；第三方中转不进主链
- 视觉类（`ui-critic-qwen38`/`verifier-multimodal`/`video-designer-gemini`）未验证个人套餐图像输入，切前需做 1 次图像探针

## 关联
`local-cron-system`（定时任务模型 SOP）、`opus-model-routing`、`workbuddy-hunyuan-subagent`、`qwen4-local-dispatcher`、`skill-registry`
