---
name: wechat-audio-dialogue
description: 从微信公众号文章中提取 mp3 音频，转写为文字并整理为多人物对话格式输出 docx 文档。本地工作站禁止本地 faster-whisper，转写走云端 bl speech recognize（MSI/GPU或用户批准例外才可本地）；适用于英语听力材料、访谈节目等多说话人音频的转录与整理。
---

# wechat-audio-dialogue

> **⚠️ 本地工作站平台硬规则（2026-12-16 新增）**：本地工作站（8GB 内存/无独显）**禁止本地运行 faster-whisper**（会内存紧张、夜间噪音、可能重启 ZCode）。在 本地工作站 上完成本流程时，提取 mp3 后转写改走云端：`bl speech recognize --url <音频本地路径> --model fun-asr`（多人对话加 `--diarization --speaker-count N`；短音频可用 `--model qwen3-asr-flash`），后续仍用本文的多人物/ docx 整理流程。下方本地 faster-whisper 方案仅适用于 MSI/GPU 机或用户明确批准的例外。详见全局规则 `AGENTS.md`「本地工作站本地高算力禁令与云端卸载」。

**Details:**

## 功能概述

本 Skill 封装了从微信公众号文章提取音频、离线语音转写、生成多人物对话稿的完整流程。适用于英语听力材料、访谈节目等多说话人音频的转录与整理。

## 何时使用

当用户需要：
- 从微信公众号文章下载 mp3 音频
- 将音频转写为文字
- 整理为多人物对话形式
- 输出为 Word (docx) 文档

时使用本 Skill。

## 依赖要求

### 系统依赖
- Python 3.8+
- ffmpeg（音频处理）

### Python 包
- faster-whisper（语音转写，本地离线运行；**本地工作站禁用**，改用云端 `bl speech recognize`）
- python-docx（生成 Word 文档）

### 模型缓存
默认将 Whisper 模型缓存到 `i:\AI\files\whisper-models\`（i 盘），避免占用系统盘空间。本地工作站无 I: 盘且禁止本地 whisper，直接用 `bl speech recognize --url <mp3> --model fun-asr` 云端转写（本地文件会自动上传）。

## 快速开始

### 1. 安装依赖
```bash
pip install faster-whisper python-docx
```

### 2. 一键完整流程
```bash
python scripts/full_pipeline.py <微信文章URL> <输出目录>
```

### 3. 分步使用

**步骤一：下载公众号音频**
```bash
python scripts/wechat_audio_dl.py <微信文章URL> <输出目录>
```

**步骤二：音频转写**
```bash
python scripts/audio_transcribe.py <mp3路径> <输出目录>
```

**步骤三：生成对话 docx**
```bash
python scripts/dialogue_docx.py <转写json路径> <输出docx路径>
```

## 脚本说明

### `scripts/full_pipeline.py`
完整流水线：下载 → 转写 → 生成对话稿。

参数：
- `url`：微信公众号文章链接
- `output_dir`：输出目录（默认 `i:\AI\files`）
- `--model`：Whisper 模型大小（默认 `small`，可选 tiny/base/small/medium/large-v3）
- `--language`：音频语言（默认 `en`，可选 zh/ja/...）

### `scripts/wechat_audio_dl.py`
从公众号文章 HTML 中提取 `<mpvoice>` 标签的 `voice_encode_fileid`，
通过 `https://res.wx.qq.com/voice/getvoice?mediaid=...` 下载 mp3。

### `scripts/audio_transcribe.py`
使用 faster-whisper 进行语音转写，输出：
- `*_raw.txt`：带时间戳的逐句文本
- `*_raw.json`：结构化 JSON（含语言、时长、分段信息）

### `scripts/dialogue_docx.py`
基于转写 JSON 生成多人物对话 Word 文档。
包含：标题、基本信息、人物介绍、对话全文（不同说话人用颜色区分）。

## 错误总结与修复方案

### 错误 1：PowerShell 中 `curl` 命令无效
**现象：** `curl -s -L URL` 报 "A parameter cannot be found that matches parameter name 'A'"
**原因：** PowerShell 中 `curl` 是 `Invoke-WebRequest` 的别名，不是真正的 curl
**修复：** 使用 `curl.exe` 显式调用，或直接使用 `Invoke-WebRequest`
**预防：** 在 Windows PowerShell 环境下优先使用 `Invoke-WebRequest`

### 错误 2：`python -m venv` 失败
**现象：** "No module named venv"
**原因：** 精简版 Python 未包含 venv 模块（如 TRAE 内置 Python）
**修复：** 直接使用系统 Python 安装包，不创建虚拟环境；或安装 `virtualenv` 替代
**预防：** 先检查 `python -m venv --help` 是否可用，不可用则直接 pip 安装

### 错误 3：HuggingFace 连接超时
**现象：** `ConnectTimeoutError`，无法下载 Whisper 模型
**原因：** 中国大陆网络访问 huggingface.co 受限
**修复：** 设置环境变量使用国内镜像
```python
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
```
**预防：** 脚本开头统一设置 `HF_ENDPOINT` 环境变量

### 错误 4：`TRANSFORMERS_CACHE` 弃用警告
**现象：** FutureWarning 提示 TRANSFORMERS_CACHE 已弃用
**原因：** transformers v5 将移除该环境变量
**修复：** 使用 `HF_HOME` 替代
**预防：** 仅设置 `HF_HOME`，不再设置 `TRANSFORMERS_CACHE`

### 错误 5：说话人分配错误
**现象：** 生成的对话稿中说话人张冠李戴
**原因：** Whisper 本身不做说话人分离（diarization），需手动或通过其他工具分配
**修复：**
1. 根据内容语义手动分配说话人
2. 对访谈类节目，按"提问=主持人/回答=嘉宾"模式分配
3. 未来可集成 pyannote.audio 做说话人分离
**预防：** 生成后人工校对说话人分配，或提供交互式分配工具

## 模型选择建议

| 模型      | 参数量 | 相对速度 | 准确率 | 适用场景               |
|-----------|--------|----------|--------|------------------------|
| tiny      | 39M    | ~32x     | 较低   | 快速预览、极短音频     |
| base      | 74M    | ~16x     | 一般   | 短音频、快速转写       |
| small     | 244M   | ~6x      | 较好   | 一般听力材料（推荐）   |
| medium    | 769M   | ~2x      | 好     | 高质量需求             |
| large-v3  | 1550M  | 1x       | 最佳   | 专业级转录             |

## 注意事项

1. **模型首次下载**：第一次使用会从 HuggingFace 下载模型，需保持网络通畅（已配置国内镜像）
2. **CPU 推理速度**：small 模型在普通 CPU 上约为实时速度的 1/3~1/6，2 分钟音频约需 5-10 分钟
3. **多说话人**：faster-whisper 本身不支持说话人分离，需手动或用其他工具（如 pyannote）处理
4. **版权**：请确保有音频使用权限，仅供学习研究使用
