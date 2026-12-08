---
name: local-deploy-troubleshooting
description: >
  本机（Windows 10 + RTX 3060 12GB + 16GB 内存 + Python 3.11/3.12 + 沙箱代理环境）部署/安装
  本地 AI 模型与各类软件时的共性故障速查与预检清单。MUST USE 当用户要求：部署/安装/运行
  本地模型（TTS/LLM/数字人/Whisper/ComfyUI 等）、pip/npm/conda 安装、下载模型权重、
  环境配置，或遇到报错需要排障（ModuleNotFoundError / CUDA OOM / 下载超时 / 沙箱限制 /
  端口占用 / DLL 加载失败 / PowerShell 禁止脚本等）。内容源自 462 个历史会话的踩坑复盘。
triggers:
  - deploy: 部署/安装/环境配置/装一下/跑起来
  - download: 下载模型/权重/checkpoint/huggingface
  - errors: ModuleNotFoundError/CUDA out of memory/连接超时/端口占用/DLL/execution policy/沙箱
---

# 本机部署排错速查（Trae 历史踩坑提炼）

## 目标机器画像（先对号入座，别照搬网上的通用方案）

- Windows 10 22H2，Git Bash 为主 shell；PowerShell 脚本默认被组策略禁用
- RTX 3060 **12GB** 显存 / 16GB 内存 / i5-10400——12GB 是硬约束，32B+ 模型不可行
- Python 3.11（系统）+ 3.12 + workbuddy skills 虚拟环境**多版本并存**，务必用绝对路径调 python.exe
- 网络：HuggingFace 被墙；`curl.exe`/`Invoke-WebRequest`（Schannel）对本机大部分境外源**不可用**
- agent 执行命令时可能处于**沙箱**：禁装 wheel、禁写系统位置、自带精简 Python

## 黄金规则（按命中频率排序，开工前先扫一遍）

1. **下载一律用 `git clone` 或 Python `urllib`（带 UA 头 + Range 续传）**，别用 curl.exe / Invoke-WebRequest（Schannel 报 `SEC_E_NO_CREDENTIALS` 或连接被意外关闭）。
2. **HuggingFace 走镜像**：代码最前面设 `os.environ["HF_ENDPOINT"]="https://hf-mirror.com"`，或改用 modelscope.cn；模型缓存放 I 盘（设 `HF_HOME`）。
3. **pip 用国内镜像**：`pip install -i https://pypi.tuna.tsinghua.edu.cn/simple <pkg>`；被沙箱阻止安装时改 `PYTHONPATH=<本地 py_deps 目录>` 绕过。
4. **跑 PyTorch 前先估显存**：12GB 上限 → 8B 需 Q4 量化；推理脚本预设 `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`、`fp16=True`、小 `max_seq_len`、长任务分段。
5. **ModuleNotFoundError 先查包名映射再查子模块**：cv2→opencv-python、moviepy.editor→moviepy、PIL→pillow；仓库子模块（如 Matcha-TTS）需 `sys.path.append('third_party/xxx')`。
6. **PowerShell 报"禁止运行脚本"**：`powershell -NoProfile -ExecutionPolicy Bypass -Command "..."`，或直接用 Git Bash。
7. **本地服务连不上先查监听**：`netstat -ano | findstr :<port>`；被占用就换端口；Chrome CDP 需 `--remote-debugging-port=9222` 启动参数。
8. **DLL 加载失败 / kaldifst 之类**：装 VC++ 2015-2022 Redistributable。
9. **HuggingFace 模型加载卡死不报错**：设 `HF_HUB_OFFLINE=1` + `TRANSFORMERS_OFFLINE=1`（离线加载已下载权重时）；librosa 卡死则重定向 `NUMBA_CACHE_DIR` 到可写目录。
10. **进程退出码 1 但产物已生成**：沙箱阻止解释器关闭时写 .pyc，结果仍有效，别盲目重跑。

## 详细排错表

按类别查阅（含报错原文、根因、已验证方案）：

- [references/network-download.md](references/network-download.md) — 镜像源、curl/urllib、断点续传、超时
- [references/sandbox-limits.md](references/sandbox-limits.md) — 沙箱装包/写盘/退出码陷阱与绕过
- [references/gpu-oom.md](references/gpu-oom.md) — 显存预算表、OOM 参数、量化选择
- [references/python-env.md](references/python-env.md) — 多版本 Python、venv、包名映射、子模块
- [references/windows-system.md](references/windows-system.md) — PowerShell 策略、DLL/VC++、Docker/WSL、端口

## 部署前预检清单（新任务照抄）

```markdown
- [ ] 目标磁盘：I 盘（C 盘紧张）；模型缓存 HF_HOME 指向 I:\AI\...
- [ ] Python 解释器：绝对路径 + 版本确认（`python -V`）；新建 venv 而非污染系统环境
- [ ] 下载通道：HF→hf-mirror / modelscope；GitHub→git clone；pip→清华源
- [ ] 显存预算：模型参数量 × 量化位宽 + KV cache + 框架开销 ≤ 11GB（留 1GB 余量）
- [ ] 依赖预装：VC++ 运行库（DLL 类）、ffmpeg（音视频类）
- [ ] 端口规划：新服务先 netstat 查占用，常用服务记端口号
- [ ] 长任务：nohup/后台运行 + 日志落盘；OOM 参数预设（fp16/分段/expandable_segments）
- [ ] 沙箱内执行：预期禁装 wheel → 准备 py_deps 目录方案；写系统位置 → 申请授权
```

## 使用方式

遇到报错时：先在本页「黄金规则」按症状匹配；命中即用。未命中 → 按类别读 references 对应文件；仍无 → 用报错签名（去掉路径/数字等噪声）在 `I:\AI\files\trae-cn-对话全文\` 里 `grep -rl` 搜历史会话，通常有完整解决过程。
