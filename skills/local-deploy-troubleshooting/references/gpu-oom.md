# GPU / 显存问题（RTX 3060 12GB 实测）

## CUDA out of memory
**症状**：
```
torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 5.91 GiB.
GPU 0 has a total capacity of 12.00 GiB of which 0 bytes is free.
If reserved but unallocated memory is large try setting
PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
```
**方案**（按优先级）：
1. `export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`（防碎片）
2. 半精度：加载参数 `fp16=True` / `torch_dtype=torch.float16`
3. 减小上下文：`max_seq_len`/`max_new_tokens`（某 TTS 框架默认 32768 → 2048 即可）
4. 长任务分段：长文本切短句逐段推理（Fish Speech 20 段案例）
5. 显存重叠占用：先 `nvidia-smi` 查是否有僵尸进程占显存

## 显存预算表（12GB 实测结论）
| 规模 | 量化 | 显存 | 可行性 |
|---|---|---|---|
| 7-8B LLM | Q4_K_M | ~5-11GB | ✅ 推荐（Qwen3-8B Q4 ≈11.3GB 极限）|
| 7-8B LLM | fp16 | ~15GB+ | ❌ 必须量化 |
| 14B LLM | Q4 | ~9-10GB | ⚠️ 勉强，上下文极小 |
| 32B+ LLM | 任何 | >12GB | ❌ 不可行 |
| TTS/语音 (CosyVoice/Fish) | fp16 | 4-10GB | ✅ 注意 4.5B 档会用到共享内存变慢 |
| faster-whisper small/medium | int8 | <3GB | ✅ CPU int8 也可跑 |

## 共享内存陷阱
显存峰值 >12GB 时 Windows 自动用共享内存（16GB 物理内存也吃紧）——**速度暴跌但"能跑"**。看到 `allocated by PyTorch: 18.xx GiB` 说明已溢出到共享内存，应降配而非硬扛。

## 部署工具结论（RTX 3060 兼容性）
- Ollama / LM Studio：对本卡支持成熟，首选
- CUDA 12.2 已装（Nsight/CUDA_PATH 环境变量齐）；NVIDIA 显卡用 CUDA 不用 ROCm
- GPU 加速 ffmpeg：I:\ffmpeg\ffmpeg-full（含 CUDA/QSV/D3D11VA 后端）
