---
name: workbuddy-hunyuan-subagent
description: 安装 WorkBuddy（腾讯 AI 办公工作台）并把它当免费混元 token 来源接入 ZCode 子代理；2026-12-20 起融入固化流程：白名单场景自动派发+回退链+free_pool_hint 预注入 hook+memory，个人套餐 GLM-5.3-Flash 仍为默认主力；含官方直链 API、CLI 桥接、存储/内存/权限规划与踩坑（2026-12-06 本地工作站）
---

# WorkBuddy 免费混元接入 ZCode 子代理

> **2026-12-20 定位修订**：默认执行已改为 GLM-5.3-Flash 个人套餐（见 AGENTS「模型优先级」与 skill `glm-personal-priority`）。本 skill 的混元免费池为**可选溢出/降本通道**：仅在个人套餐额度耗尽/限流、用户明确要求免费/夜跑批量非关键文本时使用，不再作为默认执行代理。

## 何时用
- 用户要把 WorkBuddy / CodeBuddy 当免费（混元 hy4flash-free，0 credits；旧 hy3 已禁）token 来源
- 要给 ZCode 加一个「免费混元子代理」，或重装/迁移/排障这套配置
- 或作为个人套餐不可用/限流时的免费溢出（默认仍走 GLM-5.3-Flash 个人套餐）

## 背景（是什么、为什么免费）
- WorkBuddy = 腾讯云代码助手（CodeBuddy）团队出的 AI Agent 办公工作台（Electron 桌面版 + Web 版 + 手机 App），与 CodeBuddy Code CLI 同账号体系（`Tencent-Cloud.coding-copilot`，BearerToken）。
- 免费点：CLI 内置模型 `hy4flash-free`（0 credits）当前可用；另有每月登录赠 500 积分、新用户每模型赠 100 万 Token（90 天）。以登录后 `product.json` / 实测为准。
- 免费池的坑：账户需有积分余额、每日限额、限量排队（夜间 23:00–8:00 最稳）；多模态调用不免费。旧名 `hy3` 对 personal_free_user 已禁，勿再使用。

## 第一步：装 CodeBuddy Code CLI（最轻形态）
```bash
npm install -g @tencent-ai/codebuddy-code   # Node ≥18
codebuddy --version
codebuddy auth status   # 未登录时提示 /login
```
- 配置目录 `~/.codebuddy/`；模型清单与端点在包内 `product.json`（`npm root -g` 下 `@tencent-ai/codebuddy-code/product.json`）。

## 第二步：WorkBuddy 桌面版安装包（官网直链 API，不用爬页面）
官网下载按钮的 URL 是运行时从更新 API 下发的，**直接 GET 这个 API 拿直链**（国内/国际站内容不同，国内 CDN 明显更快）：

```
GET https://copilot.tencent.com/v2/update?platform=workbuddy-win32-x64-user
→ {"version":"5.12.3...","url":"https://download.codebuddy.cn/workbuddy/saas/win32-x64-user/WorkBuddy-...exe","sha256hash":"..."}
```
- platform 可选值（Tauri/electron-builder 通道名）：`workbuddy-win32-x64-user` / `workbuddy-darwin-arm64` / `workbuddy-darwin-x64` / `workbuddy-linux-{x64,arm64}-{deb,rpm}`。
- 国内站官网 www.workbuddy.cn、国际站 www.workbuddy.ai；前端 JS 只含 APK 直链（`download.codebuddy.cn/web/workbuddy/workbuddy-latest.apk`），exe/dmg 全走 /v2/update API。
- **CDN 单连接限速 ~0.25MB/s、波动大、总包 ~470MB**：用多线程分片（已沉淀 `<home>\bin\dl_wb_parallel.py`，16 分片×8 并发实测 ~1MB/s，断点续跑：已完整分片自动 skip）。
- 坑：curl `--retry` 传输中途失败会**截断重来**而非续传；大文件必须用 -C - 或分片器。
- 坑：旧下载任务的 bash 重试循环没杀干净会反复拉起新 curl 锁文件，`rm` 报 Device or resource busy 时先 TaskStop 任务链 + `taskkill //IM curl.exe //F`。

## 第三步：安装与存储规划（本地工作站基线）
- 安装包放 `D:\软件库\workbuddy-setup\`；程序装 `D:\apps\WorkBuddy`（NSIS：`setup.exe /S /D=D:\apps\WorkBuddy`，/D 必须最后且不加引号）。
- 用户数据 Electron 默认落 `%APPDATA%`（C 盘）——配置/缓存量级小可接受；CLI 会话数据在 `~/.codebuddy/projects`，跑批量任务时可加 `--no-session-persistence`。
- 装 **不设开机自启**（装完查 `shell:startup` 与 HKCU Run 键）；桌面版只在登录/需要 GUI 时开。

## 第四步：登录（必须用户本人，CLI 与桌面版凭据独立）
- **桌面版登录不会同步给 CLI**：`codebuddy auth status` 仍报 `Authentication required`，必须单独登录 CLI。
- CLI 登录实操（2026-12-06 本地工作站验证）：
  1. 启动 TUI 必须用**真终端**（Windows Terminal 最稳）：`powershell -Command "Start-Process wt.exe -ArgumentList 'new-tab','--title','CodeBuddy','cmd','/k','codebuddy'"`
  2. TUI 首启有**信任目录选择**（1 只信任当前目录 / 2 父目录 / 3 全部子目录 / 4 退出）→ 选 1 回车，写入 `~/.codebuddy/settings.json` 的 trustedDirectories。
  3. 随后出现**登录方式选择**：`Log in via Chinese Site`（国内站，默认）/ International / Enterprise / iOA → 回车即自动开浏览器。
  4. 浏览器页 `www.codebuddy.cn/login?platform=CLI&state=...&version=...`，微信扫码或手机号/QQ/邮箱登录。
  5. 登录成功凭据落 `~/.codebuddy/`；`codebuddy auth status` 不再是 Authentication required 即成功。
- 桌面版：GUI 登录按钮 → 浏览器跳转，同一账号体系但**凭据不共享**给 CLI。登录完可关 GUI（Electron 多进程实测吃 1.08GB）。

### 启动 TUI 的三个坑（都踩过）
1. **`Start-Process cmd -ArgumentList '/k','cd /d X && codebuddy'` 的 `&&` 会被转义吃掉**，窗口只显示「系统找不到指定的路径」且 codebuddy 不启动。改用 `-WorkingDirectory` 参数或直接启动 `codebuddy.cmd`。
2. **启动后 TUI 黑屏但进程已退出**：检查 `~/.codebuddy/logs/<日期>/*.log` 尾部——若是 `AuthenticationRequiredError` + `ProcessExit code=0`，说明它在未登录时自我退出，不是崩溃。
3. **已有多个残留 cmd/黑屏窗口时**：先用 EnumWindows 枚举标题定位真正的 TUI 窗口（标题通常是工作目录或 "CodeBuddy"），`ShowWindow(SW_RESTORE)` + `SetForegroundWindow` 前置，再用 `SendKeys` 发 `{ENTER}` 推进 TUI 步骤（后台模拟鼠标点击会被 Windows 前台锁定拦掉，键盘 SendKeys 对已前置窗口有效）。
- 登录后先跑 `bash <home>\bin\wb_probe.sh hy4flash-free` 验证免费通道。

## 第五步：接入 ZCode（两条路线）
- **路线 A（provider 直连）**：登录后用 `codebuddy -d api -p "..."` 抓实际请求的 endpoint+token；若是标准 OpenAI/Anthropic 兼容 + Bearer，按 skill `zcode-custom-model-provider` 配 `provider_config.json`（providerId 如 `workbuddy-hunyuan`）。
- **路线 B（CLI 桥接，已落地）**：agent 定义 `<home>\.zcode\agents\wb-hunyuan.md`（tools=[Bash,Read]，maxTurns=30），子代理用 `codebuddy-lowmem -p --model hy4flash-free --max-turns 4 "$(cat 任务文件)"` 执行；中文提示词先写 UTF-8 文件再 `$(cat)` 防 Git Bash 乱码。
- 免费额度保护契约：单任务 CLI 调用 ≤3 次、每次 ≤4 turn、失败 2 次换法不重试、限额报错如实上报。

## 内存与权限
- CLI 按需进程（-p 模式跑完即退）= 默认内存友好；桌面版 Electron 不常驻。
- CLI 侧权限：`--permission-mode plan`（只读产出）/ `--allowedTools` 收敛；ZCode 侧 agent 定义里 tools 白名单收敛。

## 常见报错对照
| 现象 | 原因 | 修法 |
|---|---|---|
| `Authentication required` | 未登录 | TUI `/login` |
| hy4flash-free 报限额/排队 | 免费池每日限额 + 排队 | 夜间再跑或降级 `hy4flash` / `hy4std`（前一档报错才换，注明档位） |
| CLI 中文任务乱码 | Git Bash 编码 | 提示词写 UTF-8 文件再 `$(cat)` |
| 下载到一半 sha256 不符 | curl 截断重来/传输停滞误判完成 | 分片器 + 终验 sha256 |
| rm 报 Device busy | 旧任务链 curl 锁文件 | TaskStop + taskkill curl |
| 启动子代理报 `Reasoning level unsupported`（2026-12-14） | agent 定义 `thoughtLevel: enabled` 与 `deepseek/deepseek-flash` 不兼容 | 定义里**不要写** `thoughtLevel`（或写 `medium`）；改后需**新会话**才生效 |
| `Max turns (N) exceeded` 且几乎没改文件（2026-12-15 实测） | 让它通读 main.ts(2500行)/index.html 等大文件，每读一次耗 1 turn，24 turns 用尽只改了几条 CSS | 别让它自由探索：主代理先用脚本校验好 `old→new` 唯一串，写成精确 Edit 清单（≤20 条）再喂一次，2 分钟 15/15 全 DONE |
| 旧会话里子代理起不来 | 定义改动只对新会话加载 | 直接在主会话 Bash 调 `codebuddy-lowmem -p --model hy4flash-free --max-turns 3 "$(cat 提示词文件)"`，效果等价 |
| ZCode 报 `Model request failed`（provider 直连 `workbuddy-hunyuan/hy4flash-free`，2026-12-18 已修） | 桥 v2 伪流式（CLI 跑完才吐 chunk，首包=全程 7–200s）+ 全局锁串行排队 → ZCode 流空转看门狗杀请求、重试再重跑整个 CLI，耗尽即报此错；桥日志却全 ok=True（成功发生在客户端放弃之后） | **桥 v3**：`--output-format stream-json --include-partial-messages` 真·逐 token 转发；先开流再排队，排队/思考期每 10s 空delta心跳（首字节恒 <1s）；信号量并发 `max_concurrent=2`、队列上限 `max_queue=6`（超限快速 503+Retry-After）；客户端断连即杀 CLI 省额度；stdout EOF 后 `wait(5s)` 再 poll 防 OK 误标 fail。参数都在 `bridge_config.json` |
| `-p` 模式 Write/Bash 全被拒、报 `Max turns exceeded` 且零产出（2026-12-20 夜跑实测，3 任务全中） | 非交互模式无权限确认通道，Write/Bash 工具直接 deny，模型烧完 turns 在权限上打转 | 命令加 **`-y`**（auto-approve）：`codebuddy-lowmem -p -y --model hy4flash-free --max-turns 6 "$(cat 任务书)"`；写文件任务 4 turns 不够、**6~8 够用**（主对话最小探针一次定位：让它写 1 字节文件） |
| 混元写代码任务反复 Max turns（2026-12-20） | 任务书要求"先读设计文档/先读大文件"——每次读耗 1-2 turn，4-8 turns 预算下必超 | 任务书**自包含**：规则/字段速查/接口签名全部内联，明确"不要读其他文档，直接写"；涉及既有文件逐字给"原行→新行"锚点 |
| 混元产出 Map/Set 违例或对象上调 `.get()`（2026-12-20 两例） | 任务书红线写了"无 Map/Set"但模型混用两种 API 风格 | 验收代理专项 grep 核对（`.get(`/`new Map`）；本地变量用 Map 可、g.sys 持久化禁 Map；修复任务书直接给"改成 cache[k]=v"式精确指令 |
| 模型被拒（403 model not allowed）时 **exit code = 0**（2026-12-20 T5 实测） | CLI 对上游 403 不改退出码，错误只写 stderr、stdout 为空 | 失败判定=「stdout 空 + stderr 非空」，回退脚本不得只看 RC；403 报错含 `not allowed for user type [personal_free_user]` 与 traceId |
| 每次调用 `quota.percent` 可读（2026-12-20） | hy4flash-free 每日配额与 hy4flashctrl/hy4flashdev-exp1/2 共享，有 reset_at | 跑大批量前先读 quota.percent 决定拆分；配额紧就挪夜跑或降级档 |

## 模型档位（2026-12-14 实测）
- 账号支持 `hy4std / hy4flash / hy4flash-free` 三档；**默认用 `hy4flash-free`**（0 credits），前一档 400/额度错才降级到下一档。
- 旧名 `hy3` 对 personal_free_user 已禁（勿再试）。`codebuddy-lowmem` 是官方低内存入口（314MB→176MB，速度不变）。
- 文案类任务实测质量可接受（v5.8.19 changelog 一次通过，~200 字中文单行 HTML）。

## 融入固化流程（2026-12-20 版：场景白名单自动派发 + 回退链，取代 12-15"默认全派混元"）
> 定位校准：AGENTS 2026-12-20 已定"个人套餐 GLM-5.3-Flash 优先，混元为免费溢出/降本通道"。本节把"溢出"落到**可自动执行**的路由判据，主代理遇到白名单场景不需要用户提醒即派混元；其余场景仍走个人套餐。目的：减少主对话（个人套餐）额度消耗。

**白名单场景（命中即默认派 wb-hunyuan 或主会话直接调 CLI）**：摘要/提炼、翻译、归类/整理、改写/润色、文案/标题、校对/纠错、批量文本（批量生成/改写/翻译/替换）、信息抽取与格式化（JSON/表格）、点评/评语草稿、OCR 后处理、夜跑非关键批量文本。词表真源 `references/free_pool_keywords.json`（与 hook 共用）。

**黑名单（不派，走主代理/权威矩阵）**：长程编码、复杂重构、强推理、视觉/联网、凭据、不可逆、终审裁决、艺术设计（仍走氢全链路）。

**失败判定（2026-12-20 实测坑）**：CLI 模型被拒（如 403 model not allowed）时 **exit code 仍为 0**，错误只在 stderr——判定失败必须看「stdout 空 + stderr 非空」，不能只看退出码。正常成功输出为 stdout JSON（顶层 list，取 `type=='result'` 元素：`result` 正文 / `total_cost_usd`(应=0) / `num_turns` / `usage` / `quota`）。

**4-turn 结构性截断（2026-12-26 实测坑，6 连败）**：`--max-turns 4` 下「先 Read 大纲/长输入 → 再 Write 大 JSON 文件」类任务**必超轮次**（报 `Max turns (4) exceeded`，无产物文件，非认证/额度问题；hy4flash-free 与降档 hy4flash 同样死法）。规则：①CLI 任务必须**自包含提示词**（数据内嵌 prompt 文件，禁"去读某文件"）且**只产出一个写动作或纯 stdout**；②结构化数据生成（JSON 表）优先走**确定性脚本转换**或桥 API（line 148 直连法，比 CLI 轻 4 倍），不要派 CLI 逐条写文件；③单批 ≤20 条仍有意义，50+ 条/次=必截断。

**回退链（每级注明档位，禁静默）**：
1. `hy4flash-free`（免费主力）
2. 额度/排队/400 错 → `hy4flash` → `hy4std`（前档报错才换）
3. 全档挂/认证坏 → 回个人套餐 GLM-5.3-Flash 子代理（dev-flash/dev-qwen38）或主代理自己
4. 质量不达标 → 任务书重写一次（更窄、自包含、给"原行→新行"锚点）再试一次；仍差 → 主代理接手并注明

**免费池配额观测（2026-12-20 发现）**：CLI JSON 带 `quota: {percent, reset_at, shared_models}`（hy4flash-free 与 hy4flashctrl/hy4flashdev-exp1/2 共享每日配额，本次实测 percent=7）。每次 CLI 调用固定注入 ~26k 输入 token（CodeBuddy 自身系统提示，免费侧不计费）。免费池每日额度有限——适合中小文本任务，**不宜当无限批量机**；大批量任务先看 quota.percent 再拆分，夜跑（23:00–8:00 排队少）优先。

**三处落地物（改任何一处都要三处同步）**：
1. 本 skill（路由判据/回退链/坑表）
2. memory `hunyuan-free-pool-integration`（新会话开工自动可见的融入决策摘要）
3. 预注入 hook `<home>\.zcode\hooks\free_pool_hint.py`（UserPromptSubmit：命中白名单词→注入一行路由提示；每会话 ≤2 次、`free_pool_hint.off` 开关、词表与 skill 共用；挂载于 `~/.zcode/cli/config.json`，备份 `.bak-free_pool_hint`）

**不变的旧规则**：任务书要窄、自包含（规则/字段/接口签名内联，不让它读大文档）；中文提示词写 UTF-8 文件再 `$(cat)`；单次 CLI ≤4 turn（批量写文件 6-8）、单任务总调用 ≤3 次；大任务按篇/文件拆多个子代理，不整包堆一个；回传必须含 `STATUS` + `MODEL: <实际档位>`；主代理抽检内容/桥日志/CLI JSON（`total_cost_usd:0`）；禁止主模型自答冒充混元产出。
- 桥通道：`http://127.0.0.1:18830`（`/health`、`bridge.log` 记 `cost=0`）；旧会话子代理不起时主会话可直接 Bash 调 `codebuddy-lowmem -p --model hy4flash-free --max-turns N "$(cat 文件)"`。

## 免费通道接入通用模式（可复制到任何新免费通道，2026-12-20 抽象自混元实践）
任何新免费通道（将来可能有多个）接入固化的六步套路：
1. **来源探测**：确认免费形态（CLI 内置免费档 / API 免费层 / 包月套餐溢出），摸清配额、限速、排队特征、认证方式与失效信号（403/429 的准确报错文本）。
2. **最小探针**：一条命令真调一次，取回三件事——真实延迟、cost 字段读数、输出/错误结构（**错误在 stdout 还是 stderr、退出码是否可信**）。混元的教训：403 时 RC=0 错误仅在 stderr。
3. **封装**：优先 CLI 桥接子代理（窄工具 + 回传 STATUS/MODEL 契约），OpenAI 兼容的可走 provider 直连；低内存入口优先（如 codebuddy-lowmem）。
4. **路由融入**：场景白名单写进 skill（词表落 `references/*.json`）+ memory 融入决策 + `free_pool_hint.py` 类预注入 hook（词表共用、每会话降频 ≤2、off 开关、审计日志）。词表加场景须附真实命中原句。
5. **回退链挂入**：新通道按"免费→次免费→个人套餐→主代理"接入统一回退链，每级注明档位禁静默；失败判定用探针摸到的结构，不照抄别的通道。
6. **验收**：≥4 类典型任务实测（覆盖摘要/结构化/翻译/抽取）+ 回退触发面实测 + verifier 独立验收（判据预注册）。
当前已知免费/低成本通道盘点（2026-12 检索+本机已有；**2026-12-22 起全量注册表迁至 skill `free-model-channels`，下表为历史快照不再维护——GitHub Models 已于 2026-07-30 停服**）：
| 通道 | 形态 | 额度特征 | 状态 |
|---|---|---|---|
| 混元 hy4flash-free | CLI 免费档（本 skill） | 每日配额（quota.percent），夜间排队少 | ✅ 在用，已融入 |
| GLM-5.3-Flash 个人套餐 | 包月 coding plan | 月额度内近无限，默认主力 | ✅ 在用 |
| glm54-trial / start-plan 体验池 | 免费体验池 | 不计个人 token，须过三步 SOP | ✅ 在用（限 5.4 门控） |
| 智谱 GLM-Flash 开放 API | 官方免费模型 | 永久免费档、限速 | 未接入（候选） |
| 硅基流动 | API 免费层 | 低参模型免费限速+代金券 | 未接入（候选） |
| Groq | API 免费层 | ~14400 次/日、极速、开源模型 | 未接入（海外网络依赖） |
| OpenRouter `:free` | 聚合免费层 | 每日 ~50 请求 | 未接入（海外网络依赖） |
| GitHub Models | 免费试用层 | 速率限制、多模型 | 未接入（需 GitHub 号） |
| Google AI Studio (Gemini 免费层) | API 免费层 | 个人开发者免费额度 | 未接入（海外网络依赖） |
接入原则：国内直连优先（无网络依赖）；每个新通道先走上面六步再融入；同职责通道并存时按"免费档可用性→质量→速度"动态选，配额紧的留给夜跑。

## 桥通道（2026-12-18 v3）
- `http://127.0.0.1:18830`（`/health` 返回 version/concurrency/busy/waiting；`bridge.log` 记 `cost=0` 与 attempts 时间线）。
- provider `workbuddy-hunyuan/hy4flash-free` 直连本桥（OpenAI 兼容，`http://127.0.0.1:18830/v1`）；`wb-hunyuan` 子代理外壳（deepseek-flash）走 CLI 亦可直调。
- `8s/<id>` 前缀转发 <upstream>.com/v1；其中 `8s/hy4` 后端也是 hy4-flash-free 免费池（credit:0），**是思考型模型**：短 `max_tokens` 会全被 reasoning_content 吃掉（finish=length、content 空），须给足 max_tokens。
- 旧会话子代理不起时主会话可直接 Bash 调 `codebuddy-lowmem -p --model hy4flash-free --max-turns N "$(cat 文件)"`。

## 状态（2026-12-20 融入验证复测 本地工作站）
- **批量卡实战（2026-12-21 凌晨，知识库内容级整理 305 组）**：桥 v3 OpenAI 兼容直连（key=`<home>\bin\qwen4api\.hy4_bridge_key`，**桥 API 走 OpenAI 端点比 CLI 轻**：usage 6k/调用 vs CLI 26k 注入；无 stdout/stderr 判定坑，HTTP 状态直接可信）。206 卡/并发 2/2614s 全成功，1.7M tokens 0 credits。三层验收机制（可复制模板）：①脚本硬校验（JSON schema+分组名白名单逐字+覆盖对账+MODEL 行）②GLM-5.4 体验套餐盲评（金标对照 ≥8/12≥3 分+LOW 复核；金标由另一体验套餐实例先行独立撰写）③verifier-deepseek clean-context 终验带 nonce→acceptance.py 状态机。**Round1 FAIL 教训：合并器按 card_id 前缀分桶漏掉 CTXS 批（交付覆盖 36/155）**——分桶键必须显式映射全部分片类型；独立验收员抓到后 2 轮闭环。质量画像：内容级初判可作粗层，系统性丢方法点（金标 12/12≥3 分但 0 条 5 分），重要条目需强模型复核。脚本：本工作区 scripts_wk/（build_kb_cards/run_kb_cards/finalize_kb_v2/make_kb_index）。
- CLI 2.189.0 ✅；桥 v3 ✅（`/health` ok、busy=0）；`hy4flash-free` 4 类典型任务 4/4 通过：摘要 56s（首调含冷启动）、归类 18s、翻译 29s、抽取 19s，`total_cost_usd=0`、credit=0 全确认，质量人工核对全达标（70 字摘要+3 关键词 / 6 条归类 JSON / 中译英 / 会议记录抽 JSON）。
- 回退触发面验证：`--model hy3` → stderr `403 model [hy3] is not allowed for user type [personal_free_user]`，stdout 空、RC=0（见坑表）。
- 融入落地：skill 本节 + memory `hunyuan-free-pool-integration` + hook `free_pool_hint.py`（已注册 config.json UserPromptSubmit，5 case 模拟测试全过：命中注入/降频≤2/排除词/无关/off 全符合）。
- CLI 2.189.0 三档 `hy4flash-free / hy4flash / hy4std` 全部 PROBE-PASS（2026-12-18 复测）；auth 文件 `<home>\AppData\Local\CodeBuddyExtension\Data\Public\auth\Tencent-Cloud.coding-copilot.info`。
- 坑：`codebuddy auth status` 不是真子命令（会把话当 prompt 发模型）；以 auth 文件存在 + `-p` 实调成功为准。
- 仍未系统测：免费池每日额度绝对上限（仅有 quota.percent 相对读数）、客户端 thinking 档位。
