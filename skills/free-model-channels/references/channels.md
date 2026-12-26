# 通道详细档案（2026-12-22 建档）

> 每条通道统一字段：形态 / 入口 / 认证 / 当前模型 / 候选模型 / 配额 / 失效信号 / 探活 / 坑。换芯只动「当前模型」，其余不动。**本文件是唯一真源，换芯后当次更新。**

## A1 混元免费池（✅ 主力免费通道）
- 形态：CLI 免费档（codebuddy CLI 2.189.0）+ 桥 v3（OpenAI 兼容，运维细节真源 skill `workbuddy-hunyuan-subagent`）
- 入口：`http://127.0.0.1:18830/v1`；CLI 直调 `codebuddy-lowmem -p -y --model <档> --max-turns 4-8 "$(cat 提示词文件)"`
- 认证：桥 key `<home>\bin\qwen4api\.hy4_bridge_key`；CLI 登录态 `<home>\AppData\Local\CodeBuddyExtension\Data\Public\auth\Tencent-Cloud.coding-copilot.info`
- 当前模型：`hy4flash-free`（credit 0）
- 候选：`hy4flash` → `hy4std`（同账号积分档，前档 400/额度错才换，注明档位）；`8s/hy4`（<upstream> 桥后端=同一免费池，**思考型**，max_tokens 要给足否则全被 reasoning 吃掉）
- 配额：每日配额与 hy4flashctrl/hy4flashdev-exp1/2 共享；CLI JSON `quota.percent` 可读（大批量前先读再拆分）；夜间 23:00–8:00 排队少
- 失效信号：403 `model [...] is not allowed for user type [personal_free_user]`；**CLI 403 时 exit 0、错误仅在 stderr、stdout 空**
- 探活：`GET /health`；`--live` 真调 1 次（免费）
- 坑：CLI 每调用注入 ~26k 系统提示 token（桥 API 仅 ~6k，批量走桥）；中文提示词写 UTF-8 文件再 `$(cat)`

## A2 GLM start-plan 体验池（✅ 窗口制）
- 形态：ZCode 模型池（Agent frontmatter 钉 `account:bigmodel-start-plan/GLM-5.4`，或 `CreateSession(model=...)`）
- 当前模型：GLM-5.4（2026-12-20 起 5.3-Flash 条目已从池消失，探针目标用现存条目）
- 候选：池条目动态，派发前必过三步 SOP（读 frontmatter → ListModels 查目录 → 1 分钟探针）
- 配额：工作日夜 23:00→09:00 3亿 token；周五 23:00→周一 09:00 5亿；**窗口外 ListModels 消失=正常不是故障**；窗口内仍可能拥塞（`user concurrency limit exceeded` / `Start Plan is busy`）
- 失效信号：`provider-not-found; selection=account:bigmodel-start-plan/...`
- 真源：skill `glm53-trial-quota-routing`

## A3 BigModel 闲时池（✅）
- 形态：ZCode 池 `account:bigmodel-offpeak-idle-plan/GLM-5.3` / `GLM-5.3-Flash`
- 用法：仅 OffPeakCreate（闲时任务），model 参数只收闲时白名单
- 配额：闲时段不计个人套餐额度；与体验池是**两个不同的池**，勿混

## A4 智谱清言 App 逆向通道（✅）
- 形态：App 登录态 + OpenAI 兼容网关；端点/签名/SSE 解析/坑表真源 skill `zhipu-qingyan-glm54-api`
- 当前模型：GLM-5.4（文本/深度思考/联网/视觉/多轮）
- 换模型：换请求体 model 名；配额受 App 账号权益约束
- 坑：协议为逆向所得，清言 App 升级可能失效；失效时降级 A1/B3

## B1 硅基流动 SiliconFlow（✅ 已接入并激活——2026-12-23 充值 10 元后复测）
- 入口：`https://api.siliconflow.cn/v1`（OpenAI 兼容）；模型清单 `GET /models`（92 个）
- 认证：key 存 `<home>\.config\wky\siliconflow_key.txt`（内联 provider_config.json `siliconflow` 条目）
- ZCode 接线：provider `siliconflow`（templateId=openai），modelOrder 6 模型，app-server 端到端探针 PASS（DeepSeek-V4.1-Flash / Hunyuan-MT-7B 双 PASS）
- **性能画像（2026-12-23 实测，"回复OK"探针）**：`deepseek-ai/DeepSeek-V4.1-Flash` 0.9s+55tok=**主力**；`Qwen/Qwen3-VL-8B-Instruct` 0.5s（视觉）；Hunyuan-MT-7B 2.8s；GLM-5.3 3.9s/220tok（thinking）；GLM-5.3-Flash 4.9s；DeepSeek-V4-Flash 5.9s
- **烧钱坑**：`Qwen/Qwen3.5-9B` 39.9s+单答 1602 tok 思考量（已剔出 modelOrder）；`Qwen/Qwen3-8B` 10.7s+350tok 同病
- 计费待核：余额读数 API 全废（/v1/user/info deprecated、/v1/user/balance 与 /v1/users/me 404），**哪些模型计费只能看控制台账单**；免费层清单以价格页 siliconflow.cn/pricing 为准（旧「9B 以下永久免费」情报已失效）
- 判别法边界：余额 0 时所有模型 402；每模型另有一次性微量体验额度（耗尽即 402）——「402=付费」只在有余额时成立
- 历史坑（2026-12-22）：余额 0+券未领期全模型 402，3 家体验量被探针耗掉；16 元券需控制台手动领（该账户改为直接充值激活）

## B2 魔搭 ModelScope API-Inference（候选，强推荐）
- 入口：`https://api-inference.modelscope.cn/v1`（OpenAI 兼容），注册即用，国内直连
- 免费形态：魔粒制（2026 改版，不再按 token）：每日登录 ~200 魔粒 + 绑定/完善资料 ~50-70；轻量模型 0.5/主流 1/旗舰 2 魔粒每次 → 约 270 次主流或 135 次旗舰/天；当天清零
- 模型池：40+（DeepSeek/Qwen 等）
- 失效信号：超限 429；不适合生产，适合白天补位与实验
- 接入待办：注册→领魔粒→探针→封装

## B3 智谱开放平台 GLM-Flash（候选）
- 入口：`https://open.bigmodel.cn`（OpenAI 兼容）
- 免费形态：GLM-Flash 系 0 元档 + 新户赠 2000万 token（赠金 30-90 天效期）；当前免费档型号**待探针确认**（2026 检索曾见 GLM-4.7-Flash 0 元）
- 备注：本机 zai-standard-api（Z.ai 按量付费）已配置 GLM-5.3-Flash/5.4，属同厂商付费口，非免费

## B4 火山引擎豆包（候选）
- 免费形态：安心体验模式每模型 50万 token；协作奖励计划每日 200万 token（覆盖豆包/千问/DeepSeek 全系）
- 接入待办：注册→开模型→探针→封装；国内直连

## B5 阿里百炼新户赠金（候选）
- 免费形态：新户 100万–1000万 token（部分永久/部分限时）；本机 `bl` CLI 已装（aliyun-main），ASR 走它即属此类
- 备注：bailian-token-plan 是订阅池（已付费包月），非免费，仅列作对照

## B6 腾讯混元云 API（候选，与 A1 同源不同口）
- 免费形态：新户 100万 token/年；hunyuan-lite 0 元档 2026 状态待核
- 优先用 A1（已有登录态），此口仅在需要官方 API 形态时接

## B7 OpenRouter 免费层（✅ 2026-12-22 接入，本地工作站实测）
- 入口：`https://openrouter.ai/api/v1`（OpenAI 兼容）；账户状态 `GET /api/v1/key`（`is_free_tier`/`usage` 可读）
- 认证：key 存 `<home>\.config\wky\openrouter_key.txt`（内联在 provider_config.json `openrouter` 条目）
- 当前模型：**`openrouter/free`（自动路由，首选）**——路由器自动挑不拥挤的免费模型（实测 200，5.4s，落到 nemotron-3.5-super-vl）
- 候选（2026-12-22 实测 19 个免费）：`z-ai/glm-5.3:free`、`google/gemma-4-31b-it:free`、`nvidia/nemotron-3-ultra-550b-a55b:free`、`nvidia/nemotron-3.5-super-vl:free`（免费视觉）、`particle-ai/particle-1:free`、`prime-intellect/intellect-4:free` 等，动态以 `/models` pricing=0 筛选
- 配额：20 RPM；**50 次/天**（未充值）/1000 次/天（充 $10 一次永久解锁）；UTC 0 点（北京 8 点）重置；失败请求也计数
- 失效信号：**指定 `:free` 模型常 429**——`limit_source: upstream_provider_shared_pool`（上游共享池拥挤，Retry-After ~5s）；**解法=换 `openrouter/free` 自动路由或稍后重试**，不是账户日限（账户日限另有 402/credits 报错）
- ZCode 接入：provider `openrouter`（templateId=openrouter，openai-chat-completions），ListModels 露 6 个免费模型；模板自动注入的 22 个付费模型已 `enabled:false` 禁用（未充值 key 调用会 402）；app-server `provider/testModelConnectivity` 端到端 PASS
- 坑：`/models` 全量清单 ~900KB，国内直连拉取慢，curl `-m 90` 起步；配置脚本 `add_openrouter_provider.py`（workspace，幂等可重跑——桌面端退出回写若吃掉条目就用它恢复）

## B8 Groq（候选，海外）
- 入口：`https://api.groq.com/openai/v1`（OpenAI 兼容）
- 配额：30 RPM / ~1000 次/天 / ~200k token/天（按模型略有差异）；超限 429；Whisper 音频单独更低限额
- 用途：开源模型极速推理补位；海外网络依赖

## C. OCR / ASR / TTS 档案要点
- C1 TurboOCR：本机 HTTP :19527，真源 skill `turboocr-local-api`；批量纯文字 OCR 前确认已启动；本机规则：本地批量 OCR 属禁跑项， TurboOCR 属例外工具但注意 CPU 限频
- C2 WPS 端侧 PP-OCR：模型已在用户目录，真源 skill `wps-ocr`；云端接口需会员不可脚本直调
- C3/C4 云端 OCR：硅基流动 PaddleOCR-VL-1.5/1.6（免费）、百度 AI Studio 文档解析（公测免费，商用版每月 2000 页免费额度）；手写/表格/公式比本地强，可补 B1
- C5 ASR：`bl speech recognize`（Qwen3-ASR-Flash ~30.6万秒免费额度、Fun-ASR-Flash 方言）；规则红线：**禁止静默回退本地 ASR**
- C6 Cloudflare Workers AI Whisper：10k Neurons/天免费，海外
- C7 edge-tts：免费草稿；正式配音走 Qwen3-TTS（MSI 本地，默认）

## 维护记录
- 2026-12-22 建档：A1-A4/C1/C2/C5/C7/C8 为本机实测在用；B1-B8 为 2026-12 全网调研候选（来源见 workspace 总览文档 Sources 节）；GitHub Models 移除（2026-07-30 停服）；hy3 移除（403 禁用）
- 2026-12-22 二轮：挖实额度放大规则并入 SKILL「额度放大」节（火山 T+1 等量返还/硅基手动领券/OpenRouter $10 解锁/魔搭签到）；网站端点档案拆出 references/websites.md；配置方案与排班见 workspace「免费通道配置方案_2026-12-22.md」
