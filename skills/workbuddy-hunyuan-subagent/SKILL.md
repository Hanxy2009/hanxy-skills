---
name: workbuddy-hunyuan-subagent
description: 安装 WorkBuddy（腾讯 AI 办公工作台）并把它当免费混元 token 来源接入 ZCode 子代理；含官方直链 API、CLI 桥接、存储/内存/权限规划与踩坑（2026-12-06 本地工作站）
---

# WorkBuddy 免费混元接入 ZCode 子代理

## 何时用
- 用户要把 WorkBuddy / CodeBuddy 当免费（混元 hy3 / deepseek-v4.1-flash，0 credits）token 来源
- 要给 ZCode 加一个「免费混元子代理」，或重装/迁移/排障这套配置

## 背景（是什么、为什么免费）
- WorkBuddy = 腾讯云代码助手（CodeBuddy）团队出的 AI Agent 办公工作台（Electron 桌面版 + Web 版 + 手机 App），与 CodeBuddy Code CLI 同账号体系（`Tencent-Cloud.coding-copilot`，BearerToken）。
- 免费点：CLI 内置模型里 `hy3`（混元3）与 `deepseek-v4.1-flash` 标 **x0.00 credits**；另有每月登录赠 500 积分、新用户每模型赠 100 万 Token（90 天）。hy3 限免活动经常延期，以登录后 `product.json` / 实测为准。
- hy3 限免的坑：账户需有积分余额、每日限额、限量排队（夜间 23:00–8:00 最稳）；多模态调用不免费。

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
- **CDN 单连接限速 ~0.25MB/s、波动大、总包 ~470MB**：用多线程分片（已沉淀 `C:\Users\WU\bin\dl_wb_parallel.py`，16 分片×8 并发实测 ~1MB/s，断点续跑：已完整分片自动 skip）。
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
- 登录后先跑 `bash C:\Users\WU\bin\wb_probe.sh hy3` 验证免费通道。

## 第五步：接入 ZCode（两条路线）
- **路线 A（provider 直连）**：登录后用 `codebuddy -d api -p "..."` 抓实际请求的 endpoint+token；若是标准 OpenAI/Anthropic 兼容 + Bearer，按 skill `zcode-custom-model-provider` 配 `provider_config.json`（providerId 如 `workbuddy-hunyuan`）。
- **路线 B（CLI 桥接，已落地）**：agent 定义 `C:\Users\WU\.zcode\agents\wb-hunyuan.md`（tools=[Bash,Read]，maxTurns=8），子代理用 `codebuddy -p --model hy3 --max-turns 4 "<任务>"` 执行；中文提示词先写 UTF-8 文件再 `$(cat)` 防 Git Bash 乱码。
- 免费额度保护契约：单任务 CLI 调用 ≤3 次、每次 ≤4 turn、失败 2 次换法不重试、限额报错如实上报。

## 内存与权限
- CLI 按需进程（-p 模式跑完即退）= 默认内存友好；桌面版 Electron 不常驻。
- CLI 侧权限：`--permission-mode plan`（只读产出）/ `--allowedTools` 收敛；ZCode 侧 agent 定义里 tools 白名单收敛。

## 常见报错对照
| 现象 | 原因 | 修法 |
|---|---|---|
| `Authentication required` | 未登录 | TUI `/login` |
| hy3 报限额/排队 | 限免每日限额 + 排队 | 夜间再跑或换 `deepseek-v4.1-flash`（同 0 credits） |
| CLI 中文任务乱码 | Git Bash 编码 | 提示词写 UTF-8 文件再 `$(cat)` |
| 下载到一半 sha256 不符 | curl 截断重来/传输停滞误判完成 | 分片器 + 终验 sha256 |
| rm 报 Device busy | 旧任务链 curl 锁文件 | TaskStop + taskkill curl |

## 状态（2026-12-06 本地工作站）
- CLI 2.189.0 ✅ 已装；agent `wb-hunyuan` ✅；探针 `wb_probe.sh` ✅
- 桌面版：安装包直链 v5.12.3.45538627（469MB）分片下载中→装 D:\apps\WorkBuddy
- 登录与路线 A 验证：待用户完成
