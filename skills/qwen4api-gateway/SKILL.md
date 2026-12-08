---
name: qwen4api-gateway
description: 本地工作站本地 Qwen4 统一 API 网关（:18805，FastAPI）：API Key 协议、三桶 token 账本+云端计费当量、自动上下文压缩、多模态、/system/status（含 MSI 电源/显存/忙闲）。含统一度量衡口径与全部踩坑。触发：调本地 qwen4 API、套餐 vs 本地成本对比、给子代理/工具配 base_url。
---

# qwen4api-gateway：本地 Qwen4 统一网关（2026-12-07 版）

代码与数据：`C:\Users\WU\bin\qwen4api\`（qwen4api.py / weights.json / keys.json / admin.key / usage.jsonl）。
后端：MSI Strata :8085（见 skill `strata-local-llm`）。完整协议：`docs/qwen4api-protocol.md`（已上云）。

## 为什么存在（口径结论，别重新调研）
- 云端套餐按 **fresh_input + cached_input + output(含reasoning)** 三桶加权计量（智谱官方公式
  `积分=(in×系数+cache×系数+out×系数)/10000`；GLM-5.3-Flash=2.3/0.56/8；百炼 Token Plan 权重≈1:0.1:6；
  qwen4-max 按量 10/30 元/M、显式缓存创建 125% 命中 10%）。
- ZCode 实测（本地会话库 44592 请求）：单次请求平均 in 24万-39万、out ~800，**in:out=100-500x**，
  缓存占输入 96-98%；活跃会话 **255万-1088万 token/h/会话**。→ 只按输出估套餐用量（如 4并发×100tok/s=
  144万/h）会低估 2-3 个数量级。
- 本地 Strata 账本同构：/metrics `prompt_read=fresh、reused=缓存、output_tokens`（含 reasoning，
  实测 completion 44 含 reasoning 41）；`drafts_*` 是投机内部量不计账；`total_slots=1` → 本地并发≠吞吐倍增。

## 启动/接入
```bat
python C:\Users\WU\bin\qwen4api\qwen4api.py serve --port 18805    :: 常驻豁免进程
python C:\Users\WU\bin\qwen4api\qwen4api.py key add <名> [日上限]  :: 明文只显示一次
```
OpenAI SDK 直接设 `base_url=http://127.0.0.1:18805/v1`，密钥填 `key add` 返回的 q4a- 字符串；
文字+图片：content 数组 `{"type":"image_url","image_url":{"url":"data:image/png;base64,..."}}`。

## 端点速查
- GET /health（免鉴权）| GET /v1/models（容量/档位 128k-256k-1m/思考强度/模态/计费模型）
- GET /system/status（上下文容量与结构、RAM/VRAM、**msi.power/busy**、engine.totals 三桶账本）
- POST /v1/chat/completions：body 可加 `"x_qwen4api":{"compress":"auto|off|force","threshold_tokens":N,"keep_tail":6}`；
  响应多 `qwen4api` 键：`context`（压缩前后估算）、`buckets`（三桶）、`equivalents`（7 preset 当量+
  weighted_input_equiv=in+0.1cache+3out）、`queue_ms/total_ms/backend`；流式=SSE 透传+末帧 qwen4api meta。
- 压缩：估算>CAP−max_tokens−4096 时保 system+尾 6 条，中段用模型折叠成一条摘要；失败原样透传。
- GET /v1/usage?window=today|7d|all；POST /v1/keys（admin，X-Q4a-Key 头）。

## 坑表（2026-12-07 实踩）
- **docstring/字符串写 `C:\Users` 触发 `\U` unicode 转义 SyntaxError** → 模块 docstring 一律 r"""。
- **Git Bash printf 的 `\\f` 会被二次转义成换页符**、中文 JSON 过 shell 变 GBK → 跨机脚本一律 Write 文件后
  `ssh "set PYTHONUTF8=1&& python -" < file`，CLI 输出用 ensure_ascii=True。
- **Strata 无 /tokenize（404）** → 估算器：CJK 1字≈1tok、其余 3.6 字符≈1、每消息 +4、每图 512；
  待用 usage 实测校准（v0.2）。
- 621 驱动已锁 NVAPI tach/电压接口（qi 返回空）、nvml.dll 无 GetGpuVoltage → 转速/电压只能看 NVIDIA 浮窗；
  NVML 有 fan_pct 66%（≈浮窗 2000RPM）。
- PDH：ctypes 直调 PdhGetFormattedCounterValue 对 GPU Adapter Memory 返 0xc0000bbd →
  **用 .NET PerformanceCounter 且实例名运行时 GetInstanceNames()[0] 枚举**（硬编码 LUID 大小写/换卡即失效）。
- 1×1 小图上游 400（最小分辨率），测试用 ≥300×300。
- MSI 关机时 /system/status 约 10s 降级返回（msi.power=off/unreachable），属正常。
- 上游重启窗口 422/502 瞬态：已内置退避重试一次（同 msi_subagent 纪律）。

## 待办（v0.2）
token 估算校准回写、daily_equiv/rpm 拦截 429、档位切换端点（走 msi_subagent 纪律）、
推理类端到端用例复跑（`workspace tools/q4a_selftest.py`，等 GPU 空闲且用户放行）、LAN 防火墙限段。


## 2026-12-08 晚：selftest 10/10 + 估算校准实测（用户放行 GPU）
- `tools/q4a_selftest.py` 端到端 10 用例全 PASS（health/models/status/chat非流/buckets/chat.stream(21帧+meta)/multimodal(300x300答"红色")/compress/usage/keys越权403）。
- **估算校准实测**：1143 字重复中文 → 估算 1152 tok vs 上游实测 624 tok（**高估 ~85%**；重复文本 BPE 合并，实际 ≈1.8字/tok）。v0.2 回写系数：CJK 动态 0.55~1.0（重复内容取低）。
- key 用法定版：keys.json 只存 sha，明文仅 key add 时一次；selftest 走 `.selftest_key` 文件（gitignore）。
- 多模态用例图必须 ≥300×300（1×1 上游 400）。
