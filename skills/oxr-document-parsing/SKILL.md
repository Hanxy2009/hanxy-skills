---
name: oxr-document-parsing
description: OXR 1.3B 文档解析模型本地部署与调用（vLLM 三服务架构，WSL2+RTX 3060 12GB 实测投产）。触发条件：文档/PDF 转解析 Markdown、试卷讲义电子化、RAG 语料制备、或用户提到 OXR/SoMark
metadata:
  type: project
---

# OXR 文档解析模型（2026-10-27 部署投产）

OXR（SoMark 开源，1.3B，三榜第一）已部署本机 WSL2 FoldRead-Ubuntu，**三服务架构**：vLLM :8080（OpenAI 兼容）+ D-FINE 版面 :8081 + 聚合 API :8000。实测 3060 12GB（gpu-util 0.55）≈4.3s/页，公式 LaTeX / 表格 HTML 质量优秀。

## 一键操作

```bash
# WSL 内（wsl.exe -d FoldRead-Ubuntu -u root -e bash -c '...'）
bash /root/bin/oxr_start.sh   # 三服务齐起，vLLM ~90s 就绪
bash /root/bin/oxr_stop.sh    # 按端口停

# 调用（Windows 侧 localhost 直通）
curl -X POST http://127.0.0.1:8000/v1/parse/sync \
  -F "file=@paper.pdf" -F "api_key=local" -F "output_formats=markdown"
# 长文件: /v1/parse/async + /v1/parse/async_check 轮询；化学SMILES: element_formats={"cs":"smiles"}
```

## 环境底账

| 项 | 值 |
|---|---|
| 代码/权重 | WSL `/root/OXR`（commit c1a1dcb）/ `/root/models/OXR-1.0`（ModelScope SoMark/OXR-1.0） |
| venv | `/root/venv_vllm`（vllm 0.25.1+transformers 5.13.1+torch 2.11.0+cu130）、`/root/venv_la`（torch 同版+layout requirements）、`/root/venv_oxr`（oxr CLI） |
| 日志 | `/root/logs/oxr_{vllm,layout,api}.log` |
| Windows 侧 | `I:\AI\files\OXR部署\`（报告+启停脚本+样例） |

## 坑表（WSL2 特有）

1. **uv venv 无 pip**：activate 后裸 `pip` 静默用系统 Py3.10 → 装错解释器/UNKNOWN-0.0.0。一律 `python -m pip`。
2. **`VLLM_WSL2_ENABLE_PIN_MEMORY=1` 必设**：否则 `UVA is not available`（WSL 默认禁 pin memory）。
3. **`VLLM_USE_FLASHINFER_SAMPLER=0` 必设**：否则 flashinfer JIT 要 nvcc，WSL 无 toolkit 启动失败；禁用后走 PyTorch 采样无感。
4. **plugin 装法**：`python -m pip install /root/models/OXR-1.0/plugins/vllm`（entry point `vllm.general_plugins: oxr`），失败先清 `build/ *.egg-info`。
5. **vLLM 启动参数**：`--trust-remote-code --served-model-name oxr --chat-template <model>/chat_template.jinja --dtype bfloat16 --max-model-len 16384 --attention-config '{"backend":"TRITON_ATTN"}' --gpu-memory-utilization 0.55`（12GB 满载 11.9G，勿再开大）。
6. **pkill/pgrep -f 自杀坑**：bash -c 命令行含目标串会杀掉自身，按 `ss -ltnp` 端口找 PID。
7. 化学结构图若被版面归入 Picture 则不出 SMILES（版面类别召回限制，非部署问题）。

## 选型口径
- 文档→Markdown/JSON+坐标、Agent/RAG 语料：**OXR 首选**（速度+精度双优）
- 纯截图快速 OCR：RapidOCR/TurboOCR 更轻；公式密集试卷电子化也可走 exam-layout-compact 管线
- 开源版无：zip 输出/跨页合并/标题分级/PDF转Office；商用需读 OXR License 附加条款
