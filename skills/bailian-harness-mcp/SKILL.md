---
name: bailian-harness-mcp
description: 把阿里云百炼 Token Plan 个人版的 Harness 权益（联网搜索增强版/垂类搜索/网页解析/图像生成/视频生成/代码解释器等 AgentStudio 工具）以官方 MCP 服务形式接入本地 Agent（ZCode/Claude Code/Codex/Qwen Code），含服务码探测法、额度表、已落地配置与坑表。触发词：harness 权益、百炼 MCP、Token Plan 工具额度、mcp connect、sk- 与 sk-sp-、联网搜索免费额度。
metadata:
  version: "1.0.0"
  domain: "决策/搜索"
  machine: "本地工作站"
  verified: "2026-12-04"
---

# 百炼 Token Plan Harness 权益 → 本地 Agent MCP 接入

## 0. 一句话本质

Harness 权益 = **百炼 AgentStudio 官方 MCP 服务**的每月免费额度 + 超额 88 折，**用百炼通用 API Key（`sk-` 开头）调用，独立计量、不占套餐 Credits**；而 Token Plan 专属 Key（`sk-sp-` 开头）只用于模型调用（扣 Credits）。**两把 key 不可混用**——这是本域最容易踩错的一件事。

- 只有**个人版 Standard / Pro** 附赠；Lite、Essential 无；**团队版不支持**。
- 地域：个人版目前仅华北2（北京）。
- 合规：套餐只允许在编程/智能体工具内**交互式**调用（Agent 里发起 MCP/工具调用属正常）；写进脚本跑批量会被判违规。

## 1. 额度表（Standard / Pro，2026-11-09 调整后口径）

| 工具 | MCP 服务码 | Standard | Pro |
|---|---|---|---|
| 联网搜索增强版 | `EnhancedSearch` | 100 次 | 500 次 |
| 联网搜索（轻量） | `WebSearch` | 同 EnhancedSearch 计 | 同 |
| 垂类搜索 | `VerticalSearch` | 100 次 | 500 次 |
| 网页解析 | **`WebFetch`**（2026-12-08 实测 200，工具名 `web_fetch`；`WebParser` 是旧的"真实未开通"码） | 1,000 次 | 5,000 次 |
| 图像生成 | `TextGenerateImage` | 20 张 | 50 张 |
| 语音合成 | 未探明（控制台卡片为准；60+ 猜测全"不存在"） | 1 万字符 | 1 万字符 |
| 语音识别 | `SpeechToText`（真实但"未开通"，需控制台激活） | 5 小时 | 5 小时 |
| 代码解释器 | `CodeInterpreter` | 100 次 | 500 次 |
| 视频生成 | `VideoGenerate` | 无免费额度，享 88 折 | 同 |
| RAG / Memory / Managed Agent / 云沙箱 | 码未探明 | 88 折后付费 | 同 |

公共端点模板：`https://dashscope.aliyuncs.com/api/v1/mcps/<服务码>/mcp`，类型 **HTTP Streamable**，头 `Authorization: Bearer <sk- key>`。

## 2. 本机（本地工作站）已落地状态

- key 来源：`<home>\.bailian\config.json` → `aliyun-main.api_key`（`sk-ws-` 开头，百炼通用 key，可直接用于 Harness）。Token Plan 模型 key 在同文件 `token-plan.api_key`（`sk-sp-`）。
- 写入位置（ZCode 用户级真源）：`<home>\.zcode\cli\config.json` 的 `mcp.servers`，**7 个 server**（2026-12-08 补入 web-fetch）：
  `bailian-enhanced-search` / `bailian-web-search` / `bailian-vertical-search` / `bailian-web-fetch` / `bailian-image` / `bailian-code-interpreter` / `bailian-video`
- 备份：`config.json.bak-20261204-123114-bailian-harness`（6 个版）、`config.json.bak-20261208-221851-harness-full`（7 个版）
- 验证：独立 app-server `mcp/list` **7/7 connected**；本会话内真实调用通过：`search_pro`、`bailian_web_search`、`medical_search`、`execute_code`、`web_fetch`（抓官方文档 200）；image/video 用 `tools/list` 核对工具名（`bailian_image_gen/_edit/_fusion`、`bailian_*_to_video_submit_task/fetch_result`）。
- 未开通（需控制台激活，激活可能计费，须用户确认）：`SpeechToText`（语音识别）；语音合成服务码仍未知，只能在控制台 Harness 卡片抄。
- **热加载实测**：写完 config 后**无需重启 ZCode、无需新开会话**，当前会话的 `mcp__bailian-*` 工具即可用（与 `diagnosing-mcp` skill 里"session start 时连接"的说法相比，新增 http server 会被热吸进来）。

条目模板（ZCode schema 严格：**未知键会导致整个 server 被丢弃**；配置文件里 **不展开 `${VAR}`**，key 必须内联）：

```json
"bailian-enhanced-search": {
  "type": "http",
  "url": "https://dashscope.aliyuncs.com/api/v1/mcps/EnhancedSearch/mcp",
  "headers": { "Authorization": "Bearer sk-ws-xxxx" },
  "enabled": true,
  "timeoutMs": 60000
}
```

## 3. 服务码探测法（不靠猜文档，靠响应文案分型）

`bl mcp list|get|tool search` 走的是控制台 OpenAPI，**需要 `bl auth login --console` 登录态**，没登录一律 HTTP 404（不是服务不存在）。绕过它，直接对 MCP 端点发 `initialize`：

```bash
curl -s -m 20 -o - -w "\n%{http_code}" \
  https://dashscope.aliyuncs.com/api/v1/mcps/<CODE>/mcp \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -H "Authorization: Bearer $DASHSCOPE_API_KEY" \
  --data-binary '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"p","version":"1"}}}'
```

404 的**文案分型**才是信息量所在：

| 响应 | 含义 | 下一步 |
|---|---|---|
| 200 + `serverInfo` | 服务存在且当前 key 可直接用（One Key MCP / 已开通） | 直接写进 Agent 配置 |
| 404 `未开通该MCP或非可用开通状态` | **服务码真实**，只是没开通 | 控制台一键开通 或 `bl mcp activate --server <code>`（会开浏览器/可能计费，先跟用户确认） |
| 404 `MCP服务不存在` | 码猜错了 | 换码或去控制台 Harness 页签抄真码 |

2026-12-04 本机实测：可用 6 个（`EnhancedSearch`/`WebSearch`/`VerticalSearch`/`TextGenerateImage`/`CodeInterpreter`/`VideoGenerate`）；真实但未开通 3 个（`WebParser`/`SpeechToText`/`QwenImage`）；语音合成服务码 60+ 猜测全 "不存在"，**只能从控制台 Harness 卡片拿**。

列工具（走 MCP 协议，不需要 console 登录）：`bl mcp tools --server <code> --output json`。

## 4. 坑表（逐条本轮踩到）

| 坑 | 表现 | 处置 |
|---|---|---|
| `bl mcp connect --agent zcode` HTTP 404 | 该命令先查服务详情 OpenAPI，需 console 登录态；`endpoint: null` | 别绕这条路，按 §2 手写 `config.json`（文档「手动接入」同义） |
| `bl` 是 npm shell 垫片 | Python `subprocess(["bl", ...])` 报 `[WinError 2] 系统找不到指定的文件` | 用全路径 `<home>\AppData\Roaming\npm\bl.cmd`，或改走 curl 打 MCP 端点 |
| PowerShell 直读 bl 的 JSON | 中文变乱码 + `ConvertFrom-Json` 报"传入的对象无效"（GBK 控制台 + bl 尾部附加行） | 先重定向到文件，再用 Python `json.JSONDecoder().raw_decode()` 容错解析 |
| 中文参数给 `bl mcp call` | 经 Python `bl.cmd` 传参正常；Git Bash 里 curl `-d '中文'` 会被端上判乱码 | 中文一律 `--data-binary @file.json`（UTF-8 文件）或走 bl.cmd |
| 拿 `/models` 清单判定模型下线 | `qwen4-max-preview` 已从 23 项清单消失，但实际调用 **HTTP 200 正常返回** | 清单 ≠ 可调用集合；判下线必须真实发一次请求（反向验证） |
| 拿 `personalModelIds` 判定 UI 可见性 | `qwen3.8-max` / `qwen3.8-flash` 不在 personalModelIds，却在 ListModels 里（模板 `qwen-token-plan-team-cn` 的 builtin 注入 + templateModelRules 提供档位） | 查宿主实际暴露一律用 `ListModels`，别手推配置文件 |
| 内置 WebSearch 在百炼模型下不可用 | 当前模型 `bailian-token-plan/auto` 报 `Current model does not support native WebSearch` | 搜索改走本 skill 的 `mcp__bailian-enhanced-search__search_pro`（免费额度），见 `decision-search-routing` |
| `bl auth login --console` 超时伪装成功 | 浏览器里没完成登录（或回调被拦），bl 打 `Console login timed out: no credentials were received from the browser`、**真实 exit 5**；若命令被 `\| tee` 管道吞掉，外层看到 exit 0 且日志只剩"Opened the login page" | 判成功只看硬指标：`~/.bailian/config.json` 出现 console token 字段 + `bl mcp list` 不再 404。取真实退出码用 `${PIPESTATUS[0]}`，别信管道后的 `$?` |
| HTTPS 页 → `http://127.0.0.1:<port>` 回调被拦 | 控制台是 https，回调打本机 http 端口，Edge/Chrome 的本地网络访问（Private Network Access）权限会静默拦截；bl 的 hint 也明说"Check the site's local network permission" | 三选一：①Edge 地址栏右侧/站点设置里允许该站"本地网络访问"后重试；②按 hint 用 `--no-browser` 拿链接改在 **Firefox** 打开；③让用户自己在控制台开通，绕过登录态 |
| **`bl` 自更新把 CLI 弄坏**（2026-12-08 实踩） | `bl config show` 报 `Auto-updating: 2.16.0 → 2.20.0 / Auto-update failed`；随后 `bl.cmd` **凭空消失**、目录里只剩 `.bl.cmd-<随机>` `.bl-t<随机>` 等临时名；直接 `node node_modules/bailian-cli/dist/bailian.mjs` 报 `Cannot find module '../core/util.js'`（undici 半解压） | 用镜像重装：`npm install -g bailian-cli@<目标版本> --registry=https://registry.npmmirror.com --no-audit --no-fund`（实测 34s 还原全部 6 个垫片）；装完 `bl --version` 复核。**别手动改临时名文件**，包体本身已残缺 |
| Git Bash 里 exec `bl.cmd` | `timeout: failed to run command '.../bl.cmd': No such file or directory`（Bash 不能直接 exec .cmd） | 用 Bash 垫片 `<home>\AppData\Roaming\npm\bl`（无扩展名那个），或 `cmd //c "C:\...\bl.cmd ..."`；`which bl` 指到哪个就用哪个 |
| 无 session 直接 `tools/list` | 想先看工具名再决定要不要配 | 百炼 MCP **不返回 `Mcp-Session-Id`**，`initialize` 后可直接无状态发 `tools/list`，不必先 `notifications/initialized` |

## 3b. 开通"真实但未开通"服务的三条路

`bl mcp activate` / `list` / `get` / `tool search` 都走控制台 OpenAPI，**必须有 console 登录态**（只有 API Key 一律 HTTP 404，`--dry-run` 也一样）。所以：

1. **登录态路线**（推荐，能顺带拿到额度与真码）：`bl auth login --console` → 浏览器完成登录 → `bl mcp activate --server WebParser,SpeechToText,QwenImage`（**先 `--dry-run` 看 risk 字段**；官方标注 "activation may incur charges"，属需用户确认的计费动作，禁止自动加 `--yes`）→ 再按 §2 写进 `config.json`。
2. **用户手动路线**：控制台 `我的订阅 → Harness 权益` 卡片点「立即开通」，把语音合成卡片的 MCP 地址抄回来，我只改本地配置。
3. **AK/SK 路线**：`bl auth login --open-api --access-key-id … --access-key-secret …`（密钥由用户自己在终端输入，不进对话）。
4. **token 导入路线**（浏览器回调彻底走不通时）：用户在已登录的控制台里取 raw access token，然后本机执行 `bl auth login --console --token-stdin --console-region cn-beijing`（从 stdin 读，不开浏览器、不监听端口）。


## 5. 工具→场景速查（接入后怎么用）

| 需求 | 用 | 备注 |
|---|---|---|
| 中文联网搜索/事实核查 | `mcp__bailian-enhanced-search__search_pro` | 支持 `category`（finance/law/medical/internet/tax/news_province/news_center）、`timeRange` |
| 泛知识/新闻/天气 | `mcp__bailian-web-search__bailian_web_search` | 轻量版 |
| 找地点/商户、医疗问答 | `mcp__bailian-vertical-search__poi_search` / `medical_search` | 地点类别用通用搜索 |
| 生图/改图/多图融合 | `mcp__bailian-image__bailian_image_gen` / `_edit` / `_fusion` | 20–50 张/月免费，image_url 需公网可访问 |
| 文生视频/图生视频 | `mcp__bailian-video__*`（submit → fetch_result 异步） | 无免费额度，88 折后付费，**动手前先报预计花费** |
| 跑代码验证（不占本机资源） | `mcp__bailian-code-interpreter__execute_code` | Python 3.10 沙箱，100–500 次/月 |

## 6. 收尾清单

1. `mcp/list`（独立 app-server）或本会话真实调用一次 → 确认 `connected` + 出结果。
2. 更新 `decision-search-routing` 路由矩阵（新增 harness 免费通道优先）。
3. 在 `skill-registry` 的「决策/搜索」域登记本 skill。
4. 按「及时上云」：`wkycloud publish-skill bailian-harness-mcp --domain 决策搜索 --with-assets`、`context save` 复盘、`output push` 配置片段。

## 7. 可复用脚本（assets/，改路径即用）

| 脚本 | 作用 | 用法 |
|---|---|---|
| `probe_mcp_codes.py` | 对候选服务码发 `initialize`，按响应文案分型输出 可用/真实未开通/不存在 | `python -I assets/probe_mcp_codes.py`（改 `CODES` 列表） |
| `write_zcode_harness_mcp.py` | 备份 + 把 6 个 server 写入 `~/.zcode/cli/config.json` 的 `mcp.servers`，写完回读逐字段核对 | `python -I assets/write_zcode_harness_mcp.py` |
| `verify_mcp_list.mjs` | 起独立 `zcode.cjs app-server --stdio` 发 `mcp/list`，打印每个 server 的 state | `node assets/verify_mcp_list.mjs connect` |

