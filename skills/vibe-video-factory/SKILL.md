---
name: vibe-video-factory
description: Use when 要用 agent+代码驱动做「节拍对齐动效视频」——BGM→beat grid→镜头表→Remotion 渲染→审片闭环（VibeMotion 同类工作流的本机落地版）；触发词：动效视频、节拍卡点视频、vibemotion、remotion 出片、宣传片动效
---

# Vibe Video Factory：代码驱动节拍动效出片（2026-11-28 落地版）

## Overview
对标「Antigravity+Gemini4 VibeMotion」工作流的本机实现：**渲染引擎=Remotion（已装，非云生成）**，听感理解=<upstream> gemini-4 系（音频全模态实测通），拼装/审片沿用 av-capability-map 路由。一套源码 + N 份 JSON = N 条批量视频。**先读本 skill 再动手，勿重复调研。**

## 环境事实（2026-11-28 实测，本地工作站）
- Remotion：`remotion@4.0.547 + @remotion/cli` 装于工作区 `remotion-proj/`（`npx --prefix <dir> remotion render`）；全局 `@remotion/mcp@4.0.484` 已挂但**只有 `remotion-documentation` 一个查询工具**，渲染走 CLI
- ffmpeg 9.0.2 / Node v26.13 / yt-dlp（`python -m yt_dlp`，pip 清华源装，PATH 无 shim）
- **<upstream> Gemini 4 通达性（性价比分组 key 独有，其余 4 组无 gemini）**：

| 模型 | 文本 | 音频 | 图像 | 延迟 | 注入量 |
|---|---|---|---|---|---|
| gemini-4-argon | ✅ | ✅ BPM 准+音色细节 | ✅ | 慢(8-84s) | ~7.7K |
| gemini-4-carbon | ✅ | ✅ BPM 准 | ✅ | 中 | ~7.8K |
| **gemini-4-hydrogen** | ✅ | ✅ BPM 准 | ✅ | **最快 4-9s** | 文本~8.2K/音频 413 |
| gemini-4-neon | ✅ | ⚠️ 音频易 reasoning 顶格空 content | ✅ | 5-29s | ~7.7K |

- key：`<home>\.zcode\workspace\1794409783392-9999bcbb-3834-428d-a24b-e0520a9ce4c4\bench\<upstream>_key_性价比.txt`；端点 `https://<upstream>.com/v1/chat/completions`（OpenAI 兼容）
- 音频传法：content 数组 `{"type":"input_audio","input_audio":{"data":"data:audio/wav;base64,...","format":"wav"}}`（百炼同款）

## SOP 五步（源自 Vibe Video Factory 教程 + 本机适配）
1. **氛围规格**：定 画幅(16:9 教育/9:16 平台)/分辨率/FPS(30)/风格 token/动效语言，写进项目 `spec.json`
2. **BGM→节拍网格**：优先 librosa 本地打点（真值锚，免费）；长曲/复杂编曲加 gemini-4-hydrogen 听检（问 BPM/段落/重拍位）。公式：`每拍帧数=(60/bpm)*fps`；`镜头帧数=cutEveryBeats*每拍帧数` → 写 `src/beat.ts`
3. **镜头表+配置 JSON**：gemini-4-hydrogen（快）或 argon（深）产 shotlist，每镜头={id, start_beat, len_beats, scene, props文案/数据/颜色}。内容全部进 JSON，**代码零硬编码**
4. **Remotion 落地**：一 scene 一 React 纯 props 组件；Root 只用 `<Sequence>` 拼时间轴；easing/spring 集中 `src/motion.ts`。`npx remotion render <id> out.mp4 --props=shot.json`
5. **迭代固化**：人只给观感反馈→agent 改组件/JSON→qwen3-vl-plus 抽帧审片（花屏/文字/对齐）→定稿后**只换 JSON 批量渲染**。git 管理源码，视频文件 .gitignore

## 两机分工
- WU：编排、gemini API 调用、librosa 打点、审片、轻量预览渲染
- **MSI（成片渲染主战场 + agent 运行机）**：Remotion 渲染 CPU 密集 → `msi_heavytask.py` 闸门；人工审阅走 lan-screen-control 串流 MSI 桌面（MSI 无显示器）
- Antigravity IDE：**已装 MSI**（1.107.0，`<home>\AppData\Local\Programs\Antigravity IDE\`，gvt1 CDN 免代理直下 `edgedl.me.gvt1.com`，`/VERYSILENT` 安装；GUI 登录仍卡在无代理，暂用不上 GUI）
- **agy CLI：已装 MSI**（1.5.19，`<home>\AppData\Local\agy\antigravity.exe`，已入用户 PATH）——**免登录直连 <upstream>**：
  ```powershell
  $env:GEMINI_API_KEY=(Get-Content '<home>\.config\<upstream>_key.txt' -Raw).Trim()
  $env:GOOGLE_GEMINI_BASE_URL='https://<upstream>.com'
  & antigravity.exe --settings '{\"modelProvider\":\"gemini\",\"model\":\"gemini-4-hydrogen\"}' --print-timeout=180s --print='任务描述'
  ```
  （print 模式必须 `--print='prompt'` 连写；duration 带单位 s；github 二进制直连易断→断点续传循环 `curl -C -`）
- 无代理、无 Google 账号即拥有完整 agent 出片能力；有代理后才需要碰 IDE/官方 agy 额度

## 坑表（实测）
1. **max_tokens 小→空 content 假 FAIL**：gemini4 系带 reasoning，短答案也可能把 token 吃光（neon 音频 reasoning=2048 顶格）。音频任务 max_tokens≥2048，判 FAIL 前先查 `completion_tokens_details.reasoning_tokens`
2. **中转注入虚高**：argon/carbon/neon 文本调用固定 ~7.6-8.2K prompt tokens（system 注入），小调用也按 8K 计；hydrogen 音频实测 413。碎片调用优先 hydrogen
3. usage 的 `audio_tokens` 恒报 0（中转统计不透传），计费按合并 text 算——别拿它验"是否真听了"，用真值探针（如 120BPM 点击轨）
4. gemini 输出必过真值校验（旧坑沿用：长音频时间轴幻觉、调性偏关系调；BPM/调性以 librosa 为准）
5. 三引号嵌套 ssh+powershell+cmd 必炸 `$_`/`$var` → 一律写 .ps1 落盘 scp 过去执行
6. Git Bash 把 `/tmp`、`/xxx` 参数转成 `C:/Program Files/Git/...` → 文件走工作区绝对路径，云端路径加引号防转换
7. `edgedl.me.gvt1.com` URL 含空格必须 `%20`；HEAD 返回 400 是转义错误不是不可达
8. GitHub 直连与 gh-proxy.org 均不通 → pip 包走清华源，exe 类走 npmmirror 或直链镜像

## 成本
本链路边际成本≈0：渲染本地 CPU、打点 librosa 免费、gemini4 走 <upstream> 性价比组、审片 qwen3-vl ¥0.005 级/次。只有时间成本。
