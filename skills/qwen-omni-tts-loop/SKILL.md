---
name: qwen-omni-tts-loop
description: Use when building or debugging a local TTS voiceover pipeline that needs cloud quality review, self-iteration, bilingual Chinese-English broadcast/course dubbing, or resumable long-form audio generation; especially when qwen3.8-omni-flash is used as an ASR/judge and Qwen3-TTS as the local synthesizer.
---

# Qwen3.8-Omni × Local TTS 自迭代配音管线

## 核心思路

本地合成、云端审听、配置回流：

```
文本 → 本地 Qwen3-TTS 分段合成 → 拼接
     → qwen3.8-omni-flash 逐段 ASR + 整段评审 + 客观指标
     → 导演模型输出 JSON 调参补丁（音色/instruct/温度/分段/文本规范化）
     → 下一轮合成复测 → 保留最优配置
```

云端只做理解和评审，**不承担 TTS**，因此没有云端合成费用；本地 GPU 负责全部音频生成。

## 何时使用

- 需要中英混读的新闻播报、课程配音、课件旁白
- 长文本配音，任务可能中断，必须断点续跑
- 希望用评审结果自动改 prompt/音色/语速，而不是人工反复试听
- 已有本地 Qwen3-TTS，想用云端 Omni 做质量守门

## 已验证的调用事实（2026-10）

| 项 | 事实 |
|---|---|
| `qwen3.8-omni-flash` | **只出文本**；`modalities:["audio"]` 返回 400 |
| 音频入参 | 本地文件转 `data:audio/wav;base64,...`；传本地路径会报 URL invalid |
| 音频 token | 约 7 tokens/秒；21 秒约 142 tokens |
| thinking | 默认开启，评审会带 reasoning tokens；不影响结果但增加延迟 |
| 可用性 | 支持 WAV/MP3 等；单次长音频建议先转 16k mono 控制体积 |
| 本地 TTS | Qwen3-TTS 1.7B CustomVoice，9 音色，24k mono，显存约 4.6 GB |
| 本地速度 | RTX 3060 约 1–2 字/秒（不含 4–8 秒模型加载），长文本务必分段 |
| 原生响度 | 约 -21 ~ -27 LUFS，**成品必须 loudnorm 到 -16 LUFS / -1.5 dBTP** |

## 快速开始

```bash
cd <work-drive>:/AI/files/qwen_omni_tts

# 1) 本地批量合成（一次加载模型，逐段落盘，断点续跑）
/I/AI/Qwen3-TTS/venv/Scripts/python.exe local_tts_batch.py --manifest scripts/manifest_xxx.json

# 2) 云端审阅（逐段 ASR + 整段评审 + 客观指标 + 多样本对比）
python omni_review.py --trial-meta segments/<job>/*/trial_meta.json \
  --scenario news --ref scripts/xxx.txt --out eval/<job>_review.json

# 3) 导演调参（读审阅结果，输出 JSON 补丁）
python iterate.py auto --scenario news --text scripts/calib_news.txt --rounds 3

# 4) 最终生产（拼接 + loudnorm + MP3 + SRT + 成品验收）
python iterate.py final --scenario course --text scripts/course_full.txt
```

关键文件：`local_tts_batch.py`、`omni_review.py`、`iterate.py`、`config.json`、
`LESSONS.json`、`batch_state.json`、`PROGRESS.md`、`ITERATIONS.md`。

## 必须做的质量门

1. **ASR 回检**：逐段转写，比较参考文本；数字必须先做中文数字归一化，否则
   “2026→二零二六、312→三百一十二、18.5%→百分之十八点五”会被误判成错读（WER 可虚高到 19%）。
2. **句尾完整性**：ASR 转写可能偶发截断，不能只信一次；检查最后 6 个 token 是否命中，
   必要时重跑 ASR 或直接听尾段。
3. **客观指标**：响度、峰值、静音占比、中英混合语速；响度问题交给后期，不要拿去改 TTS 参数。
4. **评审只当弱信号**：LLM 绝对打分容易全给 5 分；多样本对比存在明显**首位偏置**
   （同一批音频正序/倒序会得出相反排名）。用拉丁方轮转只能缓解，不能根治。
   最终音色决策优先用“场景语言匹配 + 用户既有试听结论 + 独立评审”，不要盲信横向排名。
5. **成品复验**：loudnorm 后再跑一次 ASR/评审/响度检查，四项全过才算 PASS。

## 中英混读优化配方（2026-10-20 实测）

课程/长段中英混读，优先用 **Qwen3-TTS-1.7B-Base 的 x-vector-only 克隆**，不要只调 CustomVoice 的 instruct。

1. 下载 Base 权重：`models/Qwen3-TTS-12Hz-1.7B-Base`（ModelScope 约 4.3GB）。
2. 准备 7s 双语参考音：3.5s 英文 + 3.5s 中文，同一音色（可从现有合成片段拼）。
3. `create_voice_clone_prompt(ref_audio=(np_array, sr), x_vector_only_mode=True)`；
   只取说话人向量，避免英文参考把中文也带成英文腔。
4. **把最后一个英文句与中文旁白合并成一次生成**（`language="Auto"`），前面的英文句用 `language="English"`；
   让模型在句内完成语码转换，而不是两段独立音频拼接。
5. 每段裁掉首尾静音（各留 80ms），各段 RMS 对齐到 -20 dBFS，段间 250ms，最后 loudnorm 到 -16 LUFS / -1.5 dBTP。
6. 审阅：技术门（WER/响度/峰值/句尾）+ 相对排名；绝对分会在 3–5 漂移。

**为什么有效**：x-vector-only 只保留说话人身份，跨语言音色一致；合并段让韵律跨切换点连续；
裁剪去掉 Base 自带的 0.4–1.0s 段首 / 0.45–0.64s 段尾静音，避免 1–1.6s 假空档。

**不要**：CustomVoice 用 `language="Auto"` 生成“英文长句 + 中文尾巴”，中文会被英文音系带偏（实测 switch 1/2 分）。
**稳定备选**：CustomVoice Aiden + 按句分语言 + 表情化讲师 instruct（4.25/5，switch 4）。
**其他引擎**：CosyVoice3 zero 3.4/5、instruct2 2.8/5，均未超过 Qwen；Aiden 参考音在 CosyVoice f0 predictor 会触发卷积越界。

## 已踩坑

- **不要把 `qwen3.8-omni-flash` 当 TTS**：它只出文本；要云端语音得用 `-realtime` 变体，
  但本管线不需要。
- **不要传本地路径**：`input_audio.data` 必须是 data URL 或公网 URL；SDK `file://` 也能自动上传。
- **不要用一次 ASR 判定漏读**：曾出现同一段音频第一次转写截断、第二次完整；
  截断检查要结合多次采样或音频尾部能量。
- **语言边界指标必须先裁静音**：Base 每段自带 0.4–1.0s 段首静音，直接把静音算进 MFCC/F0
  会让“音色距离”假性变低（0.027），裁剪后才暴露真实差异（0.15）。
- **英文 WER 要处理序数/年代写法**：`Lecture Three`→ASR `Lecture 3`、`1970s`→`nineteen seventies`
  会让 WER 虚高到 6.7%，这是格式差异，不是错读。
- **评审绝对分不可靠**：同一音频多次评审可得 5/4/3；以技术门 + 多次均值 + 相对排名为准。
- **不要直接发布原始 WAV**：原生响度比播报标准低 5–11 dB，必须 loudnorm。
- **不要把长段塞给本地 TTS**：单段建议 ≤160–200 字；长段容易语速失控、切换生硬。
- **不要让评委同时听超过 3 个样本**：样本越多，排名越不可靠；3 个以内、每个 ≤30 秒最佳。
- **中断恢复**：每段 WAV + `batch_state.json` + `trial_meta.json` 三者同时落盘；
  审阅结果写 `eval/<job>_review.json`，重跑默认复用。

## 自迭代设计

- `LESSONS.json` 保存：文本规范化规则、音色画像、历史轮次与补丁。
- 导演只允许改 2 个维度/轮，便于归因；补丁必须通过安全校验（正则可编译、命中数合理、不大量删改原文）。
- 若某轮综合分下降，回滚到上一轮 `config.json` 并记录失败模式。
- 音色选择建议：
  - 英语为主课程：`Aiden`（英语母语感最好，中文也可用）
  - 中文为主新闻：`Uncle_Fu` / `Serena`（中文新闻腔更稳）
  - 需要同一音色贯穿中英：优先 `Aiden`，并把中文段落写短、语义完整
- instruct 五维度写法：音色/年龄、语速节奏、情感风格、用途场景、中英切换要求；
  可加专名音标（如 UNESCO /juːˈnɛskoʊ/）但不要指望完全覆盖。

## 测试场景基线（2026-10-19）

- 中英新闻 125 字：Serena 24.7s / Uncle_Fu 27.9s / Aiden 24.0s，ASR WER 0–1.2%
- 英语课程 228 字：Aiden 评审 4 分（最佳），Serena/Uncle_Fu 3 分
- 结论：课程配音用 Aiden；新闻可用 Aiden 做双语统一音色，Uncle_Fu 做纯中文备选
- 响度：原始 -21 ~ -27 LUFS；loudnorm 后目标 -16 LUFS
