---
name: exam-layout-compact
description: 试卷/答案/解析成册排版管线（A快速保真=PDF矢量条带重排+docx参数重排；B结构化重排=MinerU→Typst；§10-§12 深度排版=金考卷解析格式/必刷题三栏格式/双栏A4黑白打印/学生版），公式保真/选项智能并排/演算空白，逐公式编译预检替代视觉试错。触发词：金考卷解析格式、必刷题格式（三栏/学生版）、双栏A4黑白打印压缩版面、抄格式不抄内容、深度排版、解析合订本、紧凑省纸。入口路由见 print-layout-router。
metadata:
  type: project
---

# 试卷版面重排双路由管线（2026-10-10 v1 交付 5 实例全过；v2 结构化路线同日打通）

任务形态：把稀疏排版的 A4 试卷/答案重排为版面最大化的紧凑 A4。

## 路由决策树

1. **盘点**：PyMuPDF 测页面尺寸+文字层字符数+暗像素投影填充率。
2. **路线 A【快速保真，默认】**：文字型 PDF → `pdf_reflow.py`（矢量条带重排，公式 100% 保真，零 token，压缩 20-26%）；Word → `docx_compact.py`（边距/行距参数级）。
3. **路线 B【结构化重排，深度压缩/题库沉淀】**：PDF → `mineru parse`（公式→LaTeX）→ `typst/md2questions.py`（切题）→ `typst/exam_formulas.py`（LaTeX→Typst，93% 自动转换率）→ `typst/build_main.py` → `typst/exam-template.typ` → A4 PDF（实测 5 页→2 页，密度 4 倍）。**有 5-10% 上游丢失/误识风险，产出必须过校对（bad_formulas.txt 清单）**。
4. **A3/扫描件 → OCR 分支**：走 [[scanned-worksheet-retype]]。

## 资产位置（I:\AI\files\试卷排版\）

- `pdf_reflow.py` v5（条带重排引擎）/ `docx_compact.py` / `typst/`（模板+三段式链路）/ `调研报告-Agents文档工具融合.md`
- Typst 0.15.1：`tools/typst-x86_64-pc-windows-msvc/typst.exe`（单二进制）
- MinerU 4.0.11：pip 装；`mineru server start` 前须 `mineru-models-download --tier standard -s modelscope` 且 `config set parse_server.local.mode managed`（默认 disabled 会报 No engine）；CLI 在 `~/AppData/Roaming/Python/Python311/Scripts`；flash 档纯文本不含公式，公式必须 standard 档

## 路线 A 踩坑表（5 轮验收换来）

- **固定页眉裁切线必翻车**（正文从 y≈50 起被切）→ 跨页重复性自适应检测（≥70% 页顶同位±4pt 且 h<16 才判页眉）
- **MIN_H 误杀短行**（11pt 字墨迹仅 10.6pt）→ 删除一切条带丢弃规则
- **条带 clip 贴字形边缘切字** → 上下外扩 3pt；外扩空白区装箱时可减 2*PAD 找回空间
- **虚线/浅色图形投影漏检腰斩插图** → get_drawings+get_image_info bbox 聚类（≤15pt 间距、簇高≥30pt）强制标内容行
- **图块绑定**：h≥60 条带与前面文字条带绑成不可分单元，防题干孤悬页尾
- **docx 行距反放大**：先查 Normal 样式现状，答案卷直接 line=1.0/space_after=0（34→25 页）

## 路线 B 踩坑表（LaTeX→Typst 深坑，均已固化进 exam_formulas.py v2）

1. **Typst 0.13+ 移除 eval()** → JSON 数据由 build_main.py 组装成 markup 字面量（模板只收 content）
2. **多字母标识符=unknown variable**（ABC/PM/xln 全报错）→ 转换器产出符号名白名单占位 + 剩余字母串拆单字母 + 函数粘连分割（xlnx→x ln x）
3. **符号名体系不同**：`\infty`→`oo`（不是 infty！）、`\sum`→`limits(sum)`、`\cap`→`inter`、`\vec`→`arrow`、`\triangle`→`triangle`…（映射表见 exam_formulas.py OPS/GREEK）
4. **cases/aligned 行内逗号**会被当参数分隔符 → 顶层逗号转义 `\,`；`&` 对齐符须删除
5. **`\left(...\right]` 混配对** → 配对映射统一成普通定界符；双下标 `a_{_{n}}` 需剥内层防双重包装
6. **pandoc typst writer 不成熟**（`\le`→非法 lt.eq），别用作公式桥
7. **逐公式编译预检**（_formula_ok：临时 .typ 调 typst.exe 编译验证）失败降级「〖公式待校对〗」占位——用编译器当验收器，替代视觉试错循环，这是降 token 的核心机制
8. MinerU 输出坑：中文数字是康熙部首（⼀≠一）须 NFKC 规范化；`$$...$$` display 公式须归一；短小选项内容会丢（结构化路线必须校对的根因）
9. **多字母符号名连体拆散**：主循环 `^{n}rac` 拼接成 `nfrac` 后整体不在白名单 → 被按字母拆散（f r a c）。正解=emit() 函数：out 尾字母 + 新 token 首字母时补空格；WHITELIST 必须覆盖**全部**产出符号名（连 `ln`、`limits`、`sum` 都不能漏——漏一个就拆一个）
10. **heredoc patch 大文件必静默失败**：bash heredoc 里 `\` 转义层数极易算错，replace 目标不匹配时 .replace() 不报错。教训：改多处代码一律 Read+Edit，不要 heredoc 字符串替换
11. **原卷文本层与公式互补但都不全**：公式丢失时 PDF 文本层同样缺失（公式是独立字体对象不是文本）→ md2questions `repair_from_pdf` 做「动词后直接标点」空缺检测，能回填纯文字则回填，不能则插「〖?〗」显式标记，绝不无声

## §10 双端排版规范（2026-11-22 新增，L5 椭圆全解析实战验证）

讲义/解析成品的**两种目标形态**，一次数据双端产出：

### 电脑端（打印版）
- A4 **双栏**、窄边：`@page{size:A4;margin:12mm 3mm 10mm}`（**必须用 @page margin，body padding 在 Chromium 打印模式续页不重复**——正文会顶到页边与盖章页眉压叠）
- 正文 9.5pt Noto Serif SC、行距 1.42、栏距 7mm + 0.4pt 分隔线；小节标题灰底条（#e8e8e8 黑白打印友好）；题号行/答案行 `break-after:avoid` 防孤悬
- 页眉/页码：**PyMuPDF 后处理盖章**（Chromium print-to-pdf 无 running header）：`page.insert_textbox(Rect(40,18,w-40,34), 页眉, fontname="china-s")` + 页脚页码
- 公式：**MathML（Presentation）经 Edge headless 渲染**——公式对象原子换行，无 LibreOffice 行内 OMML 撕裂问题

### 手机端（阅读版）【已停产 2026-11-25 用户决定，勿再生成】
- ~~A5 单栏、11.5pt、行距 1.6、边距 11/3/9mm；公式 MathML 12.5pt~~（历史参数留档，仅旧产物维护时参考）

### 公式管线（mathify 三件套，已验证）
1. **岛切分**：按中文标点/箭头切短段（≤48 字符），段内无中文+含强数学符才转公式岛；选项前缀 `A.`/`(2)` 先剥离
2. **latexify**：√(X)→\sqrt{X}（一层嵌套）、Unicode 上下标→^_、符号→\ge\le\pm\cdot 等；**分数正则分子分母必须用严格项**（`[A-Za-z0-9]+` + 指数组只收 `\d{1,2}|单字母|{...}|(...)`——宽字符类会吞 `=3`/`+(3` 造成"分式吞等号"）；`\b(sin)(?![A-Za-z])`（θ 等希腊字母是 word char，\b 会失效）
3. **长公式拆行**：岛长>30 且 ≥2 个 `=` → 按 `=` 拆多岛 `<br>` 连接（双栏内联公式超宽会越过分栏线，Chromium 不在公式内换行）
4. 渲染：HTML→`msedge --headless=new --no-pdf-header-footer --print-to-pdf`；可编辑版另走 pandoc md→docx（OMML，MathType 可编辑）
5. 验收：PDF 文本层扫 `¿□$反斜杠` + 跨中线词检测（排除页眉页码）+ visual-judge

### 双端管线踩坑表（2026-11-22 四轮验收实录）
| 坑 | 处置 |
|---|---|
| pandoc LaTeX→OMML 对 `\frac{(x^2)}` 等复合结构产无效 OMML（Word/LO 显示红色 ¿）、LibreOffice 行内 OMML 按字符级换行撕裂公式 | 打印 PDF 不走 LO/OMML，走 MathML+Edge；OMML 仅作可编辑版 |
| body padding 打印续页不重复 → 正文顶边压页眉 | @page margin 预留页眉带 |
| 分数正则宽字符类吞等号（`\frac{b^2=3a^2}{4}`） | 严格 TERM（见上） |
| `√13/5` 单字符规则拆成 `\sqrt{1}3/5` | `√(\d+\|[A-Za-z])` 多位数优先 |
| ✓✗ 在 Noto/Edge 回退成 X | 文字化（正）（误） |
| 双栏长公式越栏 | = 拆多行 |
| 预检用 pandoc 退出码/`-t plain` 都无效（无效命令不报错、plain 打空公式） | 逐岛 `-t docx` 查 oMath 存在+可见文本无反斜杠；MathML 路线用 typst/pandoc 编译错误定位或整岛降级 |


## §11 金考卷体例深度排版（解析总文件标准，2026-12-20 投产）

参照《金考卷·数学》「参考答案与深度分析」（50 页 OCR 全文 + 体例规范 v0.1，交接包 draft-9f8d2610/…/02_数学/）深度重排解析合订本。成品样例：`TJTJ/统计概率导学案_九讲全解析_参考答案与深度分析_深度排版版.pdf`（47 页 257 题）；管线：`TJTJ/build_polish.py`。

### 版式规范（从官方 OCR 行序复原）
套头 `N 卷名`→分数线→试卷亮点（新变化/新角度/新交汇）→**题头 `N. 答案 考点1+考点2`**→解法一（方法名）→解法二→栏目→解答题 `第N步:`+`……（N分）`→通解/优解（小题小做）。

### 深度排版要素（B/W 可打印）
- **答案章**：题号后答案加 1.1pt 黑边框章（`.anschip`，9.6pt 加粗）——比纯文字答案醒目一个量级
- **考点签**：考点名 7.8pt 灰底小签（`.kt`，#e9e9e9），与答案章同行
- **解法组**：整体左缩进 2mm + 左标线 2.2pt #999（`.solgroup`），解法头 `▍解法一（方法名）` 加粗、`break-after:avoid`
- **栏目盒**：浅灰底 #f1f1f1 + 左黑粗条 2.5pt（`.secbox`），栏目名前缀图标：★必背结论 ◆错误项分析/为什么错 ▲二次精看 ●知识积累 ❯看到就想到 ▶考情速递/教材链接
- **结论行**：▶ 前缀加粗独立行（`.final`）
- **分值锚点**：`…………（N 分）` 随步骤行尾，`第N步：` 加粗、步骤缩进 1.6mm
- **题间分隔**：下一题题头上方 0.3pt dotted #aaa + 上 padding（首题免除）
- **讲次分页**：每讲 `break-before:page`；页眉按讲次动态盖章（先全文扫每讲起始页→按区间盖 `<讲次名> · 参考答案与深度分析`）
- **错误项分析表**：MD 管道表 → 真表格（8.2pt、0.4pt 边框、灰表头）

### 管线要点（JSON→fenced-div MD→单次 pandoc）
1. **由结构化 JSON 直接产 fenced-div MD**（`::: {.q}` 包题、`::: {.solgroup}`/`::: {.secbox}` 分组）比"纯文本 MD+正则后处理包裹"可控性强；单次 pandoc（`--from markdown+fenced_divs+pipe_tables --math-method=mathml --wrap=none`）。
2. **内容严禁 HTML 实体转义**：`<`→`&lt;` 会让 pandoc 的 `$...$` 数学解析回退成原文（遗留 `<span class="math inline">$…$</span>`，实测 408 处）。pandoc 自理内联 HTML；只需把 `:::` 替换为 ««« 防围栏冲突。
3. **缺题/覆盖检查必须空白归一化**：PDF 文本层会把"例5"拆成 `例
5.`，逐字 in 会假报缺题。
4. **页眉动态盖章**：第一遍打印后全文扫每讲起始页，再按页区间盖 `<讲次名> · 参考答案与深度分析` + 页码（pymupdf insert_textbox）。
5. **机检清单**：页数/A4 尺寸/257 题号覆盖/裸 LaTeX($、\命令、textcircled)=0/页眉区间=讲次数。

### 原扫描件不可复原时的替代
整页 OCR 全文的**行序=版式顺序**，配合体例规范骨架足以重建排版规范（本轮即如此：50 页 OCR txt + 体例规范 v0.1 → 深度排版成品）。不必为视觉细节执着于找回扫描页。

### 双栏塌陷与缩印硬坑（2026-12-21/22 深夜三轮追因，触发即 P0）
6. **pandoc fancy_lists 撕碎 div 配平 = 页中段塌单栏的真凶**：字段内嵌换行且行首为 `(1)`/`1.` 时，pandoc 把 div 内容就地解析成 `<ol>`，ol/li 配平吞掉外层 `</div>`（实测 -38），`<div class="wrap">` 在文档中部被提前闭合 → 之后内容全部单栏 + 残存宽行触发 Chromium 打印 **shrink-to-fit 整文档缩印 ×2/3**。修复三板斧：①所有文本字段进 markdown 前换行压成**空格**（`<br>` 也不行，仍留块边界）；②div 内容前置空 `<span></span>`（起点不再是列表标记位）；③HTML div opens==closes 必须机检。症状对照：页数虚高/字异常小=缩印；页中段起单栏=配平破坏。
7. **缩印检测靠字号比不靠几何**：缩印后栏几何与无缩印预测几乎重合（右栏 x0 都在 ~310），几何聚类发现不了；必须"span 实测字号中位 / CSS 预期 ≈1.0"。最小 HTML 对照实验（同 Edge 打印）可一锤定音区分"管线缩印"与"Edge 全局行为"。
8. **超长公式顶层拆行器**（build_polish.py `_split_math_inner`）：可见>44（含空格计数）触发，顶层 `=`/`+`/`，；、` 贪心断行（运算符挂下行行首）；**深度扫描必须把 `\left`/`\right`/圆括号都计入**，否则在 `\left(a+b\right)` 内切断 → 孤儿 `\right` → pandoc 判非法整段回退字面（实测 33 处 `$` 泄漏）；含 `$$` 或 `$` 奇数字段一律不拆（病态配对维持 pandoc 原解析）。
9. **`::: {.q}` 围栏是纯风险**：CSS 无 `div.q` 规则时为零收益；pandoc 对 raw HTML 块后的围栏闭合不稳定（33/257 漏渲染成字面 `:::` 印进 PDF）。无样式作用的围栏一律不放。
10. **压缩版变体**：`build_polish_compact.py`（真实 6.2pt/1.22、@page 8/3.5mm、栏距 4.5mm、math 6.6pt 同步缩）——保留全部深度排版元素；257 题 31 页（深度版 56 页）。omni 在 110dpi 全页图上会判"无答案章/左标线"（0.8pt 边框不可见）——260dpi 局部裁切目检为准（pymupdf `get_pixmap(dpi=260, clip=…)`）。


## §12 必刷题体例（三栏解析版 + 学生版，2026-12-22 投产，「抄格式不抄内容」）

用户提供《高考必刷题》样张截图，只抄版式不抄内容。实例：`TJTJ/统计概率导学案_九讲全解析_参考答案与深度分析_必刷题体例三栏版.pdf`（28 页 257 题）+ `TJTJ/L90_…_学生版_必刷题体例.pdf`（2 页 23 题）。脚本 `TJTJ/build_polish_bicuti.py` / `build_student_bicuti.py`（workspace draft-f4cf82bf）。

### 解析侧版式要素（三轮迭代终态=无底描边版）
- **三栏**、正文 6.6pt CSS（实测 6.52pt≈无缩印）/行距 1.24；题头=黑块答案章→**考查点▸**→【解析】
- **无底描边版刚性规则**（opus-5.5 裁决，黑白打印）：禁一切纯黑填充——答案块白底 0.75pt 黑框粗黑字（替代黑块/浅底盒）；栏目盒两档描边（必背结论/错误项分析 1pt 粗框，其余 0.5pt 细框）；步骤「第N步」→①②③；删「刷基础」横带与一题多解 tab；考查点只留▸
- 迭代史：初版（黑块+浅底盒，23 页）→ 均衡版（5.9→6.3pt/1.24、拆行阈值 30/36 防三栏超宽、表格 fixed、div 钳制，25 页）→ 无底描边版（28 页）
- 难度徽章/来源/QR：无数据**不伪造**

### 学生版版式要素
章头双行 / 刷基础横带 / 题型N▸ / 顺序题号 / 页脚引言+黑圆页码；A4 单栏紧凑仅题面。机检：题干覆盖 23/23 + 与解析版逐题一致**无答案泄漏**（混元校对 6 题抽验）。

### 遗留坑与待办
- **×0.938 隐形盒缩印未清零**：实测 5.91pt=CSS6.3×0.938，元凶为无文本越线的隐形盒（疑似 MathML），div/table 钳制均无效——下轮用浏览器 `scrollWidth` 探针定位（2026-12-22 记录）
- 跨栏线残留 1 处（p27 括号内长式无顶层断点）；硬切兜底会破坏 frac 参数致 108 处 `$` 泄漏已回退——留数据层手工断点
- 内容零改动原则：裁决建议涉内容删改（锚点只标总分、二次精看并入必背）不采纳并留驳回记录

### 通用执行与交付规则（本族任务通用，2026-12-22 用户规则）
- 实施批量生成走混元免费池；设计取舍分歧交评审团（审美 opus-5.5、创意/取舍 opus-5.6、架构成本 GLM-5.4）
- **产物链接一律给本机路径**（云端 <lan-ip> 用户不可下载）
- normalize/清理类正则**禁跨行**（`\s`→`[ \t]`）；内容进 markdown 前禁 HTML 实体转义（§11 同）
- 学生版可扩展至其他讲：复用 `build_student.py` 改 LESSONS 表；知识点讲解单独成册走双栏（实例 `TJTJ/knowledge/知识点讲解手册_统计概率_双栏版.pdf` 7 页）



2026-10 微信夹剩余 8 个文字型 PDF（路线 A 一键：`python pdf_reflow.py "文件名" ...`）：辽宁生物试卷/答案(9+2页)、物理模拟卷(3)(17页)、化学作业(18页)、生物作业(24页)、数学作业10.07(20页)、物理作业(2)(22页)、物理作业(17页)。
