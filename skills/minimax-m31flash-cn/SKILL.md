---
name: minimax-m31flash-cn
description: MiniMax M3.1-Flash 中国大陆接入与计费全链路（4 条端点、按量 1/4/0.1 元、优先档 1.5x、M Plan 三档订阅、effort 五档省钱法、订阅 Key 与按量 Key 区别、ZCode 双模板）。任务涉及「MiniMax / M3.1 / 海螺开放平台 / M Plan 订阅 / 用 MiniMax 跑 Claude Code / 给 ZCode 或 Zafiro 接 MiniMax」时加载，勿重复调研。
---

# MiniMax M3.1-Flash 国内接入与收费（2026-10-21 实测定型）

## 0. 一句话
国内直连 `api.minimaxi.com`（本机 4G 握手 0.18–0.37s，无需代理）；**Anthropic 兼容是官方推荐通道**；
按量 **¥1.00 输入 / ¥4.00 输出 / ¥0.10 缓存读** 每百万 tokens，长度不分区；优先档 ×1.5；
M Plan 订阅 Go/Explore/Build = 1x/3x/7.5x 额度，订阅 Key（`sk-cp-…`）与按量 Key（`sk-api-…`，126 字符）不通用。

## 1. 端点表（全部本机真实发过请求）
| 用途 | 端点（国内） | 鉴权 |
|---|---|---|
| OpenAI 兼容 | `POST https://api.minimaxi.com/v1/chat/completions` | `Authorization: Bearer <key>` |
| 模型列表 | `GET  https://api.minimaxi.com/v1/models` | 同上 |
| **Anthropic 兼容（推荐）** | `POST https://api.minimaxi.com/anthropic/v1/messages` | `x-api-key` + `anthropic-version: 2023-06-01` |
| 原生 | `POST https://api.minimaxi.com/v1/text/chatcompletion_v2` | Bearer；**错误藏在 HTTP200 的 `base_resp.status_code`** |
| 订阅额度 | `GET  https://api.minimaxi.com/v1/token_plan/remains` | Bearer |

国际站形状完全一致，只把域名换成 `api.minimax.io`。**国内站文档是 JS 壳抓不到正文，看 `platform.minimax.io/docs`**（参数相同）。

**M Plan 中国站是独立域（2026-10-31 发现）**：订阅 Key 管理页 `platform.minimax.cn/console/plan`，API 基址 `api.minimax.cn`（Anthropic 兼容 `https://api.minimax.cn/anthropic`），与 `minimaxi.com` 平台账号体系分离；`platform.minimaxi.com` 只管按量 Key。按量 key 在两域交叉均 401 时先怀疑 key 本身（见坑表 7）。

## 2. 价格（国内，元/百万 tokens）
- M3.1-Flash 标准：**1.00 / 4.00 / 0.10**；优先（`service_tier=priority`）：1.50 / 6.00 / 0.15
- M3 ≤512K：4.20/16.80/0.84（永久五折 2.10/8.40/0.42）；>512K 翻倍：8.40/33.60/1.68
- 缓存读 = 输入价 10%；自动前缀缓存（无 `cache_control`）
- M Plan：Go 1x（国际 $22/月，国内年缴约 ¥490）、Explore 3x（$55 / ¥1190 年）、Build 7.5x（$132 / ¥4690 年）；年付=付10送2；首月常驻 5 折
- 新用户：注册赠 ¥15 体验金 60 天（实名后另有代金券，限模型、常不可用于旗舰新模型）
- 限流：RPM 200 / TPM 10,000,000

## 3. 参数红线（M3.1-Flash）
- 上下文 1M，但**客户端建议按 512K(524288) 配**；max output 131072
- **思考恒开**：`thinking:{"type":"disabled"}` → 400（码 2013）
- `output_config.effort` ∈ `low/medium/high/xhigh/max`，**省略=max（最贵）**，`none` → 400
- `temperature/top_p/top_k/stop_sequences` **全被忽略**（固定 1 / 0.95）
- 多轮工具调用必须原样回填 thinking 块
- 输入：文本/图片(≤10MB)/视频(≤50MB, MP4/AVI/MOV/MKV)；输出仅文本
- Anthropic 兼容只支持 M3.1-Flash 与 M3

## 4. 省钱三招
1. 简单任务传 `effort=low/medium`（默认 max 会让思考 token 吃掉预算）
2. 长 system/文档放最前吃缓存（0.10 vs 1.00）
3. 不赶时间别开 priority（×1.5）

## 5. 选型规则
月按量消耗 <¥40 → 纯按量；¥40–120 → Go 年缴；¥120–400 → Explore（多出 H3 视频）；>¥400 → Build 或谈商务。
¥41 ≈ 41M 输入 或 10.25M 输出；M3.1-Flash 单价比 qwen3.8-flash 贵约 30%，比 qwen3.7-flash 便宜，比 M3 便宜约 3/4；
其真实价值 = 1M 上下文不涨价 + 原生视觉 + Agent/Coding 成功率。

## 6. 现成工具
`scripts/m31f.py`（纯 requests）：`probe()` 四通道体检、`chat()` OpenAI 兼容、`anthropic_chat()`（带 effort）、`native()`、`models()`、`cost(in,out,cached,priority)`、`key_from_env()`（读 `files/tool_output/minimax/.minimax_key`）。
运行：`import sys; sys.path.insert(0,".../scripts"); import m31f; m31f.probe()`。
（注意：key 文件按机器存放，换机不带——见坑表 9）

## 7. 坑表
1. 原生接口 HTTP200 里藏错误 → 必须看 `base_resp`
2. 订阅 Key 与按量 Key 互换 = 401；订阅超额直接拒，不自动转按量
3. M Plan 5h + 周双窗口，从首次使用起算，不累积不结转 → 突发任务撞墙
4. `service_tier` 文档自相矛盾（参数表说支持、脚注说 M3.1-Flash 不支持）→ 上优先档先小请求验证
5. 图片约 4.8 万 input tokens 起步，多图任务先估算
6. 汇率 7.1：国内 ¥1/¥4 比国际站 $0.15/$0.60 略便宜
7. **401 文案陷阱（2026-10-31）**：`login fail: Please carry the API secret key in the 'X-Api-Key' field` 对「缺 header」和「key 无效/被删/贴错」返回**完全相同** → 见此文案先怀疑 key 本身，用 `GET /v1/models`（Bearer）交叉验证：同 401 = key 死，200 = 通道/key 形状问题
8. **手机端复制陷阱（2026-10-31）**：手机浏览器控制台复制按钮可能报「复制失败，请重试」→ 截图转写可行（按换行拼接、去空格，注意 `l/I`、`0/O`），转写完必须 API 实测验证；按量 key 实测 126 字符
9. **换机陷阱（2026-10-31）**：key 文件按机器本地存放（如 `files/tool_output/minimax/.minimax_key`），换机不带；老 key 可能已被删/重置（401），直接去平台重新生成，别在旧 key 上耗
10. **ZCode 双模板（2026-10-31）**：内置模板 `minimax`（按量，`api.minimaxi.com/anthropic`，管理页 `platform.minimaxi.com/console/access?tab=api-keys`）与 `minimax-m-plan-cn`（订阅中国站，`api.minimax.cn/anthropic`，管理页 `platform.minimax.cn/console/plan`）。`MiniMax-M3.1-Flash-Preview` 仅订阅模板有且默认 disabled，需在个人配置 `providerModelRules` 里 `enabled:true`；按量模板的 M3.1-Flash 模板默认 enabled，无需任何 modelConfigRules

## 7bis. 真 Key 实测确认（2026-10-21，国内按量 Key `sk-api-…`）
- 四通道全 200；`/v1/models` 返回 9 个模型（M3.1-Flash/M3/M2.7/M2.5/M2.1/M2 及 highspeed）
- `reasoning_effort`（OpenAI 通道）与 `output_config.effort`（Anthropic 通道）都生效：low→~26、high→~60、**默认→~161 reasoning tokens**（差 6 倍，省钱第一杠杆）
- `thinking:{"type":"enabled","budget_tokens":N}` **被接受**（客户端 GLM 式写法安全）；`disabled` → 400（Anthropic 报 2013 文案 / OpenAI 报码 2012）
- `service_tier=priority` **两通道都 200**（文档脚注说不支持，实测可用；1.5x 计费无法自查）
- `max_tokens=131072` 接受；**max_tokens 含思考 token**，给小了只返回 thinking 不返回正文
- 视觉：1080×660 PNG → 仅 **954 input tokens**，3.4s，读数准确（不是三方说的 4.8 万）
- 工具调用 + tool_result 回填、Anthropic/OpenAI 双向流式（SSE 事件齐全）均通过
- 缓存：2491-token 长 system 第二次调用 **cached 2432（97.6%）**，输入成本降 87%；另有 ~174–197 tokens 内置系统提示恒命中
- 字段名：OpenAI `usage.prompt_tokens_details.cached_tokens` + `completion_tokens_details.reasoning_tokens`；Anthropic `usage.cache_read_input_tokens` + `output_tokens_details.thinking_tokens`
- Zafiro 落地：`settings/llm/saved_configs.json` 加了两条（anthropic-messages 优先 / openai-chat-completions 备选），`model_facts.json` 记 window=524288 max_output=131072；Key 存 `files/tool_output/minimax/.minimax_key`
- **ZCode 落地（2026-10-31 复验）**：`C:\Users\<user>\.zcode\v2\provider_config.json` 最小结构即可——`providerOrder:["minimax"]` + 一条 `providerRules`（templateId `minimax`、access.api-key、anthropic-messages baseUrl）+ 空 `modelConfigRules`；流式/工具调用/adaptive thinking 全通过，运行时 `testModelConnectivity` `{"success":true}`

## 8. 自更新要求（必须遵守）
每次用到本 skill 后，若发现下列任一情况，**立刻把新结论追加到"坑表"并在 §2/§3 就地修正**：
- 端点/路径/鉴权头变化，或新增通道（如 Responses API 国内是否可用）
- 价格、促销、免费额度、限流档位变化
- `effort` / `service_tier` / 缓存字段名在实测中与本文不一致
- M3.1-Flash 之外新增模型（M3.1-Pro 等）或权重开源后自托管方案
- Zafiro/ZCode 内落地遇到的问题（saved_configs 字段映射、thinking_level 传参失败等）
更新时在文末追加一行 `## 更新记录` 条目：`YYYY-MM-DD 变更摘要（来源）`。

## 9. 生图通道（2026-11-15 实测，本地工作站按量 key）

**两套端点两套模型名，互不通用（关键坑）**：

| 端点 | 模型名 | 状态 |
|---|---|---|
| `POST /v1/image_generation`（老） | `image-01`、`image-01-live` | 200 可用（旧模型，画质明显弱于 H3） |
| `POST /v1/images/generations`（新，OpenAI images 风格） | `MiniMax-H3-Image`、`MiniMax-H3-Image-Highspeed` | **200 可用（最新，推荐）** |

- 模型名必须带 `MiniMax-` 前缀；用 `H3-Image`/`image-02` 会 400 报错（报错文案会带出合法模型名清单，可当发现机制用）。
- `/v1/models` 列表**不含生图模型**（只有 9 个文本模型）——生图模型不可从 models 列表发现。
- 新端点参数：`prompt`/`size`（"1024x1024"、"4096x4096" 实测可用）/`n`/`image`（data URL 参考图，编辑用，实测单图可）；4K 14.6s 出图。
- **计费（按 token）**：1024²=4096 image output tokens、4096²=16384 tokens；图像输出价与国际站一致口径（$3.80/M → 1K≈$0.016≈¥0.11/张，4K 原价 ¥0.4522/张，**≥1660 万像素 5 折 ¥0.2261/张 至 2026-11-18**）。usage 里 `output_tokens_details.image_tokens` 可对账。
- 画质：H3-Image 明显优于 image-01（同 prompt：构图饱满、水珠/叶脉细节、商业摄影感）。
- **参考图编辑局限**：`image` 传单图"换苹果颜色"指令执行了，但**整个场景被重绘**（新增篮子/杯子），"其余保持不变"遵循度弱——关键编辑任务先小图验证，prompt 里显式"图1"引用并逐项列保留物。
- 开放权重、6 步蒸馏、最多 16 张参考图、2K/4K、无 negative prompt/steps/guidance 参数。
- 充值：国内按量直接可用（余额照扣，无 token_plan 订阅时 remains 接口报 2062）；M Plan（Explore 档以上）含图像/视频额度，仅月用量大才划算；Mage.space 三方 15 Gems≈$0.015/张 但需外币支付，摩擦大于差价。

## 更新记录
- 2026-10-21 首建并同日用真 Key 打通：四通道 200、effort 五档实测、cache 97.6%、priority 可用、视觉 954 tokens（本机实测）
- 2026-10-31 新增：坑表 7（401 文案对缺 header 与 key 无效返回相同）、坑表 8（手机复制失败→截图转写 126 字符）、坑表 9（换机 key 不带）、坑表 10（ZCode 双模板 minimax / minimax-m-plan-cn 与 M Plan 中国站独立域 api.minimax.cn）；ZCode 按量落地复验通过（本地工作站，流式+工具调用+adaptive thinking）（本机实测）
- 2026-11-15 新增 §9 生图通道：新端点 `/v1/images/generations` + `MiniMax-H3-Image`(Highspeed) 实测打通（老端点仅 image-01/-live）；计费 1K≈¥0.11、4K≈¥0.45（5 折至 11-18）；H3 画质显著优于 image-01；参考图编辑场景保持度弱（本机实测）
