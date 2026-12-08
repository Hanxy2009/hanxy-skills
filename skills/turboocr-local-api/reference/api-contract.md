# TurboOCR 本地接口完整契约

本文件是 `SKILL.md` 的展开版，字段级细节以实测为准。所有示例中的文本均为占位符。

## 传输层

| 项目 | 值 |
|------|-----|
| 基址 | `http://127.0.0.1:19527`（`lan_access=true` 时为 `0.0.0.0:19527`） |
| 服务实现 | Qt `QHttpServer`，底层 `QTcpServer` 监听 |
| 请求体 | 原始二进制字节流，**不是** multipart/form-data |
| 请求头 | `Content-Type: application/octet-stream` |
| 响应头 | `Content-Type: application/json`，正文 UTF-8 |
| 鉴权 | 无。任何能访问该端口的进程都可调用 |
| 并发 | 服务端串行处理，无批量端点 |

不支持 HTTPS、不支持认证、不支持压缩。

## 路由表

```
GET  /api/health
POST /api/ocr/image      [?parser=<name>]
POST /api/ocr/pdf
POST /api/ocr/qrcode
```

---

## GET /api/health

无请求体。响应：

```json
{ "status": "ok" }
```

只要进程在且模型加载完毕就返回 200。这是唯一可安全高频轮询的端点，适合做就绪探针。

---

## POST /api/ocr/image

查询参数（可选）：

| 参数 | 取值 | 默认 |
|------|------|------|
| `parser` | `none` / `single_para` / `single_line` / `single_none` / `single_code` / `multi_para` / `multi_line` / `multi_none` | `single_para` |

解析规则：参数缺失 → `single_para`；取值非法 → **静默回退 `single_para`**（不返回错误）。

响应顶层字段：

| 字段 | 类型 | 说明 |
|------|------|------|
| `count` | int | 识别到的文本行数，等于 `items` 数组长度 |
| `items` | array | 逐行识别结果 |
| `parser` | string | 解析器回显，**只有 `single_para` / `multi_para` / `none` 三种可能** |
| `raw_text` | string | 引擎原始文本，行间固定单个 `\n` |
| `text` | string | 经解析器重排后的正文 |
| `total_ms` | float | 本次识别总耗时（毫秒） |

`items[i]` 字段：

| 字段 | 类型 | 说明 |
|------|------|------|
| `box` | int[4] | `[x1, y1, x2, y2]` 像素坐标，左上为原点 |
| `score` | float | 置信度，0~1 |
| `text` | string | 该行文本 |

实测样例（占位内容）：

```json
{
  "count": 3,
  "items": [
    { "box": [51, 46, 941, 104], "score": 0.9900500178337097, "text": "第一行文字" },
    { "box": [53, 187, 865, 237], "score": 0.9999816417694092, "text": "第二行文字" },
    { "box": [52, 323, 866, 373], "score": 0.9999112486839294, "text": "第三行文字" }
  ],
  "parser": "single_para",
  "raw_text": "第一行文字\n第二行文字\n第三行文字",
  "text": "第一行文字第二行文字\n\n第三行文字",
  "total_ms": 919.597
}
```

### parser 回显对照（实测）

| 请求 `parser` | 响应 `parser` | `text` 与 `raw_text` 关系 |
|---------------|---------------|---------------------------|
| `single_para` | `single_para` | 行被拼接，无分隔 |
| `multi_para` | `multi_para` | 相邻行合并，段落之间 `\n\n` |
| `none` | `none` | **完全一致** |
| `single_line` | `none` | — |
| `single_none` | `none` | — |
| `single_code` | `none` | — |
| `multi_line` | `none` | — |
| 非法值（如 `bogus`） | `single_para` | 同默认行为 |

结论：`parser` 字段是三元表达式的结果，**不可用于判断服务端真实使用的解析器**。
要验证解析效果，只能比对 `text` 与 `raw_text`。

### 支持的图片格式

`.png` / `.jpg` / `.jpeg` / `.bmp` / `.tiff` / `.tif`（依赖 Qt `imageformats` 插件，随发行包一起提供）。

---

## POST /api/ocr/pdf

无查询参数（`parser` 对 PDF 端点的影响被削弱，见下）。

响应顶层字段：

| 字段 | 类型 | 说明 |
|------|------|------|
| `total_pages` | int | 总页数 |
| `pages` | array | 逐页结果，按下标顺序 |

**顶层没有 `count` 字段。**

`pages[i]` 字段：

| 字段 | 类型 | 说明 |
|------|------|------|
| `page` | int | 页码，**从 0 开始** |
| `items` | array | 该页逐行结果，结构同图片端点的 `items` |
| `parser` | string | 每页只可能回显 `single_para` 或 `none` |
| `raw_text` | string | 该页原始文本 |
| `text` | string | 该页解析后正文 |
| `total_ms` | float | 该页耗时 |

**该页没有 `count` 字段**，需要行数请取 `len(pages[i]["items"])`。

实测样例（截断）：

```json
{
  "total_pages": 3,
  "pages": [
    {
      "page": 0,
      "items": [ { "box": [69, 71, 754, 163], "score": 0.9997431635856628, "text": "第一页标题" } ],
      "parser": "single_para",
      "raw_text": "第一页标题\n第二行",
      "text": "第一页标题第二行",
      "total_ms": 206.459
    }
  ]
}
```

### 渲染说明

PDF 不是直接解码识别，而是**逐页重新渲染成位图**再送入 OCR：

- 短边被放大到 `MIN_SIDE = 1080`；
- 每页绘制到一张**白底** `Format_RGB888` 图像上（规避预乘 alpha 导致整页变黑的问题）；
- 临时 PNG 落在应用目录下的 `_pdf_tmp\`，识别完成后删除。

因此 `box` 坐标属于**渲染后位图**的坐标系，与 PDF 原始矢量坐标存在缩放关系，不能直接当作 PDF 坐标使用。
需要原始坐标时应自行按渲染倍率换算。

---

## POST /api/ocr/qrcode

无查询参数。响应：

| 字段 | 类型 | 说明 |
|------|------|------|
| `count` | int | 检出的二维码数量 |
| `qrcodes` | string[] | 解码出的内容字符串 |

未检出时返回：

```json
{ "count": 0, "qrcodes": [] }
```

这是**正常结果**，HTTP 仍为 200，不要当作错误处理。

---

## 错误响应

| HTTP | 响应体 | 触发条件 |
|------|--------|----------|
| 400 | `{"error":"empty body"}` | 请求体长度为 0 |
| 400 | `{"error":"failed to load PDF"}` | PDF 无法解析或已损坏 |
| 400 | 空 | 对 OCR 路由使用了非 POST 方法 |
| 404 | 空 | 路径不存在 |
| 503 | `{"error":"engine not ready"}` | 模型尚未加载完成 |

### 实测错误矩阵

| 请求 | 结果 |
|------|------|
| `POST /api/ocr/image`，体为空 | 400 `{"error":"empty body"}` |
| `POST /api/ocr/qrcode`，体为空 | 400 `{"error":"empty body"}` |
| `POST /api/ocr/pdf`，体为空 | 400 `{"error":"empty body"}` |
| `GET /api/ocr/image` | 400 |
| `GET /api/nope` | 404 |

### 关于连接级失败

发送**非图片、非 PDF 的随机字节**时，观测到连接被直接断开（curl 退出码 7，`%{http_code}` 为 `000`），
而不是返回一个干净的错误码。

服务进程在此之后**依然存活**，紧接着的请求正常响应，说明这是单次连接被丢弃而非常规崩溃。

客户端应对策略：

1. 发出请求前在本地校验文件后缀、magic bytes 和体积，避免把垃圾字节送到端点；
2. 把「连接被断开」归类为**可重试错误**，而不是解析错误；
3. 重试仍失败时，换一张确认有效的图片验证服务是否健康（`GET /api/health`）。

---

## 生命周期与临时文件

| 项目 | 说明 |
|------|------|
| 单实例 | `QSharedMemory("TurboOCR_SingleInstance_v1")` + `QLocalServer("TurboOCR_LocalServer")` |
| 重复启动 | 向已运行实例发送 `"show"` 后**立即退出，退出码 0** |
| 日志 | `<应用目录>\log\turboocr.log`，按天轮转，保留 3 天 |
| PDF 临时目录 | `<应用目录>\_pdf_tmp\`，启动时与退出时清理 |
| 截图临时文件 | `<应用目录>\_snapshot_tmp.png` |
| 剪贴板临时文件 | `<应用目录>\_clipboard_tmp.png` |
| 绑定地址 | `lan_access=false` → `127.0.0.1`；`true` → `0.0.0.0` |
| 服务启停 | 仅在启动时按 `[http] enabled` 决定是否监听；运行中无法通过接口开关 |

启动逻辑要点：若检测到 GPU 在当前环境不可用，程序会**自动把 `device` 改写为 `cpu` 并保存回 `config.ini`**。
所以 `config.ini` 里写的 `device=gpu` 未必代表实际运行在 GPU 上，排查性能问题时以运行日志为准。

---

## 配置项速查

`[common]`

| 键 | 取值 | 说明 |
|----|------|------|
| `model_size` | `tiny` / `small` / `medium` | 模型规格，越大越准越慢 |
| `device` | `gpu` / `cpu` | GPU 不可用时会被自动改写为 `cpu` |
| `cpu_threads` | int | CPU 推理线程数 |
| `enable_mkldnn` | bool | 启用 MKL-DNN 加速 |
| `mkldnn_cache_capacity` | int | MKL-DNN 缓存容量 |
| `text_recognition_batch_size` | int | 识别批大小 |
| `text_det_thresh` | float | 文本检测阈值 |
| `text_det_box_thresh` | float | 检测框阈值 |
| `text_det_unclip_ratio` | float | 检测框外扩比例 |
| `text_rec_score_thresh` | float | 识别分数过滤阈值 |

`[http]`

| 键 | 取值 | 说明 |
|----|------|------|
| `enabled` | bool | **false 则完全不监听端口**，命令行调用全部失效 |
| `port` | int | 默认 `19527` |
| `lan_access` | bool | true 时绑定 `0.0.0.0`，接口无鉴权，谨慎开启 |

`[hotkey]`

| 键 | 取值 | 说明 |
|----|------|------|
| `screenshot` | 组合键 | 全局截图热键，默认 `Ctrl+Q` |
| `enabled` | bool | 是否启用热键 |
| `background_mode` | bool | 后台模式 |

**所有配置在程序启动时读取一次，修改后必须重启应用。** GUI「设置」页写的是同一个文件。

引擎级参数（`limit_side_len`、`limit_type`、`use_doc_orientation_classify`、`use_doc_unwarping`、
`use_textline_orientation`、`text_type` 等）位于 `<应用目录>\configs\OCR.yml`，同样是启动时读取。
`text_det_*` / `text_rec_*` 在 `config.ini` 与 `OCR.yml` 中各有一份，排查时两处都要看。
