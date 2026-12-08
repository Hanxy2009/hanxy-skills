---
name: model-upgrade-pipeline
description: 本地 AI 模型"调研最新版→升级决策→部署→验收→退役→固化"全流程管线。当用户要求调研某模型/引擎的最新信息、判断已装模型是否值得升级、新增部署开源模型、退役清理旧模型权重、或对比"本机版本 vs 全网最新"时，必须先调用本 skill。典型话术："调研一下 XX 有没有新版本"、"本机 XX 能不能升级"、"装个 XX 模型"、"XX 不好用换掉/退役"、"对比本地和网上最新的 XX"。覆盖 TTS/LLM/生图/视频等一切本地模型场景，含 venv 依赖钉版策略、ModelScope 下载坑、长推理任务后台化、删除权重的安全流程、agent CLI 封装约定。
---

# 模型升级调研与落地管线（2026-09-30 首次验证于本机 TTS 全家桶：Qwen3-TTS 部署 + Fish 退役 + GPT-SoVITS beta 清理）

## 何时用 / 与其他 skill 的分工

- **本 skill**：对象是**若干已知的、本机已装（或计划新装）的具体模型**，要查最新版、做升级决策、并落地执行（部署/退役/验收/固化）
- [[oss-project-research]]：对象是**一个陌生领域的全景扫描**（"调研 XX 领域有什么开源项目"），产出选型报告，不落地
- [[tts-deploy]]：只有 TTS 模型部署的领域细节（显存/依赖/推理脚本模板），无调研与决策环节
- 两者不冲突：全景扫描选型（oss-project-research）→ 逐个升级落地（本 skill）

## 七步管线

### Step 1：本机盘点（先于联网，作为调研的 diff 基准）

磁盘实测，不要凭记忆/旧报告：
```bash
ls <安装目录>/                          # 代码与模型目录结构
du -sh <模型目录>/*                     # 权重实际大小（10.4G 这种数字要实测）
git -C <目录> log -1 --format="%ad %s" --date=short   # 代码版本指纹
ls <模型目录>/pretrained_models/*/      # checkpoint 文件清单（有无 llm.rl.pt 这类升级标志物）
python -c "import torch;print(torch.__version__, torch.cuda.is_available())"  # 系统 torch 底子
df -h <盘>                              # 磁盘余量（决定能装什么）
```
同时查：相关进程（`Get-CimInstance Win32_Process`）与端口占用、系统 Python 已装包版本（`importlib.metadata`）。产出一张「本机现状表」。

### Step 2：并行全网调研（5-6 路 Explore 子代理同时发）

- **每路一个模型/主题**，串行太慢；提示词五要素（缺一不可）：
  1. 本机已装版本（作为 diff 基准："本机已是 2512 checkpoint，判断是否一致"）
  2. 调研要点清单（最新版本与日期/显存需求/预训练权重链接 HF+ModelScope/音色等资源链接/协议）
  3. 工具约束（WebSearch 429 就转 GitHub API `curl api.github.com/repos/x`；ModelScope/HF API 核实 repo 存在性）
  4. 逐结论带来源 URL
  5. 查不到就明说"未找到"，禁止编造
- 回报后主线程交叉汇总；**官方 README/模型卡是一手证据**，搜索摘要只作线索

### Step 3：升级决策（四选一矩阵 + 行动清单）

| 决策 | 判据 |
|---|---|
| 保持 | 本机版本与最新一致（逐文件比对 checkpoint）；或升级收益 < 迁移成本 |
| 升级 | 官方发了新 checkpoint/整合包；注意"升级需重训"类断点（如 GPT-SoVITS v2Pro） |
| 退役 | 硬件不适配（如 S2 Pro 需 24GB vs 本机 12GB，RTF≈70 无解）+ 无官方量化路径 |
| 新增 | 显存适配 + 中文支持 + 维护活跃（push<3月）+ 许可（Apache-2.0 全绿优先；CC-BY-NC/B站非标要标注） |

决策必须落成 **P0/P1/P2 行动清单**写进报告，用户/goal 直接引用执行。

### Step 4：部署执行（Qwen3-TTS 实测配方，通用性强）

1. **目录**：`I:\AI\<模型名>\`（仓库 + venv + models + out 同层）
2. **Python 版本**：官方推荐 ≠ 硬要求，先查 `curl pypi.org/pypi/<包>/json` 的 `requires_python`（例：推荐 3.12 实测 3.11 可用）
3. **venv 依赖三策略**（省 2.5G torch 下载的关键）：
   - `python -m venv venv --system-site-packages` 继承系统 torch（先确认 `torch.cuda.is_available()`）
   - **钉住与系统 torch 匹配的 torchaudio**（如 `torchaudio==2.5.1`），否则 pip 拉 latest 会连带重装 torch
   - 目标包钉死的老版依赖（如 `transformers==4.57.3`）**必须装进 venv** 覆盖系统新版（系统 5.17 会炸）
4. **模型下载**：`python -m modelscope` 报 `no __main__` → 用 API 写脚本文件：
   `from modelscope import snapshot_download; snapshot_download(mid, local_dir=...)`
   **bash 里 python -c 写多行+反斜杠路径必翻车 → 一律写 .py 文件执行**
5. **环境变量前置**（import 前设置）：`NUMBA_DISABLE_JIT=1` + `NUMBA_CACHE_DIR=<C盘快路径>`（防 librosa/numba 卡死）、`HF_HUB_OFFLINE=1` + `TRANSFORMERS_OFFLINE=1`（防联网检查卡住）
6. **Windows 无 flash-attn**：编译成本高不值当，改传 `attn_implementation="sdpa"` 并 **A/B 实测**（本例提速 28%）

### Step 5：验证验收（不跑推理不算部署完成）

- **冒烟**：短文本真实 GPU 生成一段
- **长任务后台化**：模型加载+多段生成必超前台 timeout → `run_in_background: true` + `TaskOutput block=true` 轮询；**等待期间并行写 CLI/文档**
- **性能记账**：加载耗时 / 生成速度（字/s 或 RTF）/ 显存峰值（`torch.cuda.max_memory_allocated()`）——写入 skill 供下次对比
- **多样性调试**：同一段基准文本 × 每个候选音色/参数批量生成 → 存 `<模型>\voice_samples\` 供用户试听挑选
- **产物校验**：soundfile 读回验证时长/采样率/RMS（0.03-0.1 为正常语音，过低=静音 bug）
- **agent CLI 封装**（升级落地的标准交付物，约定与 `edge_tts_cli.py` 一致）：
  - stdout 末行 JSON `{"ok":true,"output":"绝对路径",...}`；进度走 stderr；退出码 0/1/2 区分成功/推理/参数
  - `-t/-f/stdin` 三入口 + `--list-*` + 长文本自动分段批量生成后拼接
  - 环境变量内置在 CLI 顶部（调用方零配置）

### Step 6：退役清理（删除是硬动作，按序执行）

1. **确认授权范围**：用户说"清 10.4G 权重"就只删 checkpoints，不扩大到整个目录
2. **删前查进程**：`Get-CimInstance Win32_Process` 看命令行——大内存 python 可能是别的服务（本例 7.9GB 进程=ComfyUI），确认无文件占用、不误杀在役服务
3. **删前 du 记账 → 删除 → df 对账**（280G→305G，数字对上才算删干净）
4. **同步标注**：skill 模型清单表该行划掉、记忆更新，防止下次盘点时"诈尸"

### Step 7：固化收尾

- skill 更新：新引擎入列（含路径/CLI/性能/推荐场景），优先级链重排，退役引擎标注日期
- 记忆更新：MEMORY.md hook 行 + 项目记忆写部署细节（路径/CLI/性能/坑）
- 调研报告落盘 `I:\AI\files\<主题>调研报告.md`（链接全集是核心资产，模型卡链接随时效会过期）

## 坑速查表（2026-09-30 实测）

| 坑 | 解法 |
|---|---|
| WebSearch 429 限流 | 转 GitHub API / HF / ModelScope API 一手数据 |
| 官方推荐 Python 3.12 但本机 3.11 | 查 PyPI requires_python 再定，别急着装新 Python |
| pip 拉 torchaudio latest 连带重装 torch | venv 内先钉 `torchaudio==<系统torch版本>` 再装目标包 |
| 系统新版 transformers 干扰 | 目标包钉死的版本装进 venv 覆盖 |
| `python -m modelscope` 无 __main__ | `from modelscope import snapshot_download` 写脚本 |
| bash + python -c + Windows 路径反斜杠 | 一律写 .py 文件执行 |
| flash-attn Windows 编译难 | attn_implementation="sdpa"，A/B 实测提速 |
| 前台跑长推理被 timeout 杀 | run_in_background + TaskOutput；等待期并行写交付物 |
| 删权重遇文件占用/误删在役服务 | 删前查进程命令行，删后 df 对账 |
| 官方大版本淘汰旧客户端（如 edge-tts 403） | 对照官方最新 constants/README 更新版本号常量 |

## 升级报告固定结构

1. TL;DR 升级结论速查表（每引擎：保持/升级/退役/新增 + 一句话依据）
2. 本机现状盘点表（实测数据）
3. 逐引擎详情：升级分析 + 预训练权重链接（HF+ModelScope 双通道）+ 音色/资源链接
4. 新增候选全景（Top3 推荐 + 跳过清单含原因）
5. 坑速查表 + 协议红线（商用许可）
6. P0/P1/P2 行动清单
7. 调研方法与可复现性（注明数据基准日——该领域月度级迭代）
