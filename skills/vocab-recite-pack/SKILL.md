---
name: vocab-recite-pack
description: 教材词汇/背诵/默写资料包生产管线（docx+pdf 成品）——教材 PDF 取件、OXR+pymupdf 双通道抽取、裁图定点校订出「教材校订对照表」、有道/维克多词典音标、IPA 字体选型与验收三件套、python-docx A4 双栏出稿。触发：用户要 梳理单词/词汇表/背诵版/默写卡/精讲/拔高词汇/教材校订/课本单词 单元资料时加载。
---

# vocab-recite-pack — 教材词汇/背诵资料包生产管线

> 实例锚点：云端 contexts `b2u6_vocab_20261122`（外研 B2U6 61 词精讲+音标方案）、`baiben_bici_20261115`（白本拔高 180 词 6 课）、`bio_recite_bx1`（生物必修1 全书校订）。本 skill = 三实例共性的固化（2026-11-26）。

## 七步管线

1. **取件**：教材 PDF 来源=手机 shizuku 拷 WPS 云盘缓存（`cp -p .../WPS/.Cloud/...`）或本地扫描件；锁定单元页码范围（附录词汇表按 UNIT 分段）。
2. **抽取（双通道互校）**：扫描件/图片 → **OXR 云 OCR**（结构/英文/音标骨架，`oxr_batch.py` 逐页 2000px 串行）＋ **pymupdf 文字层**（中文释义/箭头短语）；原生 PDF → pdftext，但**教材附录音标区常无 ToUnicode（抽出乱码），音标一律弃用原件、走词典源**。
3. **校订**：差异处裁 **3000px 高清图定点核对**；产出《教材校订对照表》（原表述→教材表述→教材位置三列）；事实性表述必须以教材原文为准（对照表即验收证据）。
4. **词典数据**：音标=**有道 jsonapi `ukphone`**（英式）为主，维克多 `ipa_en` 交叉核对（`'`→ˈ、`,`→ˌ 记号归一）；搭配/例句=有道（牛津/柯林斯例句优先）；变形=人工校订落 `forms_manual.json`。**禁用 ECDICT `phonetic` 字段**（ASCII 转写且个别错值）。
5. **IPA 字体决策卡**（见下）。
6. **出稿**：python-docx A4 竖版双栏 → `soffice` 转 PDF → 逐页验收。版式骨架：第 1 节单栏报头+速览（打钩框 □，**放最前**可裁作随身卡/默写卡两用）→ 第 2 节连续分节双栏精讲（词头+变+搭+考四行结构）→ 辨析/词形变化速查。
7. **归档**：交付件+src/（全部 JSON+脚本）→ 手机 `/sdcard/Alfiles/<project>/` + 云端 contexts + `索引与清单.md` + MANIFEST.tsv。

## IPA 字体决策卡（实测结论，勿再踩）

- 中文正文字体里**只有霞鹜文楷、MiSans VF** 收全 16 个特殊 IPA；思源宋/黑、Noto CJK **全不收**——「宋体排音标必出问题」的根。
- 定稿：**音标 run 单独指定 `Liberation Serif`**（16/16 全覆盖 + 与 Times 度量兼容不跳字号；DejaVu 笔画偏重），ascii/hAnsi/cs 指向它、eastAsia 留宋体，色 `2E6DA4`、7.5pt。
- 注意 `ɡ` 是 **U+0261**（script g）不是普通 g，多数字体只收后者。
- 三条渲染路径缺字行为：docx→**LibreOffice 自动回退**（不丢字但字形混杂）；**reportlab/Android Canvas 画 □ 真丢字**——后两者必须开局选对字体。

## 验收三件套（缺一不可）

1. `pdffonts` 出现 LiberationSerif，且**不出现** DejaVu 等回退字体（出现=有字被回退）
2. `mutool draw -F txt` 抽文本：IPA 字符逐个命中、`¿`=0、`U+FFFD`=0
3. 600dpi 放大目检（ɒ 圆弧 / ɪ 小型大写 / ː 长度符 / ˈ 竖撇）

## 版面参数速查（复现起点）

| 场景 | 边距 | 栏 | 字号 |
|---|---|---|---|
| 精讲版（30 词/页临界） | 上1.15/下1.05/左右1.05cm | 双栏 space=284 | 词头 9.2 / 音标 7.9（DejaVu Serif）/ 释义 8.5 / 三行 8.0pt；`SCALE 1.0→0.96` 自适应保单页 |
| 梳理背诵版（61 词 6 页） | 上/左右1.6、下1.5cm | 第1节单栏+第2节双栏 space=340 | 词头 10 / 音标 7.5（Liberation Serif）/ 变搭 8 楷体 / 考 7.5pt |

- **词条整体不跨栏**：词头+变+搭全部 `keepNext`，仅末行放开；辨析组同。
- **速览手工分栏符**断在 N/2 条（LibreOffice 不自动平衡栏高）。

## 坑表

| 现象 | 根因 | 处置 |
|---|---|---|
| PDF 抽音标全是乱码 | 专用 IPA 字体无 ToUnicode | 音标弃原件，走有道/维克多 |
| OXR 音标系统性错 | 云 OCR 对 ˈ/ɒ 识别弱 | 音标一律词典源，OXR 只给结构 |
| PDF 音标变 □ | reportlab/Canvas 不回退字体 | 换 docx→soffice 路径，或开局用全覆盖字体 |
| 双栏两栏不齐 | LibreOffice 不平衡栏高 | 手工分栏符断在 N/2 |
| 单页装不下溢出 | 字号/行距超临界 | SCALE 整体系数 1.0→0.96 递减重排 |
| 释义与原书不符 | 词典源与教材差异 | 以教材/原书为准，词典只补音标搭配例句 |

## 相关

- [[skill-registry]]（本 skill 属「词汇/背诵资料包」域入口）
- [[exam-typeset-auto]]（试卷排版域；本 skill 管词汇资料包，题型排版走它）
- [[wps-ocr]] [[turboocr-local-api]] [[oxr-document-parsing]]（OCR 引擎层）
- [[scanned-worksheet-retype]]（整卷重打录入；本 skill 管单元词汇资料包）

## A5 速记册变体（2026-12-13 实测）

- 白本 b1u1 30 词（`v3_b1u1.json`）→ A5 14.8×21cm、双栏、页边距约 0.8cm；4 页（封面/摘要/30词速览 + 3 组词条 + 双例句）。
- 入口：`<home>\.zcode\workspace\baiben_auto_test\build_a5.py --unit b1u1 --summary <摘要.txt>`；docx + soffice PDF。
- A5 页宽窄，词条用 9.4pt 词头、7.0pt IPA（DejaVu Serif）、7.2pt 搭配/例句；30 词速览用 2 列 15 行表格，避免封面页空白。
- 验收：`pdfinfo` Pages=4、Page size=419.556×595.304；`pdftotext` 命中 30 词；pdffonts 有 Liberation/DejaVu；逐页目检无溢出。
- 摘要页建议 350–500 字：主题词群 → 构词/词性/重音 → 3 条滚动复习策略；Qwen 被长卡占用时先用本地摘要兜底，空闲后替换重跑。
