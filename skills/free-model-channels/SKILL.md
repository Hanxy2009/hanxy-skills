---
name: free-model-channels
description: 免费模型通道总注册表——通道常驻、模型可换：本机已在用的免费/额度通道（混元免费池、GLM start-plan 体验池、闲时池、清言逆向、TurboOCR、edge-tts 等）+ 2026-12 调研扩充候选（硅基流动 L0、魔搭魔粒、智谱 GLM-Flash、火山豆包、OpenRouter :free、Groq 等，GitHub Models 已停服）。需要找免费 LLM/OCR/ASR/TTS 通道、给免费池换模型、或新通道接入时使用。真源=本 skill，路由仍按 AGENTS 模型优先级。
---

# 免费模型通道总注册表

> 定位：本 skill 是**免费通道的注册表与换芯手册**，不是路由覆盖——调度仍按 AGENTS「模型优先级」（个人套餐 GLM-5.3-Flash 默认主力，免费池为溢出/降本）。通道=稳定入口+认证+模型槽位；**槽位可换、入口与契约不变**。详细档案见 [references/channels.md](references/channels.md)，探活见 [scripts/probe_free_channels.sh](scripts/probe_free_channels.sh)。

## 何时用
- 要找某能力（LLM/OCR/ASR/TTS）的免费通道
- 免费池里的模型失效/降级，要换其中模型（换芯不改道）
- 要接入调研到的新免费通道

## 通道注册表（速览，2026-12-22 核）

### A. 文本 LLM——本机已在用
| 通道 | 形态/入口 | 当前模型 | 换模型方式 | 配额特征 |
|---|---|---|---|---|
| A1 混元免费池 ✅主力 | 桥 `127.0.0.1:18830/v1`（OpenAI 兼容）/ codebuddy CLI | `hy4flash-free`（credit 0） | 换 model 名一行；降级 `hy4flash`→`hy4std` | 每日配额（quota.percent 读数），夜间排队少 |
| A2 GLM start-plan 体验池 ✅ | ZCode 池 `account:bigmodel-start-plan/GLM-5.4` | GLM-5.4 | 改 agent frontmatter `model:`（新会话生效） | 窗口制：工作日夜 23:00–09:00 3亿 / 周末 5亿；窗口外目录消失=正常 |
| A3 BigModel 闲时池 ✅ | ZCode 池 `account:bigmodel-offpeak-idle-plan/GLM-5.3(-Flash)` | GLM-5.3(-Flash) | OffPeakCreate model 参数 | 闲时任务专用，不计套餐额度 |
| A4 智谱清言 App 逆向 ✅ | skill `zhipu-qingyan-glm54-api`（OpenAI 兼容网关） | GLM-5.4 | 换请求 model 名 | App 登录态权益，免官方 API key |

### B. 文本 LLM——候选（本轮 2026-12 调研，国内直连优先）
| 通道 | 免费形态 | 候选模型 | 状态 |
|---|---|---|---|
| B1 硅基流动 ✅ | **已激活**（2026-12-23 充值 10 元）：ZCode provider `siliconflow`，modelOrder 6 模型（主力 `deepseek-ai/DeepSeek-V4.1-Flash` 0.9s；视觉 `Qwen/Qwen3-VL-8B-Instruct`）；92 模型清单 | 计费归属只能看控制台账单（余额 API 全废）；烧钱坑：Qwen3.5-9B 单答烧 1602 tok 已剔出；低成本溢出通道，非零成本 |
| B2 魔搭 ModelScope | 魔粒制：每日 ~250–270 魔粒（登录领），轻量0.5/主流1/旗舰2 每次扣 | 40+ 模型（DeepSeek/Qwen 等），OpenAI 兼容，国内直连 | 未接入，强推荐 |
| B3 智谱开放平台 | GLM-Flash 系 0 元 + 新户赠 2000万 token | 当前免费档名待探针确认（曾 GLM-4.7-Flash 0 元） | 未接入（与 A4 同厂商不同口） |
| B4 火山引擎豆包 | 协作奖励计划每日 200万 token；安心体验每模型 50万 | 豆包系 | 未接入 |
| B5 阿里百炼新户 | 100万–1000万 token（永久/限时，新户） | <local-llm>全系 | 部分已有（token-plan 为订阅池非免费） |
| B6 腾讯混元云 API | 新户 100万 token/年；hunyuan-lite 0 元档待核 | hunyuan 系 | 未接入（与 A1 同源不同口） |
| B7 OpenRouter `:free` ✅ | 20 RPM；50 次/天（未充值；充 $10 一次→1000 次/天），UTC 重置 | **已接入**（2026-12-22）：ZCode provider `openrouter/*`，**首选 `openrouter/free` 自动路由**；当前 19 个免费模型，实测国内直连可达（CF 边缘） |
| B8 Groq | 30 RPM / ~1000 次/天 / 200k token/天，极速 | 开源模型（gpt-oss/qwen/llama/whisper） | 未接入，海外网络依赖 |

### C. OCR / ASR / TTS
| 通道 | 形态 | 当前模型/候选 | 状态 |
|---|---|---|---|
| C1 TurboOCR | 本机 HTTP :19527 | 免费、无限；用前先启动 | ✅ |
| C2 WPS 端侧 PP-OCR | 本地模型（已下载） | 免费 | ✅ |
| C3 硅基流动 PaddleOCR-VL | 云端免费 | PaddleOCR-VL-1.5/1.6（手写/表格/公式强）；DeepSeek-OCR 限时免费 | 候选，随 B1 |
| C4 百度文档解析 | AI Studio token 免费 | PaddleOCR-VL 公测（已到 1.6）；商用版每月 2000 页免费 | 候选 |
| C5 阿里 ASR | `bl speech recognize` | Qwen3-ASR-Flash 30.6万秒免费额度；Fun-ASR-Flash 方言 | ✅（额度内免费） |
| C6 Cloudflare Workers AI | 10k Neurons/天 | Whisper Large V3 Turbo | 候选，海外 |
| C7 edge-tts | 免费 TTS | 草稿备用 | ✅ |
| C8 本地 Qwen3-TTS | 推理工作站 I: 盘 | 默认主力（电费） | ✅ |

### D. 已失效/移除
| 通道 | 结论 |
|---|---|
| GitHub Models | **2026-07-30 已停服**（曾列候选，移除；迁移指向 Copilot credits 或 OpenRouter/Groq） |
| hy3（混元旧名） | 对 personal_free_user 已 403 禁用 |

## 额度放大（合规薅法，2026-12-22 核）
1. **火山协作奖励计划 = T+1 等量返还滚动**：授权接入点后每日采集 ≤50万/模型（个人），次日返 30 天等量包 → 用满即每天免费；冷启动再送 50万。代价：调用数据授权训练，隐私敏感禁走。规则页 volcengine.com/docs/82379/1391869
2. **硅基流动注册三步别漏**：注册（2000万 token）→ 实名 → 活动中心**手动领 16 元券（不点不发，180 天）**；L0/9B 以下永久免费
3. **OpenRouter 一次充 $10 永久解锁 1000 次/天**（不充 50 次/天）；花钱动作须用户批准
4. **魔搭每日签到魔粒**（~200/天 + 绑定一次性加码），当天清零
5. **时间窗轮换**：魔搭 0 点清零 / OpenRouter UTC 0 点（北京 8 点）/ 火山 T+1 / start-plan 23:00 开窗——按 §排班用
红线：不多账号（同主体限一号）；网站与端点档案见 [references/websites.md](references/websites.md)。

## 换芯 SOP（通道不变、只换模型）
1. **OpenAI 兼容通道**（A1 桥/A4 网关/B1/B2/B7/B8）：只换请求体 `model` 字段或 CLI `--model`；endpoint/key 不动。先跑一条 1-token 探针确认新模型名有效（免费池 403 时 RC=0 错误在 stderr，别只看退出码）。
2. **ZCode 池通道**（A2/A3）：只改 agent frontmatter `model:` 行或 CreateSession/OffPeak 的 model 参数；**改动新会话才生效**，改完必须探针（`provider-not-found`=池没了，按 skill `glm53-trial-quota-routing` 处置）。
3. **候选转正式**：按六步套路（skill `workbuddy-hunyuan-subagent`「免费通道接入通用模式」）：来源探测→最小探针（延迟/cost 字段/错误结构）→封装→路由融入→回退链→4 类任务验收。
4. **登记**：换芯/新增/失效后**当次**更新 references/channels.md 的「当前模型」与「状态」列，并 `wkycloud publish-skill free-model-channels --domain model-benchmark --with-assets`。

## 回退链中的位置（免费视角，与 AGENTS 不冲突）
AGENTS 主链：个人 GLM-5.3-Flash → start-plan → 混元 → 本地 Qwen4 → DSF。
本注册表供**免费/降本场景**取用，免费池内部互备参考链：`hy4flash-free` → `hy4flash`/`hy4std` → 硅基流动 L0 → 魔搭魔粒 → start-plan 体验池（窗口内）→ 闲时池（OffPeak 场景）→ 本地 Qwen4。每级注明档位，禁静默回退。

## 探活
```bash
bash <home>/.zcode/skills/free-model-channels/scripts/probe_free_channels.sh          # 本机通道探活
bash <home>/.zcode/skills/free-model-channels/scripts/probe_free_channels.sh --live   # 加混元真实调用（免费，1 次）
```
start-plan/闲时池在 ZCode 会话内用 `ListModels` 查 `account:bigmodel-*` 条目；窗口外缺席=正常。

## 相关
- [[workbuddy-hunyuan-subagent]]（混元通道运维细节与六步接入套路真源）
- [[glm53-trial-quota-routing]]（start-plan 三步 SOP 与窗口规律真源）
- [[glm-personal-priority]]（默认路由：免费池只是溢出，不抢默认）
- [[zhipu-qingyan-glm54-api]]、[[turboocr-local-api]]、[[bailian-cli]]
