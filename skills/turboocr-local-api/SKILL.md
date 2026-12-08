---
name: "turboocr-local-api"
description: "调用本机 TurboOCR 桌面版内嵌的 HTTP 接口做 OCR：健康探活、图片/PDF/二维码识别、?parser= 段落解析与 config.ini 调参。当需要本地 OCR 文字提取、批量识图、PDF 转文本，或用 curl/PowerShell/Python 以命令行方式程序化调用 TurboOCR 时使用。"
---

# TurboOCR 本地接口调用

## 核心事实：这个应用没有独立 CLI

`TurboOCR.exe` 是 Qt6 图形程序，**不解析任何命令行参数**——源码 `src/main.cpp` 里根本没有参数处理逻辑，
启动时只做了一件事：检查单实例锁，然后开窗口。

它对外唯一的程序化入口是**内嵌的 HTTP REST 服务**，随程序启动自动监听。

所以「用命令行调用 TurboOCR」的真实含义是：**用 HTTP 客户端（curl / PowerShell / Python）向本机端口发请求**。
不要去找 `TurboOCR.exe --input xxx` 这类用法，它不存在；也不要去伪造一个 CLI 包装。

| 项目 | 值 |
|------|-----|
| 默认基址 | `http://127.0.0.1:19527` |
| 应用目录 | `I:\AI\TurboOCR`（含 `TurboOCR.exe`、`config.ini`、`configs\OCR.yml`、`models\`） |
| 日志 | `<应用目录>\log\turboocr.log`（按天轮转，保留 3 天；该目录首次写日志时才创建） |
| 协议 | 请求体为**原始二进制**（不是 multipart 表单），`Content-Type: application/octet-stream` |
| 编码 | 响应 `Content-Type: application/json`，正文 UTF-8 |

> 版本说明：可执行文件内部自报版本为 `0.4.0`，而发布标签是 `v0.3.0`。两者不一致属正常，不必纠结。

---

## 第 1 步：确保服务在线（后台静默，不弹前台窗）

**首选直接跑本 skill 的脚本**，一次调用达到「进程活着 + 端口就绪 + 无任何可见窗口」：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<本skill目录>\scripts\ensure_turboocr_hidden.ps1"
# 成功输出 TURBOOCR_READY_HIDDEN；脚本幂等，任何时候可重复调用
```

要点（2026-10-18 实测）：
- `TurboOCR.exe` 是 Qt GUI 程序，`-WindowStyle Hidden` **会被无视**，窗口照样弹——脚本用 Win32 `ShowWindow(hwnd, SW_HIDE)` 兜底真隐藏，实测 `EnumWindows` 可见窗口归零、HTTP 服务照常。
- 窗口隐藏不影响 `/api/*` 服务；模型也不会因此重载。
- 想临时看 GUI：再跑一次 `TurboOCR.exe`（单实例消息会重新显示窗口），看完重跑脚本即可再次藏起来。
- 每次调用都会重新隐藏窗口——正好覆盖「重跑 exe 触发显示」的情况。

应用是**单实例**的。重复运行 `TurboOCR.exe` 不会开第二个进程，它只会向已运行的实例发一个「显示窗口」消息然后**立即以退出码 0 结束**。
这个特性正好可以当作幂等的「确保它在跑」用法。

```powershell
# 裸启动（会弹窗，不推荐；保留作对照）
$exe = 'I:\AI\TurboOCR\TurboOCR.exe'
if (-not (Get-Process TurboOCR -ErrorAction SilentlyContinue)) {
    Start-Process -FilePath $exe -WorkingDirectory 'I:\AI\TurboOCR'
}

# 轮询探活（首次启动要加载模型，等 10~30 秒属正常）
$ok = $false
foreach ($i in 1..30) {
    try {
        $r = Invoke-RestMethod -Uri 'http://127.0.0.1:19527/api/health' -TimeoutSec 3
        if ($r.status -eq 'ok') { $ok = $true; break }
    } catch { Start-Sleep -Milliseconds 1000 }
}
if (-not $ok) { Write-Error 'TurboOCR 服务未能就绪' }
```

`GET /api/health` 是唯一不需要请求体的端点，返回 `{"status":"ok"}`，适合做就绪探针。

**注意**：GPU 模式冷启动要初始化 CUDA 并加载模型，探活轮询要留足超时；不要只等一次就判定失败。

---

## 第 2 步：调用识别端点

四个路由，全部在同一个端口上：

| 方法 | 路径 | 作用 |
|------|------|------|
| GET | `/api/health` | 存活探测 |
| POST | `/api/ocr/image` | 识别单张图片 |
| POST | `/api/ocr/pdf` | 识别多页 PDF（逐页返回） |
| POST | `/api/ocr/qrcode` | 检测并解码二维码 |

### 三个真实可用的调用示例

**curl（Windows 自带 `curl.exe`）**

```powershell
$base = 'http://127.0.0.1:19527'
curl.exe -sS -X POST "$base/api/ocr/image" `
  -H "Content-Type: application/octet-stream" `
  --data-binary "@C:\path\to\scan.png"
```

`--data-binary "@文件"` 的 `@` 是关键，缺了它 curl 会把文件路径当成字符串正文发出去。

**PowerShell（`Invoke-RestMethod`，自动解析 JSON）**

```powershell
$base = 'http://127.0.0.1:19527'
$bytes = [System.IO.File]::ReadAllBytes('C:\path\to\scan.png')
$res = Invoke-RestMethod -Uri "$base/api/ocr/image" -Method Post `
  -ContentType 'application/octet-stream' -Body $bytes -TimeoutSec 300
$res.text          # 解析后的正文
$res.count         # 识别到的行数
$res.raw_text      # 未经过解析器的原始文本
```

必须用 `[System.IO.File]::ReadAllBytes()` 取 `byte[]`；用 `-InFile` 或字符串正文都会被服务端判为格式错误。

**Python（标准库，无第三方依赖）**

```python
import json, urllib.request

def ocr(image_path, parser=None, host="127.0.0.1", port=19527, timeout=300):
    url = f"http://{host}:{port}/api/ocr/image"
    if parser:
        url += f"?parser={parser}"
    with open(image_path, "rb") as f:
        body = f.read()
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/octet-stream")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

print(ocr(r"C:\path\to\scan.png")["text"])
```

---

## 响应结构

### 图片 / `/api/ocr/image`

```json
{
  "count": 3,
  "items": [
    { "box": [51, 46, 941, 104], "score": 0.9900500178337097, "text": "第一行文字" }
  ],
  "parser": "single_para",
  "raw_text": "第一行文字\n第二行文字",
  "text": "第一行文字第二行文字",
  "total_ms": 919.597
}
```

| 字段 | 含义 |
|------|------|
| `count` | 识别到的文本行数（等于 `items` 长度） |
| `items` | 逐行结果；`box` 为 `[x1, y1, x2, y2]` 像素坐标，`score` 为置信度 |
| `raw_text` | 引擎原始输出，**行间固定用单个 `\n`** |
| `text` | 经 `?parser=` 解析器重排后的正文，是通常要用的字段 |
| `parser` | 回显的解析器名（见下方「回显怪癖」） |
| `total_ms` | 本图耗时（毫秒，浮点） |

### PDF / `/api/ocr/pdf`

返回按页组织的数组，**没有顶层 `count`**：

```json
{
  "total_pages": 3,
  "pages": [
    {
      "page": 0,
      "items": [ { "box": [69, 71, 754, 163], "score": 0.9997, "text": "第一页标题" } ],
      "parser": "single_para",
      "raw_text": "第一页标题\n第二行",
      "text": "第一页标题第二行",
      "total_ms": 206.459
    }
  ]
}
```

| 字段 | 含义 |
|------|------|
| `total_pages` | 总页数 |
| `pages[].page` | 页码，**从 0 开始** |
| `pages[].items` | 该页逐行结果，结构同图片端点 |
| `pages[].total_ms` | 该页耗时 |

每页结果里**没有 `count` 字段**，需要行数请自行取 `len(items)`。
另外 PDF 每页会被重新渲染（短边补到 `MIN_SIDE = 1080` 并填白底）后再识别，所以坐标是渲染后的坐标，不是 PDF 原始坐标。

### 二维码 / `/api/ocr/qrcode`

```json
{ "count": 1, "qrcodes": [ "https://example.com" ] }
```

未检出二维码时返回 `{"count":0,"qrcodes":[]}`，这是**正常结果而非错误**。

---

## `?parser=` 解析器（图片端点支持）

```
POST /api/ocr/image?parser=multi_para
```

| 取值 | 行为 |
|------|------|
| `single_para` | 默认值。把整页视作一个段落，行间直接拼接 |
| `single_line` | 逐行处理（单行模式） |
| `single_none` | 单行且不重排 |
| `single_code` | 代码模式 |
| `multi_para` | 多段落。相近的行合并，段落之间以空行 `\n\n` 分隔 |
| `multi_line` | 多行模式 |
| `multi_none` | 多块且不重排 |
| `none` | 完全不做解析，`text` 等同于 `raw_text` |
| 其它任意值 | 静默回退为 `single_para`，**不报错** |

选择建议：正文/报告用 `multi_para` 能保住段落结构；需要逐行纯净文本用 `none`；表格、票据等依赖版式的内容直接读 `items` 的 `box` 自己排。

### 回显怪癖（重要）

响应里的 `parser` 字段**只可能是三个值之一**：`single_para`、`multi_para`、`none`。
它是一个三元表达式，并不是对你入参的原样回显。实测：

| 你请求的 `parser` | 响应回显 `parser` |
|-------------------|-------------------|
| `single_para` | `single_para` |
| `multi_para` | `multi_para` |
| `none` | `none` |
| `single_line` / `single_none` / `single_code` / `multi_line` | `none` |
| 任意非法值 | `single_para` |

PDF 端点更窄，每页的 `parser` 只会是 `single_para` 或 `none`（即使你传了 `multi_para`）。

**所以：不要用响应里的 `parser` 字段去判断服务端实际用了哪种解析器。** 要确认效果，请直接比对 `text` 与 `raw_text` 的差异。

`raw_text` 与 `text` 的区别（同一张图）：

- `raw_text`：`第一行\n第二行\n第三行`——行间固定单个 `\n`
- `text`（`multi_para`）：相邻行被合并，段间出现 `\n\n`
- `text`（`none`）：与 `raw_text` 完全一致

---

## 错误码

| HTTP | 响应体 | 触发条件 |
|------|--------|----------|
| 200 | 正常 JSON | 成功 |
| 400 | `{"error":"empty body"}` | 请求体长度为 0（图片、PDF、二维码三个端点都是这个响应） |
| 400 | `{"error":"failed to load PDF"}` | PDF 无法解析/已损坏 |
| 400 | — | 对 `/api/ocr/image` 用了 GET 等错误方法 |
| 404 | — | 路径不存在（注意路径是 `/api/ocr/image`，不是 `/api/image`） |
| 503 | `{"error":"engine not ready"}` | 模型尚未加载完成，稍后重试 |

**客户端自检清单**：请求体非空、`Content-Type: application/octet-stream`、方法为 POST、路径拼写正确。

---

## 配置：`config.ini`

全部行为由 `I:\AI\TurboOCR\config.ini` 控制，**在程序启动时读取一次**。
改完必须**重启应用**才生效（GUI 的「设置」页写的是同一个文件，效果等价）。

```ini
[common]
model_size=medium            ; tiny / small / medium
device=gpu                   ; gpu 或 cpu；GPU 不可用时程序会自动改回 cpu 并存盘
cpu_threads=8
enable_mkldnn=true
text_recognition_batch_size=6
text_det_thresh=0.3
text_det_box_thresh=0.2
text_det_unclip_ratio=2.0
text_rec_score_thresh=0.0

[http]
enabled=true                 ; false 则完全不监听端口，命令行调用不可用
port=19527
lan_access=false             ; false 只绑 127.0.0.1；true 绑 0.0.0.0（局域网可访问）

[hotkey]
screenshot=Ctrl+Q
```

调参要点：

- `enabled=false` 时端口根本不会打开，此时所有命令行调用都连不上——排查「连不上」先看这一项。
- `lan_access=true` 会把服务暴露到整个局域网，且接口**无任何鉴权**，仅在确有需要时开启。
- `model_size` 从 `medium` 降到 `small` / `tiny` 可显著提速，代价是精度下降；批量任务建议先用 `tiny` 跑通链路。
- 引擎级参数（`limit_side_len`、`use_doc_orientation_classify` 等）在 `configs\OCR.yml`，同样是启动时读取。

---

## 批量处理

没有批量端点，批量的正确做法是**客户端循环调用 `/api/ocr/image`**。
服务端串行处理，所以并发发请求不会更快，反而可能拖长单次耗时。

实用的批量约定：

- 单张图片超时给 **300 秒**；批量时整体超时按「张数 × 单张上限」估算。
- 引擎首次加载后的第一张图明显更慢（包含预热），做基准测试时应丢弃或单独标注第一张。
- 只把 `.png/.jpg/.jpeg/.bmp/.tiff/.tif` 交给图片端点；其它格式先转换。
- 单张失败不要中断整批，记录文件名 + 错误后继续。

---

## 排障

| 现象 | 原因与处理 |
|------|-----------|
| `Failed to connect ... port 19527`（curl 退出码 7） | 服务没启动，或 `config.ini` 里 `enabled=false`，或端口被改。先跑一次探活。 |
| 返回 503 `engine not ready` | 模型还在加载。等待后重试，别当成失败。 |
| 返回 400 `empty body` | 正文是空的。PowerShell 下常见于用字符串而非 `byte[]` 传体。 |
| 请求发出后连接被直接断开（curl 退出码 7、http 码 000） | 发了非图片/非 PDF 的垃圾字节时可能触发连接级失败。**换真图重试通常即可**，服务本身不会崩；客户端应把这种情况当作可重试错误，并优先在本地校验文件类型与大小。 |
| 中文乱码 | 响应是 UTF-8。PowerShell 里先 `[Console]::OutputEncoding = [Text.Encoding]::UTF8` 再打印。 |
| 改了 `device` / `model_size` / `port` 没反应 | 这些参数启动时读取，必须重启应用。 |
| 找不到日志 | `log\` 目录在首次写日志时才创建；没写过日志就是不存在。 |

---

## 相关文件

- `reference/api-contract.md`：逐字段的完整契约（含 `items` 各字段与解析器对照实测）。
- `scripts/ocr_client.py`：零依赖命令行客户端，支持健康检查、单图、PDF、二维码与目录批量。
- `scripts/ensure_turboocr_hidden.ps1`：后台静默确保脚本（幂等：确保进程+端口就绪，并把窗口藏掉；见第 1 步）。脚本必须纯 ASCII 注释——PS5.1 把无 BOM UTF-8 按 GBK 解析会直接报语法错。

## 边界

本 skill 只覆盖**本机服务的调用方式**。以下不在范围内：
启动参数的 CLI 化改造、服务端鉴权、GUI 自动化（热键截图、剪贴板取图、托盘菜单）、
以及 OCR 结果的语义后处理（纠错、翻译、结构化抽取）。
