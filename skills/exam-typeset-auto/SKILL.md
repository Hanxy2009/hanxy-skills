---
name: exam-typeset-auto
description: 试卷/答案自动排版路由引擎（MSI 本地全链路，零云端 token）。自动探测输入形态（文字型PDF/扫描PDF/Word/A3拼版图片）并分流到四条路线：路线A 矢量条带重排（保真省纸）、路线B MinerU→Typst 结构化重排（题库沉淀）、路线C TurboOCR 转写重建、路线D A3 拼版切分重建。触发词：试卷排版、试卷重排、A4紧凑版、压缩版面省纸、扫描试卷转排版、题库沉淀、答案重排、金考卷/必刷题原件进管线、exam typeset。注意：解析/讲义成册类（金考卷体例、必刷题三栏、双栏黑白、学生版）不走本引擎，见 exam-layout-compact §10-§12；总入口 print-layout-router。
metadata:
  type: project
  host: MSI
---

# 试卷排版自动化路由引擎（2026-11-08 建成，三级全绿）

主程序：`I:\AI\files\试卷排版\exam_pipeline.py`（MSI，本地运行）
辅助资产（同目录 `typst\`）：`mineru_json2md.py` / `md2questions.py` / `exam_formulas.py` / `build_main.py` / `exam-template.typ`

## 一、核心用法（WSH 驱动；SSH 直连 `desktop-direct`）

```powershell
$py = 'C:\msi_ts_venv\Scripts\python.exe'      # 或 ai-main 的 python
$pipe = 'I:\AI\files\试卷排版\exam_pipeline.py'

& $py $pipe doctor                              # 环境自检（venv/typst/soffice/OCR/模型）
& $py $pipe probe  <file> [<file> ...]          # 只判形态，不改文件
& $py $pipe run    <file> --route auto|A|B|ocr|a3|docx --out <dir>
& $py $pipe verify <out.pdf> --outdir <dir> --dpi 110 --pages '1-3'
```

`run` 产出：`manifest.json`（形态/路线/耗时/质量对账）+ 排版件 + 中间产物（questions.json / main.typ / MinerU解析.md / bad_formulas.txt）。

## 二、四条路线（按形态自动路由）

| 路线 | 适用 | 链路 | 特点 |
|---|---|---|---|
| **A** 矢量重排 | 文字型 PDF（A4） | `pdf_reflow.reflow()` | 公式/插图 100% 保真、零 token；实测 8 卷页数压缩 **1.20–1.43×** |
| **B** 结构化重排 | 文字型 PDF（要题库） | MinerU standard → `mineru_json2md` → `md2questions` → `build_main` → typst | 本地 GPU、零 token；实测 8 页→3 页（2.67×）；出题库 JSON，**须人工校对** |
| **C** OCR 重建 | 扫描型 PDF | TurboOCR :19527 → md + docx + pdf | 公式识别不可靠 → 低置信度/疑行**标红**待校勘 |
| **D** A3 拼版 | 拼版扫描图/图片 | 2-up 切分 → OCR → 重建 | 同 C；拼版检测=列投影找中央空白带（阈值 2%） |

Word 走 `docx_compact.compact()`（版面参数级，内容零改动）。

## 三、质量门（必须看）

- **墨量守恒**：全文档暗像素总量对比原件（重排只改空白不改笔画）→ 比值 0.90–1.15 为 PASS。
  - 只对**路线 A** 成立；路线 B 会重排内容、图形未回插，墨量仅作记录，不判失败。
- **密度倍数** = 原页数 / 新页数。
- **视觉验收**：`verify` 渲染 PNG → `pdf:visual-judge` 逐页判 pass/fail（**不要自己看图代替**）。
- **bad_formulas.txt**：路线 B 的待校对公式/未映射命令清单，人工过一遍。

## 四、环境（MSI，遵循 env-manager 先扫描复用）

| 组件 | 路径 | 说明 |
|---|---|---|
| 排版 venv | `C:\msi_ts_venv\Scripts\python.exe` | pymupdf / numpy / pillow / python-docx |
| AI 主环境 | `I:\AI\Environment\miniconda3\envs\ai-main\python.exe` | torch 2.5.1+cu121（CUDA 可用）、**MinerU 4.0.12** |
| MinerU CLI | `I:\AI\Environment\miniconda3\envs\ai-main\Scripts\mineru.exe` | 模型在 `<home>\.mineru\models` |
| Typst | `I:\AI\files\试卷排版\tools\typst-x86_64-pc-windows-msvc\typst.exe` | 0.15.1 |
| LibreOffice | `C:\Program Files\LibreOffice\program\soffice.exe` | docx→pdf |
| TurboOCR | `I:\AI\TurboOCR` + `<home>\.zcode\skills\turboocr-local-api\scripts\ensure_turboocr_hidden.ps1` | HTTP :19527 |

**pip 装包一律加清华源**：MSI 直连 PyPI 会卡死在十几 MB（实测 `pymupdf` 拉不动）：
`-i https://pypi.tuna.tsinghua.edu.cn/simple`

## 五、2026-11-08 实测踩坑（全部已修）

1. **MSI 上 PowerShell 脚本必须存 UTF-8 BOM**：`PS5.1` 按 ANSI 读无 BOM 的 UTF-8 → 中文路径变乱码 → 脚本误判文件不存在。
2. **SSH 直连 PowerShell 的嵌套引号会炸**：命令里有中文/引号时，改成「写 .ps1 → scp → `powershell -File`」落盘执行。
3. **PowerShell 变量名不区分大小写**：`$W` 会被循环里的 `$w` 覆盖 → 路径变成空串。
4. **scp 传中文路径**：Win32-OpenSSH 对非 ASCII 路径会转义失败；跨机传文件一律用 ASCII 暂存目录（如 `C:\msi_stage`）。
5. **MinerU 4.x 的四个硬门槛**：①必须先 `mineru server start`（后台常驻，SSH 断开即死，**要在同一会话内起→用→收**）；②`mineru config set parse_server.local.mode managed`（默认 disabled 会报 "Local parse-server is disabled"）；③模型须 `mineru-models-download --tier standard -s modelscope`（落在 `<home>\.mineru\models`）；④`parse` 是**异步**的，必须加 `--wait 3600`。
6. **MinerU 服务端把路径按 ANSI(GBK) 解码** → 中文路径乱码 → Permission denied。**所有交给 MinerU 的路径走纯 ASCII 临时目录**，产物再搬回中文目录。
7. **MinerU 4.0.12 的 `mineru read -f markdown -o x` 落的是 docvortex 结构化 JSON**（pages→blocks→content），不是裸 markdown；需 `mineru_json2md.py` 还原。
8. **`bad_formulas.txt` 只在有错时才写** → 不先删旧文件会读到几个月前的陈旧清单，误判「公式全坏」。
9. **LaTeX→Typst 转换器（exam_formulas.py）修的坑**：
   - Typst math 模式**不接受裸中文** → `\frac{压力}{受力面积}` 必须转成 `frac("压力","受力面积")`（字符串字面量是唯一解）
   - `\{ \}` 是「可见花括号」，Typst 里裸 `{ }` 会被当分组吃掉 → 必须保留转义（OPS 表里别把 `\{` 映射成 `{`）
   - `\left\{` 的定界符是「反斜杠+花括号」两字符，正则字符类要写成 `\\?[(.\[|{]`
   - 多字母符号名要进白名单保护，且**保护占位符的还原必须放在「多字母拆分」之后**（否则 `frac` 被拆成 `f r a c`）
   - 未映射命令（如 `\mathsf`）去反斜杠降级出片，并登记进待校对清单
10. **md2questions 按 `(1)(2)` 切小问会切穿公式**：`$f^{\prime}(1)=...$` 里的 `(1)` 被当小问号切开 → `$` 失配 → LaTeX 掉出数学模式 → Typst 报 `unknown variable: rime`。切分前要用**数学区掩码**。
11. **python-docx 默认 Letter 不是 A4**：不显式 `sec.page_width/page_height` → LibreOffice 转出 Letter 比例（视觉验收判 fail）。
12. **TurboOCR 置信度对「高置信度的错字」无效**：整页碎片却 score 全高 → 除 score 阈值外还要加形态启发式（无中文且数学符号密度高 / 长度≤2）。
13. **结构化路线的墨量天然不守恒**（图形未回插、表格转文本），别拿它判失败。
14. **答案表的编号格与内容格分属不同行** → 空格拼接会让「15.」挂在上一行末（题号悬挂）；要把行尾编号**结转**到下一行内容前。

## 六、边界（如实声明）

- 路线 B：MinerU 1.2B VLM 有 5–10% 误识/漏识；**图形未回插**（报告里说可用 `mineru read -f image` 导出，尚未接入）；**表格降级为纯文本行**（不做真表格排版）。
- 路线 C/D：数学公式 OCR 不靠谱，只能出「可读初稿 + 标红待校勘」，不能直接印。
- 路线 A：不改结构，只压空白 → 压缩上限约 25–30%（实测 1.20–1.43×）。
