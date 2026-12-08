---
name: "tts-deploy"
description: "TTS模型标准化部署指南：覆盖微软VibeVoice/CosyVoice/Fish Speech/GPT-SoVITS等主流开源TTS，含国内加速方案、常见踩坑修复、显存优化、验证脚本模板。Invoke when user needs to deploy, install, or set up TTS/voice cloning/speech synthesis models on local machine."
---

# TTS 模型部署 Skill

主流开源 TTS 模型（微软 VibeVoice、CosyVoice、Fish Speech、GPT-SoVITS 等）的标准化部署流程、国内网络加速方案、常见踩坑修复指南。

## 🎯 何时调用

- 用户要求部署/安装任何开源 TTS 模型
- 用户要求配置语音合成、声音克隆环境
- 遇到 TTS 模型安装失败、依赖冲突、CUDA 不兼容等问题
- 需要国内网络环境下的下载加速方案

---

## 📋 标准部署七步法

### Step 1: 环境预检

```powershell
# 检查 Python 版本（推荐 3.10-3.11）
python --version

# 检查 GPU / CUDA
nvidia-smi

# 检查磁盘空间（模型通常 5-15GB + 依赖 ~5GB）
Get-PSDrive <目标盘> | Select-Object Free

# 检查是否有 git / 可用下载工具
git --version
```

**关键决策：**
| 条件 | 推荐方案 |
|------|---------|
| Python < 3.10 | 升级 Python 或使用 conda |
| 显存 < 6GB | 选轻量模型（MeloTTS、PaddleSpeech）或 CPU 模式 |
| 显存 6-12GB | 中等模型 + max_seq_len 优化 |
| 显存 > 16GB | 任意模型，可跑 full 精度 |
| 无 GPU | CPU 模式，选 MeloTTS / PaddleSpeech |

---

### Step 2: 仓库验证 + 代码下载

#### 验证仓库存在性
```python
import urllib.request, json

def verify_repo(owner, repo):
    url = f"https://api.github.com/repos/{owner}/{repo}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "tts-deploy"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
            return True, data.get("default_branch", "main"), data.get("stargazers_count", 0)
    except Exception as e:
        # API限流时用 jsdelivr 验证
        try:
            url2 = f"https://data.jsdelivr.com/v1/packages/gh/{owner}/{repo}@main"
            with urllib.request.urlopen(url2, timeout=15) as resp:
                data = json.loads(resp.read())
                return True, "main", "unknown"
        except:
            return False, None, None
```

#### 下载代码（国内优先用 jsdelivr CDN）

**首选方案：jsdelivr CDN 并行下载**
```python
import urllib.request
import os
import json
from concurrent.futures import ThreadPoolExecutor, as_completed

def download_via_jsdelivr(owner_repo, target_dir, branch="main", max_workers=16):
    """通过 jsdelivr CDN 下载 GitHub 仓库全部文件"""
    owner, repo = owner_repo.split("/")

    # 1. 获取文件树
    tree_url = f"https://data.jsdelivr.com/v1/packages/gh/{owner}/{repo}@{branch}"
    req = urllib.request.Request(tree_url, headers={"User-Agent": "tts-deploy"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        tree_data = json.loads(resp.read())

    files = [f for f in tree_data.get("files", []) if f.get("type") == "file"]
    print(f"共 {len(files)} 个文件待下载")

    # 2. 多线程下载
    base_url = f"https://cdn.jsdelivr.net/gh/{owner}/{repo}@{branch}"

    def dl_file(f):
        path = f["name"].lstrip("/")
        local_path = os.path.join(target_dir, path)
        if os.path.exists(local_path) and os.path.getsize(local_path) > 0:
            return True, path  # 已下载，跳过
        os.makedirs(os.path.dirname(local_path), exist_ok=True)
        url = base_url + "/" + path
        try:
            urllib.request.urlretrieve(url, local_path)
            return True, path
        except Exception as e:
            return False, f"{path}: {e}"

    done = 0
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        futures = {ex.submit(dl_file, f): f for f in files}
        for future in as_completed(futures):
            ok, info = future.result()
            done += 1
            if not ok:
                print(f"  FAIL: {info}")
            if done % 20 == 0:
                print(f"  进度: {done}/{len(files)}")

    print(f"下载完成: {done}/{len(files)}")
```

**备选方案：直接 git clone（小仓库/网络好时）**
```bash
git clone --depth 1 --single-branch -b <branch> https://github.com/<owner>/<repo>.git <target_dir>
```

**注意：jsdelivr 不返回 `.github/` 等点开头目录**，如果需要这些文件，用 GitHub API 获取路径后单独下载。

---

### Step 3: 创建独立虚拟环境

```powershell
# 创建 venv（每个模型独立环境，避免依赖冲突）
python -m venv <安装目录>\venv

# 激活
& <安装目录>\venv\Scripts\Activate.ps1

# 升级 pip + setuptools
python -m pip install --upgrade pip
pip install setuptools==69.5.1 wheel  # setuptools 降级避免 whisper 等老包构建失败
```

⚠️ **重要：setuptools 版本问题**
- 新版 setuptools (>= 70) 移除了 `pkg_resources`
- `openai-whisper`、`pyworld` 等老依赖会构建失败
- **统一降级到 69.5.1** 是最稳妥的方案

---

### Step 4: 安装 PyTorch（CUDA 版）

```powershell
# RTX 30/40 系列 + 驱动 >= 530 → CUDA 12.1 稳定版
pip install torch==2.3.1 torchvision==0.18.1 torchaudio==2.3.1 --index-url https://download.pytorch.org/whl/cu121

# 较新驱动（>= 560）→ CUDA 12.4 / 12.6 也可
# pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu124
```

**国内加速技巧：**
```powershell
# PyTorch 官方源的 MKL 包（200MB+）下载慢
# 方案：先 --no-deps 装 torch 核心，再用清华镜像装依赖
pip install torch==2.3.1+cu121 --index-url https://download.pytorch.org/whl/cu121 --no-deps
pip install torchvision==0.18.1+cu121 torchaudio==2.3.1+cu121 --index-url https://download.pytorch.org/whl/cu121 --no-deps
pip install numpy pillow typing_extensions sympy networkx jinja2 fsspec -i https://pypi.tuna.tsinghua.edu.cn/simple
```

**验证 CUDA：**
```python
import torch
print(f"PyTorch: {torch.__version__}")
print(f"CUDA available: {torch.cuda.is_available()}")
print(f"GPU: {torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'None'}")
```

---

### Step 5: 安装模型依赖

```powershell
# 设置 pip 镜像（国内必加）
pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple

# 方式1：从 requirements.txt 安装
pip install -r requirements.txt

# 方式2：可编辑安装（有 setup.py / pyproject.toml 时）
pip install -e .

# 方式3：pip 直接安装包（如 cosyvoice, meloTTS, paddlespeech）
pip install cosyvoice
```

**Windows 常见编译错误修复：**

| 错误 | 原因 | 修复 |
|------|------|------|
| `pkg_resources` not found | setuptools 太新 | `pip install setuptools==69.5.1` |
| `pyworld` 编译失败 | 缺 C++ 编译工具 | 先装 [VC++ Redist] 或下载预编译whl |
| `apex` 安装失败 | Windows 不兼容 | 跳过（多数TTS不需要apex） |
| `onnxruntime-gpu` 安装失败 | Windows GPU 版限制多 | 改用 `pip install onnxruntime`（CPU版够用） |

---

### Step 6: 下载预训练模型

#### 方案A：HuggingFace（国内镜像）

```powershell
# 设置国内镜像（必须在 Python 脚本或环境变量中设置）
$env:HF_ENDPOINT = "https://hf-mirror.com"
```

```python
from huggingface_hub import snapshot_download
import os

# 两个环境变量必须同时设置（缺一不可）
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
os.environ["HF_HUB_DISABLE_XET"] = "1"  # 关键！新版 hf_hub 默认用 xet/CAS 后端，hf-mirror 不支持 → 报 401 Unauthorized

model_path = snapshot_download(
    repo_id="<作者>/<模型名>",
    local_dir="<保存目录>",
    local_dir_use_symlinks=False,  # Windows 不要用 symlink
    max_workers=8,
)
print(f"模型已下载到: {model_path}")
```

⚠️ **HF 镜像 xet 401 坑（重要）**：`huggingface_hub` ≥ 0.26 下载大文件默认走 xet/CAS 后端（`cas-server.xethub.hf.co`），国内镜像不支持，会报
`RuntimeError: ... CAS Client Error: Request error: HTTP status client error (401 Unauthorized)`。
必须设 `HF_HUB_DISABLE_XET=1` 强制走标准 HTTP，否则永远下载失败。

#### 方案B：ModelScope（国内首选，速度更快）

```powershell
pip install modelscope
```

```python
from modelscope import snapshot_download

model_dir = snapshot_download(
    "iic/<模型名>",
    cache_dir="<保存目录>",
)
```

#### 方案C：百度/夸克网盘（整合包/第三方分享）

B站UP主分享的模型通常通过网盘分发，注意验证安全性。

#### 模型下载大小参考

| 模型 | 参数量 | 下载大小 | 显存占用 |
|------|--------|---------|---------|
| VibeVoice 1.5b | 1.5B (AR+扩散) | ~5.2 GB | 8-12 GB |
| CosyVoice 3 0.5B | 0.5B | ~9 GB | 4-6 GB |
| Fish Speech S2 Pro | 4.56B | ~10 GB | 10-14 GB |
| Fish Speech 1.5 | 0.3B | ~1 GB | 2-3 GB |
| GPT-SoVITS v4 | ~0.5B | ~2 GB | 3-5 GB |
| ChatTTS | 0.2B | ~1 GB | 2-3 GB |
| MeloTTS | < 0.1B | ~200 MB | < 1 GB |

---

### Step 7: 验证推理

编写验证脚本，至少测试：
1. 模型能否成功加载
2. 中文推理是否正常
3. 英文推理是否正常
4. 输出音频是否可播放

**标准验证模板：**
```python
import torch
import time
import soundfile as sf
import os

# ===== 配置 =====
MODEL_DIR = r"<模型目录>"
OUTPUT_DIR = r"<输出目录>"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"

os.makedirs(OUTPUT_DIR, exist_ok=True)

def test_inference(name, text, gen_func):
    """通用推理测试函数"""
    print(f"\n=== 测试 [{name}] ===")
    print(f"文本: {text[:50]}...")
    t0 = time.time()
    try:
        audio, sr = gen_func(text)
        elapsed = time.time() - t0
        duration = len(audio) / sr
        rtf = elapsed / duration

        out_path = os.path.join(OUTPUT_DIR, f"test_{name}.wav")
        sf.write(out_path, audio, sr)

        print(f"✅ 成功! 时长: {duration:.2f}s, 耗时: {elapsed:.2f}s, RTF: {rtf:.2f}")
        print(f"   输出: {out_path}")
        return True, rtf
    except Exception as e:
        print(f"❌ 失败: {e}")
        return False, 0

# ===== 在这里调用具体模型的推理函数 =====
# 具体写法见各模型章节
```

---

## 🔧 常见踩坑速查

### 1. 下载类

| 问题 | 解决方案 |
|------|---------|
| GitHub clone 卡死 | 换 jsdelivr CDN 下载 |
| HuggingFace 下载慢/超时 | 设置 `HF_ENDPOINT=https://hf-mirror.com` |
| HF xet 401 Unauthorized | 设 `HF_HUB_DISABLE_XET=1`，强制走标准 HTTP |
| PyTorch MKL 下载慢 | 先 `--no-deps` 装核心，再用清华镜像装依赖 |
| pip 安装慢 | 配置清华镜像 `pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple` |
| modelscope 下载慢 | 正常，阿里云节点但大文件仍需时间，耐心等待 |

### 2. 依赖冲突类

| 问题 | 解决方案 |
|------|---------|
| setuptools 导致构建失败 | `pip install setuptools==69.5.1` |
| numpy 版本冲突 | 统一用 `numpy<2.0`（多数音频库兼容） |
| protobuf 版本冲突 | `pip install protobuf==3.20.3` |
| transformers 版本不兼容 | 按模型要求装，一般 4.x 都可；VibeVoice 必须 `transformers==4.51.3` + `accelerate==1.6.0` 精确版本 |
| torch import 报 `DLL load failed: 找不到指定的模块` | `pip install torch` 装到非标准变体（缺 CUDA DLL）；改用官方 cu126 源重装，或直接复用本机已验证可用的 `torch==X.X.X+cu126`（复制 site-packages 目录即可） |

### 3. CUDA / 显存类

| 问题 | 解决方案 |
|------|---------|
| CUDA out of memory | 降低 `max_seq_len`、减小 batch_size、启用 FP16/BF16 |
| 推理速度慢 | 确认用了 GPU + FP16，开启 flash_attention（如果支持） |
| torch.cuda.is_available()=False | 装了 CPU 版 torch，重装 CUDA 版 |
| 显存占用持续增长 | 推理后 `torch.cuda.empty_cache()`，或设置 KV cache 上限 |

### 4. Windows 特有问题

| 问题 | 解决方案 |
|------|---------|
| 缺少 C++ 编译工具 | 安装 "Build Tools for Visual Studio" 或下载预编译 WHL |
| onnxruntime-gpu 不可用 | 用 CPU 版 `onnxruntime` |
| numba / librosa 卡住 | 设置 `NUMBA_CACHE_DIR` 到可写目录 |
| 路径中文/空格问题 | 路径用英文，避免空格 |
| flash_attn 装不上（无 wheel） | Windows 基本无法编译 flash-attn；交给 transformers 自动回退 SDPA（VibeVoice 官方脚本已自带回退，质量正常） |

---

## 🎙️ 各模型专项部署指南

### CosyVoice 3.x（阿里通义）

| 项目 | 信息 |
|------|------|
| 仓库 | QwenAudio/CosyVoice |
| 协议 | Apache 2.0 |
| 语言 | 中/英/日/韩 |
| 模型大小 | 0.5B (约 9GB) |
| 显存需求 | 4-6 GB |

**快速安装：**
```bash
# 方式1：pip 安装（推荐）
pip install cosyvoice

# 方式2：源码安装
git clone https://github.com/QwenAudio/CosyVoice
cd CosyVoice
pip install -r requirements.txt
```

**模型下载：**
```python
# ModelScope（国内推荐）
from modelscope import snapshot_download
model_dir = snapshot_download("iic/CosyVoice3_0.5B", cache_dir="./pretrained_models")

# 或 HuggingFace
# FunAudioLLM/CosyVoice2-300M
# FunAudioLLM/Fun-CosyVoice3-0.5B
```

**推理示例：**
```python
from cosyvoice.cli.cosyvoice import AutoModel
import soundfile as sf

cosyvoice = AutoModel(
    model_dir="./pretrained_models/Fun-CosyVoice3-0.5B",
    load_jit=False,
    load_trt=False,
)

# zero-shot 推理（提供参考音频克隆音色）
output = cosyvoice.inference_zero_shot(
    tts_text="你好，这是一段测试语音。",
    prompt_text="参考音频的文本内容。",
    prompt_speech_16k="reference.wav",  # 16kHz 参考音频
)

for i, (sr, audio) in enumerate(output):
    sf.write(f"output_{i}.wav", audio, sr)

# 预音色推理（使用内置音色）
output = cosyvoice.inference_instruct(
    tts_text="Hello, this is a test.",
    instruct="用温柔的女声朗读",
)
```

**注意事项：**
- 参考音频必须是 16kHz 单声道
- Windows 上 onnxruntime 用 CPU 版
- FreeStyle 功能需要最新版模型

---

### Fish Speech S2（Fish Audio）

| 项目 | 信息 |
|------|------|
| 仓库 | fishaudio/fish-speech |
| 协议 | 自定义（非商用免费） |
| 语言 | 中英双语 + 多语言 |
| 模型大小 | S2 Pro 4.56B (~10GB) / 1.5 0.3B (~1GB) |
| 显存需求 | S2 Pro 10-14GB / 1.5 2-3GB |

**快速安装：**
```bash
git clone https://github.com/fishaudio/fish-speech
cd fish-speech
pip install -e .
```

**模型下载：**
```python
import os
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
from huggingface_hub import snapshot_download

# S2 Pro（大模型，效果最好，需 12GB+ 显存）
snapshot_download("fishaudio/s2-pro", local_dir="./checkpoints/s2-pro", local_dir_use_symlinks=False)

# 或 1.5 版本（轻量，快速）
# snapshot_download("fishaudio/fish-speech-1.5", local_dir="./checkpoints/fish-speech-1.5")
```

**推理示例（S2 Pro）：**
```python
from fish_speech.inference_engine import InferenceEngine
import soundfile as sf
import torch

engine = InferenceEngine(
    config_path="./checkpoints/s2-pro/config.json",
    model_path="./checkpoints/s2-pro",
    codec_path="./checkpoints/s2-pro/codec.pth",
    device="cuda",
    max_seq_len=4096,  # 12GB显存建议设为 4096，默认 32768 会 OOM
)

# 音色克隆推理
audio, sr = engine.infer(
    text="你好，这是一段测试语音。Hello, this is a test message.",
    reference_audio="reference.wav",
    reference_text="参考音频的文本",
    temperature=0.7,
    top_p=0.9,
)

sf.write("output.wav", audio, sr)
```

**显存优化（12GB 显卡必看）：**
```python
# 将 max_seq_len 从 32768 降到 4096
# 这会限制单次生成长度，但能把显存从 20GB+ 降到 12GB 以内
# 长文本可以分段生成后拼接
```

**注意事项：**
- S2 Pro 是 4.56B 参数大模型，12GB 显存需要调低 max_seq_len
- 1.5 版本更轻量，适合快速验证
- DAC 声码器替代了旧版 VQGAN
- 推理速度较慢（0.3-0.5 tok/s on 3060），适合离线批量生成

---

### VibeVoice 1.5b（微软，AR + 扩散，长音频多说话人）

微软自研语音生成模型，双流架构（音频语言模型 + 扩散声码器头）。

| 项目 | 信息 |
|------|------|
| 官方仓库 | microsoft/VibeVoice |
| 社区代码库 | vibevoice-community/VibeVoice（官方仓库后期删除了部分 TTS 推理代码，**务必用社区 fork**） |
| 模型 | microsoft/VibeVoice-1.5b（HF，约 5.2GB，本地实测） |
| 语言 | 中/英等多语言，1.5b 支持 90 分钟长音频、最多 4 说话人 |
| 显存需求 | 8-12 GB（实测 RTX 3060 12GB 可跑） |
| 采样率 | 24 kHz |

**Step A：下载代码（经实战验证的路径）**

官方代码库已缺核心推理文件，用社区 fork `github-downloader` skill 的 jsdelivr CDN 方式整仓下载，或复用之前写好的 `I:\AI\download_vibevoice.py`（GitHub API 取文件树 + jsdelivr 并行下载，带 UA 头）。关键文件：
- `demo/inference_from_file.py`：命令行推理入口
- `demo/voices/zh-Bowen_man.wav`、`zh-Xinran_woman.wav`：中文男/女参考音
- `demo/text_examples/`：文本示例（中文格式见 `2p_yayi.txt`）
- `pyproject.toml`：依赖（含关键精确版本）

**Step B：创建 venv（Python 3.11）**

```powershell
# 用系统 Python（非 TRAE 沙箱 python，沙箱无 venv 模块）
C:\Program Files\Python311\python.exe -m venv "I:\AI\VibeVoice\venv"
& "I:\AI\VibeVoice\venv\Scripts\python.exe" -m pip install --upgrade pip
& "I:\AI\VibeVoice\venv\Scripts\pip.exe" install setuptools==69.5.1 wheel
```

**Step C：PyTorch（关键坑！）**

清华源 `pip install torch` 可能装到**缺 CUDA DLL 的变体**，import 报 `DLL load failed`。两种可靠解法：
1. 官方 cu126 源：`pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cu126`
2. 最快：**复用本机已验证可用的 torch**（如 FishSpeech venv 的 `torch 2.8.0+cu126`，自包含 CUDA 库）：
```powershell
$src="I:\AI\FishSpeech\venv\Lib\site-packages"; $dst="I:\AI\VibeVoice\venv\Lib\site-packages"
Remove-Item "$dst\torch","$dst\torchgen","$dst\torch-*.dist-info" -Recurse -Force
Copy-Item "$src\torch" "$dst\torch" -Recurse -Force
Copy-Item "$src\torchgen" "$dst\torchgen" -Recurse -Force
Copy-Item "$src\torch-2.8.0+cu126.dist-info" "$dst\torch-2.8.0+cu126.dist-info" -Recurse -Force
```
验证：`python -c "import torch; print(torch.cuda.is_available())"` → 须输出 `True`。

**Step D：安装项目依赖**

```powershell
# 必须用清华源加速；transformers==4.51.3、accelerate==1.6.0 为精确锁定版本
& "I:\AI\VibeVoice\venv\Scripts\pip.exe" install -e "I:\AI\VibeVoice" --index-url https://pypi.tuna.tsinghua.edu.cn/simple
```
装完校验：`import torch; from vibevoice.processor.vibevoice_processor import VibeVoiceProcessor` 不报错。

**Step E：下载模型（国内镜像 + xet 修复）**

```python
# I:\AI\download_vibevoice_model.py —— 两个环境变量缺一不可
import os
os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
os.environ["HF_HUB_DISABLE_XET"] = "1"   # 不加必报 401（见常见踩坑）
os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "0"
from huggingface_hub import snapshot_download
snapshot_download(repo_id="microsoft/VibeVoice-1.5b",
    local_dir=r"I:\AI\VibeVoice-models\microsoft\VibeVoice-1.5b",
    resume_download=True, max_workers=8)
```
> 注：可用任意含 huggingface_hub 的现有 venv（如 FishSpeech venv）跑这个脚本，不必装进 VibeVoice venv。

**Step F：推理验证（中文双人多段长音频）**

文本格式必须是 `Speaker N: 文本` 逐行（`N` 从 1 开始），多说话人交替换行：
```
Speaker 1: 大家好，欢迎收听本期的《AI 一分钟》栏目。……
Speaker 2: 我是小昕。什么是人工智能呢？……
```
运行：
```powershell
& "I:\AI\VibeVoice\venv\Scripts\python.exe" demo\inference_from_file.py `
  --model_path "I:\AI\VibeVoice-models\microsoft\VibeVoice-1.5b" `
  --txt_path "demo\text_examples\cn_lecture_2p.txt" `
  --speaker_names Bowen Xinran `     # 依次映射 Speaker 1→Bowen(男)，Speaker 2→Xinran(女)
  --output_dir "outputs"
```
- Speaker → 音色通过 `demo/voices/` 下的 wav 文件名自动匹配（`zh-Bowen_man.wav` → 名字 `Bowen`）。
- Windows 下 `flash_attention_2` 装不上 → 脚本自动回退 SDPA，官方提示"质量可能略低"，实测正常。
- **实测数据（RTX 3060 12GB）**：88.9s 中文双声长音频，生成 157s，RTF 1.77×，输出 24kHz 单声道，峰值 0.54 无削波、无 NaN。

**注意事项：**
- 推理入口从默认 `microsoft/VibeVoice-1.5b` 改为本地路径时，直接用 `--model_path` 指向本地目录即可，无需改代码。
- 模型 bf16 加载，SSD 加载 5GB 需约半分钟，首轮 token 生成稍慢属正常。

---

### GPT-SoVITS v4（花儿不哭）

已有独立 skill `gpt-sovits`，详细用法见该 skill。此处为部署摘要：

| 项目 | 信息 |
|------|------|
| 仓库 | RVC-Boss/GPT-SoVITS |
| 协议 | MIT |
| 语言 | 中/英/日 |
| 模型大小 | ~2 GB（底模） |
| 显存需求 | 3-5 GB |

**部署特点：**
- 中文社区最活跃，教程最多
- 有 Windows 一键整合包（新手推荐）
- 1分钟语音即可训练音色克隆
- 沙箱环境需设置 `PYTHONPYCACHEPREFIX` 和 `NUMBA_CACHE_DIR`

**快速验证：**
```python
# 参考 gpt-sovits skill 的 TTS_infer_pack 方式
```

---

### MeloTTS（轻量快速）

| 项目 | 信息 |
|------|------|
| 仓库 | myshell-ai/MeloTTS |
| 大小 | ~200 MB |
| 安装 | `pip install meloTTS` |

**最快上手：**
```python
from melo.api import TTS

model = TTS(language='ZH', device='auto')
model.tts_to_file("你好，这是测试。", speaker_ids[0], "output.wav")
```

---

### PaddleSpeech（百度飞桨）

| 项目 | 信息 |
|------|------|
| 仓库 | PaddlePaddle/PaddleSpeech |
| 特点 | 中英混读最佳 |
| 安装 | `pip install paddlespeech` |

**最快上手：**
```python
from paddlespeech.cli.tts import TTSExecutor
tts = TTSExecutor()
tts(text="你好 hello", output="output.wav")
```

---

## 📊 选型参考

### 按场景选模型

| 场景 | 首选 | 备选 |
|------|------|------|
| 音色克隆（少样本） | Fish Speech / GPT-SoVITS | CosyVoice |
| 中英混读 | PaddleSpeech / Fish Speech | CosyVoice |
| 长文本生成 | VibeVoice 1.5b / F5-TTS / PaddleSpeech | CosyVoice |
| 多说话人对话/播客 | VibeVoice 1.5b（最多4人） | Fish Speech |
| 实时/低延迟 | ChatTTS / MeloTTS | Fish Speech 1.5 |
| 情感/语气控制 | CosyVoice 3 | ChatTTS |
| 部署最简单 | MeloTTS / PaddleSpeech | ChatTTS |
| 效果最好（质量） | Fish Speech S2 Pro | CosyVoice 3 |

### 按硬件选模型

| 硬件 | 推荐模型 |
|------|---------|
| CPU / 4GB 显存 | MeloTTS, PaddleSpeech(CPU) |
| 6-8 GB 显存 | ChatTTS, GPT-SoVITS, MeloTTS |
| 8-12 GB 显存 | VibeVoice 1.5b, CosyVoice 3, Fish Speech 1.5, F5-TTS |
| 16 GB+ 显存 | Fish Speech S2 Pro, CosyVoice 3 (全功能) |

---

## 🧪 部署验证 Checklist

- [ ] Python 版本符合要求（>= 3.10）
- [ ] 虚拟环境创建成功
- [ ] PyTorch CUDA 版安装成功（`torch.cuda.is_available() == True`）
- [ ] 模型代码下载完整（import 不报错）
- [ ] 预训练模型下载完成（文件大小匹配）
- [ ] 中文推理成功（生成可播放 WAV）
- [ ] 英文推理成功（如需要）
- [ ] 音色克隆功能可用（如需要）
- [ ] 显存占用在合理范围内
- [ ] 推理速度可接受（RTF < 5 为可用，< 1 为实时）

---

*本 Skill 总结自多个 TTS 模型的实战部署经验，持续更新*
