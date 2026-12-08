---
name: homework-grading-pipeline
description: 按评分标准对学生作业（doc/docx）批量评分并为每人生成含评分表+评语的 Word 文档、打包 zip 的完整管线；含 Word COM 批量转换 .doc 的必踩坑与解法
metadata:
  type: project
---

# 作业批量评阅管线（2026-10-01 说课稿批阅实战验证）

适用：教师给定「评分标准 docx + 学生作业包 zip」，要求逐生评分、生成评分表+评语 Word、打包交付。
首战成果：24级1班 21 份说课稿，91.5~58.5 分分布合理，视觉验收 6/6 pass。

## 七步管线

1. **解压与盘点**：`unzip -o` 解压；统计文件数/格式/大小（.doc 老格式居多）。
2. **读取评分标准**：python-docx 提取标准文档段落+表格（评分离散小点直接决定评分粒度）。
3. **格式转换**：.doc → .docx 用 Word COM，**见下方大坑**；转完后 python-docx 提取纯文本 txt 落盘。
4. **锚点亲评**：自己完整读 2~3 份（最长+最短+中等），按标准细则打出各项小分，形成评分锚点与尺度描述。
5. **并行子代理评阅**：其余每 4 份派 1 个 general-purpose 代理；prompt 必须自包含——先把评分细则+给分尺度+锚点写成 rubric.md 供代理 Read；要求输出严格 JSON（subs 每小点分/items 项分/total/评语350~500字），并要求代理自检「项分=小分和、total=项分和、0.5 步长」。**最高分和最低分样本要亲自抽读原文复核**。
6. **生成 Word**：python-docx，模板=标题三行（黑体居中）→信息行（姓名/学号/班级/分数，姓名缺失留全角空格待教师补填）→评分表（4列 Table Grid，表头与总分行底纹 D9E2F3/F2F2F2，标准列 9.5pt）→「评　语」正文（首行缩进 24pt、1.5 倍行距）→右对齐落款。中文字体必须 `rFonts.set(qn("w:eastAsia"), "宋体/黑体")`。
7. **验收与打包**：程序化验收（重开 docx 核对总分格/评语存在/表格行数）+ 渲染样张 3 份（Word COM→PDF→PyMuPDF PNG）交 documents:visual-judge；zipfile 打包后 `testzip()` 复核。交付物放用户桌面+工作区各一份。

## Word COM 批量转换大坑（必看）

- 循环内同一 Word 进程连续转换多个 .doc：**第 2 个文件必崩**（`-2146827864 发生意外`，随后全部 `RPC 服务器不可用`=进程已死）。
- `SaveAs2(..., FileFormat=7, Encoding=65001)`（wdFormatText+编码参数）同样触发崩溃。
- **解法**：每个文件独立 `DispatchEx` 新进程（Open ReadOnly → SaveAs2 FileFormat=16 转 docx → Close(False) → Quit），失败重试 1 次。21 份约 1 分钟。
- 中文文件名先复制为 ASCII 名再喂给 COM（沿用 [[docx-generation-qa-pipeline]] 的 ASCII 中转经验），另存映射表还原。
- COM 卡死残留进程先 `taskkill //IM WINWORD.EXE //F` 再重试。

## 尺度经验

- 评分标准里「语言教态与时间把控」对**书面稿**无法直接评：在 rubric 中明示替代表现（语言规范流畅 3 分+环节时长标注/时间规划 2 分），保证代理评分有据。
- 常见扣分点（本班实况）：What-Why-How 研读缺失、目标未按四维标注、作业未分层、无时长标注、课标/学段错配（初中教材引高中课标）、Part V 标题误写 Teaching Objectives、板书空缺。评语指出这些高频问题即可保持一致性。
- 学生姓名常缺失（仅文件名学号）：从正文扫「姓 名：」模式，缺失则姓名栏留空，勿编造。
