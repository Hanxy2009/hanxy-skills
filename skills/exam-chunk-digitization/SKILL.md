---
name: exam-highlight-chunk-digitization
description: 扫描版试卷绿色荧光词块→Word 电子化的完整管线（裁块精读→三列表格→docx skill 生成→LibreOffice 渲染→visual-judge 验收）
metadata:
  type: project
---

# 试卷荧光词块电子化管线（2026-10-02 首战交付）

任务形态：用户给若干张手持扫描的试卷页（绿色荧光=词块，红笔=批注/答案），要求翻译词块并整理成 Word。交付物：`I:\AI\files\英语十一假期作业（一）绿色词块整理.docx`（6 页，45 词块 + 红笔答案速查表）。

## 管线六步
1. **摆正**：扫描件常旋转 90°。PIL `transpose(Image.ROTATE_90 / ROTATE_270)` 后必须 Read 缩略图确证方向，**不要凭一次印象定方向**（本次两次误判：先 CW 后又整体差 180°，最终用 180° 修正）。确认后存 `*_rot.jpg`。
2. **裁块精读**：4096×3072 页 → 2列×3行带 12%/10% 重叠的 tile（2539×1331）逐块 Read。**overview 缩略图不可用于判断红/绿**：红下划线+黄纸在低分辨率下会显成绿色，已多次误判；tile 为准。
3. **疑点放大复核**：所有"是绿是红"拿不准的标记，按 tile 内坐标换算回全图坐标，裁 1.5~2.2× 放大图逐一确认（本次复核推翻了 5+ 处 overview 误判：如七选五选项、Time and tide、enjoyable、job opportunities 均非绿色）。坐标换算不准时，用已知锚点行重新估算。
4. **内容口径**：绿色荧光=词块（含红笔手写+荧光标底的辨析块，如 merely/hardly/nearly）；红笔批注（主题词、题号答案、旁注、圈画逻辑词）并入每条的「红笔提示」列 + 每篇「红笔要点」段；文末附红笔答案速查表。字迹潦草无法确认的红笔字写"大意"并注明潦草，不硬编。
5. **生成**：docx skill（documents:docx）路线 Create；Node 22 在 `I:\AI\files\node-v22.19.0-win-x64`，`npm install docx` 可用。结构=标题区+说明段+按篇章分节的三列表（词块36%/译文34%/红笔提示30%）+答案速查表；Profile A 字体（宋体/TNR/黑体），深蓝 1E2A5E + 描金 C9A227；中文字面量直接写 JS（勿手写 \u 转义，易出错字；只须避开弯引号）。postcheck.py 9/9 必过。
6. **验收**：LibreOffice（`C:\Program Files\LibreOffice\program\soffice.exe`）headless 转 PDF → PyMuPDF 渲染 PNG → documents:visual-judge 全页验收。孤行近空白页修复=压缩 h1 spacing.before（320→220）+ 表格 cell margins（80→55）+ 段后距，把溢出行收回上一页后全量复验。

## 踩坑
- PIL ROTATE_90=逆时针、ROTATE_270=顺时针（角度为 CCW 制）。
- 完形填空答案被红笔填进空格：空格里的手写词≠绿色词块，须逐个放大区分（本次 suddenly/need/lie to 的空格手写为红色、选项里的同词才带绿）。
- 语法填空空格编号可能被手写答案盖住：按文中顺序+已见印刷题号（40/41/44）推算补全 36-45。
- npm install docx 首次 40s；docgen 工作目录 `I:\AI\files\english_chunks\docgen\generate.js` 可改数据复用。
