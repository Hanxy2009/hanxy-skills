---
name: print-layout-router
description: 排版/打印类任务总入口路由（自动触发）：触发词覆盖金考卷解析格式、必刷题格式（三栏/学生版）、A5骑马钉小册子、A4双栏黑白打印、压缩版面省纸、试卷紧凑重排、挖空学案、词汇手册/三行对译/背诵版、抄格式不抄内容。按输入形态与目标版式分流到 exam-typeset-auto / exam-layout-compact / edu-layout-agent-team / scanned-worksheet-retype / a4-print 配方，附刚性规则（禁纯黑填充、内容零改动、手机A5停产、产物给本机路径）。
metadata:
  type: project
---

# 排版/打印任务路由器（2026-12-23 固化，触发词来自真实会话）

**用途**：用户说任何排版/打印类需求时，先在本表定性「输入形态 × 目标版式」，再进对应 skill，不要凭直觉直接动手。

## 一、触发词 → 路由总表（右列 = 承载 skill 与章节）

| 用户会这样说（真实提示词摘录） | 目标版式 | 路由 |
|---|---|---|
| 「试卷/作业/答案 PDF 重排一下，紧凑点省纸」「A4 紧凑版」 | 试卷原件→A4 紧凑 | `exam-typeset-auto`（probe→run，路线 auto） |
| 「金考卷解析格式」「参考答案与深度分析」体例成册 | 金考卷体例合订本 | `exam-layout-compact` §11（`build_polish.py` 管线） |
| 「必刷题格式排版，三栏，兼顾可读性和版面压缩」「必刷题学生版」 | 必刷题三栏/学生版 | `exam-layout-compact` §12（`build_polish_bicuti.py` / `build_student_bicuti.py`） |
| 「双栏 A4 黑白打印版，压缩版面，减少打印消耗」 | 双栏黑白讲义 | `exam-layout-compact` §10/§11 压缩变体（`build_polish_compact*.py`） |
| 「按照这个版式重新排 L90」（附截图）「抄格式，不抄内容」 | 版式移植 | 见 §三 抄版式流程；产物脚本进对应 skill 章节 |
| 「A5 骑马钉小册子」「口袋本/随身册」 | A5 骑马钉 | 见 §二 A5 分支 |
| 「词汇手册」「三行对译」「背诵版」「每课单独一页 A4，页边距 0.9cm 四边等宽」 | 教育手册多版本 | `edu-layout-agent-team`；单文件轻量版走 A5 配方 |
| 「扫描卷/挖空学案重排」「扫描版→干净 A4」 | OCR 重建 | `exam-typeset-auto` 路线 C/D；挖空+答案整管线 `scanned-worksheet-retype` |
| 「这个 MD/报告打个 A4」「日常打印」 | A4 直排 | memory `文档排版/a4-print-pdf-edge` 配方（MD→HTML→Edge） |
| 「手机上看的版本」（A5 单栏阅读版） | **已停产** | 2026-11-25 用户决定停产，勿生成；只做打印版 |

## 二、A5 骑马钉小册子分支（两级）

1. **轻量单文件**（小说/讲义已有成品 PDF/MD）：走 memory `文档排版/a4-print-pdf-edge` 配方——A5 CSS（margin 13/12/14/12mm、10pt/1.66）→ Edge 直排 → pypdf 盖页码补 4 倍数 → `make_a5_booklet.py` 拼版（正面 [N−2i|1+2i] / 背面 [2+2i|N−1−2i]）→ A4 短边翻转 100% 打印。实例：三体 IF 线 76 页/19 张纸。
2. **教育多版本手册**（词汇/对译/背诵，需设计+两遍 TOC+验收队）：`edu-layout-agent-team` 全队流水线。

## 三、抄版式（抄格式不抄内容）标准流程

1. 用户提供样张截图 → 视觉模型先做**版式要素清单**（栏数/字号/答案章/图标/页眉脚逐项），只提格式不抄内容；
2. 映射到现有参数体系（三栏=必刷题 §12、题头答案章=金考卷 §11），无对应则新建参数表；
3. 实施默认混元免费池（批量文本/HTML 生成），设计取舍分歧交评审团裁决（审美→`consult-opus55`/`consult-opus56`，架构成本→`consult-glm54`）；
4. 用户只给版式没给数据时，先用旧数据出样张确认版式再批量。

## 四、刚性规则（任何排版任务通用，违者 P0）

1. **黑白打印禁一切纯黑填充**（黑块/深底色全部改白底描边或灰阶；2026-12-22 用户原话：「不要出现任何纯黑填充的部分，这是黑白打印的刚性规则」）。
2. **内容零改动**：排版任务只动版式不动内容；裁决建议涉内容删改一律不采纳并留驳回记录；OCR 类内容修正必须数据层修复+重建下游+重传。
3. **产物链接一律给本机路径**（云端 <lan-ip> 用户不可下载；2026-12-22 用户规则）。
4. **最小字号 ≥7.5pt**（深度压缩变体按其章节自定下限）；缩印检测靠「span 实测字号/CSS 预期 ≈1.0」，不靠几何。
5. **验收三关**：程序机检（页数/字号/颜色/题号覆盖/跨栏线/$泄漏）→ omni 视觉（260dpi 局部裁切为准，110dpi 会漏细线）→ verifier 独立验收（`acceptance.py` 状态机）。

## 五、执行路由（与全局模型阶梯一致）

- 实施批量生成：混元免费池 `hy4flash-free`（codebuddy CLI，单批 ≤4-6 turn）；失败降 hy4flash→hy4std；仍败个人 GLM-5.3-Flash。
- 调度/验收/汇总：主代理（个人 GLM-5.3-Flash）；高 stakes 验收 `verifier-glm54`。
- 设计裁决：视觉审美 `consult-opus55`；创意/取舍 `consult-opus56`（2026-12-22 用户点名入评审团）。

## 六、版式参数速查（详细见各 skill）

| 版式 | 关键参数 | 出处 |
|---|---|---|
| 金考卷解析 | A4 双栏、答案章 1.1pt 黑边框、考点签灰底、栏目盒+图标、讲次页眉 | exam-layout-compact §11 |
| 必刷题三栏 | 6.6pt/1.24（无底描边版）、拆行阈值 30/36、栏目盒两档描边 1pt/0.5pt、考查点只留▸、步骤①②③ | exam-layout-compact §12 |
| 学生版 | A4 单栏 0.9cm 紧凑仅题面（`build_student.py`）；必刷题学生版：章头双行/刷基础横带/题型N▸/黑圆页码 | §12 + `build_student_bicuti.py` |
| 双栏黑白讲义 | @page 12/3/10mm、9.5pt/1.42、MathML+Edge、页眉 PyMuPDF 盖章 | §10 |
| A5 骑马钉 | margin 13/12/14/12mm、10pt/1.66、页码 pypdf、拼版公式见 §二 | memory a4-print-pdf-edge |
| A4 日常打印 | margin 17/16mm、宋体 10.5pt、Edge 直排、页码另盖 | memory a4-print-pdf-edge |

## 七、总汇文档与资产位置

- 任务总汇/成果清单：workspace `排版任务总汇_2026-12-22.md`（本会话）+ 云端 `output:layout-tasks-inventory/`。
- 重型脚本：MSI `I:\AI\files\试卷排版\`；统计概率导学案全家桶：`<home>\.zcode\workspace\draft-f4cf82bf-f66f-43ee-a860-365013438e15\TJTJ\`；三体小册子脚本：`draft-9c9cf2a6-…\scripts\`（make_print_pdf.py / make_a5_booklet.py）。
