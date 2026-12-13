---
name: agent-browsing-stack
description: 本机 Agent 网页浏览栈（A/B 档）的部署状态、任务分流路由与 browser-use 0.13 Windows 坑清单。触发条件：agent 要"操作网页/抓登录态/浏览器自动化/装浏览类 MCP"时先查本 skill，勿重复调研与踩坑。
---

# Agent 网页浏览栈（2026-10-04 部署验证）

背景报告：`I:\AI\files\本机Agent网页浏览方案调研报告.md`（范式与全景）。本 skill 只记**本机部署状态 + 分流路由 + 坑**。

## 任务分流路由（先查这里再动手）

| 任务 | 用什么 | 备注 |
|---|---|---|
| ZCode 内网页操作/本地 web 测试 | ZCode browser-use 插件（`mcp__node_repl__js` + browser-client） | 默认 IAB；官方 skill `browser-use:control-browser` |
| 中文站登录态抓取/36 平台一键化 | `bb-browser`（CLI 0.14.2，Roaming Scripts） | ⚠️ 2026-10-20 实测当前不可用（Node 路径/工作区依赖损坏），见下；修好前用 OpenCLI 或 ZCode 插件 |
| 中文站确定性 CLI（170 adapter） | **OpenCLI 2.0.1**（`opencli`，扩展桥） | 需 CfT/手动加载扩展；`opencli doctor` 看 extensionConnected |
| bb-browser 失效 | skill `chrome-cdp`（cdp.py 裸 CDP 9222） | 踩坑文档在 SKILL.md |
| 浏览器外桌面操作 | ZCode computer-use 插件 | |
| 信息获取 | agent-reach（多数无需开浏览器） | |
| 前端调试/性能/network 深查 | **chrome-devtools MCP**（已入 ZCode 配置，`chrome-devtools` 服务器） | ⚠️ 需重启 ZCode 会话生效；`--no-usage-statistics` 已加 |
| 独立 Python 脚本自主浏览 | browser-use 0.13.11（全局 pip；0.13.13 仅 GitHub） | 配方见下 |
| 省 token 的 CLI 浏览 | `agent-browser` 0.39.1（npm -g） | 2026-10-20 复查本机 PATH 无此命令，需重装；`snapshot` @ref 工作流；CfT Chrome 154 已装 `~/.agent-browser` |
| 只读高并发/低内存抓取 | **Obscura 0.2.5**（`deploy-test/obscura/full/obscura.exe`） | `serve --port 9229 --stealth`；私有 IP 要 `--allow-private-network`；不要用 9222 |
| 反爬（Cloudflare 等） | `uvx invisible-playwright-mcp`（uv 0.12.23 已装） | 仓库实际 2.8k★（2026-09-29 创建）；首次启动拉 StealthFox 引擎（较大）；无 OpenRouter key 只能用 MCP 形态接宿主 |
| 遇到验证码（滑块/点选/字符图） | **skill `captcha-solving`**（混合路线/拟人轨迹/全套坑表；第三方站维持转人工） | 自有靶场可自解，第三方不硬解 |

## browser-use 0.13.10 本机验证配方（2026-10-04，全部踩坑实证）

可直接复用：`I:\AI\files\browser_use_smoke.py`。要点：

```python
b = Browser(headless=False,  # 坑2
            executable_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            enable_default_extensions=False,  # 坑1，必须
            window_size={"width": 1280, "height": 800})
await b.start()
page = await b.new_page()          # 坑3：0.13 无 new_tab
await b.navigate_to(url)           # 浏览器级方法
title = await b.get_current_page_title()
os._exit(0)                        # 坑4：绕过关停挂起
```

## 坑清单（逐条实测）

1. **默认扩展同步下载阻塞**：`enable_default_extensions=True`（默认）会在 start() 里用同步 urllib 下载 uBlock Origin Lite，国内网络下**阻塞整个事件循环**——asyncio.wait_for 都救不了，表现为静默挂死。必传 False。
2. **headless 不稳**：headless 下 start 后 CDP WebSocket 断连重连，new_page 可能丢页面就绪事件挂死；headful 无此问题。要 headless 需 new_page 失败重试一次。
3. **API 命名**：0.13 是 `new_page/navigate_to/get_current_page_title/get_tabs`，无 `new_tab`（AttributeError）；`window_position` 要 width/height 矩形不是 x/y 点。
4. **关停挂起**：asyncio.run 收尾 `_cancel_all_tasks` 会因 watchdog 任务拒取消而挂起，成功路径后 `os._exit(0)` 绕过。
5. **GLM 直连现状（重要）**：`browser_use.ChatOpenAI(model="glm-4.6", base_url="https://open.bigmodel.cn/api/paas/v4")` 连通 200、浏览管线全通，但 GLM 输出 JSON 带 \`\`\`json 围栏 → `AgentOutput` 校验失败，任务拿不到 final_result。glm-5.1 是纯文本模型：必须 `Agent(use_vision=False)` 否则 400（code 1210 content.type），且同样围栏失败。**绕行**：① 自定义 BaseChatModel 子类剥围栏；② `Agent(fallback_llm=...)` 挂 DeepSeek；③ 社区 `browser-use-bridge` 的 ChatGLM 滞后（无 .provider 属性）与 0.13.10 不兼容勿装。ZCode 插件内浏览不受影响（走宿主模型）。
6. **两个 browser 命令勿混淆**：`bb-browser`（npm 全局，0.14.2，扩展/daemon 通道）与 `browser-use`（pip 装在 `%APPDATA%\Python\Python311\Scripts\`，不在 PATH，调它要用全路径或先加 PATH）。
7. **agent-browser 版本**：不带版本号 `npm i -g agent-browser` 会装到旧版（实测 0.27.0），必须 `npm i -g agent-browser@0.38.2`（registry latest 实测 0.38.2，原因未查明）；Node 22 有 EBADENGINE 警告但功能正常（doctor 9 pass）。
8. **uv**：官方 astral.sh 安装脚本本机 PowerShell 下静默失败；`pip install uv` 可靠（uvx.exe 在 `%APPDATA%\Python\Python311\Scripts\`）。
9. **click 8.3.3 冲突**：browser-use pin click 8.3.3，huggingface-hub 1.33 要求 >=8.4.2（仅影响 hf CLI，无碍模型加载）。

## 2026-10-20 增量扫描（全网，Windows）

- **新控制层**：OpenCLI 2.0.1（30.5k★，扩展+daemon，50–100 adapter，附身登录 Chrome，Windows App）/ Playwriter 0.8.0（扩展+CLI+MCP，只接管点选标签，遥测默认开）/ browser-harness 0.1.13（本机已装，CDP 附身真实 Chrome）/ @playwright/cli 0.1.22（微软官方 CLI+Skills）。
- **升级基线**：browser-use 0.13.11（PyPI；0.13.13 仅 GitHub）、playwright 1.64、chrome-devtools-mcp 1.11、agent-browser 0.39.1、Stagehand 4.3、OpenClaw 2026.10.5、Midscene 1.16、Nanobrowser 0.3。
- **新内核**：Obscura 0.2.x（29k★，Rust/CDP/MCP，Windows zip）、Moli 0.1.1（19.8k★，CDP+WebDriver+BiDi，Windows PowerShell）、Lightpanda 1.0.1（无原生 Windows，需 WSL2/Docker）。只读高并发试验，不上生产。
- **专用决策模型**：Jev Ultrafast（23.3k★，8 动作、约 7 秒/任务，中文弱）——英文简单任务可试。
- **WebMCP**：Chrome OT 149–162，官方记录 2027-03-30 结束（二手仍多写 149–156/2026-11-17）；Chrome 153/154 DevTools 已加调试器；Puppeteer/Playwright MCP/agent-browser 已接。
- **更正**：invisible_playwright_mcp 实际 2,774★（上一版 31.8k 有误）；UI-TARS-desktop v0.3.1（2026-10-08）仍在更新，非维护模式。
- **路由补充**：中文站登录态仍优先 bb-browser；OpenCLI 并行评估（别同时挂同一标签）；要可视接管用 Playwriter；要常驻用 OpenClaw user profile。

## OpenCLI / Obscura 本机实测（2026-10-20）

### OpenCLI 2.0.1
- 安装：`npm i -g @jackwener/opencli`；扩展从 GitHub Release `v2.0.1` 的 `opencli-extension-v1.0.26.zip` 下载，解压后 `chrome://extensions` → 开发者模式 → Load unpacked。
- **Chrome 154 稳定版忽略 `--load-extension`**：要么用 Chrome for Testing（本机 `<home>\.agent-browser\browsers\chrome-154.0.8037.92\chrome.exe`，脚本 `deploy-test/opencli/manage_chrome.ps1`），要么在日常 Chrome 手动加载扩展。
- `opencli doctor` 成功标志：`extensionConnected:true`、`extensionVersion:1.0.26`、`profiles[].extensionCompatRange:>=1.7.0`、170 个 site adapter。
- 实测耗时：HN top 5 4.3s；B站热榜 7.2s；GitHub Trending 2.2s；B站搜索 `web read` 9.1s/47.7KB；本地页 open 2.9s、state 1.2s、fill/click/get/close 各约 1.1–1.4s、screenshot 1583×938。
- 交互原语：fill/click/check/select/跳转/get text/get url/eval/extract/screenshot 全部通过（本地表单实测）。
- 坑：① B站搜索页 `state` 快照 108KB，改用 `extract`；② 后台/被遮挡窗口的原生 click 会报 `Native input requires a visible browser page`，用 `eval "el.click()"` 兜底；③ `open` 后必须先 `state` 再 fill/click，否则 ref 不存在；④ fill+Enter 不保证提交（B站未提交、本地表单正常）；⑤ 登录态本次未测（全新 CfT profile）；⑥ 与 bb-browser 的扩展/`chrome.debugger` 不要同时挂同一标签。

### Obscura 0.2.5
- Windows 完整版 zip 68.8MB（另有 stealth/no-render 变体）；解压即用，无安装器/签名；`obscura.exe` 77.5MB + `obscura-worker.exe` 71.7MB。
- 启动：`obscura serve --port 9229 --stealth --allow-private-network --quiet`；**不要用 9222**（bb-browser 的 CDP 默认端口，会被误连）。
- 实测：fetch example 1.74s；B站搜索 19.7s（--wait 3）；本地页 0.17s；截图 1.4s/1280×720；2 URL 并发 4.9s；5 个本地页并发 5 仅 0.41s；Playwright `connect_over_cdp` 0.42s，导航/填表/点击/截图/eval 通过；MCP stdio `initialize/tools/list/browser_navigate/browser_markdown` 通过。
- 内存：空闲 19.1MB WS / 5.5MB private；浏览 B站后 119.3MB / 85.5MB。
- 坑：① 私有 IP 默认阻断（SSRF），本地测试加 `--allow-private-network`；② `fetch --stealth` 的 HTTP 头仍是 Linux Chrome 145（bug），只有 `serve --stealth` 才把 JS+HTTP 一致伪装成 Windows Chrome 143；③ 默认（非 stealth）Windows 二进制也上报 Linux UA；④ `fetch -e` 结果在 `--dump text/markdown` 下不打印，要 eval 用 CDP/MCP；⑤ 不适合登录/支付/复杂 SPA 生产。

### bb-browser 当前状态（2026-10-20）
- 启动器 `<home>\.workbuddy\bin\bb-browser.cmd` 指向不存在的 `binaries\node\versions\22.22.2\node.exe`（当前 Node 22.23.3）。
- 直接用当前 Node 跑 CLI 能出版本，但 daemon 报 `Cannot find package '@bb-browser/shared'`；补 junction 后又报 `ERR_UNSUPPORTED_NODE_MODULES_TYPE_STRIPPING`（`@pinixai/hub-client/src/index.ts`）。
- 结论：**bb-browser 当前不可用**，需重新 `pnpm install && pnpm build` 或按官方包重装；修好前不要把 bb-browser 当作可用基线。

## 待办/未竟

- chrome-devtools MCP 已写入 `<home>\.zcode\cli\config.json`（servers: exa/xiaohongshu/zread/vision/reaper/chrome-devtools），**下次会话生效**；playwright-mcp 未装（同法可加：npx @playwright/mcp@latest）。
- GLM 直连剥围栏 wrapper 未写（10 行级工作，需要时按坑 5 的绕行①实现）。
- invisible-playwright-mcp 只验证了 `--help`，首次真实启动会拉 StealthFox 引擎（需预留时间/流量）。
