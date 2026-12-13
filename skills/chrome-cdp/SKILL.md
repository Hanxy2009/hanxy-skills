---
name: "chrome-cdp"
description: "Controls Chrome via CDP to list/open tabs and run JS for web research. Invoke when user asks to use the browser/Chrome, open a link, read page content with login state, or when bb-browser/extension tools fail. Trigger on 浏览器/chrome搜索/打开链接/调研网页."
---

# Chrome CDP 浏览器控制

通过 Chrome DevTools Protocol (CDP) 控制本机 Chrome：列出标签页、打开网址、在页面里执行 JS 抓取内容。复用用户已登录的会话（淘宝/京东/微博等），适合需要登录态的网页调研。

## 前置条件

浏览器必须以远程调试端口启动。若 `tabs` 命令连不上（连接被拒绝），先启动：

```powershell
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222 ^
  --remote-allow-origins=* --user-data-dir="<独立目录>"
```

- **必须带 `--user-data-dir` 指定非默认目录**：Chrome/Edge 111+ 出于安全拒绝在默认 profile 上开调试端口（报
  `DevTools remote debugging requires a non-default data directory`）。
- **必须带 `--remote-allow-origins=*`**（或实际 Origin）：否则页面级 WebSocket 握手被拒，`cdp.py` 报 `handshake EOF`。
- 若浏览器已在运行但未带调试端口，需先关闭所有进程再重启，否则参数无效。
- 验证端口：`tabs` 命令能返回标签页列表即成功。

## ⚠️ Git Bash 必加的开关（2026-11-08 实测）

`/devtools/page/<id>` 这种以斜杠开头的参数会被 MSYS 的路径转换改写成
`C:/Program Files/Git/devtools/page/<id>`，表现为 **`RuntimeError: handshake EOF`**（看起来像浏览器拒绝，其实是路径错了）。

```bash
export MSYS_NO_PATHCONV=1     # 或在每条命令前加
py -3 "<skill目录>\cdp.py" evalfile "/devtools/page/<id>" "<js文件>"
```

排查技巧：`py -3 -c "import sys; print(sys.argv[1])" "/devtools/page/x"`，若打印出 `C:/Program Files/Git/...` 就是这个坑。

## 扩展命令（cdp.py 未内置时）

`cdp.py` 只有 tabs/open/close/eval。需要 `Page.reload`、`Page.bringToFront`、`Network.getCookies`、
`Network.clearBrowserCookies` 时，直接复用它的 WS 类发任意 CDP 方法：

```python
import sys, json
sys.path.insert(0, r"<home>\.zcode\skills\chrome-cdp")
from cdp import WS
ws = WS("127.0.0.1", 9222, "/devtools/page/<id>")
ws.send_text(json.dumps({"id": 1, "method": "Page.reload", "params": {"ignoreCache": True}}))
print(json.loads(ws.recv_message(10)))
```

- `Page.bringToFront` 把标签页切到前台（computer-use 截图前必做，否则截到的是别的标签）。
- `Network.getCookies` 导出登录态给 curl 复用（注意：httpOnly cookie 只有走 CDP 才拿得到，`document.cookie` 拿不到）。
- `Network.clearBrowserCookies` 清全量 cookie（会作废当前登录会话，慎用）。

## 内部页面（edge://、chrome://）不能 eval

`edge://extensions/...` 等内部页面里 `Runtime.evaluate` 返回空/受限（`document.body.innerText` 都是空）。
这类页面**只能用截图 + computer-use 视觉操作**（例如勾选「允许用户脚本」开关）。

## 核心工具

本 skill 目录内的 `cdp.py`（纯 Python 零依赖 CDP 客户端）。**必须用 `py -3` 调用，禁止直接用 `python`**（Windows 商店占位符会被沙箱拦截，exit 9009）。

```powershell
py -3 "<skill目录>\cdp.py" tabs
py -3 "<skill目录>\cdp.py" open "https://example.com"
py -3 "<skill目录>\cdp.py" close <tabId>
py -3 "<skill目录>\cdp.py" eval "<wsPath>" "<js表达式>"
py -3 "<skill目录>\cdp.py" evalfile "<wsPath>" "<js文件路径>"
```

- `tabs` 输出格式：`tabId | 标题 | URL`。记录目标页的 `tabId`。
- `eval`/`evalfile` 的 `wsPath` 固定格式：`/devtools/page/<tabId>`。
- `open` 返回新 tab 的 JSON（含 id），等 2~5 秒让页面加载完成再 eval。

## JS 写法规范（重要踩坑点）

1. **含空格或引号的 JS 会被命令层拆参/剥引号**，导致 `SyntaxError`。解决：把 JS 写入临时文件（如 `_js1.txt`），用 `evalfile` 执行，完成后删除临时文件。这是最可靠的方式，**优先使用 evalfile**。
2. eval 表达式返回值用 `JSON.stringify({...})` 打包，方便解析。
3. 抓页面文本模板：

```javascript
JSON.stringify({
  title: document.title,
  desc: (document.querySelector("meta[name=description]")||{}).content||"",
  body: (document.body.innerText||"").slice(0, 2000)
})
```

4. SPA 页面（淘宝/京东商品页）需等渲染完成；拿不到内容就等几秒重试。
5. 大文本用 `.slice(0, N)` 截断，避免输出爆炸。

## 典型工作流

1. `tabs` → 确认 Chrome 在线、找到/记录 tabId
2. `open` 目标 URL → 拿到新 tabId
3. 等待加载 → `evalfile` 提取标题/正文/商品参数
4. 需要登录的站点（淘宝/京东）会跳登录页 → 让用户扫码登录后重新 eval
5. 任务结束删除临时 JS 文件

## 已知问题与规避

| 问题 | 规避方法 |
|---|---|
| `python` 命令 exit 9009（沙箱/商店占位符） | 用 `py -3` |
| `DevTools remote debugging requires a non-default data directory` | 加 `--user-data-dir="<独立目录>"` |
| 页面 WS `handshake EOF` | ①Git Bash 路径改写 → `MSYS_NO_PATHCONV=1`；②缺 `--remote-allow-origins=*` |
| `edge://` / `chrome://` 页面 eval 返回空 | 内部页面禁用注入，改截图 + computer-use |
| `Page.reload` 后读到旧 DOM | 用 `ignoreCache:true` 且等 8~15 秒（SPA 应用渲染慢） |
| `/json/close/<id>` 返回非 JSON 报错 | 标签实际已关，重新 `tabs` 确认即可 |
| PowerShell ClientWebSocket eval 收不到响应（EVAL_ERROR: Array cannot be null） | 不用 PS WebSocket，用本 skill 的 cdp.py |
| eval 参数含空格/引号被拆 | 用 evalfile 从文件读 JS |
| `/json/new` 用 GET 报错 | cdp.py 已内置 PUT 方法 |
| 京东搜索跳登录墙 | 改用当当/孔夫子等无需登录的站点，或浏览器内手动登录 |
| 淘宝未登录跳登录页 | 打开链接后请用户扫码，登录态会保持到后续请求 |
