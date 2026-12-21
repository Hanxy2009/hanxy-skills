---
name: msi-vllm-qwen3vl
description: MSI RTX3060 12GB 上 WSL2 部署 vLLM v0.35 + Qwen3-VL-8B-AWQ 做视频打标的完整配方——安装镜像策略、显存调参矩阵、任务通道拉起、打标 worker、与<local-llm>/压缩共存调度。触发：部署 vLLM、视频打标、Qwen3-VL、WSL2 显存调优、夜间批量生产。
---

# MSI vLLM + Qwen3-VL 视频打标配方（2026-12-20 实机验证）

## 一、环境定版
- MSI RTX 3060 12GB / 32GB RAM / WSL2 FoldRead-Ubuntu 22.04（已有发行版，勿装新的）
- vLLM v0.35.0 / torch 2.14.0+cu130 / miniconda env `vllm`（py3.12）
- 模型：`/root/models/qwen3vl-8b-awq4`（cyankiwi/Qwen3-VL-8B-Instruct-AWQ-4bit，compressed-tensors 4bit，7.05GiB，视觉塔 BF16）
- 服务：`vllm_serve.sh` 默认 **util 0.97 / seqs 2 / len 5120 / cudagraph NONE / image≤4 / max_pixels 1048576**，端口 8090，key vllm-msi-2026

## 二、安装（网络受阻时的确定性流程）
1. **镜像策略**（均实测）：pip 索引=腾讯源（阿里晚高峰会 RST 流式下载；TUNA 对本机反爬 403）；miniconda=SJTU 镜像（TUNA/BFSU 403）；包下载=aliyun（凌晨 ~9-95MB/s 波动）
2. **大 wheel 一律 curl -C - 续传**：pip 流式在 WSL NAT 下挂死无续传；`pip install --dry-run --report` 出 URL → `curl -C - --speed-limit 20000 --speed-time 30` → `pip install --no-index --find-links`
3. **模型下载**：ModelScope 无 AWQ 仓（404，别信网页标题）；用 hf-mirror `resolve/main` 直链 curl 续传；**下载完必跑 zip/safetensors 头校验**（fix_shards.py 模式：头解析尺寸 vs 实际 size）
4. **硬 import 链补齐**：v0.35 顶层要 uvloop/uvicorn/loguru/torchcodec（可用 py3-none 占位轮）——`import_fix_loop.py` 模式：试 import→解析缺名→find-links 补装→循环
5. 全部脚本 **推送后必去 CRLF**（`sed -i 's/\r$//'`），heredoc 定界符带 \r 即静默失效

## 三、显存调参矩阵（12GB 卡，实测）
| 症状 | 根因 | 处置 |
|---|---|---|
| KV cache 0.73GiB<需求 | len 16384 需 2.25G | len=5120（打标 4 帧批 ~4k tok）|
| No available memory for cache blocks | WDDM 崩溃滞留滚雪球+单图默认膨胀 16k token | **每次崩溃后 `wsl --shutdown` 清基线**；`--mm-processor-kwargs '{"max_pixels":1048576}'`；cudagraph NONE 省 1.5GB |
| 崩溃后显存读数不降 | WDDM 滞留记账 | 看真实可分配（NVENC 试压），别信读数 |
- **崩溃螺旋铁律**：一次失败→shutdown 清场→单次干净启动；连跑 guard 循环会让每轮更糟

## 四、拉起方式（关键！）
- **wsl 临时会话里的 setsid/nohup 后台树会在会话结束时被清掉**——一切长驻服务走：
  1. held-SSH（run_in_background 的 ssh 保持会话）
  2. **MSI 计划任务**（断连免疫）：`schtasks /create /f /tn VLLMServe /sc once /st 23:59 /sd 2030/01/01 /tr "wsl -d FoldRead-Ubuntu -- bash /mnt<home>/msi_link/vllm_serve.sh"` → 触发用 `schtasks /run /tn VLLMServe`；**任务 /tr 里不要带参数**（改默认值要重建任务），参数集中在脚本默认变量
- 重启加速：torch_compile_cache 与 pip 缓存都在 /root ext4，二次启动 ~1 分钟

## 五、视频打标流水线（tag_worker_v2.py）
- **采样模式**（>900s 视频）：16 个均匀时点 `-ss` 快跳单帧——65 分钟 4K 视频 22-48s/个（v1 整片解码 10 分钟+ 的 30 倍提速）
- 请求：4 帧/chunk（配 image≤4 + len 5120）；`--mm-processor-kwargs max_pixels 1048576` 后每帧 ~1k token
- 失败自动重试：worker 跳过有 JSON 的行，**失败行重跑 worker 即重试**（两遍设计）；剩余失败多为坏件（微信导出图改后缀、游戏 UI 1s 碎片）
- 产出：catalog/*.json（subject/grade/content_type/topic/quality/highlights + 元数据），全品类 163 视频实测 151 成功（92.6%）

## 六、与<local-llm>/压缩共存
- **单 GPU 单时刻一主**：vLLM 全占时 NVENC 压缩需回退 CPU 解码+NVENC 编码（去 `-hwaccel`，NVENC 仅 ~200MB）；或压缩排 vLLM 停机窗口
- 压缩队列 compress_queue_v2.py：csv 过滤→2 并发→done.csv 断点；**done.csv 可能混入 GBK 脏字节（bash 队列遗留）**，读时 errors='replace'；跳过判定加「目标 .hevc.mp4 存在」文件级检查（done 行编码坏账兜底）
- <local-llm> 恢复：wsl --shutdown → StrataServe1M 任务 /run → :8085 auth_error 即健康

## 七、已知坑（全实锤）
- ModelScope 网页标题会回显不存在模型名——判存在要用 API
- WSL /tmp 随 VM 空闲清空——产物/清单写 /root
- cmd.exe 会抢 ssh 内层单引号里的 `|`/`>`/空格拆参——复杂命令一律文件化推送执行
- pip 日志经 `| tail` 缓冲不可见——探活看缓存目录增长或落盘日志
- `cmd | head || fallback` 管道退出码恒 0——探测命令裸跑
- WDDM 显存读数在进程死后长期挂账——以能否分配为准
- NVIDIA 消费卡 NVENC 并发会话无限制（驱动 456.71+），但 NVDEC 解码面与 vLLM 共存时 4K 易耗尽——CPU 解码回退
