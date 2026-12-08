---
name: coding-plan-mcp
description: GLM Coding Plan 四大 MCP（网页读取/联网搜索/开源仓库/视觉理解）的验证状态、本地 vs MCP 场景路由、配置方法与踩坑。涉及网页抓取、联网搜索、GitHub 仓库分析、图片/视频理解任务时先读本 skill 决定用 MCP 还是本地方案。
---

# GLM Coding Plan MCP 使用手册（2026-09-22 全量实测）

## 一、四个 MCP 一览与验证状态

| MCP | 形态 | 工具 | 本机状态 | 验证结果 |
|---|---|---|---|---|
| 网页读取 web_reader | **内置**（服务端执行，无需配置） | `webReader` | ✅ 会话自动可用 | 多次调用成功；端点无凭据返回 code 1001 |
| 联网搜索 web_search_prime | **内置**（= 内置 WebSearch 工具的后端） | `webSearchPrime` | ✅ 会话自动可用 | 中文查询实测优秀（新浪/腾讯云/知乎均有） |
| 开源仓库 zread | 远程 http（需配置 Key） | `search_doc` / `get_repo_structure` / `read_file` | ✅ 已配置（2026-09-24） | 带鉴权 initialize 握手实测通过，返回 zread-server 0.0.1 |
| 视觉理解 vision | 本地 stdio（`npx @z_ai/mcp-server`） | 8 个：`ui_to_artifact` / `extract_text_from_screenshot` / `diagnose_error_screenshot` / `understand_technical_diagram` / `analyze_data_visualization` / `ui_diff_check` / `image_analysis` / `video_analysis` | ✅ 已配置（2026-09-24） | 带 Key 握手+tools/list 实测通过，zai-mcp-server 0.1.5，command 用 npx.cmd 绝对路径 |

远程端点统一为 `https://open.bigmodel.cn/api/mcp/<name>/mcp`（name ∈ `web_reader` / `web_search_prime` / `zread`），鉴权 `Authorization: Bearer <coding-plan Key>`，无凭据统一返回 `{"code":1001}`。备选 SSE 同路径 `/sse?Authorization=KEY`。

## 二、额度与计费（2026-09-24 官方文档核实）

MCP 调用与模型调用**共用套餐同一个积分池**，无独立的 MCP 次数包：

| 套餐 | 5 小时积分 | 每周积分 |
|---|---|---|
| Lite | 2,000 | 10,000 |
| Pro | 12,000 | 60,000 |
| Max | 28,000 | 140,000 |

- 刷新：5 小时积分动态刷新（请求消耗 5 小时后重置）；周积分自下单日起每 7 天刷新
- **MCP 计费公式：积分 = 调用次数 × Output 抵扣系数**。联网搜索 / 网页读取 / 开源仓库系数均为 **1.2 → 每次 MCP 调用仅扣 1.2 分**（Pro 的 5 小时池理论可调约 1 万次，MCP 几乎不构成额度压力）
- **vision MCP 例外**：不按次计费，走 GLM-5.3-Flash 模型 Token 计费（概览表标注「GLM-5.3-Flash（含视觉理解 MCP）」）
- 模型系数（÷10000）：GLM-5.3 = 6.9 / 1.7 / 24；GLM-5.3-Flash = 2.3 / 0.56 / 8（Input / Cached / Output）
- 时段优惠：非高峰时段**模型调用**按 50% 抵扣（高峰 = 周一至五 14:00–18:00；MCP 按次计费无此折扣）；2026 双节活动 9/25–10/7 全天按非高峰；夜间畅用 9/3–10/7 每日 23:00–09:00 ZCode 端 GLM-5.3-Flash 不限量
- 查消耗：总量看 bigmodel.cn/coding-plan/personal/usage；逐次调用次数/Token 看 财务-费用明细

## 三、自动调用路由表（核心规则）

### 网页读取
| 场景 | 首选 | 理由 |
|---|---|---|
| 公开文档/文章页取正文 | `webReader`（内置） | 服务端执行免本地网络干扰，返回干净 markdown+链接清单 |
| docs.bigmodel.cn 等暴露 `.md` 源的站点 | `curl` 直拉 `.md` | 实测 0.5s，比 webReader 快一个量级（文档索引在 `/llms.txt`） |
| localhost / 内网 / 带鉴权 API | `curl` / `WebFetch` | webReader 服务端够不到本地网络和登录态 |
| JS 渲染页 / 需交互 / 截图 | browser-use skill | 唯一有完整浏览器能力的路径 |

### 联网搜索
| 场景 | 首选 | 理由 |
|---|---|---|
| 一切搜索（尤其中文） | 内置 `WebSearch` | 后端即 webSearchPrime，勿用 curl 抓搜索引擎 |
| 英文技术内容补充 | exa MCP（用户级已配） | **实测常超时失败**（版本协商 5s 探测超时），失败即回退 WebSearch |
| 内置 WebSearch 不可用 / 脚本化搜索（管线、RAG、定时任务） | **Tavily `tvly` CLI / REST**（2026-11-21 已配） | key 落 `~/.tavily/config.json`（CLI 读）+ `<cred-dir>/tavily`（脚本读）；中文覆盖优（教育/政务站全命中），结果含 answer/follow_up/images；命令 `tvly search/extract/map/crawl/research`，REST `api.tavily.com`；已装 tavily-* skills ×6（tavily-search/research/sdk/entity/list/monitor，重启会话后可见） |
| 纯结构化 JSON 备用搜索 | **博查 `bocha_search.py`**（2026-11-21 已配） | `python -I C:\Users\WU\bin\bocha_search.py`，key 落 `<cred-dir>/bocha`；0.3s/次；**坑：site: 运算符无效、doc88 系文库站污染重、中文 query 必须 --query-file（argv 会 GBK 化）**——详见脚本头注释实测校准；"公众号 site: 检索"用途已被否定，改走 Tavily/WebSearch |

### 视觉理解
| 场景 | 首选 | 理由 |
|---|---|---|
| 单张图/截图理解 | `Read` 直接读图 | 会话模型原生多模态，零依赖零成本 |
| 批量纯文字 OCR | TurboOCR `:19527` | 本机常驻唯一 OCR API，**用前须确认已启动**（实测常没开） |
| 手写/表格/公式 | GLM-OCR（3.8G 本地） | 见 ocr 横评报告 |
| 视频理解 / UI diff / UI→代码 | vision MCP | Node 前置已就绪（2026-09-24），待配 Key 即可用；视频限 MP4/MOV/M4V ≤8M |
| 通用 VLM 兜底 | LM Studio `:1234` 启用 Qwen2.5-VL-7B | 模型已下载未启用，LM Studio 未启动时不可用 |

### 开源仓库
| 场景 | 首选 | 理由 |
|---|---|---|
| 初识一个库 / 查 issue·PR·贡献者 / 评估活跃度 | zread MCP（配置后） | 免 clone，带文档语义检索 |
| 深读源码 / 改代码 / 大规模检索 | `git clone`（gh-proxy，实测 20MB/s）+ 本地 grep | 行级精度和离线能力 MCP 给不了 |
| 只看单个文件 | `curl raw.githubusercontent.com` | 最快 |

## 四、配置方法（需 coding-plan Key）

Key 获取：个人版 bigmodel.cn/coding-plan/personal/overview 新建；团队版 Key 与平台其他 Key **不通用**。本机 Key 由桌面端加密存于 `~/.zcode/v2/credentials.json`，脚本无法提取。

在 `~/.zcode/cli/config.json` 的 `mcp.servers` 中追加（zcode 格式，注意是嵌套 `mcp.servers` 且 schema 严格无多余键）：

```json
"zread": {
  "type": "http",
  "url": "https://open.bigmodel.cn/api/mcp/zread/mcp",
  "headers": { "Authorization": "Bearer YOUR_CODING_PLAN_KEY" }
},
"vision": {
  "type": "stdio",
  "command": "npx",
  "args": ["-y", "@z_ai/mcp-server@latest"],
  "env": { "Z_AI_API_KEY": "YOUR_CODING_PLAN_KEY", "Z_AI_MODE": "ZHIPU" }
}
```

vision 前置（**2026-09-24 已满足**）：Node.js 已就绪——本机找到便携版 `I:\AI\files\node-v22.19.0-win-x64`（v22.19.0 + npm 10.9.3），已加入用户 PATH，`npx`/`npm` 新进程可解析，npm registry 连通（`@z_ai/mcp-server` latest=0.1.5 可拉取）。**剩余步骤只剩配置 Key**：在下方 vision 配置的 `Z_AI_API_KEY` 填入 coding-plan Key，重启 zcode（MCP 进程需读新 PATH + 新配置）。全盘搜索结论：无其他 Node 安装（无注册表卸载项、无 nodejs 官方目录、无 nvm/scoop），仅此一份便携版。

## 五、踩坑与限制

1. **内置 MCP 不出现在本地连接日志**：webReader/webSearchPrime 是服务端执行，`~/.zcode/cli/log/*.jsonl` 的 `mcp.server.connected` 里没有它们——别据此误判为未配置。
2. **webReader 够不到内网**：localhost/127.0.0.1/带鉴权页必须走本地 curl。
3. **exa 从本机网络不稳定**：5s 版本协商探测常超时，属上游网络问题，非配置错误。
4. **xiaohongshu MCP（localhost:18060）**：本地服务没起就报 fetch failed，属预期。
5. **团队套餐 Key 与个人 Key 不通用**，混用会鉴权失败。
6. **文档站有 `.md` 直拉通道**：docs.bigmodel.cn 每页 URL 加 `.md` 即得 markdown 源，索引在 `/llms.txt`——抓文档先看这个，比任何 MCP 都快。

## 六、快速自检命令

```bash
# 端点存活 + 鉴权强制（无凭据应返回 code 1001）
curl -sS -X POST https://open.bigmodel.cn/api/mcp/web_reader/mcp \
  -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"probe","version":"1.0"}}}'
# 本地依赖检查
node --version            # vision MCP 前提，2026-09-24 起可用（便携版 v22.19.0 已入 PATH）
curl -sS --max-time 3 http://127.0.0.1:19527/   # TurboOCR 是否启动
```
