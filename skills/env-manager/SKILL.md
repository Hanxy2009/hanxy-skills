---
name: "env-manager"
description: "Scans and reuses the shared AI environment at I:\AI\Environment (conda envs, tools, caches) before installing. Invoke when starting AI/tooling tasks or on environment/conda/pip/ffmpeg/torch requests."
---

# env-manager

## 目的与铁律

统一管理并**复用**共享 AI 环境 `I:\AI\Environment`。在任何 AI / 依赖安装 / 工具调用任务开始前**先扫描、先复用**，只有确认环境里没有所需依赖时才新装。

> **铁律：先扫描 → 能复用则复用 → 确认缺失才安装。** 新工具装到 `I:\AI\Environment\tools\`，新环境建到 `miniconda3\envs\`，新模型走共享缓存。

## 何时必须调用

1. 任何 AI 任务前（推理 / 训练 / 数据处理，需 Python/CUDA/工具链）
2. 需要 pip install / conda install / 下载第三方工具前
3. 用户提到 environment / conda / pip / ffmpeg / torch / 环境配置
4. 运行 Python 脚本、调用外部工具前
5. 遇到 "command not found" / "module not found" 时——先查是否有本地可用版本

## 可用环境清单（真实建成，勿用已废弃的 `ai`/`pytorch` 命名）

| 环境 / 资源 | 路径 | 状态 |
|---|---|---|
| **ai-main（主 AI 环境）** | `I:\AI\Environment\miniconda3\envs\ai-main\python.exe` | Py3.10 + **torch 2.5.1+cu121（CUDA 可用）** + transformers/diffusers/gradio/opencv/librosa |
| audio / vision | `miniconda3\envs\audio` / `miniconda3\envs\vision` | 按需创建/使用 |
| 系统 Python 3.11 | `C:\Program Files\Python311\python.exe` | 备用，torch+cu121 已装，CUDA 可用 |
| conda | `I:\AI\Environment\miniconda3\Scripts\conda.exe` | 26.5.3 |
| FFmpeg / CMake / wget | `I:\AI\Environment\tools\{ffmpeg\bin,cmake\bin,wget}` | 已就绪 |
| Node.js（便携版 v22.19.0 + npm 10.9.3） | `I:\AI\files\node-v22.19.0-win-x64`（已入用户 PATH，2026-09-24 验证） | 已就绪，npx 可用（vision MCP 前提） |
| 共享缓存 | `I:\AI\Environment\cache\{huggingface,torch,pip,modelscope}` | 已建 |
| 激活脚本 | `I:\AI\Environment\bin\activate-ai.bat`（含 env-config.bat：注入工具 PATH + 缓存变量 HF_HOME/TORCH_HOME/PIP_CACHE） | 已建 |

> 实际环境清单随安装进度变化。**每次任务前运行下方扫描脚本获取最新状态，不要硬编码假设。**

## 第一步：扫描共享环境目录（每次任务前运行）

运行以下脚本，自动枚举可用资源，据结果决定复用哪个：

```powershell
$root='I:\AI\Environment'
"== conda envs =="
Get-ChildItem "$root\miniconda3\envs" -Directory -EA SilentlyContinue | ForEach-Object {
  "  - {0}  python:{1}" -f $_.Name, (Test-Path "$($_.FullName)\python.exe")
}
"== tools =="
foreach($t in 'ffmpeg\bin\ffmpeg.exe','cmake\bin\cmake.exe','wget\wget.exe'){
  "  - {0} : {1}" -f $t, (Test-Path "$root\tools\$t")
}
"== caches =="
foreach($t in 'huggingface','torch','pip','modelscope'){ "  - {0} : {1}" -f $t, (Test-Path "$root\cache\$t") }
"== bin scripts =="
Get-ChildItem "$root\bin" -Filter *.bat -EA SilentlyContinue | ForEach-Object { "  - $($_.Name)" }
"== ai-main key pkgs =="
& "$root\miniconda3\envs\ai-main\python.exe" -c "import importlib.util as u
for m in ['torch','torchvision','transformers','diffusers','gradio','cv2','librosa','numpy']: print('  -',m,'OK' if u.find_spec(m) else 'MISS')" 2>&1
```

## 第二步：复用（按优先级）

1. **AI 任务优先用 ai-main**，直接绝对路径调用，或激活后使用：
   ```powershell
   # 直接调用（推荐，最稳）
   & 'I:\AI\Environment\miniconda3\envs\ai-main\python.exe' your_script.py
   # 或在批处理中激活（务必用 call 前缀）
   call "I:\AI\Environment\bin\activate-ai.bat"
   ```
2. 资源存在区：ffmpeg/cmake/wget 直接用绝对路径，或临时加 PATH：
   ```powershell
   $env:PATH = 'I:\AI\Environment\tools\ffmpeg\bin;I:\AI\Environment\tools\cmake\bin;I:\AI\Environment\tools\wget;' + $env:PATH
   ```
3. 模型走共享缓存，下载前设置：
   ```powershell
   $env:HF_HOME='I:\AI\Environment\cache\huggingface'; $env:TORCH_HOME='I:\AI\Environment\cache\torch'; $env:PIP_CACHE_DIR='I:\AI\Environment\cache\pip'
   ```

## 第三步：确需新装时

- 新工具 → `I:\AI\Environment\tools\<name>`
- 新环境 → `conda create -n <env> python=3.10 -y`（源不可达时用 `--override-channels -c defaults` 回退官方源）
- 装依赖用 `ai-main\python.exe -m pip install ...`（缺镜像可换阿里/ustc/官方，见 bat-script-guide 第 9 节）

## 依赖审计与升级管线（2026-10-16 首次验证于全机依赖升级）

当用户问"检查/升级依赖、环境是否最新"时，按此管线（首次执行报告：`I:\AI\files\依赖审计与升级报告.md`）：

### Step 1 全环境盘点（并发扫描，落盘）
```bash
# 枚举全部 venv：ls -d /i/AI/*/venv /i/AI/*/*/venv
# 每环境跑（并发 & 后台，tuna 镜像加速）：
<python> -m pip list --outdated -i https://pypi.tuna.tsinghua.edu.cn/simple > <name>.txt
```
环境清单（2026-10 基线）：system Py3.11、Qwen3-TTS、CosyVoice、ZipVoice、VibeVoice、ai-main(conda)、question-bank-studio、gimp-mcp、ace-step；**不动**：ComfyUI venv（运行中）、GPT-SoVITS 嵌入式 runtime（永久冻结）。

### Step 2 分类决策（五分类，勿一律升级）
| 类别 | 动作 |
|---|---|
| 构建工具（pip/setuptools） | **必升**，零运行时风险 |
| 安全类网络库（urllib3/requests/aiohttp/idna/cryptography/PyJWT/charset-normalizer） | **升补丁/小版本**，uv 安全修复 |
| 独立工具库（soundfile 等无钉版） | 可升 |
| **验证栈核心（torch/torchaudio/transformers/numpy/accelerate/onnxruntime）** | **钉住不升**——每个都在验证过的引擎栈里（cosyvoice torch2.3.1+numpy1.26 / qwen3tts transformers==4.57.3+accelerate==1.12.0 硬钉）；升级=全栈重验 |
| 大版本跨越（hf_hub 1→2 / mcp 1→2 / pillow 11→12） | 暂缓，单独评估 |

### Step 3 系统工具
- 用户级（Node 便携版）：新目录解压+用户 PATH 替换+**同步 ZCode config.json 中的 MCP 硬路径**（先备份），旧目录保留回退
- conda：`conda update -n base conda -y`（比 winget 建议版更新）
- **需管理员**（git/Python 系统级）：下载安装包 → 文档化命令 → **进维护窗口**（不停用户服务、不触发 UAC 阻塞）

### Step 4 冒烟验证（升级后必跑）
edge-tts 合成 / 各 venv 导入链（torch+transformers+关键库版本号）/ 被钉版告警的工具实测导入（声明钉≠运行钉，如 browser-use 声明 requests==2.33 但 2.34 实测可用）。

### 坑与原则
- **不要因为"最新"就升 torch**：3060 上已验证的 RTF/显存/精度会全部作废重验
- pip `--outdated` 输出行数含 2 行表头；继承 system-site-packages 的 venv 会重复显示系统包（升级系统即同步）
- 系统 python.exe 被运行中服务锁定（实测 twelvetake/ComfyUI）→ Python 升级前必须先停服务
- 声明钉版告警（`X requires Y==旧版`）不代表运行会坏——导入级实测为准；但若是**在用工具的硬钉**（qwen-tts 的 transformers）必须遵守

---

## 常见避坑

- **激活 conda 用 `call` 前缀**，否则 `exit/b` 会掐断当前脚本。
- **沙箱限制**：TRAE 沙箱可能禁止写入 `miniconda3\pkgs\cache`、`AppData\Roaming\Python` 等系统缓存路径。扫描/读取不受限，但 conda create / 部分 pip 写系统缓存可能被拦——被拦时提示用户放行或手动执行。
- **别用已废弃环境名**（`ai`/`pytorch`/`tensorflow`）：当前实现是 `ai-main`，`audio`/`vision`。
- **activate-ai.bat 实测跑不通（2026-09-24 验证）**：文件为 UTF-8 + 中文注释，开头 `chcp 65001` 触发 cmd 批处理解析器字节错位 bug（中文 locale 默认 cp936 下必现：报 `'EENV_NAME' 不是内部或外部命令` 类行碎片，退出码 3）。**不影响主路径**——ai-main/工具/缓存全部绝对路径直调正常；需缓存变量时用 PowerShell 内联 `$env:HF_HOME='I:\AI\Environment\cache\huggingface'`。修复方向：bat 改纯 ASCII 并去掉 chcp（同 slog3 工具箱教训）。