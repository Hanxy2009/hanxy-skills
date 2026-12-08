---
name: minimax-h3-cloud-api
description: MiniMax H3 云端 API 数字人视频生成（metaso 中转，音频驱动口播，多段连贯拼接）。当需要用云端 API 生成数字人/口播/参考图驱动视频、或用户给出 mk- 开头 key / 提及 MiniMax H3 API / metaso 中转时使用。
metadata:
  tags: [minimax, h3, digital-human, video-generation, metaso, api, tts]
---

# MiniMax H3 云端 API 数字人管线

已实证：2026-10-02 冒烟任务全链路通过（上传→创建→轮询→下载→验收）。完整调研报告：`I:\AI\files\digital_human_work\交付物\云端H3_API接入调研与管线实证_2026-10-02.md`。可复用管线脚本：`I:\AI\files\digital_human_work\h3_cloud_60s\h3_cloud_pipeline.py`。

## 接入要点

- **中转（2 折推荐）**：base_url=`https://metaso.cn/api/minimax`，key `mk-` 开头（metaso.cn/minimax-h3 充值获取）。768P 0.09 元/s，2K 0.15 元/s；音频素材免费，图前 5 张/任务免费。
- **官方**：`https://api.minimaxi.com`（CN，≈0.50 元/s）/ `https://api.minimax.io`（国际，$0.08/s）。同一套 V2 规范。
- 三步调用：`POST {base}/v2/video_generation` → 轮询 `GET {base}/v2/query/video_generation/{task_id}` → 取 `task.content.url` 下载 mp4。
- 上传素材：`POST {base}/v1/files/upload`（multipart，purpose=`video_generation_input`）→ `mm_file://{file_id}` 引用，存 7 天。也可公开 URL 或 base64（body≤64MB）。

## 模型/参数铁律

- 数字人口播必须 `MiniMax-H3`（H3-Max **无参考音频**能力，不能音频驱动口型）。
- 时长 4–15s 整数；**60s 必须分段生成**；15s 实际 362 帧 ≈15.08s。
- r2va（参考图≤9+参考视频≤3+参考音频≤3，各 2–15s 且合计≤15s）与 i2va（首/尾帧）**互斥**——音频驱动口播不能同时用首尾帧锚定。
- prompt 必含一个非空 text；音频驱动写法：「角色说出：『<音频转写>』，口型与参考音频1严格同步，音色一致」。
- 输出：h264+AAC 原生音轨，24fps，768P 16:9 = 1344×768。

## 多段连贯配方（4×15s→60s / 3×10s→30s）

1. 讲稿按句界切段，**每段 ≤52 字**（Qwen3-TTS 语速 3.8–4.9 字/s 波动大，逐段 ffprobe 验 ≤14.95s）；duration = min(15, ceil(音频秒+0.2))。
2. 参考图人工筛过：**带乱码文字的图会把乱字带进视频**（Z-Image 素材常见）。
3. 全段共用同一组参考图 file_id；prompt 用 **H3-Context-IR 结构骨架**（见下）+ 逐字相同的场景/连续性前缀；每段开场/收束动作写进 prompt。
4. **场景一致性最强招（已实测边界近乎无缝）**：段 N 尾部 4.2s（`ffmpeg -sseof -4.2 -c copy`）上传后以 `role=reference_video` 传入段 N+1，prompt 写「参考视频1是上一镜头：完全延续场景/人物/服装/光线，衔接自然，不复制其语音」。输入视频按秒计费（768P 0.09 元/s），逐段链式生成（无法并行）。
5. 全部完成后 ffmpeg concat 重编码拼接（-crf 18）；切点跳变兜底 xfade 0.25s。

## 旁白场景短片配方（无口播，2026-10-04 实证 `I:\AI\files\teacher_li_case`）

- 结构：片头卡(3.5s) → N 个场景镜头 → 讨论卡(5.5s)；镜头 1 **纯 t2v 定角色**（外形/服装写得极具体），完成后抽 3 帧人工选 1 张作 `ref_li.jpg`，后续镜头 `reference_image(定妆帧) + reference_video(上一镜头尾部4.2s)` 双锚定，跨场景身份一致实测通过（校门→办公室→教室）。
- 跨场景连续性前缀改写为：「参考视频1是刚演完的上一镜头：完全延续人物形象/发型/服装/整体光线基调，衔接自然，不复制其语音；本镜头按描述切换场景」；无台词，不用 ContextIR。
- 镜头时长 = min(15, ceil(TTS 旁白+0.2))；每镜头旁白 adelay 300ms + 原生环境音 volume 0.25 amix，再统一 24fps/crf18 重编码 concat。
- **字幕大坑：libass 对长中文行不自动换行，直接溢出屏幕两端裁切**——必须手动预换行（≤22 字/行，优先标点后断，标点不得落行首），`fontsdir` 指向 C:/Windows/Fonts 用微软雅黑。
- 中途 402 余额不足：已生成 seg_*.mp4/tail_*.mp4 落盘 + 链式脚本「存在即跳过」逻辑，充值后重跑 `chain --yes` 无缝续跑，不重复花钱。
- 可复用脚本：`teacher_li_case.py`（stages: cards→tts→shot1→pick→chain→assemble→final，含 --upto 预览参数）。

## 切片库 + Duix 联动省费配方（2026-10-05 实证 `I:\AI\files\microlesson_work\ch1_dh`）

- **思路**：H3 只花钱生成「可复用手势切片」（8s/个，无台词、唇闭微笑、首尾中性姿态、参考图锁身份），口播配音全部用本地 Qwen3-TTS + 本地 Duix.Avatar lite 换口型（零云端费）。后续每节课只需 TTS + 本地 GPU。
- 切片约束：**Duix easy API 要求源视频 ≥8s、单人、≥720P**，切片统一定 8s；多切片拼一条源视频（首尾中性姿态保证切点干净）覆盖整段音频即可，一次 Duix 调用换口型整段。
- **性能优化：提交前把源视频裁到 音频长+0.3s**（-an 重编码 veryfast），Duix 只算有效长度。
- **Duix lite API 大坑：任务完成后即清除查询记录**（query 返回 10004「任务不存在」），progress 一直 None ≠ 未完成——**以 `D:\duix_avatar_data\face2face\temp\<code>-r.mp4` 产物出现为准**轮询。
- ⚠️ **音色统一的正确路线（2026-10-05 重大更正）：H3 音频驱动口播的输出音轨是模型重新合成的语音，不是参考音频透传——时轴非线性（起始偏移 0.1-0.6s、句间停顿结构不同），把参考 TTS 原声换回音轨必然音画不同步（互相关实测句中漂移 0.4-1s），线性 atempo/adelay 只能对齐起点和端点、句中仍有残差。要"音色统一 + 口型精确"只能：H3 切片只当形象素材（无台词），口播配音全部本地 TTS + Duix 换口型——输出时长=音频时长、口型内建同步（波形互相关偏移=0 实证）。`microlesson_work/ch1_dh` 的问候/目标/总结/告别全部 8 段已按此路线返工，全片响度 loudnorm I=-16:TP=-1.5 统一（实测 -16.2~-16.4）。**
- watchdog 坑：resource-watchdog 杀存活 >16min 的低占 python（脚本残留误判）——H3/Duix/TTS 批处理一律**每段一个短进程**（脚本加 `--seg` 参数，bash 循环逐段调用）。
- 清单/复用文档：`ch1_dh\切片库README.md`；管线：`ch1_dh\microlesson_dh.py`（stages: tts→h3→clips→duix→segs→assemble，duix/clips 支持 --seg）。

## H3-Context-IR（0.05 元/次，多镜头一致性利器）

`POST /v2/h3_context_ir`（content 数组与生成接口同构，不含 reference_audio 也可）→ 轮询 query → `content.prompt` 取结构化提示词。返回含 `subject_definitions`（从参考图锁身份）、`summary`、`retention_analysis`（一致性保持分析）、`detailed_description`（逐镜头 + `<d>[中文台词]</d>` 台词约定）、`overall_soundscape`。
**坑：它会自己改写台词**——不能整段直用。正确姿势：保留其 `subject_definitions`+镜头动作描述+`<d>[Chinese]...</d>` 格式，替换成实际 TTS 台词文本，再补「口型与参考音频1严格同步」指令。
其余平台功能：768P→2K 再生成（`POST /v2/regeneration`，metaso 0.06 元/s）；`prompt_expansion_mode` 仅 H3-Max；callback_url 需公网回调。

## 踩坑速查

- metaso 上传接口挂在主站域名路径下；`api.metaso.cn` 已不解析（DNS 无记录）。
- key 无效排查：官方端点对 mk- key 返回 1004 属预期（key 不通用），必须打对应平台 base_url。
- 鉴权探测免费法：GET 查询接口打不存在的 task_id，返回业务错误（非 401）即鉴权通过。
- 未知余额先跑最小冒烟（4s≈0.36 元）再放量；create 前打印预估费用等确认。
- 本地对比基线：ComfyUI H3 5s/480P≈14min 且 --novram 才稳；云端 5s/768P≈2min。分工=云端量产、本地兜底（无 15s 段限制、零 API 费）。

## 实证战绩

- 2026-10-02 冒烟 5s：全链路通，身份/场景/手势一致。
- 2026-10-02 二轮 30s 成片（`h3_cloud_30s.mp4`，29.02s=9.43+10.12+9.43）：参考图+ContextIR骨架+参考视频链式锚定，**两处边界帧书架逐本一致、手位延续**；花费 ≈3.34 元（输出 2.52+参考视频输入 0.76+ContextIR 0.05），逐段链式总耗时 ≈8 分钟。脚本 `h3_cloud_30s.py`（stages: tts→upload→cir→chain→assemble）。

## 复跑

```bash
cd I:\AI\files\digital_human_work\h3_cloud_60s
python h3_cloud_30s.py all   # 30s 三段（cir 失败自动回退自写模板）
python h3_cloud_pipeline.py all   # 60s 四段
# create/chain 无 --yes 会显示预估费用并等确认
```
