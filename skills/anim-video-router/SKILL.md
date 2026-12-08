---
name: anim-video-router
description: 动画/动效视频需求分级路由器（T0-T4）。凡用户提出「做个动画、动效、宣传片、发布视频、演示动画、动画课件、片头、把内容做成视频」类需求，先读本 skill 选层，再进入对应 skill 执行。含选层决策树、触发词映射、层间升降级规则、共享渲染规范、依赖自检与统一验收门。避免拿重管线做轻需求、或拿轻方案硬凑成片。
---

# anim-video-router — 动画/动效视频分级路由

本机已装两条动画产线（2026-11-12）+ 原有视频 skill 群。先选层，再动手，不要跳过本文件直接开工。

## 五层定义

| 层 | 定位 | 首选 skill | 典型交付 |
|---|---|---|---|
| **T0 轻量动效** | 页面内嵌动画元素、微交互、GIF/Lottie、单图表动画 | `frontend-design`、`visualize`（HTML 片段）、手写 CSS/SVG/Canvas | HTML/片段/内嵌动效，**无 MP4** |
| **T1 风格代码动画** | 10–60s 短片，**视觉风格是核心**（水墨/粒子/卡通/中国风…），单 HTML 可复现 | `code-animation-prompts` | 独立 HTML（+可选 MP4） |
| **T2 一镜到底叙事片** | 产品发布片/预告/功能演示，**连贯叙事是核心**（不像 PPT），10–30s 可到 60s，带 oracle 验收 | `onetake` | 成片 MP4（1080p30 草稿 / 4K60 成片） |
| **T3 工程化视频生产** | 长片、口播讲解、字幕配音、镜头表、批量模板、React 工程 | `video-shotcraft`（152 镜头卡）、`video2code:video2code`/`url2video`、remotion MCP 文档 | Remotion 工程 + MP4 |
| **T4 后期剪辑** | 已有视频/录屏/成片的再加工：剪切、字幕、混剪、转码 | `video-editing`、`video-agent-kit:video-edit-agent`、`davinci-resolve-automation`、`handbrake-cli` | 剪辑后成片 |

## 决策树（按序问，第一个命中的即出口）

1. 素材是**已有视频/录屏**，要求剪辑/切片/压缩/加字幕？→ **T4**
2. 要的是**页面里的动画效果**（悬停、入场、滚动、图表动起来），不需要独立视频文件？→ **T0**
3. 用户**点名框架**（Remotion / HyperFrames / 工程）？→ **T3**。点名「一镜到底 / 连贯 / 别像 PPT / 帮我修节奏」？→ **T2**
4. 时长 ≤ 60s 且用户给了**风格诉求**（风格编号、参考图、风格词：水墨/像素/卡通/电影感）？→ **T1**
5. 要**产品/功能的成片感**（发布片、teaser、演示视频、给 skill/app 做视频）？→ **T2**
6. 兜底：内容讲解/知识演示类动画 → **T1** 起步，成片感不足按升降级规则处理。

## 触发词速查

- 「水墨风格动画 / 粒子动画 / 按编号 B3 / 风格挑选器导出」→ T1
- 「做个 15 秒发布视频 / 产品宣传片 / teaser / 一镜到底 / 像 PPT 帮我改」→ T2
- 「Remotion 工程 / 口播视频 / 长视频 / 批量出片 / 字幕配音长文」→ T3
- 「剪掉沉默 / 切成短视频 / 压缩体积 / SRT 字幕」→ T4

## 层间升降级

- T1 成片被评「像 PPT / 节奏散」→ 升 **T2**，借用 onetake 的 carry（交接处有东西活下来）与 rhythm（镜头长短差 ≥4×）检查改造。
- T2 素材侧超 60s、需长口播/多语言批量 → 转 **T3**。
- T1 的 341 风格提示词**可跨层复用**：给 T2/T3 当美术参考（读风格 md 提取色彩/运动/版式，不叠加全部约束，定主画风+运动+版式各自职责）。
- 任意层产出的 MP4 需再加工 → 落 **T4**。
- T0 的动效要独立成片 → 升 T1（套时间接口）。

## 共享规范（全层强制）

- **确定性渲染**：画面 = f(t) 纯函数、随机数固定种子、可 seek 到任意时刻得同一帧。接口惯例：cap 系 `window.renderAt(t)`（见其 `references/rendering.md`），onetake 系 `window.__seek(t)`。导出时关闭实时循环。
- **默认参数**：用户未指定 → 1920×1080、30fps、无声；T2 惯例为草稿 1080p30、成片 4K60。用户已给参数一律优先。
- **验收门**（交付前必过）：首/中/尾帧 + 转场检查；字体溢出、黑帧、图片加载、字幕可读；MP4 核分辨率/时长/帧率/音轨；同参数重渲一致、不同时刻确有运动。
- **交付诚实**：缺渲染依赖时交付 HTML + 源码 + 准确运行命令，明确「视频尚未导出」；HTML/录屏命令不得冒充成片。保留素材来源与第三方许可。

## 依赖自检（首次进入某层时跑一次）

```bash
python --version; ffmpeg -version | head -1; node --version   # 基线，本机已有
python -c "import playwright"        # T1/T2 渲染需要；缺: pip install playwright && python -m playwright install chromium
python -c "import numpy, scipy, PIL, matplotlib"   # T2 需要
python -c "import cv2"               # T2 参考片分析需要（可选）
```

- 国内安装加速（2026-11-12 实测直连卡死）：`pip install -i https://pypi.tuna.tsinghua.edu.cn/simple <包>`；chromium 下载加 `export PLAYWRIGHT_DOWNLOAD_HOST=https://cdn.npmmirror.com/binaries/playwright`。
- 验证 import 时不要用 `python -I`（会屏蔽 user site-packages 造成误判）；本机 pip 装在 `AppData\Roaming\Python\Python312\site-packages`。
- T1 渲染：`python <cap技能目录>/scripts/render_video.py`（依赖同上）。
- T2 配音（可选）：faster-whisper + Kokoro TTS；音乐默认免版权曲库。
- T2 许可：PolyForm Noncommercial 1.0.0，**仅非商用**；T1 素材库：勿包装成付费内容出售。
- 本地工作站基线实测（2026-11-12）：Python 3.12.10、ffmpeg 9.0.2、node v26.13、playwright+chromium 与 numpy/scipy/Pillow/matplotlib 已装。

## 各层第一条命令

```bash
# T1 选风格（341 风格，10 系列 AG/H/K/L/M/O/R/V/X/Z）
python "<skills-dir>/code-animation-prompts/scripts/styles.py" search <关键词>
python "<skills-dir>/code-animation-prompts/scripts/styles.py" show <编号>
# 离线挑选器：assets/library/风格挑选.html 双击可用，导出清单后按编号精确匹配

# T2 参考片拆解（协议第一步，不跳）
python "<skills-dir>/onetake/scripts/analyze_ref.py" ref.mp4 --out ana/

# T3 / T4 直接读对应 SKILL.md
```

## 云端扩展

同类仓库全景（183 个，持续更新）：`zhuyansen/awesome-claude-video-skills`。本路由只装了两个最优解；用户提出本机覆盖不了的场景（数字人 avatar、Vox 拼贴、数学 Manim 讲解等）再去该清单按星标+安全评级选装，装完把入口补进本文件的分层表。
