---
name: "video-understanding"
description: "让 agent 理解本地视频（长视频适用，无需本地 LLM/无需多模态 API key）。把视频转成结构化『视频档案』：ffprobe 元数据 + faster-whisper 带时间戳转写 + 关键帧联系表 + 按需全分辨率回帧，agent 阅读档案即可回答视频内容、生成摘要、定位时间戳。当用户要求看懂/分析/总结/审阅本地视频文件，或基于视频出题、写报告时调用。"
---

# 视频理解（长视频档案方案）

核心思路：**不把视频塞给任何大模型**。ASR + ffmpeg + PIL 都是传统工具，语义理解由 agent 自身完成——先读转写文本（主干），再读联系表图（视觉概览），需要细节时按时间戳回取全分辨率帧（定点深挖）。已验证 ZCode 可直接用 Read 工具读图。

> **⚠️ 本地工作站平台硬规则（2026-12-16 新增）**：本地工作站（8GB 内存/无独显）**禁止本地运行 faster-whisper / whisper.cpp / FunASR 等任何本地 ASR**（会爆内存、夜间噪音大、甚至拖垮 ZCode）。本地工作站上转写一律改用云端：`bl speech recognize --url <本地音频/视频路径> --model fun-asr`（长音频/多说话人；加 `--diarization --speaker-count N`）或短音频 `--model qwen3-asr-flash` / `qwen-audio-3.0-asr-flash`（本地路径 CLI 会自动上传）。下方 `analyze_video.py` 的本地转写步骤只允许在 MSI/有 GPU 的机器或用户明确批准的例外下使用；WU 上改为「云端 ASR 出带时间戳转写 + ffmpeg 抽帧联系表」拼装档案。详见全局规则 `AGENTS.md`「本地工作站本地高算力禁令与云端卸载」。

## 触发条件

- 用户给出本地视频路径，要求理解、总结、分析、审阅、找某个画面/语句
- 要求基于视频内容出练习题、写报告、做知识卡片（配合 exercise-ppt-generator 等）
- 长视频（30 分钟~2 小时+）同样适用：转写约 20x 实时，视觉靠分层抽帧压缩

## 环境约定（MSI/有 I: 盘 GPU 机的环境；本地工作站禁止本地 whisper，转写走云端 `bl speech recognize`）

| 组件 | 位置 | 说明 |
|---|---|---|
| Python | `I:\AI\Environment\miniconda3\envs\ai-main\python.exe` | **必须用它**（Py3.10，与 whisper-libs 的 cp310 匹配） |
| ffmpeg/ffprobe | `I:\AI\Environment\tools\ffmpeg\bin\` | 不在 PATH，脚本内已用绝对路径 |
| faster-whisper 库 | `I:\AI\files\whisper-libs\` | 便携 site-packages，脚本自动 sys.path 注入 |
| whisper 模型 | `I:\AI\files\whisper-models\` | 已有 small；medium/large-v3 首次运行自动下载（走 hf-mirror） |
| FunASR 中文模型 | `I:\AI\funasr\` | paraformer-large/vad/ct-punc 三件套已下载（引擎桩未启用） |

脚本源目录：`I:\AI\files\video_understanding\scripts\`（本 skill 的 `scripts/` 是同步副本，改动请两边同步或以工作区为准）。

## 核心流程

### 一键全链路（推荐）

```bash
cd /i/AI/files/video_understanding/scripts
"<data-drive>:/AI/Environment/miniconda3/envs/ai-main/python.exe" analyze_video.py "<视频路径>"
# 常用变体:
#   --skip-transcribe          无音轨/已有转写时跳过
#   --model medium             转写质量不够时升级（速度约降一半）
#   --language en              强制语言，避免误检测
#   --interval 45 --max-frames 300   长视频放宽抽帧密度
# 单实例锁: 同一输出目录禁止并发分析（.analyze.lock 按输出目录加锁，
#   重复启动会拒绝并报锁持有者 PID；见文末"多实例并发坑"）
```

产物在 `<视频名>_dossier/` 目录：

```
probe.json          元数据 + 场景切换时间
transcript.json/.srt 带时间戳转写（简体偏置）
thumbs/             关键帧缩略图（480px，烧录 MM:SS 水印）
sheets/sheet_NN.jpg 联系表大图（每张 4x5=20 帧）
frames_index.json   关键帧时间与联系表索引
dossier.md          ★ 视频档案 —— agent 从这里开始阅读
```

### agent 阅读与深挖（关键）

1. 先 Read `dossier.md`（转写全文 + 元数据 + 联系表索引，1 小时视频约 1-2 万字，可直接全读）
2. 再 Read 各张 `sheets/sheet_NN.jpg`（3 张图覆盖 15 分钟；时间戳水印用于与转写互相对照）
3. 转写与画面互相纠错：ASR 同音字错误、章节编号听错，靠联系表画面修正
4. 需要看清密集图表/小字时，按时间戳回取全分辨率帧，然后 Read：

```bash
"<data-drive>:/AI/Environment/miniconda3/envs/ai-main/python.exe" extract_frames.py "<视频>" --at "578,00:12:30"
# 输出 <dossier>/frames_at/at_HH-MM-SS.jpg（1920x1080 原分辨率，带时间戳角标）
```

## 长视频策略（>30 分钟）

- **转写是主干**：RTX 3060 上 small 模型约 16-20x 实时（1 小时视频约 3-4 分钟）
- **视觉分层**：场景切换点为主、均匀采样补空隙（`--interval` 控制最大空隙），关键帧总数超 `--max-frames`（默认 240）时自适应重采样 → 2 小时视频最多 12 张联系表
- **按需回帧**：不预读全部高清帧，先档案粗读、后定点细读，控制上下文消耗
- 无音轨视频（如纯演示录屏）加 `--skip-transcribe`，只走视觉路径

## 已知坑位（实测）

- **Python 版本**：whisper-libs 是 cp310，用系统 Python311 会直接 import 失败；必须 ai-main
- **繁体输出**：whisper 中文默认吐繁体，脚本已用 `initial_prompt="以下是普通话的简体中文内容。"` 偏置简体（实测有效）
- **ASR 同音错别字**：small 模型转写有同音字错误（如"句型→巨型"、"交际→交集"），属正常现象，读档案时按上下文理解，别照抄进正式产物；重要内容回取帧看画面原文
- **PPT 类视频场景检测偏少**：静态幻灯片切换少，靠 `--interval` 补均匀采样（默认 30s 一帧兜底）
- **大文件（>2GB）**：音频提取可加 `-hwaccel cuda`（参考 stt-dual-engine-dev skill），15 分钟内视频无需
- **TurboOCR 精读**：联系表上的小字看不清且回帧仍不够时，可对回取帧调 TurboOCR HTTP 服务（`http://127.0.0.1:19527`，见 turboocr-local-api skill）；本链路默认不用
- **extract_frames.py 偶发 mjpeg 报错**（2026-10-05 实测）：部分视频回帧报 "Non full-range YUV is non-standard, set strict_std_compliance…"（mjpeg 编码器色域问题，批量时中途才炸，前面时间点已出的帧保留）。绕过=直接用 ffmpeg 抽 PNG：`ffmpeg -v error -ss <秒> -i <视频> -frames:v 1 -y out.png`（PNG 是 RGB 无此问题）
- **--at 时间别超视频总长**：时间点（秒）超过视频时长会直接 RuntimeError 抽帧失败；换算时先 ffprobe 确认时长
- **外语/双语授课视频**：转写里英文单词噪声极大（同音、连读误写，如"海獭→海塔""meal kits→Milkase""forbidding→verbiting"），正式提取知识点时**必须按转写时间戳回帧核对屏上原文**，并建 ASR 校正表随产物归档
- **升级 large-v3 的三个坑**（2026-10-05 实测，RTX 3060 12GB）：
  1. 首跑下载会走 hf.co 的 **xet 协议报 401**（hf-mirror 代理不了 cas-server.xethub.hf.co）→ 预下载时加 `HF_ENDPOINT=https://hf-mirror.com HF_HUB_DISABLE_XET=1`，且模型会落到 `<home>\.cache\huggingface` 而非 WHISPER_MODEL_ROOT，**下载完手动 mv 到 whisper-models 目录**，跑批时加 `HF_HUB_OFFLINE=1`
  2. 速度 **8.7-12.7x 实时**（small 的 22x 降一半多），英文术语识别明显更好（forbidding/can't resist/runway 等实测从 0 命中到命中），但同音字错（海獭→海棠）依旧——回帧核对不可省
  3. 桌面常态占用 ~8GB 显存时 large-v3 勉强塞进 11.7/12GB 能跑；若 OOM 再降 medium
- **与 resource-watchdog 的冲突**（2026-10-05 事故）：长跑转写管线 python（GPU 推理时 CPU 空闲）会被 watchdog 判为"脚本残留"（孤儿+空闲+无socket，存活≥15min）直接清掉，批量任务无声死亡（退出码15）。**长批量前**把 `python.exe`/`ffmpeg.exe` 临时写进 `resource-watchdog/configs/keep.txt` 并重启 watchdog（改名单须重启生效），完毕后恢复名单再重启

## 🚨 多实例并发坑（2026-09-27 实战，已内置防护）

**事故**：批量分析 6 个视频时，后台任务被误启动多次/被 TaskStop 后 Windows 下 **bash 子进程树没死透**——僵尸 bash 循环继续推进，各自拉起 python/ffmpeg，最多 5 条管线并发写**同一输出目录**。后果：CPU 100%（ffmpeg 场景检测是纯 CPU 重活，多条并发直接打满，GPU 反而互相挤占降到 20% 以下）、转写/抽帧输出互相覆盖。

**防护（已内置，无需手动）**：`analyze_video.py` 现以输出目录为键加锁（`<out>/.analyze.lock`，内容=持有者 PID）。同目录第二个实例会直接拒绝启动并提示锁持有者 PID；持有者进程已死的过期锁自动清除。

**清障配方（发现并发时按序执行）**：
```powershell
# 1) 杀僵尸 bash 循环（TaskStop 只停外壳时必须做）
Get-CimInstance Win32_Process -Filter "Name='bash.exe'" |
  Where-Object { $_.CommandLine -match 'run_all|analyze_video' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force }

# 2) 杀管线 python 及 ffmpeg 子进程
Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
  Where-Object { $_.CommandLine -match 'video_understanding' } |
  ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
Get-Process ffmpeg -ErrorAction SilentlyContinue | Stop-Process -Force

# 3) 验证只剩单实例，再看 GPU/CPU
nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader
(Get-CimInstance Win32_Processor).LoadPercentage
```
- 被污染的输出目录（被 ≥2 条管线写过的）必须 **rm -rf 删除重来**，部分产物不可信
- 批量多视频用 bash 循环时给脚本加锁文件守卫（存在即退出）；且**一次只启动一个后台任务**
- 判断"转写是否走 GPU"看 `transcribe.py` 输出行的 `实时倍数`（本机 RTX 3060 small 约 16-20x）；GPU 低+CPU 满 ≠ 配置错，先查是否多实例并发

## 运动视频增强路径（2026-09-20 实战验证）

对比赛/动作类视频（运动会、球赛、舞蹈），在标准流程之上加两条量化曲线，与画面互证定位高潮：

```bash
cd /i/AI/files/video_understanding/scripts
PY="<data-drive>:/AI/Environment/miniconda3/envs/ai-main/python.exe"
"$PY" motion_analyze.py "<视频>" --out "<dossier目录>"    # 光流运动强度+音频RMS双曲线
"$PY" detect_persons.py "<视频>" --out "<dossier目录>"    # RT-DETR 人数/位置（权重走hf-mirror）
```

- 产物：`motion_audio.json`/`curves.png`（每秒运动分+音频分+峰值）、`persons.json`（逐帧人数/位置）
- 用法：峰值时刻 `--at` 回全分辨率帧；**最高峰窗口做"微相册"**（0.3s/帧拼横条）做动作阶段分解
- 抽帧密度要调高：运动视频场景切换少（镜头跟拍），`--interval 3`（约每秒0.33帧）兜底，别用默认 30s
- 坑：**librosa/soundfile 读不了 mp4 容器里的 AAC**——motion_analyze 已内置 ffmpeg 先抽 wav；RT-DETR 首跑自动经 HF_ENDPOINT 镜像下载权重（PekingU/rtdetr_r50vd，CUDA 推理 385 帧约 1 分钟）
- 实战案例：`I:\AI\files\video_understanding\dossiers\sports_163119\运动视频理解报告.md`（77 秒 4K 运动会视频，转写抓到"抽筋"事件、曲线定位 54-57s 冲刺高潮、OCR 读出班级横幅与号码布）

## 批量视频→知识库工作流（2026-09-27 实战，12 集水族系列）

大量同系列视频要"分析并沉淀成知识库"时的标准打法：

```bash
# 1) 写清单（每行: 输出子目录名 \t 视频路径），⚠️ 路径必须写 <data-drive>:/盘符形式，不能写 /<data-drive>:/（MSYS 前缀 Python 不识别，整批秒 FAIL）
cd /i/AI/files/video_understanding/scripts
"<data-drive>:/AI/Environment/miniconda3/envs/ai-main/python.exe" batch_analyze.py <清单文件>   # 建议后台跑
```

- **边跑边读**：批量任务后台运行，agent 同步逐个 Read 已完成的 `dossier.md`（转写是主干），批量结束前通常已读完大半，墙钟时间近乎减半。
- **简体偏置会部分失效**：`initial_prompt` 简体偏置并非对每个视频都生效（实测 12 集里 4 集输出整段繁体）。写正式产物时统一转简体，并按同音字建校正表（如 安→氨、绿材→滤材、沉默→沉木、早→藻、刚→缸），校正表放进知识库 README 供后人读原始转写。
- **知识库产物范式**（案例 `I:\AI\files\aquarium_knowledge_base\`）：README（来源+数据可靠性声明+ASR校正表+视频清单）、INDEX（问题→知识点→文件+时间戳，agent 入口）、按主题拆分的知识文件（每条知识点带 `[视频ID@时间戳]` 溯源）、dossiers_index（原始档案位置+回帧方法）。
- 讲解类（PPT/图表）视频转写密度高，联系表 1-2 张够用；知识点提取以转写为主，画面用于互证图表。

## 云端多模态适配器（预留，未启用）

见 `adapters/README.md`。将来若配置 GLM-4V-Flash（免费）/豆包/通义等 key，可在档案基础上批量精读关键帧，进一步降低 agent 上下文消耗；当前零成本路径已够用。

## 完整案例

`example/dossier_英语教学法流派简介视频.md` —— 15.4 分钟中文授课视频（10 种教学法 + 9 道真题）的档案实例：72 秒完成全链路（转写 16x 实时、46 关键帧→3 张联系表），agent 据此可直接回答"第 5 题答案是什么/旁轴讲到认知法是几点几分"等问题。
