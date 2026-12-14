---
name: question-bank-studio
description: 调用本地题库组卷软件 question-bank-studio（127.0.0.1:8317）：试卷 PDF/图片导入→自动 OCR 切题入库、题库 FTS/语义检索、教材挂载与章节取用、英语词块库与 44 知识点查询、试题篮组卷输出 DOCX。当需要录入题目、检索题库、查教材内容、查英语词块/知识点、组卷生成试卷 DOCX 时使用。
---

# question-bank-studio 本地题库组卷软件

## 前置：确保服务在线

```bash
# 探活；失败则让用户双击 I:\AI\files\question-bank-studio\启动题库.bat（或后台启动 uvicorn）
curl -s -m 3 http://127.0.0.1:8317/stats
```

三种调用方式（能力完全等价，按场景选）：
1. **MCP**（ZCode 已配置 `question-bank` MCP 时首选）：16 个工具原生调用
2. **REST**：`curl http://127.0.0.1:8317/...`，OpenAPI 文档 `http://127.0.0.1:8317/docs`，工作流总览 `/api/help`
3. **CLI**：`cd I:\AI\files\question-bank-studio && venv/Scripts/python.exe -m qbank <cmd>`（`help` 看全部）

⚠️ 中文 query 走 curl 时必须 `-G --data-urlencode`（Git Bash 下裸 URL 会被按 GBK 发出导致查不到）；用 Python 客户端则 `urllib.parse.quote`。

## 核心工作流

### 1. 试卷导入（自动 OCR + 切题）
```
POST /papers/import   multipart: file(PDF/图片), title, subject_id, max_pages(可限页)
```
- OCR 引擎自动链：TurboOCR(:19527，未启动会幂等自启) → PaddleOCR 回落
- 返回 `questions_inserted`（入库题数）、`low_confidence`（切分置信度<0.6 的题数）
- **切分规则只认编号试卷**（`1.`/`1、` 小题号 + `一、选择题` 大题头）；词块整理表/无编号文档会正确返回 0 题（宁漏勿误），此类内容改用 `POST /questions` 手工录题
- 试卷答案页残留块通常落在低置信题里

### 2. Agent 复核（低置信题目）
```
GET /questions?low_confidence=1&limit=20   → 每题带 page_image 路径 + crop_box 坐标
```
- 用 Read 看原图（crop_box 为页面像素坐标），判定后：
  - 是题目但字段错 → `PATCH /questions/{id}` 修 qtype/stem/answer/options
  - 不是题目（答案行/版面噪声）→ `DELETE /questions/{id}`

### 3. 检索
- 关键词：`GET /questions?q=交际` （FTS+LIKE，中文短语OK）
- **语义**：`GET /questions?q=找考抛物线顶点的题&semantic=1`（bge-small-zh 向量）
- 新入库题目补向量：`POST /reembed`（导入后调一次）
- 按筛选：`?qtype=选择题&subject_id=3&chapter_id=5`

### 4. 教材管理
```
POST /textbooks   multipart: file(PDF/图片自动OCR, txt/md直读), title, subject_id, grade
GET  /textbooks/{id}/chapters          → 章节树
GET  /textbooks/{id}/chapters?chapter_id=N → 某章全文（出题素材）
GET  /textbooks/search?q=教学目标       → 全文检索带片段
```
- 目录不规整导致章节树差时：`POST /textbooks/{id}/chapters` {title, parent_id, seq, content} 手工/Agent 精修

### 5. 组卷
```
POST /basket  {question_id, score}   → 加入试题篮（score=分值，0=用默认）
POST /compose {title, mode: student|answers|both}  → DOCX 到 output\
GET  /compose/files  列出历史组卷；GET /download?path= 下载
```
- 输出自动按题型分节（选择题→判断题→…固定顺序），docxtpl 模板在 `templates/exam_tpl.docx`，用户可自行用 Word 改版式（删掉后重启会自动重建默认模板）

### 6. 英语知识库（已内置导入）
- `GET /chunks?q=take&category=root` 词块库 628 条（chunk 500 / writing 100 / root 20 / theme 8）
- `GET /knowledge-points` 44 知识点（7 分类+前后置学习路径），出《英语教学法教程》题时先查此表定考点

## 本机事实
- 代码：`I:\AI\files\question-bank-studio\`；DB：`data/qbank.db`（SQLite+FTS5+sqlite-vec）
- 端口 8317；embedding 首次运行已下载（bge-small-zh-v1.5, 512 维, fastembed/ONNX）
- 教材已挂载：《英语教学设计（第3版 OCR）》（28 章）；试卷源文件在 `data/papers/paper_N/`
- 已知坑：mcp 2.x 已把 FastMCP 更名 MCPServer（mcp_server.py 已做兼容导入）；Windows 下 mkstemp 句柄必须 os.close 否则 unlink 报 WinError 32

## 答案/解析补全工作流（题库数据质量）

**现状口径**：入库 2294 题，答案+解析齐全 1823（79%）；双缺约 313 为评分细则/解答页长尾碎片，有解析无答案 113 为计算题（需 Agent 做题）。

**工具链（项目根目录）**：
- `reharvest.py [卷名...]`：从已存全文流按题号重切对齐，补 answer/analysis/stem（幂等，只填空）
- `rebuild.py [--dry]`：整卷重建——同题号合并（正文块出题干+答案页块出答案解析）、排除讲解文档与答案页碎片，替换全卷题目。改切分规则后用它
- 队列：`GET /questions?missing=answer|analysis|either`（MCP search_questions 加 missing 参数）

**Agent 做题补全流程**（对 missing 队列逐题）：
1. `GET /questions/{id}` 读题干+选项；需要看图时打开原 PDF：`papers.file_path`（data/uploads/ 下的副本）+ `page_no` 定位页
2. 自己解题，写 `answer`（选择/判断题给选项字母）+ `analysis`（3-6 句推导：物理规律→方程→结果）
3. `PATCH /questions/{id}` 回写；同时把 qtype 从"未知"修正
4. 每完成一批跑 `POST /reembed` 补向量
5. 无法确定/题干残缺的题：删（DELETE）或留着标注，勿编答案

**切分规则要点**（改 segment.py 后跑 rebuild.py 生效）：
- NUM_PAT 要求题号带 、.． 分隔符且分隔符后非数字（防 "8.4m" 行首小数误切、"（1分）" 评分标注）
- 真题卷答案页无【答案】标签时靠"同题号合并"：字母开头的答案页块抽 answer 字母

## 错题本（2026-10-04 新增）

- `POST /wrongbook` {question_id, reason?} 加入｜`DELETE /wrongbook/{question_id}` 移出｜`GET /wrongbook` 列表（含来源/错因）
- `POST /wrongbook/export` {title?, with_answers?} → 按来源试卷分组导出 DOCX（题目+选项分行+答案+解析+错因）
- UI 页签「错题本」；题库页每题有「＋错题本」按钮

## 组卷网(zujuan.xkw.com)解析增强工作流

会员态(优享,2026-11-04到期,50次组卷/月)已登录于 ZCode 内置浏览器。**铁律：详情页/试卷页永远不显示答案解析（服务端不下发，会员一样）——唯一获取通道是"组卷→下载 DOCX"。**

三条路径按序使用：
1. **云端试题篮**（题目级）：Agent 浏览器打开 zujuan 题/卷 → 点「加入试题篮」→ 验证 `.quest-basket-nav` 计数增长 → 用户手动去组卷下载（滑块验证码必须用户拖）。单题详情 URL=`/11q{id}.html`，整卷=`/11p{id}.html`
2. **下载 DOCX 回填**：用户把下载的组卷网 DOCX 放任意路径 → `venv/Scripts/python.exe zujuan_docx_enrich.py <docx> [--apply]`。解析器提取题干/选项/卷尾答案表/【分析】【详解】→ 按题干指纹匹配本地缺答案题 → 回填 answer/analysis。先跑 inspect 看匹配数再 --apply
3. **开放平台 API**（正解，待申请）：open.xkw.com/apply 表单申请 → 签名鉴权调用。已探明匿名演示端点 `POST /doc/api/anon/qbm/questions/text-search`（文本搜题，返回相似题+完整答案解析 JSON，可作接入前概念验证）。申请后写 xkw_api.py 适配器接入导入管线

**已知边界**：组卷网公式=图片，DOCX 正文题干有公式空洞（解析文本完整）；下载的卷子直接存档可读，不必强行入本地库（除非匹配到本地题）。

## 桌面模式与安全边界（v1.1）

- `启动题库.bat` = pywebview 桌面窗口（desktop.py，单实例复用 8317 服务）；`浏览器模式.bat` = 传统模式
- 安全：上传文件名已清洗、300MB 上限；`/download` 白名单 output/ 下 docx/pdf/png；`/image` 白名单 data/papers 图片（Agent 复核低置信题看原图就用 `/image?path=<page_image>`）；SQLite WAL+每日备份(data/backup/ 留7份)；limit 钳制 1..500
- `DELETE /papers/{id}?with_questions=1` 删试卷（默认只删卷与页记录，=1 连题目一起删）
- 题目编辑：PATCH /questions/{id}（UI 每题有「编」按钮）

## v1.2 交互层修复（2026-10-04）

- **根因教训**：向 index.html 注入 JS 时，heredoc 里的 `
` 会被 shell 转义成真实换行 → 字符串跨行 → 整个 `<script>` 块 SyntaxError → 全界面按钮无反应且静默（无 error 事件）。注入 JS 后必须用 node --check 校验（本机 node 在 <data-drive>:/AI/files/node-v22.19.0-win-x64/node.exe）
- pywebview 的 WebView2 里原生 prompt()/confirm() 不可用 → 已全部替换为自建模态框（uiPrompt/uiConfirm/uiAlert，Promise 化，#modal DOM）
- 桌面集成：window.pywebview.api 提供 open_output（打开 output 文件夹）/open_url（系统浏览器开外链，白名单 127.0.0.1:8317 与 https）/reveal_file（explorer 定位 output 内文件）
- CSRF 加固：app 层中间件校验 Host 必须 127.0.0.1:8317，非 GET 请求跨源 Origin 拒绝（403）——浏览器模式防 drive-by 写操作
- UI 改动后回归顺序：node --check → 内置浏览器 reload → 点按钮看模态/toast → 检查 #hdr-stats 初始化
