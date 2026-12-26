---
name: decision-search-routing
description: 决策模型与搜索工具主动调用总闸+验收指标。当任务出现以下任一情形必须加载本 skill 并按表执行：①任何规则决策点（算力路由/任务分级/验收路由/混元或Qwen4调度/电源/上云等，见 skill rule-decision-criteria）②≥5 个候选对象的筛选/分类/评分/排序/分流/审核/标注；③会话开工需要定路线；④需要联网搜索/深度调研/读网页；⑤要用 confidence 做自动放行。触发词：规则决策标准、决策卡、算力路由、决策模型预筛、批量判定、开工路由、search-tool-routing、验收指标、confidence 门槛。
---

# 决策模型与搜索工具主动调用总闸（2026-11-22 固化）

本 skill 是**触发规则与验收指标**的唯一定位；各工具的调用方法见下表指向的专职 skill，不在此复制。

## 一、决策模型主动调用检查表（命中即必须用，不等用户提示）

| 触发情形（满足其一） | 必做动作 | 调用方法 |
|---|---|---|
| **任何规则决策点**（算力目标 本地工作站/混元/ASR/强模型/MSI Qwen4/拒绝、任务分级、验收路由、混元/Qwen4 调度、电源/夜间、上云/复盘/资源动作、搜索路由…） | 先查 `rule-decision-criteria` 对应决策卡：硬门先行→decision-model 判边界→低置信/高风险升级强模型或人 | skill `rule-decision-criteria`（`rule_decide.py`） |
| 任务含 **≥5 个候选对象**的筛选/分类/评分/排序/分流/审核/标注（文章、题目、工单、简历、文件…） | 先 systemone 批量预筛（≤16题/批，"N候选=N问题"模式），LLM 只处理 top 候选与低置信项 | skill `bailian-decision-model` |
| **会话开工**且任务非一句话可答 | 按 `R00_session_triage` 发四问：route（工作流）+ need_plan + complexity + task_tier；未校准前输出只作建议/低置信升级（conf 阈值须 ECE 达标才自动放行） | skill `rule-decision-criteria` / `bailian-decision-model` |
| 交付前校验（PPT/docx/试卷完成） | 批量 noul 门（每页一题？答案对应？），fail 才回贵通道复检 | skill `bailian-decision-model` |
| 模型/供应商选择（本机 10 provider 116 模型） | choice 路由"轻模型 vs 重模型 vs 多代理"；复杂路由先问 GLM-5.4 | 上述 skill + `consult-glm54` |

**禁用情形**：自由生成、代码、>268,288 token 长文、需要理由链/证据分析的判断、不可逆/物理层/用户偏好决策（走强模型/人）；决策模型不得越过确定性硬门。

**置信度纪律（硬性）**：conf 阈值做**自动放行**前，必须先有 ≥30 条本域标注样本的 ECE 实测报告且 **ECE ≤0.15**；未校准只允许"低置信→追问/人工"单方向使用。（本机基线：简单题会给 conf=1.0，未验证分布前 0.9 阈值是占位符；`noul` 不返回 confidence；决策日志落 `<home>\.zcode\decision_log.jsonl`，用 `rule-decision-criteria/scripts/ece_check.py` 评估。）

**引擎与降级（2026-12-16）**：主引擎改用 GA `decision-model`（preview 已下线）；token-plan 配额耗尽/不可用时自动回退 `qwen3.8-flash`（DashScope，`enable_thinking:false`，~1s）或确定性规则，结果标注 `engine`；fallback 无可靠置信，只作建议；不得跳过决策或擅自改判据。

## 二、搜索工具路由矩阵（调用方法细节见 coding-plan-mcp skill）

| 场景 | 首选 | 说明 |
|---|---|---|
| 单事实/快讯/中文常规搜索（**百炼 Token Plan 会话**） | **`mcp__bailian-enhanced-search__search_pro`** | Harness 权益免费额度（Standard 100 / Pro 500 次/月），独立计量不占 Credits；**内置 WebSearch 在 `bailian-token-plan/*` 模型上报 `Current model does not support native WebSearch`**，此类会话必须走这条（2026-12-04 实测）。方法见 skill `bailian-harness-mcp` |
| 泛知识/新闻/天气（轻量一档） | `mcp__bailian-web-search__bailian_web_search` | 同 Harness 权益，返回更短 |
| 找地点/商户、医疗问答 | `mcp__bailian-vertical-search__poi_search` / `medical_search` | 垂类搜索权益 100/500 次 |
| 跑代码验证（不占本机 CPU/内存） | `mcp__bailian-code-interpreter__execute_code` | 代码解释器权益 100/500 次；夜间窗口尤佳 |
| 单事实/快讯/中文常规搜索（非百炼模型会话） | 内置 **WebSearch** | 后端 webSearchPrime，默认通道 |
| **深度多源调研**（对比/综述/市场扫描，≥3 子问题） | **tavily-research**（子代理并行）+ `tvly` CLI | tvly 脚本化场景 key 在 `~/.tavily/config.json`（付费），先用 harness search_pro 打底再决定是否上 tvly |
| 读已知 URL 正文 | **webReader** | 输出格式随版本漂移，用前打样 |
| 结构化 JSON 备用搜索（脚本管线/RAG） | **bocha** `bocha_search.py` | 坑：site: 无效、文库站污染、中文必须 --query-file |
| **搜索结果过滤**（候选 ≥5 篇/条） | → 决策模型批量打分 | "博查/tvly 发现 → 决策模型过滤 → 人工只读 top"标准管线 |

## 三、验收指标（V1–V10，全部可执行）

| # | 指标 | 阈值/命令 | 判定 |
|---|---|---|---|
| V1 | skill 可发现性 | `ls skills` 含本 skill、bailian-decision-model、rule-decision-criteria；description 含触发词 | 缺一即 FAIL |
| V2 | 决策模型连通 | systemone 探针 HTTP 200，热请求服务端 **≤150ms**（基线 40-56ms）；模型用 `decision-model` | 400/403/超时/配额耗尽须标注并验证 fallback，不得静默 |
| V3 | 路由质量 | 15 条基准集（workspace tokenplan/bench_results.json 的 ITEMS）重跑 **≥14/15**；开工四问单发 input ≤400 tokens | <14 FAIL |
| V4 | 批量判定 | 15 题/批墙钟 ≤3s、input ≤2500 tokens、无 4xx（上限 16 题硬限制）；配额耗尽期间记录 fallback 耗时/结果 | 任一超 FAIL |
| V5 | 校准纪律 | conf 自动放行上线前必须有 ECE 报告（≥30 条样本，**ECE ≤0.15**，`ece_check.py`） | 无报告禁止放行 |
| V6 | 搜索探针 | `tvly --json search "<英文query>"` 返回 ≥1 条 URL；`bocha_search.py --check` code=200；webReader 提取 ≥500 字 | 任一通道 FAIL 即标注降级 |
| V7 | 规则落位 | AGENTS.md 含「决策模型与搜索工具主动调用」节（含规则决策标准/降级）；MEMORY/skill 索引含本 skill 与 rule-decision-criteria | 缺 FAIL |
| V8 | 上云闭环 | `wkycloud publish-skill`（相关 skill）+ `context save` + `output push` 均成功且 show 可取回 | 失败须报告 |
| V9 | 规则决策卡覆盖 | `rule-decision-criteria/references/decision_registry.json` 的 `coverage` 覆盖 AGENTS.md 全部顶层规则节（无遗漏、每卡含硬门/输入/问题标准/动作映射/置信政策/fallback）；`rule_decide.py --list` 正常 | 有规则无卡/缺关键字段 FAIL |
| V10 | fallback 可用与留痕 | 主引擎不可用时 `rule_decide.py --card R07a_compute_target --state-file ...` 自动回退并返回合法标签，标注 engine/error，写 `decision_log.jsonl` | 失败或静默吞错 FAIL |

一键验收：`python -I <workspace>/tokenplan/tp_accept.py`（跑 V1/V2/V4/V6 自动探针；V3 用 bench 脚本；V5/V7/V8/V9/V10 为文件/命令核对项；主引擎配额耗尽时 V2 以 fallback 探针替代并标注）。

## 四、变更记录

- 2026-11-22 固化：规则来源=本日决策模型对比调研（Decision Index 301 系统口径、本机 15/15 对照实验、ECE 纪律）；验收基线=15 条路由基准集 15/15@40ms、15题批 1.5s/1.9k tokens。
