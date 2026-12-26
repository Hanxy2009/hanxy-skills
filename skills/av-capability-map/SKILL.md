---
name: av-capability-map
description: Use when 任务涉及剪辑/生成/配音/配乐/看视频/音频精修/教学短视频/数字人，需要为音视频子任务选对工具与管线时；也用于判断活该在 本地工作站、MSI 机还是云 API 上跑
---

# 音视频能力路由（对标 Opus 5.5 级 agent 全链路）

## Overview
音视频活先路由后动手。三地分工：**本地工作站**（8GB 内存/核显）只做编排、轻量 ffmpeg 剪辑、云端 API 调用，**禁止本地 ASR/whisper、本地 LLM/TTS、批量渲染等高算力任务**（2026-12-16 硬规则，见 `AGENTS.md`「本地工作站本地高算力禁令与云端卸载」）；**MSI 机**（3060 12GB，经 `msi_heavytask.py` + 电源策略）跑蒸馏生成模型与本地大算力任务；**云 API** 是视频生成、ASR 与重活的默认主通道。手眼通道分工见 `agent-hand-eye`，看本地视频用 `video-understanding`。ASR/语音转写统一云端：`bl speech recognize --url <本地音频路径> --model fun-asr`（长音频/多说话人加 `--diarization`；≤5min 低延迟 `qwen3-asr-flash` / `qwen-audio-3.0-asr-flash`）。

## 任务 → 工具路由表

| 要做什么 | 首选 | 备选/说明 |
|---|---|---|
| 看懂/总结本地视频 | skill `video-understanding`（档案法=骨架+唯一时间事实源；本地工作站上转写走云端 `bl speech recognize`，不跑本地 whisper） | 视觉增量加 API 点位（2026-11-26 定版）：出题细读=qwen3-vl-plus 帧列表（1元/M、Batch半价、100万token免费）、成片审片=豆包 fps2-5（80K token顶）、免费兜底=GLM-4.6V-Flash；API 时间戳只做段内相对定位（Qwen #1761 bug），绝对锚归云端 ASR 逐句时间戳/ffprobe |
| 声纹/语音识别（ASR） | 百炼 `bl speech recognize`（`fun-asr` 异步 / `qwen3-asr-flash` 等同步） | **本地工作站禁止本地 whisper/FunASR**；长音频 + `--diarization`；短文件用 Flash；专名用 `--context`/`--vocabulary` |
| 按文本/说话人剪视频 | **FunClip**（CPU 可跑，funasr>=1.4.9 单独 venv，仅 MSI/GPU 或用户批准例外；本地工作站 禁用本地 FunASR） | 教学录课切片首选；本地工作站 上先用云端 ASR 出文本/时间戳再剪 |
| 主题→成片全自动（脚本/配音/素材/字幕/BGM） | **MoneyPrinterTurbo**（官方 Agent Skill 可直接挂载；`pip install mpt` 或 Windows 一键包） | 路径勿含中文空格；Edge TTS 免 Key |
| 程序化剪片/QC 闭环 | 插件 video-agent-kit（37 MCP 工具） | DAVinci Resolve 走其 14 个 skill |
| 音频可视化精修/导出 | 插件 **soundcraft**（23 MCP 工具：open_editor→import_audio→execute/batch→bounce_mix→save_session） | 先 `open_editor`；或 `/soundcraft:open` |
| 混音自动化（DAW 级） | reaper MCP | 门槛高，简单活用 soundcraft |
| 配音 TTS | Qwen3-TTS 主力 / GPT-SoVITS（AA 音色已训） | edge-tts 仅草稿 |
| BGM/歌曲自产 | BGM/loop=**ACE-Step 1.5 XL**（MSI 本地，MIT）；歌曲=**StepAudio 3 Music API**（16元/输出音频h≈0.5-0.9元/首，11-23 转正式计费，时长 1-3min 不可控，新增 music_cover 翻唱/vocal_to_music 干声配乐）；器乐分轨=Mureka O3（≈$0.045/首） | 关注哨：ACE-Step 2.5 开源、`stepaudio-3-music` model_id 转正；封装必加按秒计费日志+max_tokens 上限 |
| 文生视频/图生视频 | 分层路由（2026-11-26 定版）：L0 草稿=CogVideoX-Flash（免费）；L1 批量=wan2.6-flash 无声（0.15元/s）/H3-Lite 有声（0.16）；L2 成片=wan3.0 720p（0.6元/s 7折）/Seedance 2.5 flash（0.99）；L3 控制=Kling 4.0；口播=videoretalk（0.08元/s、免费1800s）→H3 metaso（≈0.09）→s2v | 复用 bailian-gen 骨架；教育成片≈4.8-9 元/分钟；11 月核实无新旗舰（Wan3.5/Seedance3.0/Kling4.5/H3.5/CogVideoX-4/HV2.0 均不存在），变动=降价补档 |
| 本地生成（确需时） | MSI 跑 Wan2.2 TI2V-5B **蒸馏量化版**（LightX2V 类） | 原版 5B 需 24GB，12GB 跑不动原版 |
| 数字人口播 | Wan2.2-S2V（音频驱动）/ Animate（角色替换） | 先云 API 验证价值再上 MSI |
| 教学示意图 | excalidraw（已装） | 位图后期装 photocraft（23MB，同手动安装法） |
| 长文档校对/设计代码生成（V5 终判 2026-12-07） | **MiniMax-M4**：教材↔题库校对 ✅放行（探针 10/10，¥1.6/本）；审片候选 ✅（帧模式 2/2+0幻觉+细粒度超 vl-plus）；设计生成**限单焦点任务**（Logo/单场景 SVG/组件页，盲评胜氖 26:9、32:30）；**多篇章大页面单轮不可达**（三档 effort thinking 均吃满 100-120k 预算 0 交付）→ 走 `longtask-m4` agentic 多轮 | 硬约束：强制思考(关=400)/长生成必 stream:true(非流式 660s 被网关掐)/thinking 量随任务复杂度暴涨(effort 降档救不了复杂任务，须拆小任务书或走多轮)/核 stop_reason=end_turn 防静默失败/慢(单发 6-19min)；禁裁决禁即时审查；官方 API `api.minimaxi.com/anthropic`，¥5/¥20/缓存¥0.3 每百万 |
| 视觉初审（图，V5 候选） | gemini-4-hydrogen（待探针） | 兜底 GLM-4.6V-Flash；<upstream> 性价比 key（本地工作站 在 bench/<upstream>_key_性价比.txt，67 模型含 gemini-4 全家族） |

## 装插件/开源项目的坑
- 市场插件 CLI `plugins install` 静默空转 → 手动落盘法见 `zcode-plugins-workflows`（soundcraft 2026-11-11 二次验证：下载→sha256→剥前缀解压→登记→enabled→冒烟 `node dist/server.mjs` initialize+tools/list）
- 插件冒烟测试脚本：`<home>\.zcode\skills\zcode-plugins-workflows\scripts\plugin-mcp-smoke.mjs`（通用版，传 server.mjs 路径即可）
- 会话中途装的插件重启会话才挂载
- 测试残留：Windows 下 Node 子进程 kill 不彻底，收尾用 PowerShell `Stop-Process` 过滤 CommandLine 核查

## 长程成片流水线（对标 Opus 5.5 的形态）
选题→脚本（LLM）→分镜预筛（决策模型：哪些镜头值得旗舰档）→并行生成（视频分层 API + TTS + BGM）→自动 QC（视觉审片=豆包 fps2-5 查花屏/字幕/遮挡 + 音频审听=omni+librosa 双路，不合格预算内重生成≤2次）→拼装（ffmpeg/videoretalk）→交付。用户只在脚本与成片两节点确认；跑批/并行用 workflow（点名才建）。每任务记 jsonl 成本账本。

## 决策三问（动手前）
1. 活在哪家跑？生成→云 API；训练/本地推理→MSI（守电源策略）；其余→本地工作站。
2. 已有工具覆盖吗？先查上表与 `agent-hand-eye`，不重复造轮子。
3. 产出给谁？教育内容守 16:9/大字号/可编辑；发布类守平台画幅（9:16 等）。

## 实测固化（2026-11-26 Phase 1，本地工作站端到端通过）

**口播数字人链（TTS→形象图→i2v→videoretalk→vl 审片，≈¥1-2.2/5s）**：
- videoretalk API：`POST dashscope.aliyuncs.com/api/v1/services/aigc/image2video/video-synthesis`（header `X-DashScope-Async: enable`）→ 轮询 `GET /api/v1/tasks/{id}`；input=**video_url（人物视频非图片，2-120s/≤300MB）+audio_url（2-120s/≤30MB）**，取短截断；限并发 1；¥0.08/秒。可复用脚本 `scripts/videoretalk_run.py`（含 getPolicy 上传本地音频→oss:// 流程）。
- **坑**：①OpenAI 兼容模式**不认 oss:// URL**（400），oss:// 只能配 DashScope 原生端点+`X-DashScope-OssResourceResolve: enable` 头；②本地文件喂 vl 模型最省事走 `bl vision describe --video 本地路径`（CLI 自动上传）；③wan2.6-i2v-flash 默认**带音轨**（疑按有声档 0.3 元/s 计，无声参数待查）；④视频输出默认带"AI生成"水印（`bl config set --key watermark --value false` 可关）；⑤生图比例不由 prompt 里的"16:9"约束（i2v 跟随图片比例出方片），要画幅先约束生图尺寸参数；⑥`bl speech synthesize` 必带 `--voice`，且音色必须与 `--model` 匹配（longanlingxin 属 qwen-audio-3.0-tts-plus，配 cosyvoice-v3-flash 会 400 Invalid voice）。

**qwen3-vl-plus 视频理解实测锚点（审片/定位点位）**：
- URL 直传模式时间戳**精确**（40s 三页片：0-10/10-25/25-39 vs 真值 25-40 末页差 1s；Qwen3-VL #1761 时间戳坑仅限帧列表模式）；标题 OCR 全对。
- token 烧量：**40s≈2.4 万 video_tokens（≈594 tok/s）**；5s 片≈3.1k；审片单价 ≈¥0.005/次（1元/M入+10元/M出）→ 45min 录课全片直传≈¥1.6-4.8，**视觉密集段抽帧送审（0.4-0.8 元/课）仍是省费主路径**。
- 审片实测价值：当场抓到 i2v 幻觉板书（勾股定理标注与图形矛盾）——生成类视频定稿前必过 vl 审片（检查项：花屏/黑帧/人物一致性/字幕与板书文字正确性/水印）。
- 可复用脚本 `scripts/vl_probe.py`（URL 直传、打印 usage 与成本估算）。
