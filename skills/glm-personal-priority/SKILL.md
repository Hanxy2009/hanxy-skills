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

## 任务分流表 v2（2026-12-22 定稿；首轮用量审计 + consult-glm54 复核（confidence 0.72，consult-glm54-v2.json 留痕））

> 审计基线（Pro 窗口 12-18~22，source `db.sqlite model_usage`）：个人套餐 GLM-5.4 = 464 req / 33.0M tok（cache 89.8%）/ ≈3,800 积分 ≈ **4× Flash 同 token 成本（957cr）**。分布：验收 2,044cr/54%（61% 请求输入 >60K，单会话 820cr=整包喂题库）；方案评审/咨询 1,617cr/43%（主笔撰写 133cr 误用）；主代理构建 140cr/4%。路由总体：个人套餐 4.0B(97%)/DSF 0.129B(3.1%，12-21 起归零)/体验池 0.068B/<upstream> 0.018B。

### A. GLM-5.4 不可替代清单（保持，不能动）
1. **架构/方案权威裁决**——只接收 Flash 蒸馏的**决策备忘**（选项/取舍/建议，≤10K），只输出裁决；凡需 5.4 产出内容的请求一律改投 B①/D（堵住 25–60K 咨询漏洞，133cr 违规即此类）。
2. **复杂根因**（Flash 同一问题连败 2 次后的 ESCALATE）；**危险四类直通 5.4 不经升级触发**：auth/支付/数据迁移/schema 变更类——其失败形态是 Flash 假成功（测试绿但逻辑错），连败计数抓不住。
3. **OCR/教材类独立裁决**——**Flash 按判据全量过一遍，5.4 裁决"Flash 标记项 + 留出集"；抽样用风险分层：高危层（公式/表格/生僻字/低置信行——OCR 错误成簇，随机抽样抓不住）100% + 其余随机**（留出量按目标缺陷率反推：抓 10% 缺陷 95% 置信需 ≥29 份）。
4. 用户点名评审团/权威终评。

### B. 强制下放 GLM-5.3-Flash / 免费池
1. **内容主笔**：高 stakes 事实性内容（高考知识库等）→ **直接 `glm54-trial`（start-plan 免费，以免费池限流为上限，超出才个人 Flash）**；低风险内容/初稿 → 个人 Flash。标杆样卡/金标准/长文蒸馏 → `glm54-trial`/`glm54-trial-curator`。
2. **主代理接力开发 = 混合模式**：**计划权归 5.4**（开工时一次性定计划与账本字段），Flash 只执行和填账；升级用客观触发（测试败×2、账本与代码不符），不靠 Flash 自评；禁止主代理 5.4 跑执行轮。
3. **验收 = 两段制**：Flash 按判据全量预筛（标记可疑项）+ verifier-glm54 只裁决标记项与留出集；抽样量按目标缺陷率反推（≥29 份/95% 置信 10%）。
4. **>25K 的资料通读类评审** → **索引取段**（章节→行段→结论→置信 的索引表 + 按需回拉原文段，每次 ≤5K）而非 Flash 摘要——防止 5.4 审到的只是"Flash 的遗漏"。
5. 批量评分/批量质检 → Flash 或混元免费池（5.4 禁批量）。

### C. 量化闸门（按成分限额，禁截断）
- verifier-glm54 单次输入**按成分限额：diff ≤12K（DIFF_BUDGET）+ 判据 ≤3K + 抽样件 ≤10K，硬上限 VERIFIER_INPUT_CAP=25,000，工作点 8K（可调 6–12K）**；超限按文件/hunk 拆分合并结论，**禁止截断**也**禁止拆成多次 5.4 调用**（固定开销重付，60K 拆 5 次=125K 比单次 73K 更贵）→ Flash 做 hunk 分级、5.4 只收高风险 hunk；**25–60K 灰色带走 B.4 索引取段**。
- 单个 5.4 会话累计 **150cr 预警 / 300cr 前置拦截待确认**（820cr 失控案例）；**>25K 请求占比 >10% 按日整改**（取代旧 60K/周口径）。
- GLM-5.4 **绝对日闸 ≤500cr/天**（12-22 实测 ≈760）+ 日 token 占比 ≤5%、≤30 次/天（既有）。

### D. Flash 漏检率闸（新规则，最重要的未知量）
1. 上线前一次性标注：verifier-glm54 复核约 300 题（≈7cr）得 Flash 基线漏检率。
2. 每批从"Flash 已通过"集合随机留出 **≥59 份**交 5.4 复核（≈1.4cr/批；0 漏检→95% 置信漏检率 <5%）。
3. 滚动 3 批（≈177 份）累计漏检 ≥3% → 该任务类**自动回退 5.4 全审**（按任务类布尔开关 `flash_prescreen.<task>`，单类回退不影响 A 类）。
4. 最大风险="Flash 漏检且无人发现"的内容静默出货——留出复核必须有执行记录。

### E. 派发前硬拦截（待办→hook）
- 在 5.4 派发前加钩子：查输入 token+任务类型，超限/内容产出类**改投 Flash**（写进表的规则会被绕过——133cr 实证）。本轮先规则+人工闸，hook 为下一实现。

### F. 节省估算（估算口径）与下期验收线
- verifier 成分限额 ≈ 省 900–1,600cr/5 天；主笔转免费池 ≈ -133cr；合计目标 **5.4 ≤2,500cr/5 天（约 −1/3）**。
- 下期验收线：verifier 单次输入 P95 ≤25K、>60K 请求 <5%；付费 5.4 主笔类调用 0 次；滚动漏检率 ≤3% 且留出复核有记录；5.4 ≤500cr/天。

### G. 逃逸缺陷率质量闸（2026-12-22 二审增补，consult-glm54 第二意见）
- **定义**：逃逸缺陷率 = 验收通过后被下游/用户发现的缺陷数 ÷ Flash 交付件数，按 B 清单逐类统计。
- **阈值**：某类 >10% 连续 2 周 → 该类退回 5.4 全审（`force_glm54[category]` 标志位）；<5% 连续 2 周 → 才回 B 清单。
- **巡检**：5.4 日审固定件数 10 件/类起步（B 类产出的抽审）。
- **口径修正**：日 token ≤5% 闸**只计"B 类溢出"用量**，A 类不可替代与留出抽审另设上限——否则比例闸与 A 类相抵。
- 与 D 漏检率闸互补：D=交付前留出复核（送检口径），G=交付后逃逸统计（真实口径）；两闸都跑才算闭环。

### H. 5.4 减耗执行细则（2026-12-25，7d 明细驱动；F/G 节验收线此前有目标无闸，本节补机械闸）
- **明细结论**：7d 个人 5.4=61.4M/761 次，**73% 来自 verifier-glm54**（喂食过肥：avg_in=152k、max 276k、>60k 违规 382 次）；12-21/22 两天占 88%；variant=max 297 次/12.4M（max 须明示被普遍违反）。
- **六招**（按收益排序）：
  1. **喂食瘦身**：派 verifier 只传=判据文件路径+产物路径/目录+抽样页码清单+判定标准；禁止内联全文/diff 全量（>60k 一律先 grep/摘要/抽样）。
  2. **一次读多次核**：verifier 工具调用 ≤8/次，多项核对合并单响应输出，禁止逐条 round-trip（125 次×152k=19M 的教训）。
  3. **抽样+机器预筛**：判据可正则/schema/计数器化的先跑 python 脚本，5.4 只裁决脚本摘要+抽中件；P0 全查、P1 抽 30%、P2 抽 10-20%（Evidently/ConfidentAI judge 模式）。
  4. **分流**：OCR 教材类大验收优先 glm54-trial 免费池（同款 5.4，已实测可用 487 次/67.6M 免费），个人 5.4 留给 P0/不可逆/凭据终审。
  5. **effort 纪律**：默认 low；high 须 P0 级；max 须明示并记 consult.json。
  6. **consult 记忆化**：consult-glm54 前先查 consult.json/wkycloud recall 防重复咨询。
- **机械闸**（token_burn_watch.py 已加，30 分钟级）：个人 5.4 >30 次/天、单请求 >60k 违规 >10 次/天、max 档 >50 次/天 → toast+ALERT。
- **下期验收线**：verifier avg_in ≤60k（目标 P95≤25K）、>60k 违规 <10 次/天、个人 5.4 ≤30 次/天且 ≤2M tok/天（常态日）、教材类大验收 trial 池占比 ≥50%。

### I. 评审团任务-模型适配（2026-12-25；同台成本 5.4:5.5=7.7:1 实测驱动）
- **7d 画像**：consult-glm54=271 次全部 max 档/79s/10.7M（思考过深）；consult-opus55=50 次/28s/输出 3k（简洁快裁）。
- **定义层已改（新会话生效）**：consult-glm54 `thoughtLevel: max→low`，任务书可加 `EFFORT:high`（P0/不可逆/架构裁决）升级；consult-opus55/56 增**题目分诊**（架构/成本/根因类题首行 `REDIRECT: consult-glm54 EFFORT:high`）+**深思协议**（结论前给权衡维度 2-3 条+对己方结论的最强反驳+诚实 confidence，防 5.5 过浅敷衍）。
- **分工矩阵**：5.4-low=常规选型/工具链/成本测算；5.4-high=P0 架构裁决/不可逆/复杂根因；5.5=审美方向/方案 A/B/选稿（浅快是特性非缺陷）；5.6=创意发散/玩法探索。
- **同台规则**：同题双评审（5.4+5.5）仅用于 P0/不可逆或预期分歧场景，双方结论记 consult.json；常规题单域单裁。
