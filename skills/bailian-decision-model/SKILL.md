---
name: bailian-decision-model
description: 阿里云百炼决策模型（decision-model，System One API；preview 2026-12-14 下线）调用与工作流接入。**主动触发**：任务含 ≥5 个候选对象的筛选/分类/评分/排序/分流/审核/标注，或会话开工需定路线，或涉及规则决策标准/算力路由/决策卡，或涉及 decision-model、systemone、决策模型、Token Plan、confidence 门槛。含专用域名/鉴权坑、完整请求 schema、本机实测延迟与对照实验、ZCode 工作流接法与配额耗尽 fallback；规则决策卡见 skill `rule-decision-criteria`。何时必须用（检查表）与验收指标见 skill `decision-search-routing`。
---

# 阿里云百炼决策模型（System One API）接入与工作流复用

2026-11-21 本地工作站实测打通。决策模型 = 不生成文本的结构化判定模型：一次前向并行返回 `choice`（多选一）/ `noul`（是否）/ `score`（有序量表）的判定 + 概率分布 + 置信度。热请求服务端延迟约 **50ms**，限时免费期**不消耗 Token Plan Credits**。

> **2026-12-16 更新**：`decision-model-preview` 已于 2026-12-14 下线，统一用 GA 模型 **`decision-model`**（上下文上限 268,288 token、支持图片 `image/images/assets`、questions 上限 16）。2026-12-16 实测 token-plan 月配额耗尽（HTTP 429 `insufficient_quota`，12-18 16:00 UTC / 12-19 00:00 CST 重置）；此时用 `rule-decision-criteria/scripts/rule_decide.py` 自动回退轻量云端分类 `qwen3.8-flash`（`enable_thinking:false`，~1s）或确定性规则，不得卡死/静默跳过。推荐直接用 HTTP 或 `rule_decide.py`；`bl decision` 在某些环境会卡版本检查且不读 profile key（需 `DASHSCOPE_API_KEY`）。

## 何时用 / 何时不用

**用**：分类路由、是非门控、量表评分、批量标注、结果校验、**规则决策卡**（算力目标/任务分级/验收路由等，见 skill `rule-decision-criteria`）——凡是"答案在一个小集合里"的判断。
**不用**：自由文本生成、代码编写、超过 268,288 token 的长上下文（会拒收/截断）、需要理由链/证据推理的判断（它不给文本，只给判定）、不可逆/物理层/用户偏好决策（走强模型或人）。

## 端点与鉴权（三条生死线，全踩过）

1. **专用端点 `/compatible-mode/v1/systemone`**。打 `/chat/completions` 必 400 `url error`（11-15 曾因此误判它"非对话模型"）。
2. **Token Plan key 只认 token-plan 域名**：
   `https://token-plan.cn-beijing.maas.aliyuncs.com/compatible-mode/v1/systemone`
   打普通 dashscope 域名 403 invalid api-key。新加坡地域把 `cn-beijing` 换 `ap-southeast-1`。
3. **`bl decision` 子命令不读 profile 里的 api_key**（`bl auth status` 显示正常也没用），必须带环境变量：
   ```bash
   DASHSCOPE_API_KEY="$KEY" bl decision --config token-plan --quiet --output json ...
   ```
   （key 在 `~/.bailian/config.json` 的 `token-plan.api_key`，或 `<home>\.zcode\v2\provider_config.json` 的 bailian-token-plan access.apiKey。凭据不得写进任何记录。）

## 请求 schema

```jsonc
POST /compatible-mode/v1/systemone
{
  "model": "decision-model",
  "state": "文本 | 对象 | 数组",          // 业务状态；对象/数组会被序列化后送模型
  "questions": {
    "qid": { "type": "choice", "instructions": "...",
             "criteria": {"选项名": "选项描述"} },          // 1-255 项，建议含 other 兜底
    "yn":   { "type": "noul", "instructions": "..." },     // 可选 criteria {"true":..,"false":..}
    "lvl":  { "type": "score", "instructions": "...",
              "criteria": ["低级描述", "...", "高级描述"] } // 2-255 级，建议 3-7
  }
}
```
**questions 服务端硬上限 16**（文档写"不设上限"，2026-11-21 实测 30 题直接 400 `ValidationError: questions: 30 exceeds the limit of 16`）——超 16 题**按 ≤15 一批切分**多次调用；15 题批实测 115-127ms/批，input ~1.9k tokens。批量判定惯用法：**N 篇文章 = N 个问题**（state 放全量标题清单，每题 instructions 指向单篇），一次拿全部判定。

## 返回结构

```jsonc
{ "answers": {
    "qid": { "type": "choice", "choice": "x", "confidence": 0.94, "probabilities": {...} },
    "yn":  { "type": "noul",  "noul": 0.99 },                 // P(yes)
    "lvl": { "type": "score", "score": 2.25, "confidence": 0.91,
             "legend": {"0": "..", "1": ".."}, "probabilities": {"0":0.0,...} } },
  "usage": {"input_tokens": 125}, "latency_ms": 52.9 }
```
`score` 是概率加权期望，可落在两级之间（如 1.43）——排序/平均场景比取整更好用。

## bl CLI 用法

```bash
DASHSCOPE_API_KEY="$KEY" bl decision --config token-plan --quiet --output json \
  --state "工单文本" \
  --questions '{"route":{"type":"choice",...},"urgent":{"type":"noul",...}}'
# 长内容：--state-file f.json（.json 解析为对象/数组，其它按文本）/ --questions-file / --request-file
```

## 三类语义坑（实测）

- **数组 state = 整批合并判定**，只返回 1 个答案（如"这批里有没有要改的"），不是逐条结果。逐条判定要逐条发或逐题发——热请求 50ms/条，逐条发即可。
- **首调冷启动可达 4s**（bl CLI 首次 4090ms），热请求 40-60ms。批量脚本忽略第一条延迟。
- **置信度校准未验证**：探针里简单题给 confidence=1.0。上工作流阈值前（如 conf>0.9 自动执行），先对本工作流跑 20-50 条标注样本验证分布，再设门槛。
- **「N 篇=N 题」题录筛选时禁用下标/序号引用**（2026-11-21 gzlib 论文筛选实测）：instructions 写「state 数组第 1 个（下标 0）」混用 1-based/0-based 会导致**判定错位**（跑题项反而得分最高）。正确姿势：把每个标题/条目**原文嵌入**各自 instructions（`评估标题「X」与课题 Y 的相关性`），state 只放课题等公共上下文——修正后 3 题排序全对（41.7ms）。短标题（<10 字）信号弱，能拿到摘要就带上摘要。

## ZCode 工作流接法（已验证的落地形态）

决策模型**不能挂进 ZCode 模型选择器**（不走 chat/completions），正确姿势是作为"预决策层"被 ZCode 会话/脚本调用：

1. **新任务分流**：会话开工先一发 choice（路由到 ppt/题库/TTS/调研/ops 工作流）+ noul（是否需要先出计划征求确认）+ score（复杂度档位），高置信直接执行，低置信才追问或上 LLM。
2. **题库/试卷管线**（question-bank-studio / exam-chunk-marking / homework-grading-pipeline）：逐题判题型 choice、是否泄答案 noul、难度 score；confidence 低于阈值进人工复核队列。
3. **交付前校验门**：PPT/docx 生成后用 noul 批量查"每页一题？答案与题号对应？"，fail 才回到贵通道（LLM）复检。
4. **模型路由**：多 provider 场景用 choice 选"轻模型 vs 重模型 vs 多代理"，省主对话轮次。

## 维护

- 模型清单刷新：`GET /compatible-mode/v1/models`（端点实测优先于爬文档；help.aliyun.com 是 JS 渲染，webReader 拉不到）。
- 2026-11-21 端点清单 23 项；`qwen4-max-preview` **2026-11-25 24:00 UTC 到期退役**，到期若 404：删 provider_config.json 里该 manual 条目 + personalModelIds/modelOrder 引用（备份 `provider_config.json.bak-20261121-205712-qwen4max` 可整体还原）。
- `qwen4-max`（GA）已于 2026-11-21 挂载进 ZCode（GENERIC map，图片实测 200）。
- 微调：官方另有 `decision-model-finetune-best-practice`（服务模型 `decision-model-preview-2026-09-24`），领域判据不稳时优先微调而不是堆 prompt。
- **开源备选**：Karpo Decision 31B（MachinePulse AI）——Decision Index 0.4.1 并列第一 73.9，单卡单并发 94ms，校准 **4.8 点**（HF 模型卡口径；媒体 2.3% 口径不一致，以模型卡为准）。**许可证已变更**：2026-11-12 起为 MachinePulse Community License（商用须署名；年营收 >$1000 万实体生产商用需另签；此前取得的 Apache 副本保留原权利）——个人/内部使用无影响。权重 62.5GB 需 ≥64GB 显存单卡、无官方量化、GGUF 不可替（生成头已换成 255×5376 readout）、仅 HuggingFace 有。非商用轻量替身：StartLux-Decision Instant 0.8B–27B（权重 CC BY-NC 非商用，25-52ms）。Agent 决策的 Sys1/Sys2 双层架构（快筛+深做）已是社区共识做法。
- **第二家国内决策 API（2026-11-21 发现）**：火山方舟"决策评估 beta"——模型 doubao-seed-2-1-lite-260915，请求头 `ark-beta-systemone-api: true`，按所选模型输入 token 计费、输出免费、128K 上下文、支持多模态判定。走"通用模型开放 System One 通道"路线（非专训决策模型），校准质量未知；需图片/音视频判定时的备选。
- **本机对照实验（2026-11-22）**：15 条带标准答案的工作流路由题，decision-model-preview **15/15 全对（服务端 p50 40ms）**，qwen3.8-flash（reasoning=none）13/15 且两个 MISS 恰在类别边界题——判据写进 criteria 比写进 prompt 更有效；决策模型对模糊边界题正确给出低置信（conf=0.35），置信度可当控制面信号。原始数据 bench_results.json（workspace tokenplan/）。
- **调研底稿**（2026-11-22，四份带 URL+证据等级的笔记已上云）：research_notes/decision-model-comparison/{performance,platforms,scenarios,frontier}.md——榜单 Top10、平台矩阵、场景收益表、校准/微调/级联三杠杆与 20 余篇 arXiv 线索。
