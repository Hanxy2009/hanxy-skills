---
name: "gpt-sovits"
description: "GPT-SoVITS v4 语音合成：零样本/少样本TTS，支持中英文混合。Invoke when user needs text-to-speech, voice cloning, multi-role dubbing, or converting script to audio with custom voices."
---

# GPT-SoVITS v4 语音合成 Skill

本地部署的零样本/少样本语音合成工具，支持中文、英文、中英混合，可训练自定义音色。

## 环境信息

| 项目 | 路径 |
|---|---|
| 安装目录 | `I:\AI\GPT-SoVITS\GPT-SoVITS-v4-20250529` |
| Python 运行时 | `I:\AI\GPT-SoVITS\GPT-SoVITS-v4-20250529\runtime\python.exe -s` |
| FFmpeg（内置） | `I:\AI\GPT-SoVITS\GPT-SoVITS-v4-20250529\ffmpeg.exe`（精简版） |
| FFmpeg（完整版） | `I:\AI\files\tools\ffmpeg\ffmpeg-8.1.2-full_build\bin\ffmpeg.exe` |
| GPT 权重目录 | `GPT_weights_v4/`（安装目录下） |
| SoVITS 权重目录 | `SoVITS_weights_v4/`（安装目录下） |
| 训练数据目录 | `logs/<voice_name>/` |

## ⚠️ 沙箱环境必读

如果在 TRAE 沙箱环境中运行，**必须**在启动 Python 进程前设置以下环境变量（PowerShell 中设置），否则会遇到权限错误：

```powershell
# 必须在 Python 启动前设置（不能在脚本内设置）
$env:PYTHONPYCACHEPREFIX = "C:\path\to\writable\pycache"
$env:NUMBA_CACHE_DIR     = "C:\path\to\writable\numba_cache"
$env:HF_HUB_OFFLINE      = "1"
$env:TRANSFORMERS_OFFLINE = "1"
$env:version             = "v4"
$env:is_half             = "True"

# 创建缓存目录
New-Item -ItemType Directory -Path $env:PYTHONPYCACHEPREFIX -Force | Out-Null
New-Item -ItemType Directory -Path $env:NUMBA_CACHE_DIR -Force | Out-Null
```

**原因：**
- `PYTHONPYCACHEPREFIX`：重定向 `.pyc` 字节码缓存，避免向安装目录写入（沙箱禁止）
- `NUMBA_CACHE_DIR`：重定向 numba JIT 编译缓存，同上
- 如果不设置，librosa 导入会卡住（numba 无法写入缓存导致死锁），或直接触发沙箱权限错误

**推荐方式：** 使用 `TTS_infer_pack`（见下文），不要用 `inference_webui`，因为后者会尝试在安装目录写入 `weight.json`。

## 快速开始：TTS_infer_pack 方式（推荐）

使用 `TTS_infer_pack.TTS` 类，配置文件驱动，不需要写入安装目录，沙箱友好。

### 完整示例脚本

```python
import os
import sys
import time
import numpy as np
import soundfile as sf
import yaml
import tempfile

# ===== 环境变量（脚本内双重保险，但必须保证进程启动前也设置了）=====
WORK_DIR = r"c:\your\work\dir"
V4_DIR = r"I:\AI\GPT-SoVITS\GPT-SoVITS-v4-20250529"
os.chdir(V4_DIR)
sys.path.insert(0, V4_DIR)

# ===== 1. 导入 =====
from TTS_infer_pack.TTS import TTS, TTS_Config

# ===== 2. 准备配置 =====
config_path = os.path.join(V4_DIR, "GPT_SoVITS/configs/tts_infer.yaml")
with open(config_path, 'r', encoding='utf-8') as f:
    config_data = yaml.safe_load(f)

# 自定义配置（覆盖默认值）
config_data['custom'] = {
    'bert_base_path': 'GPT_SoVITS/pretrained_models/chinese-roberta-wwm-ext-large',
    'cnhuhbert_base_path': 'GPT_SoVITS/pretrained_models/chinese-hubert-base',
    'device': 'cuda',          # 'cuda' 或 'cpu'
    'is_half': True,            # 半精度加速（GPU only）
    't2s_weights_path': 'GPT_weights_v4/teacher_Liu-e15.ckpt',
    'version': 'v4',
    'vits_weights_path': 'SoVITS_weights_v4/teacher_Liu_e8_s1584_l32.pth',
}

# 将配置写入临时文件（必须在可写目录）
fd, temp_config_path = tempfile.mkstemp(suffix='.yaml', dir=WORK_DIR)
os.close(fd)
with open(temp_config_path, 'w', encoding='utf-8') as f:
    yaml.dump(config_data, f, allow_unicode=True)

# ===== 3. 加载模型 =====
tts_config = TTS_Config(temp_config_path)
tts_pipeline = TTS(tts_config)

# ===== 4. 准备参考音频 =====
ref_wav = os.path.join(V4_DIR, "logs", "teacher_Liu", "5-wav32k",
                        "teacher_Liu.wav_0000037120_0000169600.wav")
ref_text = "Good morning, everyone. Today, let's come to unit one."

# ===== 5. 合成 =====
params = {
    "text": "你好，这是一段测试语音。",
    "text_lang": "zh",             # zh / en / ja / yue（注意：英文缩写，不是"中文"）
    "ref_audio_path": ref_wav,
    "prompt_text": ref_text,
    "prompt_lang": "en",            # 参考音频语言
    "top_k": 5,
    "top_p": 1.0,
    "temperature": 1.0,
    "text_split_method": "cut5",    # 切句方式：cut0 / cut1 / cut2 / cut3 / cut4 / cut5
    "batch_size": 5,
    "batch_threshold": 0.75,
    "split_bucket": True,
    "speed_factor": 1.0,            # 语速调节（1.0正常）
    "fragment_interval": 0.3,       # 句间停顿（秒）
    "repetition_penalty": 1.35,
    "media_type": "wav",
    "streaming_mode": False,
    "parallel_infer": True,         # 并行推理（加速）
    "seed": -1,
    "sample_steps": 32,
    "super_sampling": False,
}

result = tts_pipeline.run(params)

# 收集音频片段
audio_chunks = []
sr = None
for item in result:
    if isinstance(item, tuple) and len(item) == 2:
        sr, audio_data = item
        if hasattr(audio_data, 'cpu'):
            audio_data = audio_data.squeeze().cpu().numpy()
        audio_chunks.append(audio_data)

final_audio = np.concatenate(audio_chunks)

# 保存
sf.write("output.wav", final_audio.astype(np.int16), sr, subtype="PCM_16")

# 清理临时配置
os.unlink(temp_config_path)
```

### 语言代码对照（TTS_infer_pack 版）

| 代码 | 语言 |
|---|---|
| `zh` | 中文 |
| `en` | 英文 |
| `ja` | 日语 |
| `yue` | 粤语 |
| `zh_en` | 中英混合 |

**注意：** TTS_infer_pack 用的是英文缩写（`zh`/`en`），inference_webui 用的是中文（`中文`/`英文`），不要混淆。

## 方式二：inference_webui（仅非沙箱环境）

如果不在沙箱中运行（有安装目录写入权限），也可以用传统方式：

```python
import os
import sys

os.environ["version"] = "v4"
os.environ["is_half"] = "True"

V4_DIR = r"I:\AI\GPT-SoVITS\GPT-SoVITS-v4-20250529"
os.chdir(V4_DIR)
sys.path.insert(0, V4_DIR)

from GPT_SoVITS.inference_webui import (
    change_gpt_weights,
    change_sovits_weights,
    get_tts_wav,
)

# 加载模型
gpt_path = os.path.join(V4_DIR, "GPT_weights_v4", "teacher_Liu-e15.ckpt")
change_gpt_weights(gpt_path=gpt_path)

sovits_path = os.path.join(V4_DIR, "SoVITS_weights_v4", "teacher_Liu_e8_s1584_l32.pth")
list(change_sovits_weights(
    sovits_path=sovits_path,
    prompt_language="英文",
    text_language="中英混合"
))

# 合成
result = list(get_tts_wav(
    ref_wav_path=ref_wav,
    prompt_text=ref_text,
    prompt_language="英文",
    text="Hello, this is a test.",
    text_language="英文",
    top_k=20, top_p=0.6, temperature=0.6,
))
sr, audio = result[-1]
```

**inference_webui 语言参数：** `中文` / `英文` / `中英混合` / `日文` / `粤语` / `多语种混合`

## 已训练音色清单

| 音色名 | GPT 权重 | SoVITS 权重 | 参考音频目录 | 特点 |
|---|---|---|---|---|
| teacher_Liu | `teacher_Liu-e15.ckpt` | `teacher_Liu_e8_s1584_l32.pth` | `logs/teacher_Liu/5-wav32k/` | 女教师声线，中英混合，适合讲课 |
| aa | `aa-e15.ckpt` | `aa_e8_s2664_l32.pth` | `logs/aa/5-wav32k/` | 年轻女声，中文为主 |

**查找参考音频的方法：**
```python
# 方法1：从 5-wav32k 目录选一个
import glob
wavs = glob.glob(os.path.join(V4_DIR, "logs", "teacher_Liu", "5-wav32k", "*.wav"))
ref_wav = wavs[0]

# 方法2：从 .list 文件获取（含对应文本）
list_path = os.path.join(V4_DIR, "logs", "teacher_Liu", "teacher_Liu.list")
for line in open(list_path, encoding="utf-8"):
    parts = line.strip().split("|")
    if len(parts) >= 4:
        wav_path, spk, lang, text = parts[0], parts[1], parts[2], parts[3]
        # 选择合适的参考音频
```

## 性能参考（GPU RTX 4070 + FP16）

| 指标 | 数值 |
|---|---|
| 模型加载时间 | ~8 秒 |
| 批量合成 RTF | ~1.6x（比实时快 60%） |
| 单句合成 RTF | ~0.4x（首次较慢，有缓存后加速） |
| 显存占用 | ~4-5 GB |

**加速建议：**
- 开启 `is_half = True`（FP16 半精度）
- 开启 `parallel_infer = True`（并行推理）
- 批量合成时 `batch_size` 设为 5-10
- 长文本先切句再合成

## 视频配音工作流（完整）

### 1. 生成音频

使用上述 TTS_infer_pack 方式批量生成每段音频。

### 2. 视频合成

**幻灯片视频（静态图片 + 音频）的快速合成方案：**

由于 NVENC 可能存在驱动版本兼容问题（ffmpeg 8.x 需要驱动 610.00+），推荐使用 libx264 ultrafast + stillimage 调优，速度可达 10x 实时：

```python
import subprocess

FFMPEG = r"I:\AI\files\tools\ffmpeg\ffmpeg-8.1.2-full_build\bin\ffmpeg.exe"

def create_slide_video(slide_png, audio_wav, output_mp4):
    """静态图片+音频合成视频"""
    cmd = [
        FFMPEG, "-y",
        "-loop", "1",
        "-i", slide_png,
        "-i", audio_wav,
        "-c:v", "libx264",
        "-preset", "ultrafast",
        "-crf", "23",
        "-pix_fmt", "yuv420p",
        "-tune", "stillimage",      # 关键：静态图片优化
        "-c:a", "aac",
        "-b:a", "192k",
        "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1",
        "-shortest",
        output_mp4
    ]
    subprocess.run(cmd, check=True, capture_output=True)
```

**多片段拼接（无损，极快）：**
```python
def concat_videos(segments, output_path, list_path):
    with open(list_path, 'w', encoding='utf-8') as f:
        for seg in segments:
            f.write(f"file '{seg}'\n")
    cmd = [
        FFMPEG, "-y",
        "-f", "concat", "-safe", "0",
        "-i", list_path,
        "-c", "copy",              # 直接复制流，不重编码
        output_path
    ]
    subprocess.run(cmd, check=True, capture_output=True)
```

**NVENC 尝试（如果驱动版本足够）：**
```python
# 先测试 NVENC 是否可用
def test_nvenc():
    r = subprocess.run([
        FFMPEG, "-y",
        "-f", "lavfi", "-i", "testsrc=duration=1:size=1920x1080:rate=30",
        "-c:v", "h264_nvenc", "-preset", "p4", "-cq", "23",
        "-t", "1", "nvenc_test.mp4"
    ], capture_output=True)
    return r.returncode == 0
```

## 多角色配音技巧

用有限音色区分不同角色：

### 方法 1：调整语速（speed_factor）

直接在 TTS 参数中设置 `speed_factor`：
- `speed_factor = 1.0`：正常
- `speed_factor = 1.15`：变快（活泼角色）
- `speed_factor = 0.9`：变慢（沉稳角色）

### 方法 2：使用不同的参考音频切片

同一音色下，选择不同情绪/语速的参考切片，输出风格会有差异。
从 `logs/<voice>/5-wav32k/` 目录中挑选不同的 wav 文件。

### 方法 3：调整采样参数

- 活泼角色：`temperature=1.2, top_k=10`
- 沉稳角色：`temperature=0.7, top_k=3`

## 常见问题 FAQ

### Q1：librosa 导入卡住不动？
**A：** 99% 是缓存目录权限问题。确保以下环境变量在 **Python 进程启动前** 设置：
```powershell
$env:PYTHONPYCACHEPREFIX = "C:\可写目录\pycache"
$env:NUMBA_CACHE_DIR     = "C:\可写目录\numba_cache"
```
不能在 Python 脚本内部用 `os.environ` 设置（import 机制在脚本执行前已初始化）。

### Q2：沙箱报错 "hit restricted" 或 Permission denied？
**A：** 原因是 Python 尝试向安装目录写入 `__pycache__` 或其他文件。
- 使用 `TTS_infer_pack` 方式（不写 weight.json）
- 设置 `PYTHONPYCACHEPREFIX` 和 `NUMBA_CACHE_DIR`
- 临时文件用 `tempfile.mkstemp(dir=可写目录)`

### Q3：`change_sovits_weights` 不生效？
**A：** 它返回的是生成器，必须用 `list()` 或迭代消费。
```python
list(change_sovits_weights(sovits_path=xxx, prompt_language="中文", text_language="中英混合"))
```

### Q4：NVENC 硬件编码失败？
**A：** 检查驱动版本。ffmpeg 8.x 的 NVENC 需要 NVIDIA 驱动 610.00+。
- 报错 `Driver does not support the required nvenc API version` → 驱动太旧
- 替代方案：用 `libx264 -preset ultrafast -tune stillimage`，幻灯片视频速度可达 10x 实时

### Q5：英文合成效果不好？
**A：**
- 确保 `text_lang = "en"` 或 `"zh_en"`
- 参考音频用英文内容（teacher_Liu 有英文参考音频）
- 适当降低 `temperature`（如 0.6-0.8）

### Q6：合成速度慢？
**A：**
- 确认 GPU 推理（`device: 'cuda'` + `is_half: True`）
- 开启 `parallel_infer: True`
- 批量合成时 `batch_size` 调大到 5-10
- 长文本先切短句

### Q7：TTS_infer_pack 和 inference_webui 选哪个？
| 对比项 | TTS_infer_pack | inference_webui |
|---|---|---|
| 沙箱友好 | ✅ 是 | ❌ 否（写 weight.json） |
| 配置方式 | YAML 配置文件 | 函数调用 |
| 语言参数 | 英文缩写（zh/en） | 中文（中文/英文） |
| 速度 | 相当 | 相当 |
| 适合场景 | 脚本/批量/沙箱 | 交互式调试 |

## 音色训练参考

训练自定义音色需准备：
- 3-10 分钟清晰语音素材（WAV，单声道，48kHz）
- 对应文本标注
- 使用 GPT-SoVITS 内置 WebUI 进行数据预处理和训练

训练好的模型文件：
- `GPT_weights_v4/<name>-e15.ckpt` — GPT 模型
- `SoVITS_weights_v4/<name>_e8_sXXXX_l32.pth` — SoVITS 模型
- `logs/<name>/` — 训练数据和切片

## 命令行运行模板

PowerShell 中运行（沙箱环境完整设置）：

```powershell
# 1. 设置环境变量（必须在 Python 启动前）
$env:PYTHONPYCACHEPREFIX = "c:\your\work\dir\pycache"
$env:NUMBA_CACHE_DIR     = "c:\your\work\dir\numba_cache"
$env:HF_HUB_OFFLINE      = "1"
$env:TRANSFORMERS_OFFLINE = "1"
$env:version             = "v4"
$env:is_half             = "True"

# 2. 创建缓存目录
New-Item -ItemType Directory -Path $env:PYTHONPYCACHEPREFIX -Force | Out-Null
New-Item -ItemType Directory -Path $env:NUMBA_CACHE_DIR -Force | Out-Null

# 3. 运行脚本
cd "I:\AI\GPT-SoVITS\GPT-SoVITS-v4-20250529"
.\runtime\python.exe -s "c:\path\to\your\script.py"
```

**注意：** 必须用 `-s` 参数跳过 user site 包，避免与系统 Python 冲突。
