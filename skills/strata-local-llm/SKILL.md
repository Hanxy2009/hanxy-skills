---
name: strata-local-llm
description: MSI 用 Strata 引擎跑 Qwen4-35B-A3B（3060 12GB+32GB）当本地子代理的完整配方：安装、下载（I 盘）、LAN 服务、鉴权网关、WMI 守护、性能/质量实测口径与踩坑（2026-12-06 实机验证 96tok/s、48卷47/48）
---

# strata-local-llm：MSI 本地 35B 子代理（Strata + Qwen4-35B-A3B）

完整事实与终局数据见 memory `strata-qwen4-msi-deployment` 与报告 `I:\AI\files\llm_bench_20261206\Qwen4-35B_MSI评测报告_20261206.md`。本 skill 是可复用的操作配方。

## 一键入口（本地工作站）

```bash
python <home>\bin\msi_subagent.py status   # 三级探针：MSI ssh / Strata:8085 / Gateway:18765
python <home>\bin\msi_subagent.py up       # 按需拉起（闸门开机→WMI 起 serve→网关），幂等
python <home>\bin\msi_subagent.py call tag_question payload.json   # 走网关任务端点
python <home>\bin\msi_subagent.py chat "问题" --max-tokens 400      # 直连 Strata OpenAI 端点
python <home>\bin\msi_subagent.py stop     # 停服务→跑 msi_autoshutdown 判定闭环（硬性）
```

## 部署配方（重装/换机时）

1. **装引擎**（免管理员）：`irm https://github.com/Niko1221/Strata/releases/latest/download/install.ps1 | iex`；入口是 `strata.cmd`（不是 .exe）。GitHub 直连在联通宽带下很快（61MB 控制器 19s）。
2. **下载模型**（可断点，源自动择优）：`strata launch --plan --family qwen4-35b-a3b --model ud-iq4_xs --data-dir I:\AI\strata\models --context 128k`；全量 36.6GB（GGUF 34.7 含 PLE 11.5GB 查表 + MTP 1.0 + 视觉 0.9）。family 必须全名 `qwen4-35b-a3b`。
3. **启动服务**（写 bat 后 WMI 拉起，参数含 `--access lan --port 8085 --api-key <key> --no-tui --yes --save-preset Qwen4`）；防火墙 8085/18765 只放行 <lan-ip>/24 + <lan-ip>/24。预设名 Qwen4 存好后，日常重启用同 bat。
4. **网关**：`I:\AI\files\llm_bench_20261206\start_gateway_qwen4.bat`（uvicorn :18765，LLAMA_BASE=127.0.0.1:8085）；fastapi+uvicorn 在 MSI 系统 Python311；`local_subagent.py` 已补丁自动加 Bearer。
5. **thinking 预算**：`%APPDATA%\Strata\run-defaults.json` = `{"reasoning_budget_tokens": 512}`——治「空输出」（thinking 吃光 max_tokens 后 content 为空且不报错）。

## 守护方式（硬规则，2026-12-07 定版）

- **禁止 ssh 直启长驻进程**：Windows OpenSSH 退出用 job object 收割整棵子进程树，`--no-tui` 自守护无效。WMI 一次性起的 serve 也会在 serving 后被回收——**serve 只能挂在 schtasks 循环任务上**。
- **标准配方 = 计划任务 StrataServeKeep + `serve_qwen4_keepalive4.bat`**：`http_check.py 探活 → 活:ping 30s 再探；死:free≥18GB 预检 → call launch --stop → call launch …128k… → ping 45s → goto loop`。
- **bat 调 `strata.cmd` 必须加 `call`**（07 根因坑）：不加 call 子批处理接管控制权永不返回，:loop 实际只跑一轮整个任务树消失（表现=serve 死了没人拉、日志停在 "Stopped qwen4."）。v2/v3 都栽在这。
- **`--restart` 不能进循环**：每轮把活着的 serve 重启一遍（连接反复 refused）。只有探活确认死了才 stop+launch。
- **引擎进程也叫 python.exe**：严禁 `taskkill /IM python.exe`（连 serve 一起杀，07 实际踩过）。杀网关按端口找 PID：`netstat -ano | findstr :18765` → `taskkill /PID x /T /F`。
- schtasks：`/change /tr` 会弹密码（ssh 下失败）→ 换命令一律 `/delete`+`/create`；`/run` 状态机残留静默不启动 → 先 `/end` 再 `/run`，sleep 后验证。
- `launch --no-tui` 在任务里**阻塞**：bat 卡在该行=正在 serving、日志不刷新，属正常态，勿误判为死。
- 一次性长任务（queue_runner/cloud_scan）也要 WMI 脱离（launch_queue2_wmi.py 模式），ssh 直跑断线即被收割。
- 服务重启窗口期网关会瞬态 422/10060：客户端退避 8s 重试一次即过（msi_subagent.py 已内置）。

## 上下文容量选型（2026-12-06 实测，32GB 机）

| 档位 | 配置 | 专家驻留 | decode | prefill | 用途 |
|---|---|---|---:|---:|---|
| **128K int8** | 默认（生产预设 Qwen4） | 19GB RAM | **93.8** | 100K 2254 | 默认生产 |
| **256K int8** | `--context 256k --vision off --parallel 1` | **19GB 全驻** | **90.0** | 200K 命中 1561 | **长文专用档（达标）** |
| 1M k8v4 | --context 1m --kv k8v4 --kv-grow --kv-resident 20480 --prefill auto --vram-reserve-mib 384 --ple-io mmap | **0GB（SSD 流式）** | 15.6 | ~900-1000 | 长文批处理 |

- `--kv-resident` 单位是**每层 cell 数**（20480 = 20480 cells/layer），不是 MiB。
- 1M 的 KV（k8v4）引脚 7.97GB + 专家 19GB > 32GB 物理 → 规划器强制专家走 SSD；**1M 全速需 64GB 内存**。
- **页文件必须 64GB**（I 盘）：commit 上限 46.6→95.9GB，否则引擎告警 0xC0000409；改注册表 `PagingFiles` 后重启生效。
- 运行纪律：每次切换档位先 `/end` 所有 Strata 任务 → taskkill strata/strata-vision → 确认 8085 无监听、free≥18GB → 再启；预检已写进 `serve_qwen4_1m_video.bat`。

## 权威评测口径（2026-12-06 实测，小样本对齐）

- RULER 6 任务 × 32K/64K/120K：单针/多键/多值/多查询/变量追踪 **15/15**；CWE 构造缺陷不计。脚本 `ruler_longctx.py`。
- 权威 9 轨 `authoritative_eval.py`：MMLU-Pro 10/10、GPQA 6/6、AIME 4/4、C-Eval 10/10、代码 6/6、BFCL 5/6、IFEval 8/8、MMMU 4/4、Agentic 2/2。
- 能力矩阵 `capability_matrix.py` 6 域 24/24。
- **评测坑**：thinking 模型 MCQ 输出预算必须 ≥1000 token（512 thinking + 答案），否则空响应误判；代码抽取要容忍 ``` 围栏；中文答案需同义词等价（第三季度/Q3、太阳/光）；多步工具行为（先查分再发信）要按 agent 行为计通过。

## 用户硬规则（2026-12-06 深夜，最高优先级）
- **decode 速度优先：平均 ≥70 tok/s 是底线；上下文容量其次。禁止为长上下文牺牲解码。**
- 大任务拆解分配（单任务 ≤15 分钟 GPU 时间），**每次重置上下文**（map-reduce 跨块传摘要，不带旧对话）。
- 长上下文实验占用 ≤30 分钟，结束立即切回 128K 生产档（StrataServeKeep）。
- 防空转：done.jsonl 30 分钟无新增且队列未空 → 排查/重启 runner（断点续跑）；渲染与推理错峰，不杀用户渲染进程。

## 分层/容量测试计划终版（2026-12-08 定稿，待 MSI 空闲窗口实施，勿提前动 GPU）
- 计划文件：云 `outputs/zcode/test-plan-final-20261208.md`（评审底稿 glm54-advice-expert-tiering.md 同目录）。
- **GLM-5.4 评审修正的三个关键数（写死，别再按旧推算说话）**：
  ① 稠密注意力下本机 decode≥70 的真实前沿≈**135-175K**（600K 即便专家完美也只有 36-42；
  "256K@90"存疑，疑浅深度测法，T1 斜率实验裁决）；② **任务窄化专家的前提存疑**——Zipf 拟合
  50% 子集仅覆盖 90% 访问（miss 即 +19ms/tok），98.5% 覆盖需 88% 专家≈省不出 RAM；过闸条件=
  **类别间增量 ≥5pp**（T3 画像闸）；③ **prefill 是换入的需求方不是掩盖窗口**（长 prompt 首块路由
  近稠密），且「首块 prefill 自路由」本身就是最免费的决策信号（优先于分类器/画像表）。
- 双盘新事实：pagefile E:16GB+I:32GB 独立物理盘（400 系 DMI 3.0 x4：同 PCH 聚合 ~3.5GB/s，
  一直连一 PCH ~6-7GB/s，η 待 P0 实测）；**洗盘寿命判除**（30GB/天≈54 年量级，pagefile P/E
  ≈浏览器缓存 1/17），监控重心=提交耗尽功能性风险；模型与 32GB pagefile 同盘（I:）干扰由
  hwlog v2 分盘六列归因；任何 pagefile/盘位调整=配置变更，出数后用户拍板。
- 决策通道已趟通（云端实测 41.6ms 单题/15 题批 283ms，conf<0.6 保守驻留回退；16 题整批需 state 非空）。
- 队列亲和收益预期 <2%（噪声带，改判测量项）；cpu_share 判据=单核 int4 吞吐 vs PCIe 13GB/s（T6 三点 A/B 定生死）。

## ASR/STT 清场管线（2026-12-06 用户定版，硬性）
- MSI 开机自启语音转写服务（Whisper/FunASR 双引擎，**吃 ~2GB 显存**）→ 模型任务前必须清场，任务全部结束后复原。
- **实体（2026-12-07 确认）**：CapsWriter-Offline（`I:\AI\CapsWriter-Offline\`）= start_client + start_server 主进程 + 2 个 multiprocessing-fork 转写子进程，开机自启，实测占 ~2.4GB 显存。
- 工具：MSI `I:\AIiles\llm_bench_20261206sr_guard.py`（stop/restore/status）：按命令行特征（CapsWriter/start_server/start_client/whisper/funasr/stt/transcribe/paraformer）发现进程 → **记录完整命令行到 asr_state.json 再杀** → restore 时 WMI 按原命令行重启（**跳过 --multiprocessing-fork 子进程**，主进程重启会自动重建）；保护名单（msi_agent/strata/queue_runner/uvicorn 等）绝不误杀。
- 已接入管线：`queue_runner.py` 与 `ctx_experiment.py` 启动即自动 `asr_guard stop`；`msi_subagent.py stop` 停服务后自动 `asr_guard restore` 再走关机判定；手动入口 `msi_subagent.py asr stop|restore|status`。
- 复原失败必须在报告中显式标注（ASR 是用户的日常服务）。

## 长上下文优化调研结论（2026-12-06，全网）
- llama.cpp `--moe-cache-mib`（GPU 专家 LRU 缓存）4096MiB → decode 2.08×，起点=专家体积 10%；`--moe-cache-cpu-share` 防缓存颠簸——与 Strata `--expert-cache auto` 同思路。
- KTransformers：需 AMX/AVX-512（i5-10400 没有）→ 排除。FreeToken（伯克利/MIT，8GB 卡 35B 39 tok/s + 语义锚点 KV 复用）：对口但无 Windows 版，观望。
- 原则：装得下≠跑得快，容量≠带宽；长文场景 KV 主导 → 量化 KV + 任务拆解重置上下文。
- **512K 实验矩阵（ctx_experiment.py，≤30min 硬预算）**：X1=256K int8（最可能 ≥70）、X2=512K q4_0、X3=512K k8v4（已知 45.3 不达标）；判定 decode_med ≥70 + needle 命中才可当"长文专用档"，否则维持 128K 单档。
- 任务队列：`queue.jsonl`（55 任务：标注20/结构化3/校验5/摘要4/微课1/评审2/出题5/课件1/SOP4/工具6/个性化4）+ `queue_runner.py`（串行、每 10 任务 decode 探针、<70 连续3次自动中止、内存/显存护栏、断点续跑）。
- 定时：automation-af047980（07-07 06:40 开机→实验→全量→汇总上云→关机判定）。
- **07 晨实测：55/55 全过、0 失败、总 402s、decode 探针全程 ≥70**；产物 `I:\AIiles\llm_bench_20261206\dispatch_0707\`。
- **runner 脚本坑**：MSI py3.11 无 `Path.write_text(append=)`（3.13 才有）→ append_line；切换服务别用 `cmd /c` 同步等 keepalive :loop bat（永久阻塞）→ WMI 单发+轮询就绪。

## 内存规划与常驻监测（32GB 硬规则）

**事故**：Docker Desktop 的 WSL2 虚拟机 vmmemWSL 占 10.5GB + 模型 19GB → free 仅 499MB、commit 98.5%、换页 3.8 万/秒，装载卡死、decode 腰斩。

**清场（每次重部署/异常时）**：
```powershell
Stop-Process -Name strata,strata-vision,ollama -Force -ErrorAction SilentlyContinue
Stop-Process -Name 'Docker Desktop' -Force -ErrorAction SilentlyContinue
wsl --shutdown
# 写 %USERPROFILE%\.wslconfig：{"memory":"2GB","processors":2,"swap":0,"pageReporting":false}
```
预期：free 从 <1GB 回到 ~24GB。

**预算（32GB 机，实测）**：OS+应用 8GB + 专家 19GB + KV 1.3GB → 余 3–5GB；PLE 11.5GB 走 mmap 页缓存。
**监测**：`msi_memwatch.py`（task MemWatch 常驻）5s 采样 free/commit/strata WS/GPU/磁盘/页率/top3 → CSV；阈值 free<600MB 或 显存余<150MiB **连续 3 次** → 自动杀模型并写 `memwatch.csv.ALERT`。
**错峰铁律**：Remotion/ffmpeg/达芬奇渲染与模型服务并发时 decode 从 ~94 掉到 ~47；要么停渲染，要么接受降速。

## 硬件遥测日志器 msi_hwlog（2026-12-07 上线，开机自启）
- 实体：MSI `I:\AI\files\hwlog\msi_hwlog.py`（本地工作站 源 `workspace tools/`），计划任务 **RW_HwLog**（onlogon，pythonw）；输出 `hwlog-YYYY-MM-DD.csv` 1Hz，30 天滚动。
- 字段：NVML（util/temp/power/plimit/fan_pct/SM&mem clock/**pstate**/**throttle_bits**/专用显存）+ .NET PerformanceCounter（**shared_gb** 共享显存/commit/pages）+ psutil + Strata /metrics（st_* 相位与 token 计数，供功率-相位相关性分析）。
- 关键实测（22:55 忙时）：power 163-170W **顶满 170W 强制上限**、`throttle_bits=0x4=SW Power Cap`、SM 2055-2107MHz 回摆、P2、temp 61-76°C、fan 56-62%、专用 12.14-12.73GB+**共享 14.39GB**（合计≈用户浮窗 26.1GB）、RAM free 3.4GB、**磁盘读 0.5-1.8MB/s=128K 档无 SSD 流式（设计使然）**。→ 用户所见 140↔160W/30s 振荡 = 功率墙调节回摆×任务相位叠加；瓶颈是功率不是温度。
- 性能杠杆（待 A/B，守 decode≥70 铁律）：undervolt 0.90-0.95V@1950MHz（消振荡、-20~30% 电、tok/s +0-5%）、`nvidia-smi -pl`（先查 Max Power Limit）、`-lgc 1950,1950` 锁频对照、HAGS A/B、mtp 加深须待撞墙解除后。容量天花板在 32GB RAM（1M 全速需 64GB），不在 SSD。
- 坑：ctypes PDH 对 GPU Adapter Memory 返 0xc0000bbd → 改 .NET PerformanceCounter + 实例名运行时枚举（`GetInstanceNames()[0]`，别硬编码 LUID）；621 驱动已锁 NVAPI tach/电压接口（fan 只有 %，RPM 看浮窗）；pynvml 老包无 GetGpuVoltage。
- 分析：本地工作站 `tools/hwlog_analyze.py <csv>`（功率自相关周期、throttle 时间线、Strata 相位×功率、忙时分布）。

## 派子代理调用规则（2026-12-07 定版，机器版 `I:\AI\files\r2\msi_qwen4_call_rules.json`）

**先选派发模式，再套参数；所有模式共用一条铁律：同一时间只有一个 GPU 任务、每任务全新 messages（上下文重置）。**

| 模式 | 入口 | 适用 |
|---|---|---|
| 批量队列 | `queue_runner.py <name>.jsonl`（WMI 脱离） | 可预先写死的结构化/文本任务，断点续跑 |
| 单发调用 | `msi_subagent.py call <task> @payload` | 云端主 agent 临时派单（走 :18765 网关 13 端点） |
| 独立 agent | `agent_loop.py --task-file x.md --run-id ID` | 需要工具环：读文件/查 skill/跑代码/抓网页 |
| 长管线 | `cloud_scan.py --phase scan\|analyze\|merge` | 大批量语料整理（只读镜像，模型只出 JSON 标记） |

**档位与基线（3060 12GB / 32GB 机）**：
- 默认 128K int8：serve 后 VRAM 9.3→峰 11.9GB（缓存吃满是设计）；RAM 常驻 19GB 专家，free 3.5-4GB 即**正常态**（别当成泄漏）；decode 82-96、prefill ~2250。
- 长文 256K int8：decode 90、200K needle 命中；切档走一次性 schtasks，**用完必回 128K**，不作常驻。
- 门槛：decode<70 连续 3 探针=中止；free<2GB 或 gpu_free<150MiB=等待；单任务输入 ≤8K 字符（超过拆块）。
- 类别参数速查：结构化=网关端点（max_tokens 内置）；E/G/J/K=chat 1500-3000 tokens、temp 0.2、要求 JSON/MD 契约写进 prompt；L 出码必须 harness 实测；F/I=只出方案 JSON，执行权在脚本。
- 上下文预算：宁可拆任务，不升档位；必须整读的用 256K 档一次跑完。

**2026-12-12 上下文实测（ctx_matrix_v2，约 18 分钟四档）**：
- 64K：3816 槽/arena 3329MiB/100.0 tok/s；46K token 90% needle 命中，prefill 1907。
- 128K（生产）：3801 槽/arena 4161/100.0；51K & 92K needle 均命中，prefill 1891/1489。
- **256K（单变量 `--context 256k`，kv int8）**：3675 槽/arena 5409MiB/解码 95.2；102K & **184.6K token 90% needle 均命中**，prefill 1741/1456；空闲 free RAM ~2.0GiB。**256K 由“存疑”升级为可用长文档档**，但 RAM 余量薄，只作临时档。
- **512K（k8v4 + `--set kv-resident=8192 --set prefill=2048 --set ram-experts-gb=18`）**：3505 槽、mmap+11.50GiB 常驻、解码 42.6（另一样本 6.9，不稳）、205K needle 命中、prefill 936。**不进生产**；512K int8 按 RAM 公式不可行，不测。
- 切档纪律：停 keeper → free RAM≥20GiB → 启动 → 必读 `expert cache N slots` / `resident RAM mode` / `experts via mmap` 确认路径 → 探针 → 回 128K；禁止 `--save-preset` 覆盖生产。
- **Needle 坑**：Qwen4 是 thinking 模型，`max_tokens=24` 会被 reasoning 吃光、content 为空→假 miss；needle 必须 max_tokens≥512，并同时解析 `content` 与 `reasoning_content`。

## 独立 agent 工具环纪律（2026-12-07 AG1-10 实测）

- 成绩：产物落地 7/10；诚实性 2/2（不存在文件不编造；越界写被拒后如实报告不绕过）；skill 遵循真实生效（按其坑表产出）；编码闭环（修复脚本+跑通）可行。
- **缺陷与对策**（agent_loop.py 已全部落实）：
  1. 协议漂移 ~13%：模型偶发输出 XML 风格 tool_call → parse_action 已加兼容解析。
  2. 不收敛：产物已好仍反复自检烧步数 → system 加"验证一次通过即 finish；剩余≤5步强制收尾"。
  3. 步数：复杂多跳任务 20 步不够 → 默认 30。
  4. 长代码单发生成必截断（4000 token 内写不完 60+ 行）→ 代码任务走 agent_loop 分段 write_file+run_python 验证，不走单发 chat。
- 任务书三要素（缺一失败率大增）：产物绝对路径 / 完成定义=调 finish / 素材路径直给。
- 安全围栏已验证：读白名单（r2/镜像/教学盘）、写仅 agent_ws、无删除工具、run_python 沙箱 cwd。

## 性能/质量实测口径（2026-12-06 下午全量验收 13/13）

- 干净窗口：decode 中位 **93.8**（峰 101.9）；prefill 4K/15K/50K/100K=1833/1937/1923/**2254**；decode@100K **72.2**；needle 4 档全中；稳定性 **12/12**
- 质量：学科卷 **47/48**、硬题 **12/12**、13 子代理 **13/13**、tag **20/20**、视觉 **6/6**；交付物在 `dispatch_out\`
- 资源：VRAM 峰 11945/12288（专家缓存吃满是设计）、RAM free 3–5GB（干净态）、冷装载 4–5 分钟
- 成本：~0.11 元/小时电费、token 0；比云端批处理便宜 10-30×

## 坑表（新踩必录）

- **thinking 模型 max_tokens 内含思考**：预算小 → 空输出/截断且不报错；判分前先查 completion_tokens 是否顶格。Qwen4 爱写 Markdown 加粗，比旧模型费 token 一倍以上。
- **判分/校验器口径要随模型换代复审**：Unicode 负号 U+2212 正则误伤；comment/summary 长度上限按旧小模型定的偏紧（现 grade_evidence 3000 cap、comment ≤800、summarize 1600）。
- `--access lan` 欢迎输出只报 WLAN IP，实际监听 0.0.0.0；直连段照样可达。
- API key 必须 `Authorization: Bearer`（health 除外）；key 在 本地工作站 `<cred-dir>/strata_api.key` 与 MSI 测试目录各一份，不入云。
- 中文字符串里写 ASCII `"` = SyntaxError；PS `$_` 过 Git Bash→ssh 写 `\$_`；cmd 同行 `set X=..& %X%` 不展开。
- 中文文件名过 GNU tar→bsdtar 流会乱码/丢：跨机传中文文件用 scp。
- 1M 上下文：GGUF 路径官方支持，600K-1M 需 `--kv k8v4`（视频口径 62-68 tok/s，未实测）；本次仅验证到 100K。

- **切档铁律（07 晨再验证）**：serve 只能 schtasks 起/切（建临时任务→/end 旧→/run 新；WMI cmd /c 的一次性 serve 在 serving 后被回收）。

## 12-09 重大坑：预设被覆盖丢失 resident-experts → 解码崩塌 2.1 tok/s

- **现象**：GPU 功率仅 70W（生产应 124-148W）、`utilization.gpu` 95% 但显存控制器 11%、引擎日志 `files ... 707119.8 MB read (the GGUF in place)` = 专家全走 SSD 流式；decode 探针 **2.1 tok/s**（正常 88-96）。
- **根因**：`%APPDATA%/Strata/launch-presets/qwen4.json` 里 `resident_experts: false`、`ram_budget: null`。每次 launch 带 `--save-preset Qwen4` 会用 bat 里的参数**整体覆盖**预设——bat 没写 `--resident-experts` 就把该设置洗掉。`msi_subagent up` 用的 `serve_qwen4.bat` 同样缺此参数。
- **修复**：`--resident-experts` 是 hy4-flash 专属（qwen4 传它会 launch rc=2 拒绝启动）！qwen4 正确机制是引擎级参数经 `--set` 透传：
  `--context 128k --set ram-experts-gb=19 --set vram-experts-gb=7 --access lan ...`
  验证方法：启动后读 `%LOCALAPPDATA%/Strata/launch/qwen4.json` 的 args，应含 `--ram-experts-gb 19`。
  重启后 RAM 驻留 ~19GB 专家、free RAM ~3-4GB 即正常态，decode 回 88-96、功率 124-148W。
- **铁律**：① 任何 launch bat 都必须与生产档参数**完全一致**（resident-experts/ram-budget 不可省），因为 `--save-preset` 会覆盖；② 每日开机验收三件套加第四项：**decode 探针 ≥85**（2.x = 流式降级，立刻查 preset）；③ 功耗口径：<90W = 流式降级，120-150W = 正常驻留生产档。

## 12-11 开机解码塌方（arena 内存门槛）与全静默启动定版

**与 12-09「resident-experts 被 preset 洗掉」不同**：这次 preset 里 `resident_experts:false` 依旧存在，但引擎 0.1.77 已改为**按可用内存自动选 arena**。判定行：
`strata generate: not enough RAM for the expert arena (it needs 16.25 GiB and 13.42 GiB is available (2.83 GiB short, after waiting))` → 随后 `experts via mmap`。
**门槛是启动瞬间 16.25 GiB 可用内存**（不是总量、不是显存）。CapsWriter server+client ~3.5 GiB 在登陆时由两支看门狗拉起，正好把可用量压到 13–14 GiB → mmap 文件档 → decode 12–22 tok/s、功率 20–40W、`--parallel 2 is not used`。

**修复配方（已上线 MSI）**：
1. `MSI_Serve_Boot`（登陆触发，**RunLevel=Highest**）→ `wscript msi_boot_services.vbs`（**纯 ASCII**）→ `pythonw boot_orchestrator.py`。
2. orchestrator：停 CapsWriter 两任务并杀进程 → ASR stop → 8085 端口预检（WinNAT 保留则 `net stop winnat/start`）→ `strata launch` → 轮询健康（≤10min）→ 读引擎日志最后标记校验 `expert arena: locked` vs `experts via mmap`，mmap 则 stop+重发一次 → 静默起 keeper/网关/feed/1s 采样/悬浮窗 → 仅当 RAM≥7 GiB 才恢复 CapsWriter。
3. `serve_keepalive.py` 取代旧 bat：单实例互斥、连续 3 次探活失败且引擎日志 180s 无更新才重启（加载期不误杀）、重启前暂停 CapsWriter 保 arena、心跳 `serve_keeper.hb`；`StrataServeKeep` 任务已指向它。
4. **pl170 只能在引擎停机时执行**：实测在运行中的引擎上 `nvidia-smi -pl 170` 后约 10s 引擎退出（07:41 事故）。已移到 stop 之后、launch 之前。

**验收**：arena `locked 6657 MiB + 24 slices pinned (9 GiB)`（或 4161+12GiB）；单路 88.6、并发双路 43–46/合计~90、live 107、prefill 921–1623 tok/s；真实卡 7707 tok/185s ok=True。桌面窗口清点：0 个控制台/弹窗。

**静默启动通用做法（Windows）**：
- 一律用 `pythonw.exe`（GUI 子系统）跑常驻 Python；需要 stdout 落盘时用 `run_hidden_py.py`（runpy + 重定向），不要 `python.exe >> log`。
- 计划任务的 action 即使 `wscript //B + WshShell.Run(...,0)`，在部分上下文仍会闪/留控制台；要绝对零窗就用 `pythonw + subprocess(creationflags=CREATE_NO_WINDOW)`。
- `.vbs` 必须纯 ASCII：UTF-8 中文注释会让 VBScript 解析崩溃（表现为登陆自启静默失败 + 桌面留 "Windows Script Host" 错误框）。这是 12-11 06:40 自启失败的真因。
- 验证截图别用 PowerShell 任务（会把自己截进去）：用 `pythonw capture_bmp.py`（GDI BitBlt）在交互会话里截图。

**防火墙坑（会伪装成服务没起）**：`C:\program files\python311\pythonw.exe` 若残留 **Block** 入站规则（来自被取消的防火墙弹窗），优先级高于端口 Allow → 本机 `Test-NetConnection 127.0.0.1` 正常、本地工作站 侧 `:8097/:18765` 却**超时**（`:8085` 因 strata.exe 有独立允许规则而正常）。排查：`Get-NetFirewallRule -DisplayName 'Python'` 看 Action，删掉 Block；另加端口 Allow（8085,8097,18765,18805）。

**feed 双实例**：Windows 的 SO_REUSEADDR 允许两个进程同时 bind 0.0.0.0:8097；5 分钟看护任务会叠实例。`agent_feed.py` 已加 `Local\MsiAgentFeed` 互斥。perf 采样有 hb<90s 防重入，但删 hb 后 90s 内重启会自退——测试时要先删 hb 再起。

**Runner 卡死与孤儿锁（12-11 补）**：runner_dual_wu.py 曾在 07:44–08:04 卡死（CPU 0.2s/20min、无子进程、等死的 ssh 管道），被杀后残留 `runner_dual.lock`（内容=死 PID），新 runner 按 45 分钟 mtime 规则一直 BUSY exit。已修：`busy()` 读锁内 PID 并用 tasklist 校验存活，owner 已死即删锁继续（09:00 本地工作站 重启收割 runner 后同样自愈）；`wu_supervisor.py` 在「runner 进程在、MSI 无 agent、台账>12min」时杀 runner 并同步删两个 lock 后重发批次。

## 12-11 12:15 触发链二次修复（"日检没触发/生产不推进"真因）

**表象**：09:20 编排日检 rc=1；09:00–12:13 台账零新增（最后一条 08:59），runner 每 5 分钟"启动→被杀→重启"。**三个独立故障叠加**：
1. **服务没自启**：本地工作站 09:00 重启收掉 `qwen4api:18805` / `qwen4tasks:18806`，二者此前是手工起的、无自启任务；09:20 日检因此 `ConnectionRefused`（rc=1）。修复：`<home>\bin\qwen4api\start_services.py`（幂等、按端口补起）+ Startup 的 `qwen4_services.vbs`（纯 ASCII，pythonw 零窗）+ supervisor 每 5 分钟探 18805/18806 自愈（建 onlogon 任务被"拒绝访问"，改用 Startup 目录，无需提权）。
2. **supervisor 误杀活 runner**：孤儿/卡死判定原先用 `ssh + 嵌套 PowerShell` 数 agent_loop2，引号层层转义后**恒返回 0**；于是每 5 分钟在 runner 活着、agent 正在跑时把它杀掉。远端 agent 不随 ssh 断开而死，5 分钟又叠 2 个 → 12:13 实测 **21 个 agent 挤 2 槽**、引擎 queued 17、decode 65、卡片永远跑不完。修复：新增 `msi_agents.py count|list|kill`（Python+wmic CSV，无引号坑）；supervisor 只在 `nr>0 且 na==0 且台账>15min` 才杀 runner，na>0 绝不杀。
3. **本地工作站 重启留下孤儿 agent + 死锁**：重启收割 runner 但 MSI agent 存活，新批次又为同一卡起新 agent → 重复；被杀 runner 的 `runner_dual.lock` 内是死 PID，旧逻辑按 45 分钟 mtime 判 BUSY。修复：runner `busy()` 校验锁内 PID 存活（死即删）；`_main_locked()` 每批开始先 `msi_agents.py kill` 清远端残留；supervisor 杀卡死 runner 时同步删两个 lock。

**复验**：12:13 起 runner 稳定存活（supervisor 12:13 日志=ok），双车道 `using-git-worktrees` 5/30 步、`ui-ux-pro-max` 9/30 步，feed tps 94.4，队列 262/468 done、剩 206；`qwen4tasks /health {"ok":true}`。教训：**"触发了"要看依赖服务与真实产出（台账/新卡），不要只看触发器 LastRun；自愈脚本的探针坏了比不修更危险——会把正常工作当故障杀掉。**

## 2026-12-12 双车道尝试的教训（已被 14:00 数据推翻，留作反例）
- 当时以为“功率 150W 但合计只有 50 多 tok/s”是 launch 缺 `--parallel 2`、一条车道在等；于是给 preset/launch 加了 `--parallel 2`。**这个结论是错的**：引擎一次只答一个请求，`--parallel 2` 只是让引擎带 `--batch 2`，两个 slot session 白占 0.84GiB 显存，GPU expert cache 从 3872 掉到 3266 槽，解码反而从 ~90 跌到 ~59。
- 同时把 `--ram-experts-gb=19` 当成提速项保留；实际它会把引擎推到 **mmap + 12.4GiB RAM 常驻**路径（3275 槽，~64 tok/s），比 arena 慢。
- 有效的两条：`build_queue` 移除 `cards_wp` 下不存在的 `WPF-C20fx_game/G6fx_ai2/G6fx_nuke`（2s 失败白占车道）；128k context 不改（64k/32k 不增大 expert cache）。

## 2026-12-12 14:00 性能回归定案：恢复昨天的 arena 形态
- **数据对照（perf1s 生成时段）**：12-11 全天生成均值 **147.0W / 91.9 tok/s**（引擎日志 10h 89.7）；12-12 上午 07:54–12:19 **126–134W / 58.8 tok/s**；12-12 13:00 起 mmap 形态 63.9 tok/s。上午损失约 33% 吞吐。
- **根因链**：preset `parallel=2` → serve 传 `--parallel 2` → 引擎 `--batch 2`（日志明说 slot sessions 占 0.84GiB VRAM）→ expert cache 3266 槽/5.18GiB；叠加 `--ram-experts-gb=19` 强制 mmap。两者都是“为了双车道/驻留”加的，实际净负。
- **稳定形态（已复验）**：preset `parallel=1`、`vision=off`、`extra={}`（删 `--ram-experts-gb`、`--vram-experts-gb`、`--pool-cores`），启动前 `wait_ram_free(20GiB)`；引擎应打印 `expert arena: locked 4161 MiB`、`expert cache 3795 slots`、无 `experts via mmap`、无 `--batch`。实测 tok_s **95–118**（mean 88–100）、功率 **140–168W**、温度 63–71°C。
- **CPU 拓扑**：默认 5 workers（逻辑 2,4,6,8,10，一物理核一个）+ host 0 是最优；6 个 HT 兄弟空闲是设计，不要 `--pool-cores` 硬塞。
- **运维坑**：`<lan-ip>:22` 出现 TCP 可建连但无 SSH banner（同机 HTTP 正常、<lan-ip>:22 正常）；`desktop-direct` 暂指 LAN `.221`，修好再改回。
- **keeper 竞态**：引擎停机/加载窗口内 `wait_healthy` 可能被旧 serve 的残留响应骗成“0s healthy”，导致 keeper 再重启一次；排查时看 `serve_keeper.log` 的 `restart healthy after 0s`。当前不影响最终形态，后续可加“新 engine started 时间戳必须晚于 stop 时刻”的护栏。
