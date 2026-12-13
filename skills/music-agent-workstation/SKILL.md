---
name: music-agent-workstation
description: I盘音乐AI工作站（REAPER/LMMS/SonicPi/SurgeXT/pyvenv）路径与启动方式、agent化集成配方（MCP/OSC/reapy/无头渲染）、音乐创作与理解大模型选型速查。凡涉及音乐创作、电子合成音乐、MIDI生成、DAW自动化、音乐分析任务，先读本skill再动手。
---

# 音乐 AI 工作站（I:\AI\music，2026-10-03 部署）

## 组件速查（全部已启动验证）

| 组件 | 路径 | 用途/通道 |
|---|---|---|
| REAPER 7.81 便携 | `I:\AI\music\REAPER\reaper.exe` | 主 DAW；ReaScript(Python/Lua/EEL)/OSC/MCP；便携标记=同目录 reaper.ini |
| LMMS 1.2.2 | `I:\AI\music\LMMS\lmms.exe` | 免费开源 EDM 编曲（无脚本API，人用） |
| Sonic Pi 5.0.0 | `I:\AI\music\SonicPi\SonicPiApp\app\gui\build\Release\sonic-pi.exe` | Ruby 代码作曲（MSI管理提取，无快捷方式） |
| Surge XT 1.4n 便携 | `I:\AI\music\SurgeXT\Surge Synth Team\` | 合成器；`surge-xt-cli.exe --osc-in-port N --no-stdin` 可无头驱动；VST3 同目录可挂 REAPER |
| Python venv 3.11 | `I:\AI\music\pyvenv\Scripts\python.exe` | mido + pretty_midi + music21 10.5（MIDI 生成回读已验证） |
| 安装包 | `I:\AI\music_downloads\` | 重装备用（约600MB） |

## 模型选型速查（详见 I:\AI\files\音乐AI调研报告.md；**2026-11-21 增量实测更新，路由 v2**）

- **音频理解路由 v3（2026-11-26 重测定版，取代 v2）**：主力=**qwen3.8-omni-flash@百炼官方直连**——双曲重测调性零漂移（06_defeat=Am✓ 58-62BPM、warfront_02_battle=Dm✓ 120BPM，判据描述与 librosa chroma 逐音互证），延迟 40-44s，计费实测 **≈×5.6-6.5/s**（远低于官方口径 ×12.5；预算上限按 ×12.5、下限按 ×7），单曲成本 ≈¥0.01 级；质量备胎=gemini-3-flash/4-hydrogen@<upstream>（灰色通道，仅疑难慢曲/专辑审听）；客观锚=librosa（保留）+MERT（待接）。**StepAudio 3 Music 是生成模型不是理解模型**（11-26 纠偏，勿路由给它）；qwen-audio-3.1-asr-flash 只做歌词转写支线；qwen4 系无音频输入（维持出局）；`use_multichannel` 立体声影响待补测。重测数据：WU 工作区 research/_omni_*.md（06-Phase1实测报告.md）
- 全曲带人声：**YuE2-3B**（开源第一,10.7k★,HF mrfakename/YuE2-3B）/ 云端 Suno v6、天工（中文国风+可商用,API 0.15元/次起）
- 纯音乐/loop：ACE-Step（4.9k★,本地可跑）、MusicGen；**生成侧云端主力=Mureka API（2026-11-26 定版直充 mureka.cn ¥200 起充最优：器乐口径 $0.045/首≈626首/200元，唯一商用+分轨+V9.5/O2/O3 齐备通道；价目=模型×接口矩阵：器乐$0.045/歌词歌$0.15/描述歌$0.50/stems 12轨$0.70每套/歌词$0.009；每次充值续期全部余额；尾部强制水印不可裁剪；替代通道均已评估淘汰——apiframe 无V9.5/O3无分轨无商用条款、DMXAPI 实价黑箱、useapi ToS高危总成本更贵；详见云端 outputs/ai-music 或 av-agent-pipeline 的 07/09 报告）**；DiffRhythm 2（Apache2.0,50倍速全曲）
- 音效素材：Stable Audio Open
- MiniMax Music 3：API 已停新用户，**模型已开源到 HF/魔搭**，自部署用
- 音乐理解（听/审/标注）：**omni 双模型路由 v2（见上）**；工程化标注 Cyanite.ai；分轨/和弦 Music.ai(Moises)；本地批量 MERT/CLAP
- **本地工作站两轮同题盲测定版（2026-10-31，真值 chiptune 素材）**：迭代循环=**qwen3.5-omni-plus**（6-7s 最快、BPM/调性最稳、issues 带时间戳）；终审深听=**qwen3.8-omni-flash**（6-8条 issues 100%带时间戳，但 28-72s 且单次 BPM/调性有轮间波动）；**qwen3.5-omni-flash 弃用**（两轮调性全错、issues 从不带时间戳）。Step-Audio 2 mini 基准分最高但需自托管（无GPU不可行）→ **2026-09 StepAudio 3 系列发布后已有云 API 可直连（见路由 v2）**。omni 单次 BPM/调性读数轮间波动 → 必须与 librosa 锚点双路互证
- **给审听模型喂的素材必须先过频段体检**（800Hz-3kHz 与低频差 <10dB 为合格）：实测素材过闷时三代 omni 全部只听到 sub-bass 嗡鸣，修素材后三代全部正确识别——审听失真先查素材

## REAPER MCP（TwelveTake，179 工具，2026-10-03 已端到端验证）

- ZCode 配置：`~/.zcode/cli/config.json` → mcp.servers.reaper = stdio `I:\AI\music\pyvenv\Scripts\twelvetake-reaper-mcp.exe`（会话重启后自动加载）
- 前提：REAPER 在跑 + 桥已启动。**桥的启动**（REAPER 7.81 评估版 `__startup.lua/eel` 均不自动执行，已实测）：桥注册为动作 `_RS7a81McpBridge0001Xl0ngun1que0k`，用键盘自动化拉起：
  ```powershell
  Add-Type -AssemblyName Microsoft.VisualBasic; Add-Type -AssemblyName System.Windows.Forms
  [Microsoft.VisualBasic.Interaction]::AppActivate((Get-Process reaper).Id)
  Start-Sleep -Milliseconds 800
  [System.Windows.Forms.SendKeys]::SendWait('?')            # 打开 Actions
  Start-Sleep -Milliseconds 1500
  [System.Windows.Forms.SendKeys]::SendWait('reaper_mcp_bridge')
  Start-Sleep -Milliseconds 1500
  [System.Windows.Forms.SendKeys]::SendWait('{ENTER}')
  ```
- 常用工具：get_track_count/insert_track/set_track_name/get_all_tracks/set_track_volume/渲染等 179 个；每调用一次 = 一个 undo 步；慢操作（渲染）需容忍 >5s。
- 架构与坑：MCP(stdio) ↔ 文件信箱 `%APPDATA%\REAPER\Scripts\mcp_bridge_data\` ↔ REAPER 内 Lua 桥(defer 轮询~50ms)。**REAPER 7.81 便携判定失效**（exe 旁 reaper.ini/portable=1 均无效）→ 资源路径就是 `%APPDATA%\REAPER`，csurf/启动脚本必须写那里；reapy distant API 在 7.81 废弃（bonfire 版 MCP 不可用）；mcp 包须 `<2`；Web 接口(2307)触发的动作 defer 不驻留，必须 UI 上下文启动桥。

## 多轨管线定版（2026-11-26，社区经验+决策模型双路验证）

用户构想「各轨分别生成再合成」的评估结论——**"分别处理"成立，"分别生成"不成立**：

- **主推 C 分离逆用（默认路线）**：ACE-Step（固定 BPM/调式 prompt+LoRA）→ 整曲**未压限** WAV → demucs htdemucs 4 轨 → REAPER MCP 铺轨混音 → bitwize 母带 -14 LUFS。决策模型 1.72/六维表 26 双路第一；本机四轨复现已过盲听 QA；**分离必须用未压限生成源**（压限母带显著劣化分离质量）。
- **备选 A' 条件化分层**：ACE-Step repainting/Add-a-Layer/参考音频驱动逐层生成（对齐靠条件注入）；动手前先验证本地 1.5 XL 的 repainting 可用性（acestep.io 宣传可能是云端版专属）。
- **场景件**：交付级 12 轨分轨走 Mureka stems（$0.70/套）；和声教学演示用符号先行（pretty_midi/music21→SurgeXT→ACE-Step 参考音频）。
- **淘汰 B 独立分层生成**（各轨独立生成再拼）：社区只有失败案例（AI 各轨 tempo 漂移、提示不守 BPM/调式、AI stem 污染混音），业界系统性绕开（平台 stems 全是事后分离；Suno Studio/Stable Audio DAW=共享时间线条件化生成；Stemphonic ICASSP 2026=单次联合生成，未开源）。除非联合生成开源，不再评估。
- **分轨审听升级**：审听对象从整曲改为逐轨（响度/频谱客观指标 + omni 逐轨听）——恰好规避 omni 整曲音色分辨弱的已知痛点，与专辑审听 v2「客观测量为主」判据一致。
- 依据：research/08-多轨生成合成方案调研.md（社区失败/成功案例带来源）、09-评估与决策.md
- **2026-11-27 实战验证（战争风云主题曲，全 本地工作站+云 API ≈¥4）**：StepFun 生成（响应结构=顶层 `task_id/status/audio`，勿信旧文档嵌套 data）→ dual_loop 定窗（源码截断法复用，cos0.94-0.953）→ 86s 上下文 demucs CPU `-j 0 --shifts 0`（白天 1.02 s/s、夜间限频 1.33 s/s）→ 逐轨 doc10 预设+评审修正（drums 门 attack≤1ms、总线直通）→ amix normalize=0 同点回贴 0.15s crossfade → hp30+静态增益 -16.5±0.5+alimiter limit0.779。**份额必须对标基线**：逐轨 LPF 叠加后 low 0.814（旧版 0.280）结构性失衡，other+4dB/drums-1dB 一轮修正。omni 伪影指控须 flatness 仲裁（5.5-8s「水泡」实为 flatness=0.0000 纯音乐=幻觉推翻）。**跨变体 drums 替换定量失败**：onset 包络互相关峰值 0.031≈噪声底——独立生成的两个变体节奏型不相容，stems 级替换只成立在同源或 tempo 精确已知的外部 stem；BPM 读数是系统偏移（慢板管弦全读 ~117.5，真值 72），兼容性判据用 onset 相关不用 BPM 数字。脚本坑：title_generate.py 输出名固定会覆盖，批处理输出名必须带场景前缀。详见云端 outputs/av-agent-pipeline 的 10-13 号文书与成片。

## gemini-4-neon 审听通道（2026-11-28 实测定版）

- **key 必须用性价比分组**：`~/.zcode/workspace/1794409783392-*/bench/<upstream>_key_性价比.txt`（67 模型含 gemini-4-argon/carbon/hydrogen/**neon**）；`~/.config/<upstream>_max` 是满血分组**没有 gemini**——错 key 时报 HTTP 503 model_not_found（**503 不一定是宕机，先 GET /v1/models 查路由**，别按"重试即止"放弃）。
- 调用：`scripts/neon_listen.py <mp3> <prompt文件> <out.md> [model]`；78s 曲≈10.3k audio tokens、16.5s 返回；212s 曲≈7.3k in/9.4k out tokens、100-185s 返回，128k mp3 3.4MB 透传无碍。
- 能力画像：neon 深听报告质量高（逐段时间点+可执行 dB 级修法），但**高频伪影指控仍不可靠**（01 主题曲 7kHz"毛刺"被谱证伪 0.0003；02"7k 过载耳鸣"证伪）——与 omni/hydrogen 同款边界：**指控一律先过 flatness/频段份额仲裁**。
- **跨源鼓轨替换第 3 次证伪**：StepFun 独立生成的 128BPM 战鼓轨（bpm 实测 129.2 匹配）与 02 曲 onset 相关 0.008，atempo+±3s 滑窗对齐后仍 0.055——节奏型结构不相容与 BPM 匹配无关。彻底解决只剩：同源重生成、Mureka stems 或真军鼓采样库。
- **曙 v8 应用验证（2026-11-29）**：neon 时间窗经 librosa RMS 10s 曲线证实可用（能量跳变点对齐，旧 omni 结构表偏差 15-20s 作废）；**同题同裁判三连**（v7/v8b/v8c 各听一次）读"哪些抱怨消失/哪些残留"是可行的收敛判据；其"低频不足/高频拥挤"指控部分源于编曲级限制，它不知道 demucs 把 kick 低频归进 bass 轨——**跨源诊断必须以分轨实测校正后再转指令**。
- **通道故障降级（2026-11-29 晚实测）**：<upstream> gemini-4-neon 音频通道可被上游单边限死（`UNSUPPORTED_CONTENT_TYPE`，5s 切片即 400、文本探针正常）——音频 400 先跑 5s 切片探针定位是通道故障还是体积问题；gemini 系音频审听通不了时的兜底主路由=qwen3.8-omni@百炼。
- **音频通道可用性矩阵（2026-11-30/12-01 双日复测，探针脚本 probe_audio_models.py）**：稳定可用=**qwen3.8-omni-flash@百炼（主力，5s/全曲 3-40s）**、**gemini-4-neon@<upstream>（11-29 晚 400→11-30 超时→12-01 恢复，逐日会变，用前先探针）**、gemini-4-carbon@<upstream>（双日全绿，灰色备耳）；gemini-4-hydrogen=<upstream>→Google 通道把 audio 以 inline_data 送、上游拒 `audio/mp3`（`only raster image`）→ **hydrogen 经此 key 审听不可用，其历史"成功"报告全判编造作废（reasoning-only 假阳性）**；qwen3.5-omni-plus 可用；gemini-3.5-flash 假可用（自述听不到）；argon/3-flash-preview 超时。**探针判真伪纪律（12-01 定）**：①要求"描述你听到了什么"并与已知内容对照，OK 状态码≠真听见，reasoning-only/与真值矛盾一律判不可用；②**prompt 禁放"听不到就直说"逃逸条款**——qwen3.8 会顺杆答"听不到"造成假死误判（同文件中性 prompt 立即正确），neon/carbon 不受影响；③通道故障形态逐日漂移（400→超时→mimeType 改判），按日先测边界。**生成通道**：StepFun 全绿（85s 出片，query 偶发读超时重试即过）；Mureka 未配置（充值决策停在用户环节）。

## 曙 v8 分离打磨实战坑（2026-11-29，本地工作站）

- **ffmpeg sidechaincompress 的 threshold 是线性振幅（0.015625-64），不是 dB**：th=0.03 配 drums-LPF key 峰 0.3 → 超阈 20dB，ratio 6 实际 GR 17dB（设计意图 4-6dB）→ 全曲频段结构性失衡（份额硬指标抓出+qwen 听到 pumping 佐证）。定阈前先实测 key 路峰值线性电平；正确姿势例：key 峰 0.3、想要 GR≈5dB → th=0.15/ratio=4。
- **分离打磨的份额基线=「四轨直和」不是原混音**：demucs 直和自带频谱倾斜（曙实测 low 份额原曲 0.542 → 直和 0.614）；逐轨处理后对标直和基线判失衡。
- **pyloudnorm 与 ffmpeg ebur128 在重侧链素材上读数差 3.6dB**（-19.2 vs -15.6 同一文件）→ 母带目标口径统一 ebur128，pyloudnorm 只做趋势参考。
- **demucs 坑补**：`--segment` 超 htdemucs 上限 7.8s 直接报错（别加）；HF 直连 10060 超时 → `HF_ENDPOINT=https://hf-mirror.com` 重跑（权重已在 torch hub 缓存）；212s 曲 CPU 6min03s；命令尾部 `| tail` 会吞退出码，用 `>log 2>&1; echo EXIT=$?`。
- **器乐曲 vocals 轨判据**（曙 v7 实测）：全曲 RMS -46.9dB、Drop 段 -41dB=合成器共振峰泄漏非人声；neon 判据"极低电平伪影（<-45dBFS）可门限/静音"与实测吻合，强 gate+衰减近似静音安全。

## 换窗手术经验（01 主题曲 v1.4，2026-11-28）

neon 指出「编曲结构问题 EQ 治不了」（重鼓 27s 才进 vs 要求 10s 内）→ **换循环窗是第三类修复手段**（EQ/桥接之外）：
1. 先扫全曲 10s 粒度 rms+onset 密度轨迹定位"高潮能量带"（title_3 80-120s onset 1.4-1.8 峰值）
2. 以该带重切上下文再分离（B 段 41-124s）
3. dual_loop 定窗若 cos 偏低（B 窗 0.67），**crossfade 从 0.15s 加宽到 1 小节**（72BPM=3.3s）补接缝
4. 验证开场 8s onset 密度与 rms（v1.1: onset≈0 → v1.4b: 1.14、rms 提前进鼓）
- 另实锤两坑：ffmpeg filter_complex 的 `[N:a]` **索引按输入声明顺序**（-f lavfi 插中间会把 drums/sine 标签全错位——本次 drums 被静音效替换、drone 被 HPF 杀光，low 份额 0.61→0.87 才发现）；`amix` 前置 automation 段别越界到原生活跃段（03 的 52-57s 是渐强高潮非空洞，误抬致 peak 0dBFS）。

## 与 neon 商讨方案（两轮模式，2026-11-29 实证）

**第 1 轮 审听**：逐段问题清单 + 频段/dB 级修法。**第 2 轮 约束裁决**——把我方工程硬约束一次性喂给 neon，让它把方案重写为可执行参数：

约束模板（每次照抄改）：
- 源是 AI 整曲 → demucs htdemucs 分离**恰好 4 轨**（drums/bass/other/vocals），**other = 所有中频乐器混合**，无法分"独奏 X 轨 vs 背景 Y 轨"
- 可用算子：`equalizer`(bell, width_type=q)、`highpass`/`lowpass`、`volume`(含 eval=frame 自动化)、`agate`、`acompressor`、`alimiter`、`atrim`+`acrossfade`、`amix`(normalize=0)、`afade`
- 不可用：侧链压缩、动态 EQ(触发式)、混响发送/湿量、瞬态整形、光学压缩、总线动态处理、立体声扩展
- **禁 `treble`**（自激）；循环接缝须自然（尾首能量比 0.7-1.4）
- neon 会**主动否决不可实现项**并给出替代写法（例："独奏大提琴轨分层"→"other 轨窄带 EQ 480Hz -2dB"）——这一步能省掉大量无效返工

**neon 调用参数坑**：`max_tokens` 在音频场景必须 **12000**（2000/2500/4000/6000 均可能报 400 "输出为空：在产生可见文本前达到 maxOutputTokens 上限"）；纯文本场景 2000 足够。**400 有两种含义要区分**：`model_not_found`=分组 key 用错（查 GET /v1/models）；`输出为空`=预算不足（调大 max_tokens）。长音频（>60s）更易触发预算不足。

**源级结构问题 ≠ 混音问题**：AI 生成曲的段落抽空/情绪跑偏/结尾硬切，EQ 治不了。可行三招（按优先级）：
1. **选段/截断**——避开空洞段与跑偏段（如 05 尾部 -39dB 空洞→窗收 45.5s；06 后段跑偏→截 48s；08 冷起引子→t0 移到 20s）
2. **换窗**——dual_loop 在原曲上搜 cos 最优窗（04 从 cos0.69 提到 0.95）
3. **重生成**——换 caption（唯一根治）
接缝判定修正：**有 crossfade 时尾首能量比 0.4-1.6 可接受**（crossfade 的 fade-out 天然压低尾部能量），硬线 0.7-1.4 只适用于无 crossfade 的情形。

## 本地工具坑与修正（2026-11-29）

1. **`local_analyze.py` 调性标签镜像错位（已修，共享工具）**：`roll_corr` 里 `np.roll(np.arange(12), -i)` 实为**右移 i 位**（numpy 语义与直觉相反），导致 KS 标签=真实根音的镜像（root 读成 12-root，如 D major 读成 A# major）。**正确写法 `r = (np.arange(12) - i) % 12`**（已改 `C:/AI/music/local_analyze.py`，备份 `local_analyze.py.bak-20260729`，14 例合成 chroma 回归全通过）。
   - **影响面**：历史所有 `key_krumhansl_top3` 标签**不可信**（排序值可信、标签全错）；**`chroma_cqt_pitch_class_rank` 不受影响**（直接按音级名排序，不经 roll_corr）→ 本机历次调性判定一贯以 chroma 为据，结论仍成立。
   - **教训**：改测量工具必须做**合成输入回归**（用 KS 模板生成理论 chroma 验标签），不能只看真实曲子的输出。
2. **StepFun caption 的否定词会反向激活**（子代理实测 6/6 全中）：写 `no trap / no choir / no synthesizer` 反而生成了 trap 鼓、合唱、合成器。**对策**：负面语义改写成正向替代描述（"acoustic orchestral only, no electronic drums" 这类仍会命中；更稳的是不提这些词，改写为正向乐器与织体描述），并把 L1 客观门当第一道筛（生成后先查鼓组是否 boom-bap / 是否有合唱，再进审听）。
3. **demucs 离线加速**：`HF_HUB_OFFLINE=1` 让 4.1 版跳过 HF 网络重试（每次 ~2min 超时），直接回落本地 legacy repo（`demucs/remote/htdemucs.yaml` + torch hub 缓存权重），分离前设该环境变量可省大量等待。
4. **同源子代理产出可复用**：子代理因模型通道失败中断时，先查产出目录（raw/mp3/work/成品），可能已产出可交付物——别急着接管重做（重做要钱）。

## OST Agent 自打磨管线 v3（2026-11-22 实战验证）

用于"审听低分曲 → 云端重生成 → 自评 → 自替换/自打磨"的 agent 编排。目录 `C:\AI\music\score_polish\stepfun\`。

- **角色**：① 生成执行 agent（general-purpose，跑 regen_polish.py：StepFun 生成 N 变体→循环窗优化→交付链→审计）② 审计（gemini-4-hydrogen A/B 新旧版本）③ 裁决（music-editor-55 / opus5.5，判 KEEP/REPLACE + 数值级打磨指令）
- **StepFun Music API**：`POST /v1/audio/music/submit`（task=text_to_music, model_id=stepaudio-3-music-preview, caption 英文, instrumental=true）→ `POST /v1/audio/music/query` 每 5s 轮询到 SUCCESS（audio 字段 base64 或 URL）；出片约 45-90s，**时长不可控（1-3min）**
- **核心坑：StepFun 曲弱起强收**（tail/head 5-16），只裁尾端 crossfade 循环必跳变 → 必须**双端点循环窗**（loop_v2.py：跳过弱起 intro 13-15.6s，head/tail 都落在高能乐句，能量比≈1，验证 cos 0.94-0.98 / 比 0.93-1.35）
- **loop 口径**：2s 接缝口径比 4s 乐句口径更能反映循环质量（4s 会混入乐句级强弱，08 曾 2.41 vs 2s 1.05）
- **裁决打磨实例**：low 贴上限压 0.41-0.43（120Hz shelf -0.4~-1dB，压过头要回退半步）；段内 EQ 用 `enable='between(t,a,b)'`；尾 3s -1dB 用 `volume=enable='gt(t,DUR-3)':volume=0.891`
- **风格风险**：StepFun caption 无负向词，仍会出 trap/808 鼓组 → 下轮 caption 加 "acoustic orchestral only, no electronic drums, no trap"
- 产物约定：`stepfun/gen/raw|processed`、`scorecards.json`、`loop_v2.json`、`finalize_v3.json`；旧版归档 `gen/archive_old/`；专辑连播版另出 `_ALBUM`（淡出 2-3s）

## ACE-Step 本地纯音乐生成（2026-10-03 实测投产）
```powershell
I:\AI\music\ace-step\venv\Scripts\python.exe I:\AI\music\ace-step\test_gen.py
# 改 test_gen.py 里的 prompt/audio_duration/manual_seeds；纯音乐=lyrics留空
# 输出 I:\AI\music\outputs\*.wav (48kHz stereo)
```
- 配置：bf16 + cpu_offload + overlapped_decode（3060 12GB 与 ComfyUI 共存实测 OK）；30s 音频约 22s 出片
- test_gen.py 内置 torchaudio→soundfile monkeypatch（torchaudio 2.11 默认 TorchCodec 在 Windows 缺失，必加）
- 服务化：`acestep --port 7865 --cpu_offload true --overlapped_decode true`；LoRA 风格训练见仓库 TRAIN_INSTRUCTION.md
- 选型速记：3060 12GB 本地=ACE-Step 唯一解（YuE2-3B 需 24GB/Linux 且 CC BY-NC 非商用；天工/Mureka 云端按次 0.15 元/次起）

## Qwen3.8-Omni-Flash 商用速查（音乐理解/审听）

- 国内百炼：输入 ¥0.8/M token、缓存命中 ¥0.1/M、输出 ¥2.7/M；国际站 $0.15/$0.47
- Key：百炼控制台 API-KEY 管理（bailian.console.aliyun.com/?apiKey=1）；OpenAI 兼容端点 dashscope.aliyuncs.com/compatible-mode/v1
- 审听闭环：渲染 WAV → 音频输入给 qwen3.8-omni-flash 出结构/情绪/瑕疵报告 → agent 迭代

## 会话内直调 Qwen3.8-Omni-Flash（2026-10-03 已验证可用）

- 现成脚本（**均已 argv 参数化，2026-10-04**）：`python qwen_omni_analyze.py <audio.mp3> <out.md>` / `python local_analyze.py <audio.mp3> <out.json>`（用户 key 内置；北京端点直连，备用新加坡端点在脚本内）
- 调用姿势：`POST {兼容端点}/chat/completions`，model=`qwen3.8-omni-flash`，`modalities:["text"]`，音频走 `{"type":"input_audio","input_audio":{"data":"data:audio/mp3;base64,...","format":"mp3"}}`
- 音频格式：**OGG 不支持，先 ffmpeg 转 MP3 192k**；audio_tokens ≈ 时长秒×7，154s 曲=¥0.031/122s、195s 曲=¥0.058/233s（thinking 默认开，输出大头是 reasoning tokens）
- 双路分析范式：云端深听（结构/和弦/曲谱/置信度）× 本地 librosa 锚点（`local_analyze.py`：BPM/调性 K-S/和弦模板/能量核心窗/pyin 音高）交叉验证；两路并发跑（4 任务 run_in_background 一次拉起）
- **⚠️ 云端绝对音高漂移坑（批次二实证）**：Omni 模型可能把整曲听高/低固定半音数（JVKE 曲云端 A小调=真实 F#小调 +3，四个和弦映射无一反例，而级数/轮廓/节奏骨架全对）。**裁决配方**：对争议段跑 `chroma_cqt(bins_per_octave=36)` 取音级均值排序——云端音池特征音（如 ♮C/♮F）跌出前八、本地音池霸榜 → 判定漂移，按最小移位数把云端音名整体对齐本地再融合；可再加第三方（songbpm/snaplyrics，基于 Spotify 特征）三证
- **pyin 坑**：808 重的 trap/funk 曲，pyin（fmin=80）会锚在 sub 贝斯上而非人声，top_pitch_classes 应读作"低音根音证据"，主旋律八度不可靠
- KS 调性坑续：循环强调 iv/VI 和弦时 KS 榜首会偏向它（Falling Stars 本地 D#m vs 真实 Bbm=iv/i 歧义）；看逐小节模板 + Intro/终止式首尾和弦定主音
- pretty_midi **0.2.11 写出方法是 `pm.write(path)`**（`write_midi` 不存在）；`initial_tempo=` 建拍
- 已验证案例：①《Manasha》Brazilian Funk/Phonk 130 C#m（`I:\AI\files\Manasha核心段曲谱.md`）；②Falling Stars=Vocal Trance 140 Bbm VI-VII-iv-i（`I:\AI\files\FallingStars分析报告.md`，第2小节 Ab/C#m 存争议已记录）；③JVKE winter feels like=Emo-pop trap 115 F#m i-VI-III-VII（`I:\AI\files\JVKE-this-is-what-winter-feels-like分析报告.md`，含漂移裁决全过程）；核心段 MIDI 渲染脚本 `I:\AI\music\render_scores_batch2.py`（lead/chords/bass+glide/drums 四轨，16分格元组写法）




## REAPER MCP 复现编曲管线（2026-10-04 三曲实战验证）

**成品级 remix 增强配方（2026-10-05 B站库乐队作品实战）**：只有混音成品、无工程时（如 B 站别人作品）：yt-dlp 提音频 → Omni 定向点评（prompt 含"现状盘点/问题诊断/可操作建议"模板 `outputs/prompt_kindness.txt`）× librosa 锚点互证 → 改进实施。**成品上可做**：剪头（ffmpeg -ss）/平行 Sub 层（同素材+ReaEQ hishelf −30dB@110Hz=只放 <90Hz，轨 +4dB）/主轨 EQ（3kHz 凹治理拥挤+80Hz 低架补身体）/段落 riser+impact（numpy 合成 8-bit 方波上滑）/结尾终止长音 pad/分段增益曲线（ffmpeg volume 'if(lt(t,..))' eval=frame 烘焙进素材，跳变点由 impact 掩蔽）。**成品上做不了/难达**：真终止式（叠 pad 力度不够会被原曲尾音掩盖）、和声重写、旋律发展——如实告知边界。
- MCP 包络坑：`add_envelope_point` 需包络已存在，`run_action(40415)`（toggle volume envelope）对不存在包络**不会创建**（get_track_envelope 空 ok 也别信）——音量自动化改走 ffmpeg 预烘焙最稳。
- REAPER 空闲会退出（信箱空/超时=进程可能已死），先 tasklist 检查再重启+SendKeys 拉桥。

**人声曲目全曲复现配方（2026-10-04 冬季单曲实战）**：demucs 四轨分离 → REAPER 重组。① 分离：`ace-step venv + pip install demucs`，`python -m demucs -n htdemucs -o <dir> <song.ogg>`（3060 GPU，3分钟曲约2分钟，出 vocals/drums/bass/other 四条 44.1k stem，加和≈原曲）；② REAPER：每 stem 一轨 0dB + Original Reference 对照轨（mute）+ MIDI 分析层（和弦骨架铺全曲）+ 逐段 `add_region` 标注结构；③ master −2.5dB+ReaLimit 渲染。盲听 QA：**stem 复现件调性零漂移全指标命中**（低保真 MIDI 复现件才有 ±3 漂移）。
- **Surge XT VST3 注册正解**：reaper.ini 自定义 vstpath 无效；复制 .vst3 目录到用户级 `%LOCALAPPDATA%\Programs\Common\VST3` + 重启 REAPER（启动全量扫描）即被识别；41236 动作不触发增量扫描。**Surge XT preset 无法经 REAPER API 选择**（VST3 内置 preset 浏览器不暴露，set_fx_preset 返回 false）——程序化用 Surge 只能默认 init 音色，选音色场景用 ReaSynth。
- qwen_omni_analyze.py 已支持 `argv[3]` = prompt 文件（定向深听：编曲手法/制作实现等自定义听法）。
- Omni 全曲编曲定向深听模板见 `I:\AI\music\outputs\prompt_arrangement.txt`（作曲动机/音画关系/制作实现/编排动态/精妙TOP3/置信度六段式，3:15 曲成本 4 分钱、4 分钟）。

从核心段 MIDI 在 REAPER 内重建编曲并渲染，全程 MCP 调用（每曲 ~40 次）：
1. `prep_reaper_reproduce.py`（pyvenv）：`.mid` → pretty_midi 提取各轨音符表（拍位）存 JSON + 鼓轨按音高映射合成 one-shot（numpy+scipy：36=正弦扫频 kick、38=带通噪声+乐音 snare、42/46=高通噪声 hat）渲染成整轨鼓 stem WAV
2. `set_tempo` → `insert_track`×4 → `track_fx_add_by_name("ReaSynth")`×3 → **先 `track_fx_get_param_name` 探参再 `track_fx_set_param`**（ReaSynth 18 参：0 Attack/1 Release/2 Square mix/3 Saw mix/4 Triangle mix/5 Volume；波形=mix 滑条）
3. `create_midi_item`（秒）→ `add_midi_notes_batch`（pitch/velocity/start_beat/length_beats，单批 60+ 音符 OK）→ `insert_audio_file`（鼓 stem）
4. 混音：`set_track_volume/pan`；headroom 正解=**`set_track_volume(-1, -2.5)`（master 可用 -1）+ `add_limiter(-1)`**，别猜 ReaLimit 归一化参数
5. `render_project(overwrite=true)` → **渲染后必验 ffprobe 时长**

- 坑：①三曲复用一项目（规避新建/保存对话框）时，**渲染目标文件必须与当前项目轨内容一一对应**，否则把 A 曲渲进 B 曲文件名（已踩，靠时长校验发现补救）；②便携 Surge XT 的 VST3 目录未注册进 REAPER 扫描路径时 add_by_name 返回 −1，回退 ReaSynth，升级=偏好→VST 加 `I:\AI\music\SurgeXT\Surge Synth Team\VST3\` 重扫；③ffmpeg 不能同名覆盖输入，经临时文件回写；④QA 盲听回归：BPM/结构/律动可信，**调性读数与音色相关**（方波 lead 零漂移，三角/锯齿 pad 易 ±3 系统性漂移），以工程数据为准。


## Agent 集成配方

1. MIDI 直生（零依赖起步）：venv 里用 pretty_midi 写 note/chord/tempo → 存 .mid → REAPER/LMMS 直接导入。
2. REAPER 自动化三通道：
   - ReaScript：动作/批处理脚本（Lua 最稳）
   - OSC：REAPER 偏好 Control/OSC surface 开 8000 端口，agent 直接发 OSC 消息控制走带/轨道/参数
   - MCP（推荐）：TwelveTake-Studios/reaper-mcp（176工具,更新最勤）或 bonfire-systems/reaper-mcp（147★）；走 reapy 桥需 `pip install python-reapy` 并在 REAPER 偏好→Plug-ins→ReaScript 允许外部访问
3. 无头出声：`surge-xt-cli --init-patch <.fxp> --osc-in-port 9001 --no-stdin` 后台起，OSC 发 noteon/off 实时演奏。
4. 审听闭环：渲染 WAV → Qwen3.8-Omni API 输入音频出结构/情绪/瑕疵报告 → agent 迭代。

## 自评自改系统（2026-10-31 建成，C:\AI\music\self_improve）

**架构**：耳朵=qwen3.8-omni-flash（听，出 JSON 审听）→ 大脑=MiniMax-M3.1-Flash（决策，出可执行指令）→ 手=ffmpeg/REAPER MCP（执行+客观测量）→ 复测 → 收敛。

- **能力边界（重要）**：M3.1 Flash **无原生音频输入**（实测拒收 audio media type）→ 它只能当大脑，耳朵必须是 omni。
  系统能修：削波/响度/频段EQ/动态/首尾淡入淡出；**不能**凭空生成缺失的旋律鼓组段落（大脑会诚实标 fixable=false）。
- 用法：`python loop.py --audio <音频> --tag <名> --iter 3`；产物在 `out/<tag>/`（history.json + FINAL_best.wav + 每轮 report/measure/plan）。
- **判据**：客观测量为主（响度/削波/频段），听感评分为辅——omni 对合成器音色分辨力弱（ReaSynth 方波被判"缺旋律"，实测音符全在）。
- 详见 `C:\AI\music\self_improve\README.md`。

### 本次实测新坑（补进坑表）
11. **ffmpeg `treble`/`bass` 窄带自激振荡（2026-11-27 主题曲 v1.1 实锤）**：`treble=g=1.5:f=8000:width_type=h`（默认 width≈100Hz 极窄）在 8k+ 近乎空白的输入上自激产生振荡音——单算子受控实验 8-12k 份额 0.009%→5.524%，成片出现 8kHz 62×中位尖峰（用户听感=高频尖锐噪音）。**任何 shelf 滤波（treble/bass/equalizer 带 width_type=h 窄带）后必须跑前后频谱校验**（8-12k 份额+细峰检测）；安全替代：`highshelf/lowshelf` 或显式 `width_type=o/q` 且 width≥0.5；源无高频内容时 shelf 无增益意义直接删。**omni 对这类 HF 振荡音漏检**（v2 刺耳度仅评 2/10），HF 伪影判据以客观频谱为准、人耳+频谱双证。
12. **情绪分跨 prompt 口径不可直读（v2.1 实证）**：同一成片在「四维 A/B prompt」下情绪 8/10、在「刺耳度专项 prompt」下 5/10——omni 评分强烈受 prompt 框架影响；A/B 比较必须**同题同裁判**（同 prompt、同模型、同批），跨题 delta 无效。
1. **MiniMax anthropic 兼容端点不认 `thinking` 字段**：传 `{"type":"enabled","budget_tokens":N}` → thinking 无上限吃满 max_tokens，正文 JSON 永远为空（stop_reason=max_tokens）；传 `{"type":"disabled"}` → 400。正解：**整个不传 thinking 字段**，max_tokens 给 16000。
2. **thinking 长度随任务复杂度剧烈波动**：简单任务 ~35 token，复杂母带决策可能烧 8000+ → 必须 max_tokens 给足 + 失败自动重试（重试时通常思考更短）。
3. **百炼 `response_format=json_object` 要求 messages 里含 "json" 字样**，否则 400 InvalidParameter。
4. **omni 审听输出偶发空对象 `{}`** → 必须校验必需字段（scores/issues），空/坏就重试，否则静默污染下游（overall=0 + issues=0 会让收敛误判"无问题"）。
5. **新版 ffmpeg astats 行首带 `[Parsed_astats_0 @ 00000...]` 前缀** → 解析要用 `line.rsplit("] ",1)[-1]` 取实际内容，否则 Peak/Flat factor 全解析成 None。
6. **ffmpeg `acompressor` 的 makeup 取值范围是 [1,64]** → 传 0 报 "out of range" 导致整条 filter 链失败。
7. **链式 master_chain 必须合并**：大脑常给 2-3 条表示"先退增益→再EQ→再限幅"，各自独立执行会重复扣 pre_gain（4+3+3=10dB 过冲）且后条 EQ 覆盖前条 → 合并为一条（pre_gain 累加、eq 合并同频段取最强、comp 取更激进）。
8. **收敛判据要区分可修/不可修**：素材级缺陷（无旋律/无鼓组/无段落）不可修，若不区分会无限迭代空转烧钱；让**大脑**输出 `fixable` 字段来判定（比按 dimension 硬编码更准）。
9. **收敛判定必须用产出件的复测指标**，不是输入件的——否则第一轮改完就误判"无进展"。
10. **多 action 时必须保证最终产出 dst**：若最后一个 action 不可执行（如 track_gain 需分轨工程），要兜底把中间产物落盘到 dst，否则下游无件可测。

## 安装/迁移坑（实测 2026-10-03）

- REAPER 便携 zip（dlcf.reaper.fm）S3 反爬 403，curl 各姿势均拒 → 用安装包 `/S` 静默装。
- **MSYS_NO_PATHCONV=1 会禁用 `//c`→`/c` 转换**，`cmd //c "..."` 变交互空跑（打印banner即退）→ REAPER 曾被静默装进 C 盘。补救：robocopy 搬目录 + exe 旁放 reaper.ini = 便携化，再 `Uninstall.exe /S` 清 C 盘。
- NSIS 静默最稳：`powershell Start-Process <exe> -ArgumentList '/S','/D=I:\dir' -Wait`（/D 最后、路径不引号）。
- MSI 遇 1603（要管理员）→ `msiexec /a x.msi /qn TARGETDIR=dir` 管理提取免提权，提取树可直接运行（Sonic Pi 即此法）。
- Vital 免费版要官网注册，GitHub 无 release → 已用 Surge XT 替代（便携 zip 含 standalone+CLI+VST3）。
- GUI 冒烟测试统一用 PowerShell：Start-Process → Start-Sleep → Get-Process → Stop-Process -Force（别用 MSYS_NO_PATHCONV=1 下的 taskkill //IM）。
- 下载通道：GitHub 大包走 gh-proxy.com 前缀（LMMS 36MB/Surge 384MB 均秒级）；sonic-pi.net、reaper.fm 官网直连正常。

## 本地工作站复现（C:\AI\music，2026-10-30 全链路端到端验证）

远程工作站（<hostname>，I:\AI\music 原部署）工具链在无独显的 本地工作站（<hostname>，仅 C 盘）上的复现布局：

| 组件 | 本地工作站路径 | 备注 |
|---|---|---|
| REAPER 7.84 | `C:\AI\music\REAPER\reaper.exe` | 官网直链 `reaper.fm/files/7.x/reaper784_x64-install.exe` NSIS `/S /D=C:\AI\music\REAPER` |
| LMMS 1.2.2 | `C:\AI\music\LMMS\lmms.exe` | gh-proxy 下载 36MB，NSIS `/S /D=` 静默 OK；GUI 冒烟通过 |
| Surge XT Nightly 2026-10-29 便携 | `C:\AI\music\SurgeXT\Surge Synth Team\` | 385MB portable zip；**解压用 Windows 自带 bsdtar**（`/c/Windows/System32/tar.exe -xf`），PowerShell Expand-Archive 对重复条目会炸 |
| Sonic Pi 5.0.0 | `C:\AI\music\SonicPi\PFiles64\Sonic Pi\app\gui\build\Release\sonic-pi.exe` | MSI 管理提取（`msiexec /a x.msi /qn TARGETDIR=...`），GUI 冒烟通过；下载用 range 4 段并行 |
| Python venv 3.12 | `C:\AI\music\pyvenv\Scripts\python.exe` | mido/pretty_midi 0.2.11/music21 10.5.2/librosa 1.0/numpy 2.5/scipy/soundfile |
| ffmpeg BtbN 最新 | `C:\AI\music\ffmpeg\bin`（已入用户 PATH） | gyan.dev 超时率高 → 用 gh-proxy + BtbN `ffmpeg-master-latest-win64-gpl-shared.zip` |
| 音源 | `C:\AI\music\soundfonts\` | FluidR3_GM.sf2 由 aliyun Debian deb 解包（给 .mmp 路径替换用） |
| omni 审听 | `C:\AI\music\qwen_omni_analyze.py` / `local_analyze.py` | key 在 `%USERPROFILE%\.config\dashscope\api_key`（不入任何记录）；流式 SSE 读取防大 payload 断连 |
| 曙项目工作区 | `C:\AI\music\shu_project\README.md` | 学生作品曙2.m4a 编曲复现，交接包待从手机/远程工作站到位 |

**本机排除项**（无独显，云端路由约定）：ACE-Step、demucs 本地不装；生成走云端 API。

### 本地工作站新坑（相对 远程工作站记录的差异）

- **本地工作站 Surge XT CLI 参数语法变了**：新版要 `--osc-in-port=9001`（等号连接），老记录的 `--osc-in-port 9001`（空格）会报 "argument was not expected"。无头 daemon 模式存活验证 OK。
- **本地工作站 REAPER 7.84：`__startup.lua` 依旧不自动执行**（与 7.81 一致）；但 TwelveTake MCP **v1.9.4 提供 `--install-bridge --autostart`**，它会写 `Scripts\__startup.lua` + 装 jsfx，动作仍需手动拉起一次。**免 SendKeys 的替代注册法**：REAPER 首启生成 `%APPDATA%\REAPER` 后，直接在 `reaper-kb.ini` 写一行
  `SCR 4 0 RS7a81McpBridge0001Xl0ngun1que0k "Custom: reaper_mcp_bridge.lua" reaper_mcp_bridge.lua`
  然后 SendKeys `?` → 输 `reaper_mcp_bridge` → Enter 拉起；实测 v1.9.4 **180 工具**，`get_track_count` 实调返回 ok。
- **python 直调必须全路径**：本地工作站 PATH 有 WindowsApps Store stub（`python` 命中假 stub 静默退出）→ 一律 `C:\Program Files\Python312\python.exe` 或 venv 全路径。
- **wkycloud 客户端在 Git Bash 的路径转换坑**：wrapper 依赖 MSYS 转换（MSYS_NO_PATHCONV=1 会坏它的内部路径），传云端绝对路径参数时用 `MSYS2_ARG_CONV_EXCL="*" python "<home>/tools/onecloud-tools/wkycloud.py" ls /agent-cloud` 直调客户端。
- **zip 解包工具选型**：Windows 上解大 zip（Surge 385MB）用 bsdtar；`tar`（GNU，Git Bash 自带）不认 zip 且会把 `C:` 当远程主机。
- **LMMS 1.2.2 手写 .mmp 结构（本地工作站 GUI/无头双验证）**：①乐器轨是 `<track type="0">`（0=instrument；1=bbtrack、6=automation）；②track 放在**非自闭合** `<trackcontainer type="song">` 内部（Empty.mpt 的自闭合+兄弟节点写法会让 render 报 "project is empty"）；③`<pattern type="1">` 是 `</instrumenttrack>` 之后的**兄弟节点**；④tick 刻度：16分=12、1拍=48、1小节=192；⑤note 属性 key/vol/pos/pan/len。无头渲染 `QT_QPA_PLATFORM=offscreen lmms render x.mmp -o x.wav -f wav -s 44100` 在 Windows x86 正常出声（fluidsynth "channel 15 no preset" 警告无害，16 通道初始化只用 0 通道）——手机 proot 的静音洞怪癖不复现。
- **sonic-pi.net 限速对策**：单连接 ~40KB/s 且易断，用 curl range 4 段并行（每段 `curl -r S-E -o partN.bin`）聚合 ~100KB/s×4，拼接前按 Content-Length 总字节核对。

## 音乐制作技能库 bitwize-music（2026-11-11 装入，本地工作站实测）

- 位置 `<home>\.zcode\skills\bitwize-music\`（整仓 git，入口 SKILL.md 路由 53 子 skill；源自 github bitwize-music-studio/claude-ai-music-skills，CC0，Windows CI 全量验证）
- **分工定位**：后段制作（混音→母带→QC→乐谱）用 bitwize；审听/理解用 omni+librosa 双路；全曲生成走云端 Mureka API/远程工作站 ACE-Step；音效素材用 sound skill（Freesound）
- **已实测（2026-11-11）**：`tools/mastering/analyze_tracks.py`（响度/频段/专辑一致性建议）、`master_tracks.py --genre pop`（两曲 -22/-17.2 → 统一 -14.0 LUFS，range 0.00dB；预设自动高中频驯化+1.5:1 胶水压缩+24bit -1dBTP）✓
- 依赖已补进音乐 venv：pyloudnorm、matchering、pyyaml（venv 原有 numpy/scipy/soundfile/librosa）
- 坑：①`--genre` 只认 `tools/mastering/genre-presets.yaml` 里的流派（pop/k-pop/anisong 等约百个，`genres/` 目录的 72 流派是制作指南≠母带预设名）；②子 skill frontmatter 引用的 `bitwize-music-mcp` MCP 工具在 ZCode 不可用（需 PostgreSQL+plugin 环境）→ 改为直接 Bash 调 tools/ 脚本；③`model:` 字段忽略
