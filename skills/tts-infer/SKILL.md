---
name: "tts-infer"
description: "TTS文字转音频统一工具：默认首选本地 Qwen3-TTS-1.7B-CustomVoice（9内置音色+instruct风格控制，断句情感综合最佳，显存4.6GB），快速草稿/无GPU场景用零依赖edge-tts CLI（微软在线318音色秒级），长文本/多说话人/音色克隆用VibeVoice/CosyVoice 3/GPT-SoVITS；智能选模型、规划停顿、故障时联网搜索排错。Invoke when user wants to convert text to speech, generate audio from text, make voiceover, TTS synthesis, or turn script/lecture text into audio files. 职责边界：本 skill 是引擎执行手册（命令与参数），通常由 tts-assistant 路由进入；用户直接给出具体合成任务时也可单独用本 skill，两者勿同时全量加载。"
---

# TTS 文字转语音 Skill

TTS 统一调用入口：在线 edge-tts CLI（首选，秒级）+ 本地模型（Qwen3-TTS 1.7B、VibeVoice 1.5b、CosyVoice 3、GPT-SoVITS v4）。**Fish Speech 已于 2026-09-30 退役**（S2 Pro 需 24GB 显存，12GB 卡 RTF≈70 不可用，权重已清）。
**优先级：Qwen3-TTS 1.7B（🚀 默认首选：断句/情感综合最佳，9 内置音色+instruct 控制）→ edge-tts CLI（快速草稿/无 GPU 时）→ VibeVoice（长文本/多说话人/克隆）→ CosyVoice 3 → GPT-SoVITS（备选）**

## ⚠️ 重要规则

1. **默认不使用 GPT-SoVITS**，除非用户明确指定或其他模型均失败
2. **🚀 默认首选 Qwen3-TTS-1.7B-CustomVoice**（2026-10-01 用户指定默认；2026-09-30 部署，Apache-2.0，9 内置音色 + instruct 风格控制，显存仅 4.6GB）——常规 TTS/课件朗读/配音一律先走它：
   ```powershell
   # agent CLI（stdout 末行 JSON，同 edge-tts 约定；模型加载 ~10-30s + 生成约 1字/s）
   I:\AI\Qwen3-TTS\venv\Scripts\python.exe I:\AI\Qwen3-TTS\qwen_tts_cli.py -t "文本" -o out.wav
   I:\AI\Qwen3-TTS\venv\Scripts\python.exe I:\AI\Qwen3-TTS\qwen_tts_cli.py -t "文本" -v Uncle_Fu --instruct "用沉稳亲切的语气" -o out.wav
   I:\AI\Qwen3-TTS\venv\Scripts\python.exe I:\AI\Qwen3-TTS\qwen_tts_cli.py --list-speakers
   ```
   - 9 音色：serena(温暖女/**默认**)/vivian(明亮女)/uncle_fu(浑厚男)/dylan(北京男)/eric(成都男)/ryan/aiden(英男)/ono_anna(日女)/sohee(韩女)；**课件朗读首选 serena/vivian/uncle_fu**
   - 试听样本：`I:\AI\Qwen3-TTS\voice_samples\`（5 中文音色 + instruct 变体，同一段课件文本）
   - 实测（3060 12GB）：24kHz wav，显存峰值 4.58GiB；attn_implementation="sdpa" 比默认快 28%；速度约 1 字/s（未装 flash-attn，离线配音可接受）
   - 环境变量已在 CLI 内置（NUMBA_DISABLE_JIT/HF_HUB_OFFLINE 防 librosa 卡死）；加载器 `Qwen3TTSModel.from_pretrained(本地目录, dtype=bfloat16)`
3. **edge-tts CLI 作快速草稿/无 GPU 备用**（零依赖秒级、318 音色；GPU 被占用或要快速出草稿时用）：
   ```powershell
   python I:\AI\files\edge-tts\edge_tts_cli.py -t "要合成的文本" -o out.mp3
   python I:\AI\files\edge-tts\edge_tts_cli.py --list-voices zh-
   ```
   - 实测：242 字 ≈ 5.7s，24kHz MP3；长文本自动分片拼接
   - **🎙️ 播音/播报场景 = 用户首选 edge-tts**（2026-10 试听裁决，5 条对照中胜出）：中文男播 `zh-CN-YunyangNeural`（云野，天生新闻腔，`-r -5%`）；英文男播 `en-US-AndrewMultilingualNeural`（`-r -5%`）；中文女播 `zh-CN-XiaoxiaoNeural`（`-r -6%`）
   - **🚨 403 排障（两级）**：**① 2026-10 起是 DRM 协议 v2**——改版本号无用，需 `drm_v2.py`（vendored 官方魔改哈希算法）+ 令牌改 `cs64-sha256` 格式 + 握手带 MUID Cookie（本机已修好并内置；再报 403 先比对官方 [constants.py](https://github.com/rany2/edge-tts/blob/master/src/edge_tts/constants.py) 与 [drm.py](https://github.com/rany2/edge-tts/blob/master/src/edge_tts/drm.py) 是否又变）；**② 2026-09 旧坑**：版本号过旧（130→143），已被 v2 取代。另有：系统时钟偏差>5分钟会403；偶发"连接被服务端关闭"为瞬时限流，等几秒重试
   - 技术原理与完整参数见 `I:\AI\files\edge-tts\README.md`
4. **长文本/多说话人/音色克隆用 VibeVoice**（1.5b，中英支持好，24kHz；纯速度最快实为 GPT-SoVITS）
5. **其次 CosyVoice 3**（instruct 模式，情感丰富、中英支持好；18 种中文方言）
6. **遇到报错立即联网搜索排错**，不要盲目重试
7. **API 版本差异**：CosyVoice3 用 `inference_instruct2`，不是 `inference_inference`
8. **🚨 强制使用 GPU 运行（严格规则，仅适用于本地模型）**：
   - **启动前检查**：必须先验证 `torch.cuda.is_available() == True`，GPU 不可用时立即报错退出，禁止 CPU 回退
   - **显式指定设备**：所有模型调用必须显式传 `--device cuda` 或 `device="cuda"`，禁止依赖默认值
   - **环境变量强制**：设置 `CUDA_VISIBLE_DEVICES=0`（或指定卡号），确保模型绑定到 GPU
   - **数据类型强制**：GPU 模式下必须使用 `bfloat16`（VibeVoice/CosyVoice）或 `float16`（GPT-SoVITS），禁止 float32
   - **子模块设备断言**：VibeVoice 加载后必须断言 `language_model`/`prediction_head`/`acoustic_tokenizer` 的参数 `.device` 均为 cuda，防止扩散头/tokenizer 残留 CPU
   - **启动后验证**：模型加载后必须确认显存已占用（`nvidia-smi` 查看），显存无变化说明模型在 CPU 上
   - **利用率说明**：AR（自回归）+ 扩散架构的模型（VibeVoice/Fish）GPU 利用率 15-40% 是正常现象（逐 token 生成），只要显存占用正常且 RTF 合理（VibeVoice 1.5b 本机约 2.1）即说明 GPU 正在工作
   - **利用率低排查**：若显存占用 < 1GB 且 GPU 利用率 < 5%，说明模型未加载到 GPU，需立即排查 device 设置
9. **🚨 VibeVoice 文本长度上限（防假死，强制规则）**：
   - 单次输入纯中文 ≤ 1800 字、中英混合 ≤ 1200 字，**超限不报错而是进入低效循环（假死）**——表现为 CPU 持续消耗、GPU 利用率近零、长时间无输出无报错
   - **长文本必须分段生成**：按自然段/幻灯片切分（每段 ≤ 1000 字），逐段生成、增量保存（`segments/seg_NN.wav` + `manifest.json` 记录每段时长），支持断点续传
   - 段间插入 0.5-0.8s 静音后拼接成完整音频；manifest 中的分段时长可直接用于视频音画精确对位
10. **🚨 numba/librosa 缓存死锁（Windows 高危坑，强制规则）**：
   - **症状特征**：进程卡死、CPU 满载（单核或多核）、GPU 空闲、无任何报错与进度输出；py-spy 抓栈可见 `numba\core\caching.py` / `ensure_cache_path` / `tempfile` 帧
   - **根因**：VibeVoice processor 加载音色文件路径时懒加载 `import librosa` → numba JIT 缓存初始化在 I: 盘（慢盘/AV扫描/多进程锁竞争）创建临时文件时死锁；**且 StopCommand 停掉 PowerShell 外壳不会杀死子 python 进程**，残留进程会与新进程争抢 numba 缓存锁，导致连环死锁
   - **强制修复（三条同时执行）**：
     1. 脚本顶部（import torch 之前）设置 `os.environ["NUMBA_DISABLE_JIT"]="1"` 和 `os.environ["NUMBA_CACHE_DIR"]=<C盘快路径>`
     2. **绕开 librosa**：用 `soundfile.read(音色路径, dtype="float32")` 预加载数组，直接把 numpy 数组传给 processor 的 `voice_samples`（而非文件路径），librosa 永远不会被 import
     3. 启动前用 `Get-Process python` 检查并 `Stop-Process -Force` 清理残留卡死进程（显存被残留进程占着时新进程会 OOM）
   - **诊断利器**：`pip install py-spy --target <临时目录>` 后 `py-spy.exe dump --pid <PID>` 可秒级定位卡死函数（沙箱会拦截写入 venv\Scripts，必须装到 C 盘临时目录）
11. **💾 优化内存占用**：每段推理后调用 `torch.cuda.empty_cache()`，监控显存使用
12. **🕐 长任务监控规范**：分段生成任务按 1-2 分钟间隔轮询（日志 grep `\[N/M\] 完成` 行统计进度），全部完成后立即拼接并校验总时长
13. **🚨 视频合成必须用 NVENC GPU 硬件编码（强制规则）**：
    - **禁止** MoviePy 逐帧渲染 + libx264 合成幻灯片视频——纯 CPU 满载、GPU 完全闲置、耗时数倍（用户红线：CPU 满占用 + GPU<10% 即违规）
    - **正确做法**：生成 ffconcat 列表（每张图 + manifest 精确时长，最后一帧重复一次），一条命令完成：
      `ffmpeg -f concat -safe 0 -i concat_list.txt -i audio.wav -vf "fps=10,format=yuv420p" -c:v h264_nvenc -preset p1 -b:v 4M -c:a aac -b:a 128k -shortest -movflags +faststart out.mp4`
    - ffconcat 中 `file` 用相对路径（Windows 绝对路径含盘符冒号易出错）；`subprocess.run(cmd, cwd=工作目录)`
    - 本机实测：imageio_ffmpeg 自带 ffmpeg（v7.1）已含 h264_nvenc，无需额外安装；924s 视频 < 1 分钟合成完毕，音画偏差 0.00s
    - 合成后必须校验：输出视频 Duration 与音频总时长偏差 < 0.5s 方为 PASS

## 🎯 何时调用

- 用户要求将文字转语音/音频
- 用户要求制作课件配音、朗读音频、有声书
- 用户要求 TTS 合成、语音生成
- 用户要求给 PPT/视频配旁白
- 用户提到"文字转语音"、"配音"、"朗读"、"TTS"、"生成音频"

---

## 📋 已安装模型清单

| 模型 | 版本 | 安装目录 | Python 运行时 | 显存占用 | 音色克隆 | 中英混合 | 优先级 | 推荐场景 |
|------|------|---------|--------------|---------|---------|---------|--------|---------|
| **edge-tts CLI**（在线） | v1（DRM v2，2026-10） | `I:\AI\files\edge-tts\edge_tts_cli.py` | 系统任意 Python 3.10+ | **0（纯网络）** | ❌ | ✅ 好（Emma 多语言） | ⭐⭐⭐ 快速草稿 | 快速出稿/无 GPU 时用，秒级，318 音色；**播音首选（云野/Andrew）** |
| **ZipVoice** | 123M（+distill） | `I:\AI\ZipVoice`（venv 继承系统 torch） | `venv\Scripts\python.exe` | **~1 GB 最小** | ✅ zero-shot（中文可用；英文需 Py3.13+） | ⚠️ 中文好 | ⭐⭐⭐ 轻量离线 | 新闻域基因（WenetSpeech4TTS 训练），25s 含加载出音频；CLI: `zipvoice_cli.py` |
| **VibeVoice** | 1.5b | `I:\AI\VibeVoice`（模型 `I:\AI\VibeVoice-models\microsoft\VibeVoice-1.5b`） | `venv\Scripts\python.exe` | 8-12 GB | ✅ 预置中文音色 | ✅ 好 | ⭐⭐⭐⭐⭐ 最快 | 长文本、多说话人对话、快速生成（24kHz） |
| **CosyVoice 3** | 0.5B | `I:\AI\CosyVoice` | `venv\Scripts\python.exe` | 4-5 GB | ✅ 好 | ✅ 好 | ⭐⭐⭐ 首选 | 情感朗读、FreeStyle指令、多语言 |
| **CosyVoice-300M-SFT** | 300M | `I:\AI\CosyVoice`（模型 `pretrained_models\CosyVoice-300M-SFT`） | `venv\Scripts\python.exe` | **2.4 GB 最省** | ✅ **内置 7 个成品音色，免参考音频** | ⚠️ 按音色语种 | ⭐⭐ 正式讲述首选 | 旁白/播报，零调参零授权，开箱即用 |
| **Qwen3-TTS** | 1.7B-CustomVoice | `I:\AI\Qwen3-TTS`（venv 继承系统 torch 2.5.1） | `venv\Scripts\python.exe` | **4.6 GB 峰值** | ❌（CustomVoice 版；克隆用 Base 版） | ✅ 好 | ⭐⭐⭐⭐⭐ **默认首选** | 9 内置音色+instruct 风格控制，24kHz；CLI: `qwen_tts_cli.py` |
| **Fish Speech S2** | Pro 4.56B | ~~已退役 2026-09-30~~（权重已删，代码留存） | — | 需 24GB | — | — | ❌ | 12GB 卡 RTF≈70 不可用；要音质走 fish.audio 云端 |
| **GPT-SoVITS** | v4 | `I:\AI\GPT-SoVITS\GPT-SoVITS-v4-20250529` | `runtime\python.exe -s` | 3-5 GB | ✅ 强 | ⚠️ 一般 | ⭐ 备选 | 用户指定或其他失败时 |

---

## 🎯 模型选择指南

### 按场景选

| 场景 | 首选模型 | 备选模型 | 理由 |
|------|---------|---------|------|
| **教师授课/课件配音** | VibeVoice | CosyVoice 3 (instruct) | 一次生成整段，中英支持好，24kHz |
| **情感朗读/故事** | CosyVoice 3 (instruct2) | Fish Speech | FreeStyle指令控情感，自然丰富 |
| **中英混读/双语课件** | VibeVoice / Fish Speech | CosyVoice 3 | 中英文无缝切换，自然度最高 |
| **大批量/长文本一次成型** | VibeVoice | CosyVoice 3 | 一次跑完长文本，无需分段拼接 |
| **纯速度最快（短篇）** | GPT-SoVITS | CosyVoice 3 | 端到端 RTF 0.76，本机实测最快 |
| **最高音质/音色克隆** | VibeVoice / CosyVoice 3 (zero_shot) | Fish 已退役；克隆待装 Qwen3-TTS-Base |
| **多角色/多人对话** | VibeVoice（最多4人） | CosyVoice 3 (instruct) | 用 `Speaker N:` 脚本直接多人切换 |
| **正式讲述/旁白播报（免克隆、免调参）** | **CosyVoice-300M-SFT** | VibeVoice | 内置 7 个成品音色直接用，显存仅 2.4GB，零授权风险 |

### 按语言选

| 语言需求 | 首选 | 备选 |
|---------|------|------|
| 纯中文 | CosyVoice 3 | Fish Speech |
| 纯英文 | CosyVoice 3 | Fish Speech |
| 中英混合 | Fish Speech | CosyVoice 3 |
| 多语言(日韩) | CosyVoice 3 | - |

### 按速度/质量权衡

| 优先级 | 模型 | RTF (RTX 3060 实测) |
|--------|------|--------------------|
| 纯速度最快 | GPT-SoVITS v4 | **0.76**（加载仅 8s） |
| 最省显存 / 免克隆 | CosyVoice-300M-SFT | 1.71（126 字讲稿→音频 23.3s/25.0s，峰值显存 **2.4GB**，加载 41s） |
| 长文本一次成型（默认，优化版） | VibeVoice | **1.06**（优化配置 `vibevoice_opt_v3.py --stage full`，2.88× 提速，显存 5.6GB） |
| 均衡 | CosyVoice 3 | 1.63（纯推理 1.24） |
| 长文本（原版配置） | VibeVoice | 3.54（纯推理 3.04，steps=10/cfg=1.3 原版） |
| 长文本（10 步 / CFG 1.3 + 加速栈） | VibeVoice | **1.67**（`vibevoice_cloudplan_bench.py --steps 10 --cfg 1.3`，A 组实测） |
| 质量优先 | Qwen3-TTS / CosyVoice 3 | Qwen3-TTS 约 1字/s，显存 4.6GB |

> **云端文本规划说明（2026-09-12 实测）**：把文本规划搬到云端 agent、本地只做合成，**不改变本地 RTF**（A 组 1.674 vs B 组 1.718，差异被采样抖动淹没）；价值在质量与流程（本地 GPU 0.0 s、剔除 1 条 meta 朗读指示、21 条发音提示、15 处标点改写）。本轮最大单项收益来自加速栈（原版默认 3.036 → A 组 1.674，1.81×）。详见「云端文本规划实验」章节。

> **VibeVoice 优化版说明（2026-09-06 实测）**：steps 10→5 + TF32 + flash-attn 2.7.4 + triton 3.4.0 + torch.compile + cfg=1.0 快速路径补丁，RTF 3.04 → 1.055（2.88×），峰值显存 7683 → 5604 MiB。cfg=1.0 需模型文件补丁（已打，备份 `.bak`）；音频无 NaN/削波。跑法见「VibeVoice 推理优化」章节。

---

## ✍️ 输入格式规范

### 文本准备

**✅ 推荐格式：**
```
第一段文本，用正常标点符号结尾。
第二段文本，每段不宜过长。

段落之间空一行表示长停顿。
```

**⚠️ 避免：**
- 一整段超过 300 字（建议每段 50-150 字）
- 缺少标点符号（会导致无停顿、不自然）
- 中英文混排时没有空格分隔
- 包含 Markdown 格式标记（#、**、``` 等）

### 停顿规划

文本中的停顿由标点和段落结构自动控制：

| 标记 | 停顿时长 | 说明 |
|------|---------|------|
| `,` `，` | 短停顿 (~0.2s) | 逗号、顿号 |
| `。` `.` `！` `？` | 中停顿 (~0.4s) | 句末标点 |
| `\n\n` (空行) | 长停顿 (~0.8s) | 段落间停顿 |
| `[pause=0.5]` | 自定义停顿 | 在文本中插入指定秒数停顿 |

### 文本预处理步骤

1. **清理格式**：移除 Markdown 标记、HTML 标签、多余空格
2. **分段处理**：按空行/句号切分为段落，每段控制在 50-150 字
3. **中英混排优化**：英文单词前后加空格（GPT-SoVITS需注意）
4. **数字替换**：特殊数字读成中文（如"2024年"→"二零二四年"，可选）
5. **添加停顿标记**：在需要强调或换气的位置插入停顿

---

## 🔧 GPT-SoVITS v4 使用方法

### 环境要求

```powershell
# 沙箱环境必须设置（进程启动前）
$env:PYTHONPYCACHEPREFIX = "<可写目录>\pycache"
$env:NUMBA_CACHE_DIR     = "<可写目录>\numba_cache"
$env:version             = "v4"
$env:is_half             = "True"
```

### 可用音色

| 音色名 | 特点 | 适用场景 |
|--------|------|---------|
| `teacher_Liu` | 女教师声线，中英混合 | 英语教学、课件配音 |
| `aa` | 年轻女声，中文为主 | 日常朗读、旁白 |

### 完整推理脚本模板

```python
import os
import sys
import time
import numpy as np
import soundfile as sf
import yaml
import tempfile

# ===== 配置 =====
V4_DIR = r"I:\AI\GPT-SoVITS\GPT-SoVITS-v4-20250529"
WORK_DIR = r"<工作目录>"
OUTPUT_DIR = r"<输出目录>"

os.chdir(V4_DIR)
sys.path.insert(0, V4_DIR)
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ===== 导入 =====
from TTS_infer_pack.TTS import TTS, TTS_Config

# ===== 加载配置 =====
config_path = os.path.join(V4_DIR, "GPT_SoVITS/configs/tts_infer.yaml")
with open(config_path, 'r', encoding='utf-8') as f:
    config_data = yaml.safe_load(f)

def get_voice_config(voice_name="teacher_Liu"):
    """获取指定音色的配置"""
    # 查找参考音频
    import glob
    ref_dir = os.path.join(V4_DIR, "logs", voice_name, "5-wav32k")
    wavs = glob.glob(os.path.join(ref_dir, "*.wav"))
    if not wavs:
        raise ValueError(f"找不到音色 {voice_name} 的参考音频")
    ref_wav = wavs[0]

    # 获取参考文本
    list_path = os.path.join(V4_DIR, "logs", voice_name, f"{voice_name}.list")
    ref_text = ""
    if os.path.exists(list_path):
        with open(list_path, 'r', encoding='utf-8') as f:
            for line in f:
                parts = line.strip().split("|")
                if len(parts) >= 4 and os.path.basename(ref_wav) in parts[0]:
                    ref_text = parts[3]
                    break
        if not ref_text:
            # 取第一条
            with open(list_path, 'r', encoding='utf-8') as f:
                first_line = f.readline().strip()
                parts = first_line.split("|")
                if len(parts) >= 4:
                    ref_text = parts[3]

    gpt_path = os.path.join(V4_DIR, "GPT_weights_v4", f"{voice_name}-e15.ckpt")
    sovits_path = os.path.join(V4_DIR, "SoVITS_weights_v4", f"{voice_name}_e8_s1584_l32.pth")

    return ref_wav, ref_text, gpt_path, sovits_path

def synthesize(text, voice="teacher_Liu", text_lang="zh", speed=1.0, output_file=None):
    """
    合成单段语音
    
    Args:
        text: 待合成文本
        voice: 音色名 (teacher_Liu / aa)
        text_lang: 语言 (zh / en / zh_en / ja / yue)
        speed: 语速 (1.0=正常, 0.9=慢, 1.1=快)
        output_file: 输出文件路径
    """
    ref_wav, ref_text, gpt_path, sovits_path = get_voice_config(voice)

    # 判断参考音频语言
    prompt_lang = "en" if voice == "teacher_Liu" else "zh"

    config_data['custom'] = {
        'bert_base_path': 'GPT_SoVITS/pretrained_models/chinese-roberta-wwm-ext-large',
        'cnhuhbert_base_path': 'GPT_SoVITS/pretrained_models/chinese-hubert-base',
        'device': 'cuda',
        'is_half': True,
        't2s_weights_path': gpt_path,
        'version': 'v4',
        'vits_weights_path': sovits_path,
    }

    # 写入临时配置
    fd, temp_config_path = tempfile.mkstemp(suffix='.yaml', dir=WORK_DIR)
    os.close(fd)
    with open(temp_config_path, 'w', encoding='utf-8') as f:
        yaml.dump(config_data, f, allow_unicode=True)

    try:
        tts_config = TTS_Config(temp_config_path)
        tts_pipeline = TTS(tts_config)

        params = {
            "text": text,
            "text_lang": text_lang,
            "ref_audio_path": ref_wav,
            "prompt_text": ref_text,
            "prompt_lang": prompt_lang,
            "top_k": 5,
            "top_p": 1.0,
            "temperature": 1.0,
            "text_split_method": "cut5",
            "batch_size": 5,
            "batch_threshold": 0.75,
            "split_bucket": True,
            "speed_factor": speed,
            "fragment_interval": 0.3,
            "repetition_penalty": 1.35,
            "media_type": "wav",
            "streaming_mode": False,
            "parallel_infer": True,
            "seed": -1,
            "sample_steps": 32,
            "super_sampling": False,
        }

        result = tts_pipeline.run(params)

        audio_chunks = []
        sr = None
        for item in result:
            if isinstance(item, tuple) and len(item) == 2:
                sr, audio_data = item
                if hasattr(audio_data, 'cpu'):
                    audio_data = audio_data.squeeze().cpu().numpy()
                audio_chunks.append(audio_data)

        final_audio = np.concatenate(audio_chunks)

        if output_file:
            sf.write(output_file, final_audio.astype(np.int16), sr, subtype="PCM_16")

        return final_audio, sr
    finally:
        os.unlink(temp_config_path)

def synthesize_long_text(text, voice="teacher_Liu", text_lang="zh", speed=1.0,
                         output_file=None, pause_between_paragraphs=0.8):
    """
    合成长文本（自动分段 + 段落间停顿）
    
    Args:
        text: 长文本，段落间用空行分隔
        voice: 音色名
        text_lang: 语言
        speed: 语速
        output_file: 输出文件
        pause_between_paragraphs: 段落间停顿秒数
    """
    # 按空行分段
    paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]

    all_chunks = []
    sr = None

    for i, para in enumerate(paragraphs):
        print(f"  合成第 {i+1}/{len(paragraphs)} 段: {para[:30]}...")
        audio, sr = synthesize(para, voice=voice, text_lang=text_lang, speed=speed)
        all_chunks.append(audio)

        # 段间停顿（最后一段不加）
        if i < len(paragraphs) - 1 and pause_between_paragraphs > 0:
            silence = np.zeros(int(sr * pause_between_paragraphs), dtype=np.int16)
            all_chunks.append(silence)

    final_audio = np.concatenate(all_chunks)

    if output_file:
        sf.write(output_file, final_audio.astype(np.int16), sr, subtype="PCM_16")

    return final_audio, sr

# ===== 使用示例 =====
if __name__ == "__main__":
    # 示例：合成一段英文教学内容
    text = """Good morning, everyone. Today we will learn about Unit 1 Friendship.

What is friendship? Friendship is a relationship between people who care about each other.

Now, let's look at some examples of friendship in our daily life."""

    output = os.path.join(OUTPUT_DIR, "lecture_output.wav")
    synthesize_long_text(
        text=text,
        voice="teacher_Liu",
        text_lang="en",
        speed=1.0,
        output_file=output
    )
    print(f"完成! 输出: {output}")
```

### 语言代码

| 代码 | 语言 |
|------|------|
| `zh` | 中文 |
| `en` | 英文 |
| `zh_en` | 中英混合 |
| `ja` | 日语 |
| `yue` | 粤语 |

---

## 🔧 CosyVoice 3 使用方法

### ⚠️ API 关键注意事项

| 易错点 | 正确做法 | 错误做法 |
|--------|---------|---------|
| 模型加载 | `AutoModel(model_dir=..., fp16=True)` | 不要传 `load_jit`（v3不支持） |
| 指令式生成 | `inference_instruct2()` | 不是 `inference_instruct()`（v1的方法） |
| prompt格式 | 前缀 `You are a helpful assistant.<|endofprompt|>` | 直接写纯文本会导致质量差 |
| 返回值 | 字典: `{'tts_speech': tensor}` | 不是 tuple |

### 环境要求

```powershell
# 使用 CosyVoice 虚拟环境
& I:\AI\CosyVoice\venv\Scripts\Activate.ps1
```

### 推理脚本模板

```python
import os
import sys
import time
import numpy as np
import soundfile as sf
import torchaudio

# ===== 配置 =====
COSYVOICE_DIR = r"I:\AI\CosyVoice"
MODEL_DIR = os.path.join(COSYVOICE_DIR, "pretrained_models", "Fun-CosyVoice3-0.5B")
OUTPUT_DIR = r"<输出目录>"

sys.path.insert(0, COSYVOICE_DIR)
sys.path.insert(0, os.path.join(COSYVOICE_DIR, 'third_party', 'Matcha-TTS'))
os.makedirs(OUTPUT_DIR, exist_ok=True)

from cosyvoice.cli.cosyvoice import AutoModel

# ===== 加载模型 =====
print("正在加载 CosyVoice 3 模型...")
# ⚠️ CosyVoice3 不支持 load_jit 和 load_trt(Windows)
cosyvoice = AutoModel(model_dir=MODEL_DIR, fp16=True)
print(f"模型加载完成，采样率: {cosyvoice.sample_rate} Hz")

def synthesize_zero_shot(text, prompt_wav, prompt_text, output_file=None):
    """
    零样本音色克隆推理
    
    ⚠️ prompt_text 必须加前缀: "You are a helpful assistant.<|endofprompt|>"
    
    Args:
        text: 待合成文本
        prompt_wav: 参考音频路径 (16kHz)
        prompt_text: 参考音频对应的文本（必须加前缀）
        output_file: 输出文件路径
    """
    # 确保 prompt_text 有正确前缀
    if not prompt_text.startswith("You are a helpful assistant."):
        prompt_text = f"You are a helpful assistant.<|endofprompt|>{prompt_text}"

    output = cosyvoice.inference_zero_shot(
        tts_text=text,
        prompt_text=prompt_text,
        prompt_speech_16k=prompt_wav,
    )

    # 收集音频（返回值是字典，key 为 'tts_speech'）
    audio_chunks = []
    sr = cosyvoice.sample_rate
    for item in output:
        if isinstance(item, dict) and 'tts_speech' in item:
            audio = item['tts_speech']
            if hasattr(audio, 'cpu'):
                audio = audio.squeeze().cpu().numpy()
            else:
                audio = np.array(audio).squeeze()
            audio_chunks.append(audio)

    final_audio = np.concatenate(audio_chunks)

    if output_file:
        sf.write(output_file, (final_audio * 32767).astype(np.int16), sr)

    return final_audio, sr

def synthesize_instruct(text, instruct="用温柔的女声朗读", output_file=None):
    """
    指令式音色生成（FreeStyle / CosyVoice3 用 inference_instruct2）
    
    ⚠️ CosyVoice3 必须用 inference_instruct2，不是 inference_instruct！
    
    Args:
        text: 待合成文本
        instruct: 音色描述指令 (如"温柔的女声"、"沉稳的男声")
        output_file: 输出文件路径
    """
    # instruct_text 格式: "You are a helpful assistant. 指令内容<|endofprompt|>"
    instruct_text = f"You are a helpful assistant. {instruct}<|endofprompt|>"

    # 需要一个参考音频作为风格锚点（用内置的）
    prompt_wav = os.path.join(COSYVOICE_DIR, "asset", "zero_shot_prompt.wav")

    output = cosyvoice.inference_instruct2(
        tts_text=text,
        instruct_text=instruct_text,
        prompt_wav=prompt_wav,
    )

    audio_chunks = []
    sr = cosyvoice.sample_rate
    for item in output:
        if isinstance(item, dict) and 'tts_speech' in item:
            audio = item['tts_speech']
            if hasattr(audio, 'cpu'):
                audio = audio.squeeze().cpu().numpy()
            else:
                audio = np.array(audio).squeeze()
            audio_chunks.append(audio)

    final_audio = np.concatenate(audio_chunks)

    if output_file:
        sf.write(output_file, (final_audio * 32767).astype(np.int16), sr)

    return final_audio, sr

def synthesize_long_text(text, mode="instruct", instruct="温柔的女声",
                         prompt_wav=None, prompt_text=None,
                         output_file=None, pause_between_paragraphs=0.8):
    """
    长文本合成（自动分段）
    
    Args:
        text: 长文本（空行分段）
        mode: "instruct" 或 "zero_shot"
        instruct: 指令音色描述（instruct模式）
        prompt_wav: 参考音频（zero_shot模式）
        prompt_text: 参考文本（zero_shot模式）
        output_file: 输出文件
        pause_between_paragraphs: 段间停顿
    """
    paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
    all_chunks = []
    sr = cosyvoice.sample_rate

    for i, para in enumerate(paragraphs):
        print(f"  合成第 {i+1}/{len(paragraphs)} 段: {para[:30]}...")

        if mode == "instruct":
            audio, _ = synthesize_instruct(para, instruct=instruct)
        else:
            audio, _ = synthesize_zero_shot(para, prompt_wav, prompt_text)

        all_chunks.append(audio)

        if i < len(paragraphs) - 1 and pause_between_paragraphs > 0:
            silence = np.zeros(int(sr * pause_between_paragraphs), dtype=np.float32)
            all_chunks.append(silence)

    final_audio = np.concatenate(all_chunks)

    if output_file:
        sf.write(output_file, (final_audio * 32767).astype(np.int16), sr)

    return final_audio, sr

# ===== 使用示例 =====
if __name__ == "__main__":
    # 示例1：指令式生成
    text = "你好，欢迎来到今天的课程。今天我们学习人工智能的基础知识。"
    audio, sr = synthesize_instruct(
        text=text,
        instruct="用亲切的女教师声音，语速适中",
        output_file=os.path.join(OUTPUT_DIR, "cosyvoice_test.wav")
    )
    print(f"完成! 时长: {len(audio)/sr:.2f}秒")
```

### 内置参考音频

```python
# CosyVoice 自带的示例参考音频
prompt_wav = os.path.join(COSYVOICE_DIR, "asset", "zero_shot_prompt.wav")
prompt_text = "You are a helpful assistant.<|endofprompt|>希望你以后能够做的比我还好呦。"
```

---

## 🔧 CosyVoice-300M-SFT 使用方法（内置 7 音色，免克隆免调参）

> **一句话定位**：唯一自带**成品音色**的 CosyVoice 模型——不需要参考音频、不需要 instruct 指令、不需要授权，`inference_sft(文本, 音色名)` 一行出声，显存仅 **2.4GB**。正式讲述/旁白播报场景的**最低风险路径（路径 A）**。

### 部署位置

| 项目 | 路径 |
|------|------|
| 代码 | `I:\AI\CosyVoice` |
| 虚拟环境 | `I:\AI\CosyVoice\venv`（Python 3.11.5，torch 2.3.1+cu121） |
| 模型权重 | `I:\AI\CosyVoice\pretrained_models\CosyVoice-300M-SFT`（约 **5.4 GB**，modelscope `iic/CosyVoice-300M-SFT`） |
| 关键文件 | `cosyvoice.yaml`（分派到 `CosyVoice` 类）、`spk2info.pt`（**7 个音色的物理载体**）、`llm.pt`、`flow.pt`、`hift.pt`、`campplus.onnx`、`speech_tokenizer_v1.onnx` |
| 采样率 | **22050 Hz**，单声道 |
| 实测数据 | `I:\AI\files\tts_benchmark\data\cosyvoice_300m_sft.json` |

### 7 个内置音色（`list_available_spks()` 实测返回）

| 音色名 | 语言 | 音色名 | 语言 |
|--------|------|--------|------|
| `中文女` | 中文 | `英文女` | 英文 |
| `中文男` | 中文 | `英文男` | 英文 |
| `日语男` | 日语 | `韩语女` | 韩语 |
| `粤语女` | 粤语 | | |

### ⚠️ API 关键注意事项

| 易错点 | 正确做法 | 错误做法 |
|--------|---------|---------|
| 导入入口 | `from cosyvoice.cli.cosyvoice import AutoModel` | 不要直接 `import CosyVoice` |
| 模型分派 | `AutoModel(model_dir=...)` 按 `cosyvoice.yaml` 自动分派到 `CosyVoice` 类 | 目录必须存在，否则会触发 `snapshot_download` 联网下载 |
| 生成接口 | `inference_sft(tts_text, spk_id, stream=False)` | 不是 `inference_zero_shot`（那需要参考音频） |
| 返回值 | **字典**：`out["tts_speech"]` | 不是 tuple，不能 `for _, out in` |
| 音色名 | 必须是中文字符串 `"中文女"` / `"中文男"` | 不能用拼音或自造 id |
| 长文本 | 会自动切段，每段一次 yield（本测 126 字 → 2 段） | 无需手动分段 |

### 完整推理脚本模板（实测跑通 ✅）

```python
# -*- coding: utf-8 -*-
import os, sys, time, json
import numpy as np, soundfile as sf, torch

# ---- 沙箱环境（必须在 import torch 之前）----
os.environ["CUDA_VISIBLE_DEVICES"] = "0"
os.environ["PYTHONPYCACHEPREFIX"] = r"C:\Users\MSI\.trae-cn\work\pycache"   # 防 .pyc 写入被拦截
os.environ["NUMBA_CACHE_DIR"]      = r"C:\Users\MSI\.trae-cn\work\numba_cache"  # 防 librosa/numba 死锁
os.environ["HF_HUB_OFFLINE"]       = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

COSYVOICE_DIR = r"I:\AI\CosyVoice"
MODEL_DIR     = r"I:\AI\CosyVoice\pretrained_models\CosyVoice-300M-SFT"
OUT_DIR       = r"I:\AI\files\tts_output\cosyvoice300m_sft"

sys.path.insert(0, COSYVOICE_DIR)
sys.path.insert(0, os.path.join(COSYVOICE_DIR, "third_party", "Matcha-TTS"))
os.makedirs(OUT_DIR, exist_ok=True)

# ---- 强制 GPU，禁止 CPU 回退 ----
if not torch.cuda.is_available():
    print("[FATAL] CUDA 不可用，禁止 CPU 回退。"); sys.exit(2)

from cosyvoice.cli.cosyvoice import AutoModel

TEXT = "各位老师，各位同学，大家好。今天这节课……"      # 正式讲述口径，书面、平稳
SPEAKERS = [("中文女", "zh_female"), ("中文男", "zh_male")]

cosyvoice = AutoModel(model_dir=MODEL_DIR, fp16=True)      # 300M 用 fp16 足够
spks = cosyvoice.list_available_spks()                     # ['中文女','中文男','日语男','粤语女','英文女','英文男','韩语女']

for spk_id, tag in SPEAKERS:
    torch.cuda.reset_peak_memory_stats(); torch.cuda.empty_cache()
    t0, chunks = time.time(), []
    for out in cosyvoice.inference_sft(TEXT, spk_id, stream=False):
        audio = out["tts_speech"]                          # ⚠️ 字典取值
        audio = audio.squeeze().cpu().numpy() if hasattr(audio, "cpu") else np.asarray(audio).squeeze()
        chunks.append(audio)
    gen_s = time.time() - t0
    final = np.concatenate(chunks)
    sr = cosyvoice.sample_rate
    sf.write(os.path.join(OUT_DIR, f"{tag}.wav"),
             (final * 32767).astype(np.int16), sr, subtype="PCM_16")
    print(f"[{spk_id}] 音频 {len(final)/sr:.2f}s / 生成 {gen_s:.2f}s / "
          f"RTF {gen_s/(len(final)/sr):.3f} / 峰值显存 "
          f"{torch.cuda.max_memory_allocated()/1024**2:.0f} MiB")
```

### 本机实测（RTX 3060 12GB / fp16 / 2026-09-13）

| 音色 | 音频时长 | 生成耗时 | RTF | 首块延迟 | 峰值显存 | 峰值幅度 | NaN | 产出文件 |
|------|---------|---------|-----|---------|---------|---------|-----|---------|
| `中文女` | 23.34 s | 39.76 s | 1.704 | 21.07 s | 2424.5 MiB | 0.893 | 无 | `I:\AI\files\tts_output\cosyvoice300m_sft\zh_female.wav` |
| `中文男` | 24.98 s | 42.71 s | 1.709 | 22.72 s | 2444.7 MiB | 0.327 | 无 | `I:\AI\files\tts_output\cosyvoice300m_sft\zh_male.wav` |

- 公共参数：模型加载 40.9 s、采样率 22050 Hz、文本 126 字（切 2 段）、**一次跑通 ✅**
- **注意音量差异**：男声音色峰值幅度仅 0.327（女声 0.893），同文本男声明显偏轻，如需配对使用请做响度归一化（如统一拉到 -1 dBFS 或 -16 LUFS）。

### 性能特征与瓶颈（重要）

| 观察 | 说明 |
|------|------|
| RTF ≈ 1.70 | 略慢于实时，远慢于同机的 CosyVoice 3（1.63 含加载 / 纯推理 1.24）、GPT-SoVITS（0.76） |
| 瓶颈在 `flow.decoder.estimator.fp32.onnx` | 该 ONNX 声学解码器**跑在 CPU 上**（onnxruntime），GPU 只承担 LLM/flow，故 GPU 利用率不高、整体 RTF 被 CPU 段拖住；这是 CosyVoice v1 架构特性，非配置错误 |
| 显存极省 2.4 GB | 300M 参数 + fp16，是全部已装模型里最省的，可与其它任务共享显卡 |
| 首块延迟 ~21 s | `stream=False` 下需等整段（约 11.7 s 音频）生成完，首块延迟≈半段耗时；如需低延迟改 `stream=True` |

### 下载方式（复现用）

```powershell
& 'I:\AI\CosyVoice\venv\Scripts\python.exe' -c "from modelscope import snapshot_download; snapshot_download('iic/CosyVoice-300M-SFT', local_dir=r'I:\AI\CosyVoice\pretrained_models\CosyVoice-300M-SFT')"
```

---

## 🔧 Fish Speech S2 Pro 使用方法

### 环境要求

```powershell
# 使用 Fish Speech 虚拟环境
& I:\AI\FishSpeech\venv\Scripts\Activate.ps1

# 注意：12GB显存需限制 max_seq_len
# MAX_SEQ_LEN = 4096
```

### 推理脚本模板

```python
import os
import sys
import time
import torch
import numpy as np
import soundfile as sf

# ===== 配置 =====
FISH_DIR = r"I:\AI\FishSpeech"
CHECKPOINT_DIR = os.path.join(FISH_DIR, "checkpoints")
OUTPUT_DIR = r"<输出目录>"

sys.path.insert(0, FISH_DIR)
os.makedirs(OUTPUT_DIR, exist_ok=True)

device = "cuda" if torch.cuda.is_available() else "cpu"
precision = torch.bfloat16
MAX_SEQ_LEN = 4096  # 12GB显存优化值

# ===== 加载模型 =====
print("正在加载 Fish Speech S2 Pro 模型...")

from fish_speech.models.text2semantic.inference import load_codec_model, init_model

# DAC 声码器
codec = load_codec_model(
    codec_checkpoint_path=os.path.join(CHECKPOINT_DIR, "codec.pth"),
    device=device,
    precision=precision,
)

# Text2Semantic 模型
model, decode_one_token = init_model(
    checkpoint_path=CHECKPOINT_DIR,
    device=device,
    precision=precision,
    max_seq_len=MAX_SEQ_LEN,
)

print("模型加载完成!")

def synthesize(text, reference_audio=None, reference_text=None,
               temperature=0.7, top_p=0.9, output_file=None):
    """
    Fish Speech 推理
    
    Args:
        text: 待合成文本（支持中英文混合）
        reference_audio: 参考音频路径（音色克隆）
        reference_text: 参考音频文本
        temperature: 温度，越低越稳定
        top_p: 核采样阈值
        output_file: 输出文件
    """
    from fish_speech.inference_engine import InferenceEngine

    engine = InferenceEngine(
        config_path=os.path.join(CHECKPOINT_DIR, "config.json"),
        model_path=CHECKPOINT_DIR,
        codec_path=os.path.join(CHECKPOINT_DIR, "codec.pth"),
        device=device,
        max_seq_len=MAX_SEQ_LEN,
    )

    audio, sr = engine.infer(
        text=text,
        reference_audio=reference_audio,
        reference_text=reference_text,
        temperature=temperature,
        top_p=top_p,
    )

    if output_file:
        sf.write(output_file, audio, sr)

    return audio, sr

def synthesize_long_text(text, reference_audio=None, reference_text=None,
                         temperature=0.7, top_p=0.9,
                         output_file=None, pause_between_paragraphs=1.0):
    """
    长文本合成
    
    注意：S2 Pro 4.56B 推理较慢，长文本建议分段后生成
    """
    paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
    all_chunks = []
    sr = 44100  # Fish Speech 默认采样率

    for i, para in enumerate(paragraphs):
        print(f"  合成第 {i+1}/{len(paragraphs)} 段: {para[:30]}...")
        t0 = time.time()

        audio, sr = synthesize(
            text=para,
            reference_audio=reference_audio,
            reference_text=reference_text,
            temperature=temperature,
            top_p=top_p,
        )

        elapsed = time.time() - t0
        duration = len(audio) / sr
        print(f"    耗时: {elapsed:.1f}s, 时长: {duration:.1f}s, RTF: {elapsed/duration:.2f}")

        all_chunks.append(audio)

        if i < len(paragraphs) - 1 and pause_between_paragraphs > 0:
            silence = np.zeros(int(sr * pause_between_paragraphs), dtype=np.float32)
            all_chunks.append(silence)

    final_audio = np.concatenate(all_chunks)

    if output_file:
        sf.write(output_file, final_audio, sr)

    return final_audio, sr

# ===== 使用示例 =====
if __name__ == "__main__":
    text = """你好，这是一段 Fish Speech 的测试音频。

Hello, this is a test of Fish Speech text to speech.

中英文混合朗读测试：Today we will learn about 人工智能技术的发展历程。"""

    audio, sr = synthesize_long_text(
        text=text,
        temperature=0.7,
        top_p=0.9,
        output_file=os.path.join(OUTPUT_DIR, "fish_test.wav"),
    )
    print(f"完成! 总时长: {len(audio)/sr:.2f}秒")
```

### 注意事项

- S2 Pro 模型大（4.56B参数，LLM 权重 ~8.7GB + 声码器 1.78GB），推理较慢，适合高质量离线生成
- 中英混读效果是三个模型中最好的；音色克隆效果最佳，但需要质量较好的参考音频

### 显存优化（RTX 3060 12GB 实测成功 ✅）

**推荐硬件**：Fish Audio S2 官方要求 **≥24GB 显存**，A800/H200 推荐；
RTX 3060 **12GB 属最低可运行档**（FP16 推理约需 9.9GB），必须激进优化，否则反复 OOM。

**已实测在 12GB 卡上成功生成 20 段/351s 音频**的完整方案：

1. **改 `I:\AI\FishSpeech\checkpoints\config.json`**：`text_config.max_seq_len` 32768 → **4096**（省 ~5.1GB 显存，提速 1.7×）。
2. **强制 GPU（禁止 CPU 回退）**：`os.environ["PYTORCH_CUDA_ALLOC_CONF"]="expandable_segments:True"`、`os.environ["TOKENIZERS_PARALLELISM"]="false"`，启动即 `assert torch.cuda.is_available()`。
3. **必须分阶段加载，禁止 LLM+Decoder 同载**（同载即占满 12GB→首段生成 OOM）：
   - 加载 Decoder → 编码参考音频（峰值 ~4.58GB）→ 卸载
   - 加载 LLM → 逐段生成 VQ tokens（峰值 ~8.58GB，KV 后 ~9.14GB）→ 存 pkl → 卸载
   - 加载 Decoder → 解码 → 保存
   - 参考实现：`I:\AI\files\generate_elaborate_fishspeech_3phase_v2.py`
4. **解码必须分块**：整段 `decoder.from_indices()` 会一次性膨胀到 ~18GB OOM。把每段码序列切成 **200 帧/块**（`codes[:, :, start:end]`）分别解码再 `np.concatenate`，峰值压到 **4.59GB**。参考实现：`I:\AI\files\decode_elaborate_fishspeech_chunked.py`；token 缓存 `fish_speech_tokens_v2.pkl` 可复用，解码阶段 <1 分钟。
5. **低版本/沙箱排错**：导入 `fish_speech` 会在其源码目录写 `.pyc`，被沙箱拦截（无害，仅致进程 exit code 1，不影响 wav 写出）；可通过 `PYTHONPYCACHEPREFIX` 指定可写缓存目录规避。
6. **生成耗时参考**：20 段 tokens 约 29 分钟（长段 ~100-150s），解码约 1 分钟。

---

## 🔧 VibeVoice 1.5b 使用方法（🚀 默认首选，长文本/多人一次成型）

微软自研 AR + 扩散架构语音模型，**一次生成整段长文本（支持最长 90 分钟）**，无需分段拼接；支持中/英等多语言、最多 4 说话人。默认首选（长文本/多人一次成型），纯速度最快为 GPT-SoVITS（见基准对比）。

### 部署位置

| 项目 | 路径 |
|------|------|
| 代码 | `I:\AI\VibeVoice` |
| 虚拟环境 | `I:\AI\VibeVoice\venv`（Python 3.11） |
| 模型权重 | `I:\AI\VibeVoice-models\microsoft\VibeVoice-1.5b`（约 5.2GB） |
| 推理脚本（原版） | `I:\AI\VibeVoice\demo\inference_from_file.py` |
| **推理脚本（优化版，2.88× 提速）** | `I:\AI\files\tts_benchmark\vibevoice_opt_v3.py --stage full`（需先 `$env:PYTHONPATH="I:\AI\files\tts_benchmark\py_deps"`） |
| 中文音色样本 | `I:\AI\VibeVoice\demo\voices\zh-Bowen_man.wav`（Bowen 男）、`zh-Xinran_woman.wav`（Xinran 女）、`zh-Anchen_man_bgm.wav` |
| 采样率 | 24 kHz，单声道 |

> **速度提示（2026-09-06 实测）**：原版 RTF 3.04 → 优化版 **RTF 1.055**（steps=5 + TF32 + flash-attn + compile + cfg=1.0 快速路径补丁），显存 7683 → 5604 MiB。长文本生产建议直接用优化版脚本；批量小段或嫌编译预热慢（41.5s/进程）可用原版脚本 + 手动加 TF32 三行 + steps=5（RTF ~1.6）。详见下方「推理速度优化方案」章节。

### 输入文本格式（关键）

文本必须是 `Speaker N: 正文` 逐行格式，`N` 从 1 开始计段。**单说话人**：全部正文都写 `Speaker 1:` 开头的多行即可。**多说话人**：按段落交替换行，每段 `Speaker N:` 开头即可（同一个人继续说话继续用同一 N）。示例：

```
Speaker 1: 同学们，现在我们来做一个小型的教材二次开发实践。
Speaker 2: 好的，老师。我们先看一下教材的活动设计。
Speaker 1: 大家请看第180页的例7.2，我们来分析这三个活动。
```

> 注意：不要混入 Markdown 标记、`【】`舞台指令等非朗读字符。英文单词前后留空格。
> 换行（`Speaker N:`）即自然停顿；句内靠标点控制停顿。

### 命令行调用（推荐，一步生成）

```powershell
# 在 VibeVoice 项目目录运行（cwd = I:\AI\VibeVoice）
& "I:\AI\VibeVoice\venv\Scripts\python.exe" demo\inference_from_file.py `
  --model_path "I:\AI\VibeVoice-models\microsoft\VibeVoice-1.5b" `
  --txt_path "demo\text_examples\cn_lecture_2p.txt" `
  --speaker_names Bowen Xinran `     # 按顺序把 Speaker 1→Bowen(男)、Speaker 2→Xinran(女)
  --output_dir "outputs"
```

**参数说明：**
- `--speaker_names` 依次把 `Speaker 1`、`Speaker 2`…映射到音色。可用名：`Bowen`（男）、`Xinran`（女）、`Anchen`（男）。单说话人传一个名字即可。
- `--txt_path`：你的授课稿 txt（用上面 `Speaker N:` 格式）。
- `--output_dir`：输出目录，默认在该目录生成 `{文件名}_generated.wav`。
- `--model_path`：默认是 HF 名，跑本地必须显式指向本地目录。
- `--cfg_scale`：清晰度参数，默认 1.3 即可。

### 封装函数式调用（合成长文本或自定义）

```python
import os, subprocess

VIBE_DIR = r"I:\AI\VibeVoice"
VENV_PY  = os.path.join(VIBE_DIR, "venv", "Scripts", "python.exe")
MODEL    = r"I:\AI\VibeVoice-models\microsoft\VibeVoice-1.5b"

def vibevoice_tts(txt, speaker_names, output_dir, out_name="output"):
    """调官方 inference_from_file.py 生成音频。txt 为 Speaker N: 格式的多行文本"""
    txt_path = os.path.join(VIBE_DIR, "demo", "text_examples", f"{out_name}.txt")
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write(txt)
    cmd = [
        VENV_PY, "demo/inference_from_file.py",
        "--model_path", MODEL,
        "--txt_path", txt_path,
        "--speaker_names", *speaker_names,
        "--output_dir", output_dir,
    ]
    subprocess.run(cmd, cwd=VIBE_DIR, check=True)
    return os.path.join(output_dir, f"{out_name}_generated.wav")
```

### 常用中文音色&映射速查

| 你说的话（Speaker N 序号） | --speaker_names 对应 | 音色 |
|------|------|------|
| 单说话人（全用 Speaker 1） | `Bowen` | 中文男声 |
| 单说话人（全用 Speaker 1） | `Xinran` | 中文女声 |
| 双人对话 | `Bowen Xinran` | 男 + 女 |
| 多人播客 | `Bowen Xinran Anchen` | 男 + 女 + 男 |

### 注意事项 / 坑

- **Windows 下 `flash_attention_2` 装不上**：推理脚本会自动回退 SDPA（官方提示"质量可能略低"，实测质量正常），无需手动处理。
- **跑长文本一次到位**：1.5b 支持长音频，直接整段 `Speaker N:` 文本放进 txt 一次生成即可，不要像 Fish Speech 那样分段。
- **实测（RTX 3060 12GB）**：88.9s 中文双声长音频，生成 157s，RTF 1.77×，输出 24kHz 单声道，峰值 0.54 无削波、无 NaN。
- 模型 bf16 加载约需半分钟；首轮 token 较慢但整体吞吐高。
- 完整部署流程见 `tts-deploy` skill 的「VibeVoice 1.5b」章节。
- **🚨 processor 硬编码 Qwen tokenizer（2026-10-02 实测已修）**：`VibeVoiceProcessor` 按模型目录 `preprocessor_config.json` 的 `language_model_pretrained_name`（默认 `Qwen/Qwen2.5-1.5B`）加载 tokenizer，HF 缓存没有就报 `OSError: Can't load tokenizer`。修法：hf-mirror 下 4 个小文件（tokenizer.json / tokenizer_config.json / vocab.json / merges.txt，共 ~11MB）到 `I:\AI\VibeVoice-models\Qwen2.5-1.5B-tokenizer\`，再把 preprocessor_config.json 该键改成本地路径（路径含 "Qwen" 即可通过小写校验）。本机已修好。
- **🚨 音色传路径会触发 librosa→numba 编译崩（2026-10-02 实测）**：`_load_audio_from_path` 对 wav 直接 `import librosa`，numba 报 `'function' object has no attribute 'get_call_template'`（冷热 numba 缓存都崩，与 NUMBA_CACHE_DIR 无关）。修法：`soundfile.read(音色, dtype="float32")` 预载 ndarray 直接传 `voice_samples=[[wav_array]]`（processor 原生支持裸 ndarray），librosa 永不 import。可复用驱动脚本 `I:\AI\files\tts_output\vibevoice_h3_30s\vibevoice_h3_30s.py`（单进程多段连跑）。
- **🚨 processor 调用必须带 `padding=True, return_tensors="pt", return_attention_mask=True`**：否则 input_ids 是 list，`model.generate` 报 `'list' object has no attribute 'shape'`。
- **实测补充（2026-10-02，短篇 3 段直驱）**：TF32+ddpm 5 步+cfg 1.2+SDPA，38 字/段：7.33s/8.93s/8.40s 音频，单段生成 14.5/16.3/15.0s，RTF 1.79–1.97，峰值 5603MiB，峰值幅度 0.33–0.37 无削波；产物 `digital_human_work/产物/云端H3讲稿_VibeVoice_Xinran_段{1,2,3}.wav` + 全篇 24.7s。

### ⚡ 推理速度优化方案（CPU 高 / GPU 低专项）

**问题现象**：RTX 3060 12GB 下推理 RTF ≈ 3.04，GPU 利用率仅 20-30%，CPU 持续满载 → **典型的 CPU 调度瓶颈**。

#### 瓶颈根因分析

VibeVoice 采用 **AR-LLM + 扩散解码器** 架构：每生成 1 个语义 token，扩散头要跑 **10 步 DDPM** 去噪，即每 token 触发 10 次前向传播 + 10 次 CUDA kernel 启动。Windows 下 CUDA kernel launch 开销本就高于 Linux，加上无 FlashAttention（SDPA 替代），导致 **CPU 在调度 kernel 上花的时间 > GPU 实际计算时间**，GPU 频繁空转。

| 瓶颈因素 | 影响程度 | 说明 |
|---------|---------|------|
| DDPM 步数过多（默认 10 步/token） | ⭐⭐⭐⭐⭐ | 扩散头占推理总耗时 ~60%，步数减半直接省一半扩散时间 |
| 无 FlashAttention（SDPA 开销大） | ⭐⭐⭐⭐ | SDPA 比 flash-attn-2 慢 30-50%，且 CPU 调度开销更大 |
| Windows CUDA kernel launch 开销 | ⭐⭐⭐⭐ | 每步扩散需多次 kernel launch，CPU 端调度成瓶颈 |
| CFG 分类器自由引导 | ⭐⭐⭐ | cfg=1.3 时需跑 2 次前向（有条件+无条件），降 cfg 可省 |
| 默认未开 TF32 加速 | ⭐⭐ | Ampere 架构 matmul 用 TF32 可提速 10-20% |
| `torch.compile` 未使用 | ⭐⭐⭐ | 可融合 kernel、减少 launch 次数，显著降低 CPU 开销 |

#### 分级优化方案（按投产比排序）

**🟢 第一级：参数级优化（零成本，立竿见影，预计 1.6-2.0× 提速）**

只需修改 2 个参数 + 加 3 行环境配置：

```python
import torch
# 1. 开启 TF32（Ampere 架构 matmul 提速 10-20%）
torch.backends.cuda.matmul.allow_tf32 = True
torch.backends.cudnn.allow_tf32 = True
# 2. 启用 memory-efficient SDP（显存效率更好，间接提速）
torch.backends.cuda.enable_mem_efficient_sdp(True)

# 3. 减少 DDPM 推理步数：10 → 5（扩散时间减半，质量可接受）
model.set_ddpm_inference_steps(num_steps=5)

# 4. 降低 CFG：1.3 → 1.2（减少无条件前向的权重，略省时间）
outputs = model.generate(..., cfg_scale=1.2, ...)
```

**实测收益（2026-09-06）**：RTF 从 3.04 → **1.606**（提速 1.89×）。  
**质量影响**：DDPM 5 步 + cosine schedule 下，扩散质量下降不明显（VibeVoice 用 v-prediction + cosine，少步长鲁棒性好）；CFG 略降对自然度影响轻微。  
**验证脚本**：`I:\AI\files\tts_benchmark\vibevoice_opt_v3.py --stage l1`

**🟡 第二级：编译级优化（triton-windows + flash-attn + torch.compile，需与 L4 补丁搭配）**

实测结论（重要）：**compile/flash-attn 单独上没有收益**（cfg=1.2 下 RTF 1.606 → 1.654 反而略慢），只有与 cfg=1.0 快速路径搭配才见效（1.188 → 1.055，+12%）。原因：1.5B 模型 + 短序列下注意力不是瓶颈；compile 的收益来自 reduce-overhead CUDA Graphs 降低 launch 开销，但 dynamic 语言模型每步形状变化带来重编译开销；cfg=1.0 后扩散头 batch 减半、kernel 更规整，CUDA Graphs 才吃到红利。

落地三件套（本机已全部装好）：
1. **triton 3.4.0**（triton-windows）：沙箱拦截 venv 安装 → 解压到 `I:\AI\files\tts_benchmark\py_deps\triton`，运行时 `PYTHONPATH` 旁路
2. **flash-attn 2.7.4**（mjun0812 预编译 wheel）：同样 py_deps 旁路，加载时 `attn_implementation="flash_attention_2"`
3. **torch.compile 分模块包装**：

```python
# Windows 必须：static_cuda_launcher 指针转 C long 溢出（torch 2.8.0 已知 bug）
torch._inductor.config.use_static_cuda_launcher = False
# 扩散头：CUDA Graphs 吃 launch 开销；LLM：dynamic 适应逐步增长的序列
model.model.prediction_head = torch.compile(model.model.prediction_head, mode="reduce-overhead", fullgraph=False)
model.model.language_model = torch.compile(model.model.language_model, dynamic=True, fullgraph=False)
```

**🔴 第三级（L4）：cfg=1.0 快速路径补丁 —— 收益第二大（1.606 → 1.055 的主力）**

原版代码 `sample_speech_tokens()` 把正负条件 `torch.cat` 成双倍 batch 无条件计算，cfg=1.0 时数学上负向分支完全多余但照跑不误。需给 `I:\AI\VibeVoice\vibevoice\modular\modeling_vibevoice_inference.py` 打 5 处补丁（本机已打，备份 `modeling_vibevoice_inference.py.bak`）：LLM 生成循环与扩散头两处加 `if cfg_scale == 1.0: 跳过负向前向`。核心补丁：

```python
def sample_speech_tokens(self, condition, neg_condition, cfg_scale=3.0):
    self.model.noise_scheduler.set_timesteps(self.ddpm_inference_steps)
    if cfg_scale == 1.0:
        # fast path: 跳过整个负向半边（扩散 batch 减半，无 CFG 混合）
        condition = condition.to(self.model.prediction_head.device)
        speech = torch.randn(condition.shape[0], self.config.acoustic_vae_dim).to(condition)
        for t in self.model.noise_scheduler.timesteps:
            eps = self.model.prediction_head(speech, t.repeat(speech.shape[0]).to(speech), condition=condition)
            speech = self.model.noise_scheduler.step(eps, t, speech).prev_sample
        return speech
    # 原版 CFG 路径……
```

质量风险：cfg=1.0 相当于关闭分类器自由引导，音色相似度可能轻微下降（社区评价"轻微"）；实测音频无 NaN/削波（峰值 0.449）。不满意可回 cfg=1.2（此时不需要补丁收益，RTF 1.606）。

**🟣 第四级：量化加速（AWQ 量化 LLM）** —— 未实施，复杂度高，前三级已把 RTF 压到 1.055，暂无必要。

#### 实测优化对比（RTX 3060 12GB，2026-09-06，同一 benchmark_plain.txt）

| 配置 | steps | cfg | flash-attn | compile | 实测 RTF | tok/s | 提速 | 峰值显存 |
|------|-------|-----|-----------|---------|---------|-------|------|---------|
| 基线（原版） | 10 | 1.3 | ❌ | ❌ | 3.04 | 2.49 | 1.00× | 7683 MiB |
| L1 参数级 | 5 | 1.2 | ❌ | ❌ | 1.606 | 4.71 | 1.89× | 5604 MiB |
| L2L3 编译级 | 5 | 1.2 | ✅ | ✅ | 1.654 | 4.57 | 1.84× | 5604 MiB |
| L1+L4（无编译对照） | 5 | 1.0 | ❌ | ❌ | 1.188 | 6.36 | 2.56× | 5604 MiB |
| **全套 L1-L4（推荐）** | 5 | 1.0 | ✅ | ✅ | **1.055** | **7.16** | **2.88×** | 5604 MiB |

数据 JSON：`I:\AI\files\tts_benchmark\data\vibevoice_v3_{l1,l2l3,l1f,full}.json`

#### 生产跑法（固化脚本，4 个环境坑已内置修复）

```powershell
# triton + flash-attn 旁路加载（沙箱拦截 venv 安装的替代方案）
$env:PYTHONPATH = "I:\AI\files\tts_benchmark\py_deps"
& "I:\AI\VibeVoice\venv\Scripts\python.exe" "I:\AI\files\tts_benchmark\vibevoice_opt_v3.py" --stage full
# 输出：out\vibevoice_v3_full.wav（24kHz），RTF ≈ 1.06
```

脚本头部内置的 4 个 Windows 修复（复用到其它脚本时必须带上）：
1. `HF_HUB_OFFLINE=1` + `TRANSFORMERS_OFFLINE=1` —— 防 processor 阶段 HF 网络请求挂死
2. `NUMBA_CACHE_DIR` 重定向到 `tts_benchmark\numba_cache` —— 防 import librosa 时 numba JIT 缓存在 I: 盘死锁
3. `torch._inductor.config.use_static_cuda_launcher = False` —— Windows 指针溢出 bug
4. `PYTHONPATH=py_deps` —— triton/flash-attn 旁路

详细方案与社区调研：`I:\AI\files\vibevoice-optimization-v2.html`

#### 云端文本规划实验（2026-09-12 实测，DDPM 10 步 / CFG 1.3）

**用法**（规划产物由 agent 云端生成，本地只做合成）：

```powershell
$env:PYTHONPATH = "I:\AI\files\tts_benchmark\py_deps"
# A 组：云端规划文本 + 10 步 / 1.3 + 全加速栈
& "I:\AI\VibeVoice\venv\Scripts\python.exe" "I:\AI\files\tts_benchmark\vibevoice_cloudplan_bench.py" --mode planned --steps 10 --cfg 1.3 --tag A
# B 组：原文对照（同配置，隔离文本规划收益）
& "I:\AI\VibeVoice\venv\Scripts\python.exe" "I:\AI\files\tts_benchmark\vibevoice_cloudplan_bench.py" --mode raw --steps 10 --cfg 1.3 --tag B
# C 组：规划文本但不编译
& "I:\AI\VibeVoice\venv\Scripts\python.exe" "I:\AI\files\tts_benchmark\vibevoice_cloudplan_bench.py" --mode planned --steps 10 --cfg 1.3 --tag C --no-compile
```

关键前提：**原版默认档就是 10 步 / CFG 1.3**（源码 `demo\inference_from_file.py` 第 379 行硬编码 `set_ddpm_inference_steps(num_steps=10)`，`--cfg_scale` default=1.3），它唯一缺的是 TF32 + flash-attn + `torch.compile`。因此「原版默认 vs A」构成一组干净的单变量对照。

| 组别 | 文本来源 | steps | cfg | 加速栈 | 生成段(s) | 音频(s) | RTF | 每帧(ms) | tokens | 峰值显存 |
|------|---------|-------|-----|--------|----------|---------|-----|----------|--------|---------|
| 原版默认 | 同一语料 | 10 | 1.3 | ❌ | 514.98 | 169.60 | 3.036 | 401.7 | 1282 | 7683 MiB |
| 优化档 | 同一语料 | 5 | 1.0 | ✅ | 195.89 | 185.73 | **1.055** | 139.7 | 1403 | 5604 MiB |
| **A** 规划 | 云端 agent 产物 | 10 | 1.3 | ✅ | 284.40 | 169.87 | 1.674 | 221.5 | 1284 | 5604 MiB |
| B 原文 | `benchmark_corpus.md` | 10 | 1.3 | ✅ | 282.94 | 164.67 | 1.718 | 227.3 | 1245 | 5604 MiB |
| C 规划 | 云端 agent 产物 | 10 | 1.3 | 仅 flash | 321.15 | 163.07 | 1.969 | 260.5 | 1233 | 5604 MiB |

> 口径：原版默认的 `wall_s` 599.71 含加载与预填约 84.7 s，上表统一用**生成段**口径对齐。数据 JSON：`I:\AI\files\tts_benchmark\data\vibevoice_cloudplan_*.json`。

**三条结论（如实呈现）：**

1. **云端文本规划不改变本地 RTF**。A vs B：1.674 vs 1.718（每帧 −5.8 ms，−2.6%），而两组生成 token 数本身相差 3.1%、音频时长相差 5.2 s，属逐帧采样随机性。正确表述是"文本规划对本地 RTF 的影响在当前测量精度下**不可分辨**"。原因是原始管线里文本只经过 tokenize 与 prefill（秒级），并不存在一块可供卸载的"本地文本规划算力"。
2. **本轮最大的单项收益来自加速栈**，而非文本规划。原版默认与 A 同为 10 步 / 1.3，仅加装 TF32 + flash-attn + `torch.compile`，RTF 3.036 → 1.674（**1.81×**，每帧 −180.2 ms）。
3. **云端规划的价值在质量与流程**，不在速度：`text_plan_local_gpu_s` 实测 0.0 s（本地 GPU 不参与文本处理）；剔除 1 条会被误读的 meta 朗读指示；产出 21 条发音提示与 15 处标点/结构改写，5 段字符数（240/266/286/168/436）与原文严格一致，说明是"标点与结构化改写"而非增删内容。

**每帧预算拆解**（7.5 Hz，帧预算 133.3 ms）：

| 档位 | LLM 前向 | DDPM 扩散 | 声学解码+语义重编码+调度 | 合计 |
|------|---------|-----------|------------------------|------|
| 优化档 5 步 / 1.0（1 次前向） | 51.9 | 22.9 | 64.8 | 139.7 |
| A · 10 步 / 1.3（2 次前向） | 103.8 | 49.3 | 68.4 | 221.5 |
| C · 10 步 / 1.3（无 compile） | 103.8 | 49.3 | 107.4 | 260.5 |
| 帧预算（7.5 Hz 实时线） | — | — | — | **133.3** |

**硬判据：10 步 / CFG 1.3 在这台机器上不可能实时。** 即使把固定开销理想化压到 0，仅 LLM 双前向 + 双批扩散就需 103.8 + 49.3 = **153.1 ms/帧 > 133.3 ms**。CFG 快速路径的源码依据：`modeling_vibevoice_inference.py` 第 629 行 `if cfg_scale == 1.0: negative_condition = positive_condition`、第 706 行 `if cfg_scale == 1.0:` 走单批前向；取 1.3 后两条快速路径同时失效，LLM 前向翻倍、扩散按双批计算。

**本次踩坑与解决：**

| 问题 | 现象 | 解决 |
|------|------|------|
| raw 模式把 md 小节标签当正文 | 输入字符数 1604、切出 10 段（应为 1455 字符 / 5 段） | 正则过滤行首 `#`、`-` 等标记行，并加 `assert len(paras) == 5` 断言兜底 |
| C 组以 exit 1 结束 | 沙箱拦截 `__pycache__/*.pyc` 写入（einops、`modeling_vibevoice_inference`） | **非致命**：音频、日志、指标 JSON 均已完整落盘，实测耗时未受影响；脚本已设 `PYTHONPYCACHEPREFIX` 缓解 |
| A/B 字符数必须严格相等 | 否则"文本长度"成为混杂变量 | 两组固定 1455 字符 / 5 段，差异只可能来自标点与结构化改写 |
| 跨轮对照基线口径不一致 | 原版默认系历史基线，`wall_s` 含加载 | 统一改用**生成段**口径（原版 514.98 s）后再比较 |

---

## 📊 本机基准性能对比（RTX3060 12GB）

> **统一基准语料**：同一段中英混合教学讲稿（5 段，含专业术语/生僻字/长句断句），文件 `I:\AI\files\tts_benchmark\benchmark_plain.txt`。采集器统一 `nvidia-smi` 峰值显存 + 端到端耗时（含模型加载）。数据 JSON 在 `I:\AI\files\tts_benchmark\data\*.json`。

| 模型 | 音频时长 | 采样率 | 端到端耗时(含加载) | RTF(端到端) | 峰值显存 | 一次跑通 | 备注 |
|------|---------|--------|----------------|-----------|---------|---------|------|
| **GPT-SoVITS** v4 | 240.8s | 48kHz | 183.5s | **0.76** | 4816 MiB | ✅ | 加载仅 7.9s，纯推理 RTF 0.69，**速度第一** |
| **VibeVoice 优化版** 1.5b | 185.7s | 24kHz | ~259s（含编译预热 41.5s + 加载 15.2s） | 1.39 | **5604 MiB** | ✅ | 纯推理 RTF **1.055**（7.16 tok/s，2.88× 提速）；`vibevoice_opt_v3.py --stage full` |
| **CosyVoice 3** 0.5B | 211.3s | 24kHz | 344.7s | 1.63 | 5716 MiB | ✅ | 纯推理 RTF 1.24，加载约 80s |
| **VibeVoice 原版** 1.5b | 169.6s | 24kHz | 599.7s | 3.54 | 7683 MiB | ✅ | 加载约 85s，纯推理 RTF 3.04；steps=10/cfg=1.3 默认配置 |
| **Fish Speech S2** 4.56B | 205.7s | 44.1kHz | 解码30s(复用tokens) / tokens生成本身约1227s | — | 12079 MiB | ✅ | 分块解码成功；tokens 生成为瓶颈，解码 RTF 仅 0.15；峰值近 12GB 满载 |
| **CosyVoice-300M-SFT** 300M ⚠️ | 23.3s / 25.0s | 22.05kHz | 加载 40.9s + 生成 39.8s / 42.7s | 1.70 / 1.71 | **2424 / 2445 MiB** | ✅ | ⚠️ **非统一语料**（126 字短稿，仅中文，2 音色），横向参考用；**显存最省** |

**结论（如实客观呈现）：**
- **纯生成速度排名：GPT-SoVITS > VibeVoice 优化版 > CosyVoice 3 > VibeVoice 原版 > Fish Speech**。GPT-SoVITS 端到端最快（RTF 0.76）；VibeVoice 优化后纯推理 RTF 1.055 接近实时，且保留**一次生成整段长文本/多人对话脚本**的核心优势，长文本默认首选。
- **显存峰值排名（低→高）**：GPT-SoVITS(4.8GB) < VibeVoice 优化版(5.6GB) < CosyVoice 3(5.7GB) < VibeVoice 原版(7.7GB) < FishSpeech(12GB 满载)。
- 音频语速差异会导致不同模型对同一文本产出不同时长（GPT 240s 最慢最自然，VibeVoice 169s 最快但略急）；Fish 205.7s 分块解码一次跑通。

**因此"选哪个"的务实建议：**
- 长文本/多人对话、需要一次成型 → **VibeVoice**（默认首选）
- 纯速度优先、短篇 → **GPT-SoVITS**
- 中文情感/讲故事、均衡 → **CosyVoice 3**
- 最高音质且有耐心、能承受解码调参 → **Fish Speech S2**（12GB 需更多优化）

### 本次实验踩坑与解决（写回参考）

| 问题 | 现象 | 解决 |
|------|------|------|
| GPT-SoVITS 语言码不合法 | `text_lang="zh_en"` → `AssertionError: text_lang not in configs.languages` | v4 无 `zh_en`，中英混合用 `text_lang="auto"`（自动逐句识别）；prompt_lang 用参考音频语言 `zh` |
| Fish Speech 整段解码 OOM | `from_indices` 整段解码 → 12GB 全满、allocted 超 18GB 崩 | 必须**分块解码**（100 帧/块，失败退 40 帧），且本卡上 expandable_segments 不生效易碎片；长音频仍可能需更小块/降 bf16 |
| Fish 解码 `Can't call numpy() on Tensor that requires grad` | `from_indices` 输出带梯度，直接 `.numpy()` 报错 | 分块后用 `.squeeze().detach().cpu().numpy()`（复用 tokens 单独解码 + detach 即可一次跑通） |
| argparse 子命令参数冲突 | 采集器 `--cmd` 被子命令 `--model_path` 抢占 | 采集器用 `--` 分隔元参数与子命令（见 `run_bench.py`） |
| FishDecoder 传目录当权重 | `torch.load(checkpoints 目录)` → PermissionError | decoder 权重必须指 `checkpoints/codec.pth`，不是目录 |
| Fish 解码参考音频缺中文 | 需中文音色提示 | 复用 CosyVoice 内置 `asset/zero_shot_prompt.wav` + 文本"希望你以后能够做的比我还好呦"作 Fish 参考 |
| CosyVoice-300M-SFT 首次运行会联网拉 wetext 资源 | 日志出现 `https://www.modelscope.cn/api/v1/models/pengzhendong/wetext` 与 `Downloading [zh/itn/*.fst]`，看似卡顿 | 属**正常首次初始化**（约 1-2 分钟，下载文本正则化 fst），之后本地缓存命中；`HF_HUB_OFFLINE` 拦不住 modelscope 域，无需处理 |
| CosyVoice-300M-SFT 未装 `ttsfrd` | `frontend.py` 自动回退，日志输出 `use wetext frontend` | 正常回退路径，**不是错误**；如要更快前端可另装 `pretrained_models/CosyVoice-ttsfrd` |
| CosyVoice-300M-SFT RTF 约 1.7，GPU 利用率偏低 | 以为配置错了 | 瓶颈是 `flow.decoder.estimator.fp32.onnx` **在 CPU（onnxruntime）上跑**，CosyVoice v1 架构特性；GPU 只做 LLM/flow，CPU 段拖住整体速度 |
| CosyVoice-300M-SFT 男声音量明显偏小 | 同文本 `中文男` 峰值幅度 0.327 vs `中文女` 0.893 | 内置音色自带响度差异，成品音频需做响度归一化（如 -16 LUFS）后再用 |
| 脚本打印 `[done]` 后 PowerShell 仍报 `TRAE Sandbox Error: hit restricted`、exit code=1 | 误判为脚本失败 | 实为 **Tee-Object 管道退出阶段的沙箱噪声**；只要见到 `[done]` 且 wav/json 已落盘即为成功，产物完整 |

### 每次调用后自动更新 skill（必做规则）

> 每次成功用本 skill 完成一次文字转音频后，**必须**：
> 1. 记录该次使用的模型、文本长度、`端到端耗时`、`RTF`、`峰值显存`、`音频时长`、`采样率`、是否一次跑通；
> 2. 若遇到报错/坑，1 条简明记法追加进上方表格；
> 3. 将新增数据追加/刷新到本文件"基础性能对比"区，并**覆盖安装**（写回本 SKILL.md）；
> 4. 数据保存单：`I:\AI\files\tts_benchmark\data\<模型>.json`（用 `run_bench.py`, `--` 传子命令）。

---

## ☁️ VibeVoice 云端卸载可行性（结论：只卸载"文本规划"，不要拆模型）

> **完整报告**：`I:\AI\files\vibevoice-cloud-offload\vibevoice-cloud-offload.html`
> **数据来源**：`tts_benchmark\data\vv_module_microbench.json`、`vv_cloud_split_sim.json`、`vv_cloud_text_offload.json`、`net_rtt_probe.json`

### 一句话结论

**VibeVoice 的 LLM 主干不要拆到云端；唯一零惩罚的卸载点是「生成前的文本规划/归一化」。**

原因：VibeVoice 是**逐帧闭环**——LLM 每输出一帧隐状态，就要经扩散头→声学解码→语义重编码再喂回 LLM 输入。任何以隐状态为边界的拆分，**每帧都要付一次完整 RTT**（7.5 Hz，一帧仅 133.33 ms）；而文本规划是**一次性调用**，1 次 RTT 分摊到整段音频的全部帧上。

代价差 **1153 倍**：

| 卸载点 | 每帧附加时延（阿里云百炼 35.7 ms） | 每帧附加时延（RunPod 美国 264.8 ms） |
|--------|--------------------------------|----------------------------------|
| 隐状态级拆分（每帧 1 次往返） | 35.7 ms | 264.8 ms |
| 文本规划一次性调用（摊薄 2306 帧） | **0.0155 ms** | 0.1148 ms |
| 比值 | 2306 : 1（= 1153× 于 2 次调用的场景） | 同 |

### 本机基准（拆分数学模型的输入）

| 阶段 | 优化后（L1–L4） | 原始基线 |
|------|---------------|---------|
| LLM 主干解码 / 帧 | 51.885 ms | 103.8 ms |
| 扩散头（5 步）/ 帧 | 22.932 ms | 106.271 ms |
| 其他算子 / 帧 | 65.85 ms | 195.3 ms |
| **本地每帧合计** | **140.7 ms（RTF 1.055）** | 405.3 ms（RTF 3.04） |
| 音频帧预算 | 133.33 ms | 133.33 ms |

### 临界 RTT（超过此值，拆分即慢于本机）

| 拆分点 | 云端加速 s=6（4090 级） | s=10（H100 级） |
|--------|---------------------|----------------|
| P1 仅 LLM 上云 | **43.2 ms** | 46.7 ms |
| P2 LLM + 扩散头上云 | **62.3 ms** | 67.3 ms |

**实测国内节点中位 RTT**：火山方舟 46.5 / 阿里云百炼 35.7 / 腾讯云 62.8 / 阿里云 ECS 62.6 / DeepSeek 77.8 / 硅基流动 78.3 / 月之暗面 83.4 ms；**海外**：RunPod 264.8 / Together 266.5 ms。

即国内节点**刚好卡在临界值附近**（P1 每帧 133–181 ms，RTF 0.998–1.356，多数已慢于实时）；海外节点 P1/P2 慢到 **2.0–2.7 倍**，在数学上不可能跑赢本地。

### 拆分方案分层（P0–P3）

| 方案 | 内容 | 每帧耗时（国内 s=6） | RTF | 可否采用 |
|------|------|------------------|-----|---------|
| **P0** | 全本地（当前方案） | 140.7 ms | 1.055 | ✅ **默认** |
| **P0+** | 本地 + 云端文本规划 | 140.7 + 0.0155 ms | 1.055 | ✅ **推荐** |
| P1 | 仅 LLM 上云 | 133.1–180.8 ms | 0.998–1.356 | ⚠️ 仅局域网/同城专线 |
| P2 | LLM + 扩散头上云 | 114.0–161.7 ms | 0.855–1.213 | ⚠️ 仅局域网/同城专线 |
| P3 | 全流水线上云 | 23.4 ms | 0.176 | ❌ 需重建流式服务，工程投入过大 |

### 带宽与成本（都不是瓶颈）

- 单向带宽：1536 维 bf16 隐状态 × 7.5 Hz = **22.5 KB/s**；双向合计 **368.6 kbps**，约为家庭宽带上行的 1%。
- 云端文本规划成本：**2 次调用**（本机 2306 帧 / 307.5 s 语料）→ **不足 0.01 元**。
- 真正的瓶颈是**长尾抖动**：探测期内阿里云百炼 p95 达 700 ms、RunPod p95 达 1225 ms。一次性调用无感；逐帧闭环会造成 0.5 s 以上静音断裂。

### 怎么用云端文本规划（推荐落地方式）

Prompt 模板（已在中英混合教学语料上跑通，契约校验全部通过）：
`I:\AI\files\tts_benchmark\cloud_offload\cloud_text_planner_prompt.md`

用法：把模板的 SYSTEM / USER 两段直接填进任意托管 LLM API，替换三个占位符：

- `{{RAW_SCRIPT}}` → 原始讲稿全文
- `{{TARGET_DURATION}}` → 目标音频秒数（可留空）
- `{{SPEAKER_PROFILE}}` → 说话人设定

返回 JSON 的 `script_text` 字段可直接交给本地 VibeVoice `generate()`，无需后处理。模板内含 8 条引擎硬约束（`Speaker N: ` 行首格式、标点即停顿、数字中文化、>25 汉字强制切句、生僻字 `pronunciation_hint` 等）和 6 项输出前自检。

**回退规则**：云端不可用时降级为本地规则化处理（正则归一化数字 + 标点切句），保证不阻塞生成。

### 明确不要做的两件事

1. **不要为了"换更强 GPU"把 LLM 放到云端公网节点**。即便 4090 级算力（s=6），腾讯云节点 P1 仍是 160.2 ms/帧（RTF 1.202，比本地慢 14%），美国节点慢 2.7 倍。算力优势被时延税完全吞没。
2. **不要把扩散头拆到云端**。扩散头同样在逐帧闭环内，往返次数不变，只多省 19–31 ms 本地算力；继续降扩散步数（10→5 已得 4.6 倍）比上云更划算。

### 下一步实验（若确需拆分）

允许 *k* 帧前瞻缓冲（云端一次返回 *k* 帧隐状态）可把每帧时延税摊薄为 *RTT / k*，临界 RTT 放宽约 *k* 倍，代价是首帧延迟增加 (*k*−1) 帧。*k* = 4–8 时有望把国内节点的 P1 从"勉强持平"推到"稳定领先"——但需先实现真实流式拆分原型，当前结论**未做端到端实测**（加速比、持续大流量下的 bufferbloat 均为估算）。

---

## 📝 标准工作流程

### Step 1: 分析需求

```
输入内容：
- 文本类型：教学课件 / 朗读材料 / 旁白 / 对话
- 语言：中文 / 英文 / 中英混合
- 音色要求：女教师 / 男声 / 童声 / 自定义
- 时长：短文本(<30s) / 中等(1-5min) / 长文本(>5min)
- 质量要求：速度优先 / 均衡 / 质量优先
```

### Step 2: 选择模型

根据需求分析，参考上方"模型选择指南"选模型。
默认优先顺序：**VibeVoice（最快，默认）→ CosyVoice 3（情感丰富）→ Fish Speech（最高质量）→ GPT-SoVITS（备选）**

### Step 3: 预处理文本

1. 复制文本到变量
2. 清理 Markdown/HTML 格式
3. 按段落拆分（空行分隔 = 段间长停顿）
4. 检查每段长度，过长则按句号拆分
5. 中英混排优化

### Step 4: 生成音频

1. 激活对应模型的虚拟环境
2. 调用对应模型的合成函数
3. 分段生成后拼接
4. 保存为 WAV 文件

### Step 5: 后处理（可选）

- 音量归一化
- 降噪
- 转换为 MP3（节省空间）
- 添加背景音乐

---

## ⚡ 快速调用模板

### ⚡ 最快：VibeVoice 整段合成长文本（默认推荐）

```powershell
# 1) 先建 txt（Speaker N: 逐行格式，N 从 1 起，单人多人都行）
# 2) 一行命令生成（自动回退 SDPA，无需 flash-attn）
& "I:\AI\VibeVoice\venv\Scripts\python.exe" "I:\AI\VibeVoice\demo\inference_from_file.py" `
  --model_path "I:\AI\VibeVoice-models\microsoft\VibeVoice-1.5b" `
  --txt_path "你的授课稿.txt" --speaker_names Xinran --output_dir "I:\AI\files\tts_output\vibevoice"
# 输出：I:\AI\files\tts_output\vibevoice\你的授课稿_generated.wav（24kHz 单声道）
```

### 最简：GPT-SoVITS 教师音色（英文课件）

```python
# 复制到 I:\AI\GPT-SoVITS\GPT-SoVITS-v4-20250529 同级目录运行
# 或直接在脚本中修改 V4_DIR
import os, sys
V4_DIR = r"I:\AI\GPT-SoVITS\GPT-SoVITS-v4-20250529"
os.chdir(V4_DIR)
sys.path.insert(0, V4_DIR)

from TTS_infer_pack.TTS import TTS, TTS_Config
import yaml, tempfile, soundfile as sf, numpy as np, glob

def quick_tts(text, output, voice="teacher_Liu", lang="en", speed=1.0):
    ref_wav = glob.glob(os.path.join(V4_DIR, "logs", voice, "5-wav32k", "*.wav"))[0]
    ref_text = ""  # 从.list文件读取（详见完整模板）

    config_path = os.path.join(V4_DIR, "GPT_SoVITS/configs/tts_infer.yaml")
    with open(config_path) as f:
        cfg = yaml.safe_load(f)
    cfg['custom'] = {
        'device': 'cuda', 'is_half': True, 'version': 'v4',
        't2s_weights_path': os.path.join(V4_DIR, "GPT_weights_v4", f"{voice}-e15.ckpt"),
        'vits_weights_path': os.path.join(V4_DIR, "SoVITS_weights_v4", f"{voice}_e8_s1584_l32.pth"),
        'bert_base_path': 'GPT_SoVITS/pretrained_models/chinese-roberta-wwm-ext-large',
        'cnhuhbert_base_path': 'GPT_SoVITS/pretrained_models/chinese-hubert-base',
    }

    fd, tmp = tempfile.mkstemp(suffix='.yaml', dir=r"I:\AI\files")
    os.close(fd)
    with open(tmp, 'w') as f:
        yaml.dump(cfg, f, allow_unicode=True)

    try:
        tts = TTS(TTS_Config(tmp))
        result = tts.run({
            "text": text, "text_lang": lang,
            "ref_audio_path": ref_wav, "prompt_text": ref_text, "prompt_lang": "en",
            "speed_factor": speed, "parallel_infer": True,
        })
        chunks = []
        for item in result:
            if isinstance(item, tuple):
                sr, a = item
                if hasattr(a, 'cpu'): a = a.squeeze().cpu().numpy()
                chunks.append(a)
        sf.write(output, np.concatenate(chunks).astype(np.int16), sr)
    finally:
        os.unlink(tmp)

# 使用
quick_tts("Hello, class. Today we learn Unit 1.", "output.wav")
```

---

## 🔍 常见问题与排错

### 🚨 排错原则

1. **遇到报错先查官方源码**：直接看模型目录下的 `cosyvoice/cli/cosyvoice.py` 等源文件确认API签名
2. **其次联网搜索**：用 agent-reach 搜索 GitHub issues、B站教程、技术博客
3. **不要盲目重试**：同一种报错重试不超过2次，立即换思路
4. **版本差异优先怀疑**：CosyVoice v1/v2/v3 API 差异很大，注意版本对应

### CosyVoice3 专属排错

| 报错 / 现象 | 原因 | 解决方案 |
|------|------|---------|
| `unexpected keyword argument 'load_jit'` | CosyVoice3 不支持 JIT | 去掉 `load_jit` 参数，只用 `model_dir` + `fp16` |
| `inference_instruct is only implemented for CosyVoice!` | 用了v1的方法 | 改用 `inference_instruct2()` |
| 返回值类型错误 / 音频为空 | 返回值是 dict 不是 tuple | 用 `item['tts_speech']` 获取音频张量 |
| **LLM生成0个token / f0_predictor kernel size错误** | instruct文本格式不对 | instruct文本必须以 `<|endofprompt|>` 结尾，格式见下方 |
| `kaldifst` DLL 加载失败 | 缺 VC++ 运行库 | 安装 VC++ 2015-2022 Redistributable |
| `ModuleNotFoundError: Matcha-TTS` | 子模块未加载 | `sys.path.append('third_party/Matcha-TTS')` |
| **模型加载极慢 (>10分钟)** | matcha.utils.__init__ 导入lightning/torchmetrics极慢 | **方案A（推荐）**：手动加载模型（见下方"快速加载方案"），加载时间从 10+分钟 降到 ~40秒；**方案B**：首次加载耐心等待 |
| 显存不足 OOM | 长文本 + fp32 | 开启 `fp16=True`；按短句分段生成 |

> **🚀 CosyVoice3 instruct2 文本格式（必须严格遵守）**：
> ```
> instruct_text = "You are a helpful assistant. {用中文描述的指令}<|endofprompt|>"
> ```
> - 必须以 `"You are a helpful assistant. "` 开头
> - 必须以 `<|endofprompt|>` 结尾（token ID: 151646）
> - 缺少此标记会导致 LLM 断言失败、生成 0 个 token
>
> **💡 快速加载方案（绕过 load_hyperpyyaml，加载时间 ~40秒）**：
> 1. 手动创建 LLM (Qwen2Encoder + CosyVoice3LM)、Flow (CausalMaskedDiffWithDiT)、HiFT 三大组件
> 2. 用 `torchaudio` 替代 `matcha.utils.audio.mel_spectrogram`（避开 librosa 依赖）
> 3. 用 `model.load(llm_path, flow_path, hift_path)` 加载权重
> 4. 创建 `CosyVoiceFrontEnd`（feat_extractor 用 torchaudio 版本）
> 5. 调用 `frontend.frontend_instruct2()` + `model.tts()` 推理
>
> **📊 性能实测 (RTX 3060 12GB)**：
> - 模型加载：~40 秒（手动加载版）
> - 峰值显存：~4.2 GB（fp16）
> - 推理 RTF：1.2-1.5（长文本约 1.2，短文本约 1.5）
> - 5 分钟音频生成约需 6-7 分钟

### Fish Speech 专属排错

| 报错 / 现象 | 原因 | 解决方案 |
|------|------|---------|
| CUDA OOM (out of memory) | max_seq_len 默认 32768 太大，或 4.5B 模型显存不够 | 设 max_new_tokens=2048 (12GB)；S2 Pro 需约 10GB 显存 |
| `ModuleNotFoundError` | 缺 DAC 声码器模块 | 补全 `fish_speech/models/dac/` 下的文件 |
| 推理速度极慢 | S2 Pro 4.5B 参数模型本身大 | 正常现象，RTX 3060 加载约 4-5 分钟，推理 RTF~3-5 |
| 推理返回 error | 缺少参考音频或参考音频格式不对 | 必须提供参考音频 (wav格式) + 对应文本 |
| 显存峰值 > 18GB | S2 Pro 模型较大 + 共享内存 | 12GB 显卡会使用共享内存，速度下降但可用 |

## 📌 排错表修正补充（12GB 实测）

| 报错 / 现象 | 原因 | 解决方案 |
|------|------|---------|
| LLM+Decoder 同载 → 首段生成 OOM | 两者同载占满 12GB，无余量生成 KV/激活 | 分阶段加载，参考「显存优化」第 3 条 |
| 解码阶段 OOM（`from_indices` 峰值 ~18GB） | 整段一次性解码，激活爆炸 | 解码分块（200 帧/块），参考「显存优化」第 4 条 |
| 进程静默卡在 Loaded Tokenizer | 权重加载慢（约 3.5 分钟，非死机） | 耐心等待，GPU 显存被占用即正常 |
| 进程退出码 1 但 wav 已生成 | fish_speech 目录写 `.pyc` 被沙箱拦截（无害） | 用 `PYTHONPYCACHEPREFIX` 指定可写缓存目录 |

> **💡 Fish Speech S2 Pro 显存参考（12GB 卡）**：完整 LLM+Decoder 同载约 18GB（含系统共享内存）；改 max_seq_len=4096 后单 LLM 峰值 ~8.58GB、KV 后 ~9.14GB，分块解码峰值 ~4.59GB。实测可在 12GB 卡成功生成完整长音频。

### 通用排错

#### Q: 生成的语音有杂音/爆音？
A: 检查输出格式，确保 int16 范围正确（-32768~32767）。如果是 float32 音频，乘以 32767 再转 int16。

#### Q: 长文本生成中间断了？
A: 可能是 OOM 或文本过长。解决方案：
- 按段落拆分，分段生成后拼接
- 降低 batch_size
- 降低 max_seq_len（Fish Speech）

#### Q: 英文发音不自然？
A:
- CosyVoice：用英文 instruct 描述，或 zero_shot 用英文参考音频
- Fish Speech：直接输入英文即可，模型自动识别
- 确保文本中英文单词前后有空格分隔

#### Q: 生成速度太慢？
A:
- 确认 GPU 推理 + FP16/BF16
- 速度优先（默认）用 VibeVoice：整段一次生成，无需分段；优化版 RTF 1.06（跑法：`vibevoice_opt_v3.py --stage full`，需 `PYTHONPATH=py_deps`），原版配置 RTF 3.04
- CosyVoice 开启 fp16=True
- Fish Speech S2 Pro 本身较慢，适合离线批量生成

#### Q: 如何做多角色配音？
A:
- CosyVoice：用不同的 instruct 描述生成不同风格（如"沉稳的男声"、"活泼的女声"）
- Fish Speech：用不同参考音频做音色克隆
- 同一脚本中切换参数，生成后分别保存再拼接

#### Q: 如何添加背景音乐？
A: 使用 ffmpeg 混合：
```powershell
ffmpeg -i voice.wav -i bgm.mp3 -filter_complex "[1:a]volume=0.3[bg];[0:a][bg]amix=inputs=2:duration=first" -c:a aac output.mp4
```

---

## 📁 输出文件规范

- **格式**：优先 WAV（无损），需要压缩转 MP3
- **采样率**：24000 Hz (VibeVoice) / 22050 Hz (GPT-SoVITS) / 22050 Hz (CosyVoice) / 44100 Hz (Fish Speech)
- **位深**：16-bit PCM
- **命名**：`{项目名}_{段落号}_{音色}.wav`，如 `unit1_para1_teacherLiu.wav`
- **目录**：统一保存到 `I:\AI\files\tts_output\` 下的项目子目录

---

*本 Skill 覆盖本机已安装的全部 TTS 模型，持续随新模型部署更新*
