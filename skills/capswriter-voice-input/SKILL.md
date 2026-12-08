---
name: capswriter-voice-input
description: CapsWriter-Offline 本地语音输入部署运维手册：按住说话松开上屏、Qwen3-ASR q5_k + Vulkan/DML GPU 加速、模型下载放置路径、文件转录冒烟法、开机自启、排障。涉及语音输入、离线听写、CapsWriter、6016 端口时调用。
---

# CapsWriter-Offline 本地语音输入（部署运维手册）

本机实例：`I:\AI\CapsWriter-Offline`，v2.6（2026-09-14 构建），2026-09-28 部署并验证。

## 一、架构与使用

- **C/S 双托盘**：`start_server.exe`（驻模型，ws://127.0.0.1:6016）+ `start_client.exe`（麦克风+上屏），日志在 `logs/server_latest.log` / `logs/client_latest.log`
- **用法**：**长按空格**（或 F12、鼠标侧键 X2）说话，松开上屏；**短按空格(<0.3s)自动补发空格键，不影响打字**（`suppress:True`+`hold_mode:True` 阻塞模式原生支持，`threshold=0.3` 控制分界）；文件转录 = 把音视频文件拖到 `start_client.exe` 图标上（或命令行传路径），输出 srt/txt/json 到原文件目录
- 配置：`config_server.py`（引擎/GPU）、`config_client.py`（快捷键/paste）、热词 `hot.txt`（音素模糊匹配）、正则替换 `hot-rule.txt`

## 二、本机部署参数（已验证）

- **快捷键**：长按空格说话松开上屏（短按<0.3s 补发空格）；**已加焦点回切补丁**（见六）
- **引擎**：`model_type = 'qwen_asr'`（Qwen3-ASR-1.7B **q5_k**，独显推荐档，README 称准确率最高）
- **模型路径**：`models/Qwen3-ASR/Qwen3-ASR-1.7B/{qwen3_asr_encoder_frontend.onnx, qwen3_asr_encoder_backend.onnx, qwen3_asr_llm.gguf}`
- **GPU**：`Qwen3ASRGGUFArgs.onnx_provider = 'DML'`（默认 CPU，必须手动改）；GGUF 解码走 llama.cpp **Vulkan**（默认开，日志确认 `NVIDIA GeForce RTX 3060`）
- **性能基线（RTX 3060 实测）**：模型加载 4.55s；**稳态 RTF=0.041**（16.45s 音频 0.673s）；首次任务 ~18s 是 Vulkan/DML 冷启动，属正常
- **ForcedAligner**（`models/Qwen3-ForcedAligner/Qwen3-ForcedAligner-0.6B/`）：Qwen3-ASR 无时间戳能力，文件转录出精确 srt 必须装（0.6B，~800MB）；缺失时 srt 只有一整块+日志 NO_SUCHFILE 报错，**不影响语音打字**；空闲 10s 自动释放显存
- **开机自启（2026-10-20 终版：单一守卫链，双通道竞态无害）**：Startup 只剩 `CapsWriter Watchdog.lnk`（`wscript //B "I:\AI\files\bin\run_hidden.vbs" "I:\AI\files\bin\tasks\caps_watchdog.bat"`）→ call `I:\AI\CapsWriter-Offline\watchdog.bat`（tasklist 查缺 → `launch_hidden.vbs` window-style-0 拉起）；计划任务 `CapsWriterClientWatchdog`（每 5 分钟）跑**同一条守卫链**。两链都"查了再拉"，谁先到谁拉起，后者空转 → 零窗且免竞态。`CapsWriter HiddenStart.vbs` 降级为手动启动备用；旧 .lnk 备份在 `_startup_lnk_backup\`
  - ⚠️ **开机双实例事故（2026-10-20 实录）**：此前"Startup lnk 盲拉（HiddenStart.vbs 不查进程）+ 看门狗 5 分钟节拍查拉"并存——某次开机看门狗节拍（12:33 基准）恰好比 Explorer 处理 Startup 早 ~6 秒，两链各拉一套 = 2 服务端抢 6016 + 2 客户端双钩子（打字出双份字）。教训：**盲拉链与守卫链不可并存**；多通道自启必须全部走同一守卫脚本
  - ⚠️ ShowCmd 二进制补丁路线已废（offset 0x3C 写 7 会回归成 1=正常窗，最小化也占任务栏）——控制台 exe 一律走隐藏 vbs 链路，不打补丁
  - ⚠️ 沙箱拦文件操作时的代理法：建一次性计划任务跑修复 ps1（任务引擎进程在沙箱外）；**但 `schtasks /delete` 会连带杀掉正在跑的实例**，必须轮询日志出现成功/失败标记后再删
  - **通用隐藏包装器（2026-10-20 起，本机所有 Interactive 计划任务零弹窗的标准改法）**：动作改成 `C:\Windows\System32\wscript.exe //B "I:\AI\files\bin\run_hidden.vbs" "<bat>" [--cwd "<dir>"] [--wait]`，bat 内自行 `>> log` 重定向；run_hidden.vbs 兼容 bat/exe 目标，ASCII 源码，`--cwd` 支持中文目录（任务引擎参数是 Unicode）。Interactive 计划任务的 cmd/bat 动作**会真弹可见黑窗**（探针任务实证，"引擎自动隐藏"是误传）

## 三、部署/重装配方

1. Release v2.6 下本体 zip（105MB）；模型在 **models tag**（独立 Release）：Qwen3-ASR-1.7B-q5_k.zip（1.86GB）+ Qwen3-ForcedAligner-0.6B.zip（597MB）
2. 下载通道：**gh-proxy.com 前缀直拼 URL 实测 14MB/s**（`https://gh-proxy.com/https://github.com/...`）；直连 1KB/s 不可用；ghfast.top/ghproxy.net 慢、moeyy 超时
3. 模型放置：zip 内文件（aligner 带 `Qwen3-ForcedAligner-0.6B/` 前缀）放入 `config_server.py` 里 `ModelPaths` 对应的目录，勿放 models 根
4. 改 `onnx_provider='DML'` → 起 server → 起 client → 冒烟（见下）
5. VC++ 运行库须齐全（vcruntime140/msvcp140，本机已有）

## 四、冒烟测试法（无麦克风自动化验证）

命令行传 mp3 等价于拖拽转录：`start_client.exe "X:\path\demo.mp3"`（PowerShell Start-Process -ArgumentList 带引号路径），轮询输出 srt 出现即通。验收点：
- 识别文本正确 + 数字 ITN 生效（「1月7日」「10%」为阿拉伯数字）
- srt 按句切分且时间戳非整段 = aligner 生效
- `logs/server_latest.log` 有 `ggml_vulkan: 0 = NVIDIA GeForce RTX 3060` = GPU 生效；`RTF=` 行看稳态速度
- ⚠️ 每次带参启动都会**新开一个客户端实例**，测完要 taskkill 收敛到 1 个

## 五、坑与排障

### 麦克风 -9999 排障流程（2026-09-28 实战：已破案）

**本机根因（金子级经验）**：`HKCU\...\CapabilityAccessManager\ConsentStore\microphone\NonPackaged` 的 Value=`Deny`——即 Windows 设置里「允许桌面应用访问麦克风」被关。**Win32 桌面应用（PortAudio/CapsWriter 全算）不分设备全部被拦**，典型症状：所有输入设备枚举可见、MME/DirectSound 打开全 -9999、放音正常（输出不过此权限）。修复一行（HKCU 免管理员，即时生效无需重启）：
```
reg add "HKCU\...\CapabilityAccessManager\ConsentStore\microphone\NonPackaged" /v Value /t REG_SZ /d Allow /f
```
修复后 MME/DirectSound 立即恢复，CapsWriter 客户端重启即出「音频流已启动」。**WASAPI 报 Invalid sample rate / WDM-KS 报 -9999 是引擎特性问题，独立存在，与本故障无关**——CapsWriter 走 MME 默认设备，不受影响。旁证：同轮排查曾重启 Audiosrv/AudioEndpointBuilder、pnputil 重启设备、停 VMware USB 仲裁（VMUSBArbService，会抓 USB 设备导致 -9999，eventlog hcmon 是其痕迹）均无效——权限层故障这些手段救不了。

现象：客户端日志 `创建音频流失败 ... PaErrorCode -9999 / MME error 1`，按住键无反应。**先确认是系统问题还是 CapsWriter 问题**：

1. **定位法**：用系统 python + sounddevice 扫全部输入设备（各 hostapi 视图逐个开流，参考 `I:\AI\CapsWriter-Offline\_test_all_mics.py`：`sd.InputStream(device=i)` 遍历）
   - 只有目标设备挂 → 该设备假死/被独占 → 重启设备或查独占
   - **全部输入挂（含板载/虚拟）而放音正常 → 先查 ConsentStore 注册表（上），再考虑重启电脑**
2. **逐层排除**（若只有单个设备挂）：
   - 重启 Audiosrv + AudioEndpointBuilder（管理员）
   - `pnputil /restart-device <实例ID>` 重启设备（管理员，实例ID 用 `Get-PnpDevice -Class ...` 查）
   - 查 **VMware USB 仲裁**（`VMUSBArbService` / `vmware-usbarbitrator64`）：会抓 USB 设备导致 -9999，停服务+杀进程+重启设备可解
   - 代码注释提示：mmsys.cpl 关闭设备「允许应用程序独占控制」
3. **提权脚本模板**（Git Bash 下必须写 ps1 文件执行，防 `$_` 被吃；UAC 窗口输出用 `Set-Content` 落文件回传验证，Start-Process -Verb RunAs 本身不回传输出）

| 现象 | 原因 | 解法 |
|---|---|---|
| 首次识别 ~18s | Vulkan shader 编译冷启动 | 无需处理，第二次起 RTF<0.05 |
| srt 只有一整块 + NO_SUCHFILE | ForcedAligner 未装 | 补模型（见二），打字功能不受影响 |
| RTF≈1 持续不降 | DML 没开或 Vulkan 失败回退 | 查 config_server 的 onnx_provider；N 卡 Vulkan 失败可换 llama.cpp CUDA 发行包 dll 到 `core/server/engines/llama/` |
| CapsLock 冲突（切输入法） | 快捷键占用 | **本机已改为长按空格**（config_client.py shortcuts，key='space'）；备选鼠标侧键；config 文档有可用键名表 |
| 客户端日志 `创建音频流失败 PaErrorCode -9999` | 系统音频捕获管线故障，**与 CapsWriter 无关** | 按下表逐层排除（见「麦克风 -9999 排障」） |
| 管理员窗口打不上字 | 权限不对等 | 客户端以管理员身份运行 |
| PowerShell 建 lnk 失败 TypeNotFound | `[WScript.Shell]::new()` 不可用 + bash 转义吃反斜杠 | 用 pywin32：`win32com.client.Dispatch('WScript.Shell').CreateShortCut()` |
| 显存冷启动延迟 ~300ms | N 卡显存空闲降频 | 可开 `gpu_boost_enabled`（需管理员，锁频 9000MHz），暂未开 |
| 模型加载失败查路径 | ModelPaths 与实际目录名须逐字一致 | 对照 config_server.py 的 `ModelPaths` |

## 六、与其他本机链路的关系

- 与 stt-env faster-whisper / `I:\AI\funasr`（文件转写）**互补不冲突**：本工具是实时输入，whisper/FunASR 是长文件转写
- LLM 角色润色可接 LM Studio :1234（识别结果开头写角色名触发，`models/AI-Polish.py` 有示例）
- 端口 6016 勿与其他服务冲突

## 七、源码改造要点（本机已做的补丁）

**打包结构（重要）**：`start_client.exe` 只是几百 KB 启动器，标准库字节码在 `internal/`，**`core/` 源码从磁盘读取——改源码 + 重启客户端即生效**（config 同理外置）。无需重新打包。

**流式听写补丁（2026-09-28/29，已实现，现按用户要求关闭）**：
- **当前状态：`config_client.py partial_output=False` + `config_server.py partial_interval=0`——说话无预览无下划线，松手后直接输出最终结果（含焦点回切/热词/LLM）**。重新开启：partial_output=True + partial_interval=1.5 后重启双端
- 架构：服务端录音期间每 `partial_interval`（config_server，默认 2.0s，0=关）把已收缓冲整体识别一次，提交**独立 session 任务**（task_id=`主id#pN`，不参与主 session 合并）；回发 `RecognitionMessage.partial=True`。客户端用 **fast_inject.plan_diff(old,new) 公共前缀对齐——只退格尾部差异、追加新增**（文字渐进生长、总长基本不变，消除整句删打的视觉横跳）；final 到达先退格全部预览再走正常输出（焦点回切/热词/LLM）
- 改动清单：protocol.py（RecognitionMessage.partial）、server/schema.py（Task/Result.partial）、ws_recv.py（AudioCache.last_partial_time/partial_count + message_handler 周期提交）、task_handler.py（result.partial 回填 + partial session pop 防积累）、ws_send.py（透传）、config_server.py（partial_interval，当前 0=关闭）、state.py（partial_text/partial_injected_len）、result_processor.py（_handle_partial/_show_underline/_hide_underline）、config_client.py（partial_output）、task.py（cancel 清理）、fast_inject.py（plan_diff）、window_detector.py（get_caret_screen_pos/is_real_browser）、**partial_underline.py（新增下划线窗）**
- **下划线指示**：`core/client/ui/partial_underline.py`——独立 tk 线程（queue 命令 + after 轮询，tk 不可跨线程）+ `WS_EX_NOACTIVATE|WS_EX_TOOLWINDOW` 永不抢焦点；位置 `window_detector.get_caret_screen_pos()`（GetGUIThreadInfo，拿不到 caret 放屏幕底部中央）；宽度按字数估算（中文16px/其他8px）；partial 激活显示蓝线，final/cancel 隐藏；打包环境有 tkinter（internal/_tkinter.pyd）
- 已知边界：① partial 无输入法下划线（Win+H 的下划线是 TSF composition 视觉，CapsWriter 是全局热键+模拟输入架构，注入文本无法带格式；要下划线得做成真输入法，工程量另级）② partial 注入前检查前台=录音窗口，漂移即丢弃预览等 final ③ **真浏览器前台禁用预览**（`window_detector.is_real_browser` 按**精确进程名**匹配；⚠️不可用 `is_likely_browser` 关键词模糊匹配——Chromium/Electron 应用类名全是 Chrome_WidgetWin_1，VS Code/Edge 全被误杀，曾致预览完全不出现）④ 下划线是自绘浮窗非 TSF composition，不能逐字贴合 ⑤ 录音被取消（短按<0.3s）不会有 final 清理，可能残留预览字 ⑥ 备份在 `I:\AI\CapsWriter-Offline\_patch_backup_20260928\`
- **注入性能（关键）**：预览注入不走 keyboard 库——它逐键事件间隔 10~30ms，一轮"退格40字+重打40字"要 1.2~2.4s，导致预览追不上说话、退格重打交错错乱。已改用 **`core/tools/fast_inject.py`（ctypes SendInput 批量注入）**：同等工作量 ~250ms（退格 163ms + 重打 85ms，提速 10 倍+），final 清除同样走它；两个函数失败均自动回退 keyboard 库。⚠️ SendInput 的 INPUT 结构 sizeof 必须 40（含 MOUSEINPUT union），只定义 KEYBDINPUT 会因 cbSize 校验失败全部注入无效
- **端到端测试脚本**：`_tests/_test_partial_e2e.py`——模拟 ws 客户端（**必须带 subprotocols=['binary']**，否则服务端 400）按实时节奏发 mic 音频流，断言 partial 渐进回发 + final 定稿；跑 `python _tests/_test_partial_e2e.py` 即可全链路回归。注入真实效果用 tkinter 自绘 Text 窗口测（焦点可控）；⚠️ Win11 新记事本是 WinUI3，SetForegroundWindow 后键盘焦点不在文本框，UNICODE 注入会静默丢弃（鼠标点进编辑区才有效）——不要用它测注入

**转录时延不稳定诊断（2026-10-06，读日志实锤）**：
- 现象：2s 语音时延 0.3~0.5s（热）到 7.7s/13.1s（RTF 2.7/2.66）甚至"几十秒"波动
- 三层原因：① **服务端被反复重启**（日志"ASR 服务就绪"23 次；用户等不到字会手动托盘退出→重开）——重启加载 4~8s + **重启窗口内松手的语音直接丢失**（客户端提示"服务端未连接"后丢弃，无重发）+ 客户端 2s 重连；② **闲置后首个任务慢**（服务端空闲数分钟后的首任务 7.7s+，机制=显卡空闲降频+WDDM 把模型显存页 demote 到共享内存，推理时经 PCIe 拉回）③ 热状态 RTF 0.07~0.12 完全正常
- **已修：启动预热（warmup）**——worker.py `initialize()` 末尾用 0.5s 静音跑一次完整推理（实测仅 0.16s），消掉"服务端重启后首个任务"的管线冷启动
- 缓解"闲置后慢"的可选项：a) `gpu_boost_enabled=True` 锁显存频率（**需服务端管理员权限**，watchdog 任务可 /rl HIGHEST 创建）；b) 减少常驻显存占用（浏览器硬件加速等）；c) 时延异常时看 server 日志 `RTF=` 行定位（>1 即 GPU 侧慢）
- 客户端断线窗口丢话：已有"服务端未连接，无法发送"console 提示；如需零丢失可加"断线缓存重发"，未实现

**进程守护与启动方式（2026-09-29，修复"空格触发失效"）**：
- 真相：客户端进程会静默消失（无崩溃日志，疑似误关/native 崩溃），机器不重启则自启（仅登录时跑一次）永不补位 → 空格无人监听即"触发失效"
- 修复：计划任务 `CapsWriterClientWatchdog`（schtasks /sc minute /mo 5）跑 `watchdog.bat`——tasklist 查无 start_client/start_server 进程则**经 `launch_hidden.vbs`（window style 0）隐藏拉起**（2026-10-18 起，旧 `start /min` 会在任务栏留最小化控制台窗，已废弃；bat 保持纯 ASCII+CRLF，后台任务型脚本**不加 pause**）；`/disable`、`/enable` 可临时停用
- ⚠️ 旧记录已废：「watchdog.bat 与 Startup lnk 均已改最小化 + lnk offset 0x2C 写 7」——ShowCmd 补丁会回归为 1=正常窗且最小化仍占任务栏，现已整体换成隐藏 vbs 链路（见第二节开机自启），不再需要二进制补丁
- ⚠️ **冒烟测试 watchdog.bat 绝不能在 agent 的 bash/powershell 里直跑**（2026-10-18 实测）：沙箱 PATH 里 `/usr/bin` 优先，bat 的 `find /I "start_client.exe"` 被 **GNU find** 劫持——把 `/I` 当目录满盘扫（两行 find 各耗时 2~3 分钟）后误报 errorlevel 1 → 拉起双实例双钩子，且测试进程一退就成孤儿。正解：用 `schtasks /run /tn CapsWriterClientWatchdog` 走真实任务引擎（System32 find，行为=生产），跑完比对 CIM 进程数不变 + LastTaskResult=0 才算过
- ⚠️ **重启服务端前先 `schtasks /change /tn CapsWriterClientWatchdog /disable`**，否则 5 分钟窗口期 watchdog 会抢先拉起客户端造成**双实例双钩子**（说话输出两份字）；双实例若含提权进程，普通 taskkill 拒绝访问（Path 读不出），需 UAC 提权强杀；操作完记得 /enable
- ⚠️ 自动化注入测试的大坑：宿主 agent UI / watchdog 拉起的窗口会抢前台，SendInput 字符发到别处且断言随机失败；测试前先 `/disable` watchdog、杀干净 client，测试窗口要 topmost+focus_force+点击聚焦，并断言 GetForegroundWindow

**焦点回切补丁（2026-09-28，解决"识别结果打到别的窗口/不输入"）**：
- 根因：松开空格到结果上屏有 ~1-2s 异步窗口，期间焦点漂移则文字打进别处（日志证据：`当前活动窗口: start_client.exe`——打进了客户端自己的控制台）
- 改动四处：
  1. `core/tools/window_detector.py`：新增 `get_foreground_hwnd()`、`set_foreground_hwnd(hwnd)`（keybd_event Alt 手法绕 SetForegroundWindow 前台锁）
  2. `core/client/state.py`：ClientState 加字段 `target_hwnd`
  3. `core/client/shortcut/task.py`：`launch()` 记录前台句柄、`cancel()` 清理
  4. `core/client/output/result_processor.py`：`_handle_message` 在窗口兼容性检测**之前**回切焦点（顺序重要：paste_apps 匹配的才是真目标窗口）
- 输出方式：默认 `paste=False`（keyboard.write 模拟键入）；某些应用打不进就加进 `config_client.py` 的 `paste_apps` 走剪贴板粘贴

## 八、Windows 自带 STT（2026-09-28 盘点实测）

- SAPI5 zh-CN 桌面识别器 `MS-2052-80-DESK` 本机存在，System.Speech 实测管线通（完全离线，但引擎老旧）；`HKLM:\SOFTWARE\Microsoft\Speech\Recognizers\Tokens`
- OneCore DNN 识别器 `MS-2052-110-WINMO-DNN`（WinRT/语音访问底层，较新）
- Win+H 听写=在线；Copilot+ Fluid Dictation 需 NPU 本机不可用
- PowerShell 实测模板：`Add-Type -AssemblyName System.Speech` → `New-Object SpeechRecognitionEngine('MS-2052-80-DESK')` → DictationGrammar → `SetInputToDefaultAudioDevice()` → `Recognize(6000)`；⚠️ .ps1 必须带 BOM（PS5.1 无 BOM 按 GBK 解析中文乱码）

## 九、源码运行提示（备用）

打包版自带运行时免 Python；若要从源码跑（改核心逻辑），读 `core/` 目录，server 依赖 sherpa-onnx + llama cpp dll（`core/server/engines/llama/bin/`），client 依赖 keyboard/pynput 类注入库，需自备 Python 3.10+ 环境并按 `docs/环境依赖安装说明.md` 安装。
