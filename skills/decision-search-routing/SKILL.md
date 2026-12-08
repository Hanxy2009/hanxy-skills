---
name: decision-search-routing
description: 决策模型与搜索工具主动调用总闸+验收指标。当任务出现以下任一情形必须加载本 skill 并按表执行：①≥5 个候选对象的筛选/分类/评分/排序/分流/审核/标注；②会话开工需要定路线；③需要联网搜索/深度调研/读网页；④要用 confidence 做自动放行。触发词：决策模型预筛、批量判定、开工路由、search-tool-routing、验收指标、confidence 门槛。
---

# 决策模型与搜索工具主动调用总闸（2026-11-22 固化）

本 skill 是**触发规则与验收指标**的唯一定位；各工具的调用方法见下表指向的专职 skill，不在此复制。

## 一、决策模型主动调用检查表（命中即必须用，不等用户提示）

| 触发情形（满足其一） | 必做动作 | 调用方法 |
|---|---|---|
| 任务含 **≥5 个候选对象**的筛选/分类/评分/排序/分流/审核/标注（文章、题目、工单、简历、文件…） | 先 systemone 批量预筛（≤16题/批，"N候选=N问题"模式），LLM 只处理 top 候选与低置信项 | skill `bailian-decision-model` |
| **会话开工**且任务非一句话可答 | 一发三连问：route（走哪条工作流）+ noul（是否先出计划）+ score（复杂度档位）；conf>0.9 直按判定走，否则按常规流程并说明 | 同上 |
| 交付前校验（PPT/docx/试卷完成） | 批量 noul 门（每页一题？答案对应？），fail 才回贵通道复检 | 同上 |
| 模型/供应商选择（本机 10 provider 116 模型） | choice 路由"轻模型 vs 重模型 vs 多代理" | 同上 |

**禁用情形**：自由生成、代码、>65536 token 长文、需要给出理由的判断、候选 <5 且一眼可判。

**置信度纪律（硬性）**：conf 阈值做**自动放行**前，必须先有 ≥30 条本域标注样本的 ECE 实测报告且 **ECE ≤0.15**；未校准只允许"低置信→追问/人工"单方向使用。（本机基线：简单题会给 conf=1.0，未验证分布前 0.9 阈值是占位符。）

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

## 三、验收指标（V1–V8，全部可执行）

| # | 指标 | 阈值/命令 | 判定 |
|---|---|---|---|
| V1 | skill 可发现性 | `ls skills` 含本 skill 与 bailian-decision-model；两 description 含触发词 | 缺一即 FAIL |
| V2 | 决策模型连通 | systemone 探针 HTTP 200，热请求服务端 **≤150ms**（基线 40-56ms） | 400/403/超时 FAIL |
| V3 | 路由质量 | 15 条基准集（workspace tokenplan/bench_results.json 的 ITEMS）重跑 **≥14/15**；开工三连问单发 input ≤400 tokens | <14 FAIL |
| V4 | 批量判定 | 15 题/批墙钟 ≤3s、input ≤2500 tokens、无 4xx（上限 16 题硬限制） | 任一超 FAIL |
| V5 | 校准纪律 | conf 自动放行上线前必须有 ECE 报告（≥30 条样本，**ECE ≤0.15**） | 无报告禁止放行 |
| V6 | 搜索探针 | `tvly --json search "<英文query>"` 返回 ≥1 条 URL；`bocha_search.py --check` code=200；webReader 提取 ≥500 字 | 任一通道 FAIL 即标注降级 |
| V7 | 规则落位 | AGENTS.md 含「决策模型与搜索工具主动调用」节；MEMORY.md 有索引行 | 缺 FAIL |
| V8 | 上云闭环 | `wkycloud publish-skill` ×2 + `publish-memory` + `context save` 均成功且 show 可取回 | 失败须报告 |

一键验收：`python -I <workspace>/tokenplan/tp_accept.py`（跑 V1/V2/V4/V6 四项自动探针并输出 PASS/FAIL 表；V3 用 bench 脚本，V5/V7/V8 为人工/文件核对项）。

## 四、变更记录

- 2026-11-22 固化：规则来源=本日决策模型对比调研（Decision Index 301 系统口径、本机 15/15 对照实验、ECE 纪律）；验收基线=15 条路由基准集 15/15@40ms、15题批 1.5s/1.9k tokens。
