---
name: edu-layout-agent-team
description: 教育出版物（A5 骑马钉/黑白打印/多版本手册）的 Agent Team 固化流程：氢/fable-5.2/opus5.5 设计→M4 融合→混元免费池实施→主代理校验→氢验收 + verifier-deepseek 独立验收→acceptance 收口。含角色分工、调度路由、模型调用命令、失败回退与踩坑清单。触发词：A5骑马钉小册子、词汇手册、三行对译、背诵版、口袋本/随身册、教育手册多版本、两遍TOC、拼版验收。轻量单文件小册子（小说/单份讲义）不必全队，走 memory `文档排版/a4-print-pdf-edge` 配方；总入口 print-layout-router。
---

# 教育出版排版 Agent Team（固化工作流）

适用：教材词表/古诗文三行对译/诵读本等 A5 骑马钉黑白打印手册，要求“少页数 + 可读性 + 设计性”，多模型协同设计与验收。实证任务：2026-12-15 外研英语分单元词汇手册（76 页/2247 词）、语文三行对译深度优化（79 篇含补充篇目，1870 对）、语文正文版 32 页 + 三行对译版 124 页。

## 1. Team 角色与调用方式

| 角色 | 模型/工具 | 职责 | 调用方式 |
|---|---|---|---|
| **主编（Orchestrator，主代理）** | deepseek/deepseek-flash（本会话） | 拆解任务、写设计任务书、分派、程序化校验、修混元代码缺陷、两遍 TOC、拼版、验收收口、上云 | 直接执行 |
| **设计·视觉（氢）** | `gemini-4-hydrogen`（<upstream>） | 看图诊断、版式设计、艺术稿/复验；omni 不可用时作为备选视觉验收（注明降级） | `python ~/.zcode/skills/dual-model-acceptance/scripts/hydrogen_review.py --prompt-file <p> [--image ...] --max-tokens 8000 --timeout 300` |
| **设计·挑战者（fable）** | `claude-fable-5-2`（<upstream>） | 独立第二设计稿，制造真实取舍；不依赖单一审美 | 同上加 `--model claude-fable-5-2`；大图多图易 GOAWAY → 减到 2–3 张图重试 |
| **设计·审美裁决（opus5.5）** | `consult-opus55` 子代理 / <upstream> `claude-opus-5-5` | 黑白打印美学、封面/版心/层级最终裁决 | Agent `subagent_type=consult-opus55`，给现状参数与 2–3 选项，要求 ≤600 字裁决 |
| **设计融合（M4）** | MiniMax-M4：`longtask-m4` 子代理（推荐，可 Read/Write 大文档）或 codebuddy `minimax-m4` | 把多份设计提案融合成**唯一可执行规格书**（决策矩阵+JSON 参数+页数推算+实施清单） | Agent `subagent_type=longtask-m4`，read 设计文档、Write `merged_design_m4.md`；codebuddy 直接调用 20k+ 字 prompt 易超时，仅小任务用 |
| **实施（混元免费池）** | WorkBuddy/codebuddy CLI `hy4flash-free`（免费）→ `hy4flash`（付费兜底） | 读“M4 规格 JSON + 数据 schema + 旧脚本”，生成完整 python-docx 脚本 | `Popen([cmd /c codebuddy-lowmem -p --model hy4flash-free --max-turns 10], input=prompt)`；超时 `taskkill /T /F /PID`；免费池常见 100–200s，给 ≥220s |
| **验收（独立）** | `verifier-deepseek` 子代理（clean context）+ `acceptance.py` 状态机 | 只读复核内容/页数/版式/拼版/目录/生僻字，输出带 nonce 的 PASS/FAIL JSON | Agent `subagent_type=verifier-deepseek`；须把 start 的 nonce 写进 prompt；最终报告落 `.zcode/acceptance/<task>.report.md` 后 `acceptance.py finish` |
| **视觉验收（omni，必做）** | `qwen3.8-omni-flash` | 版式内页/封面/目录/封底的客观断言视觉验收（全局规则：视觉验收必用 omni；艺术设计稿另加氢全链路） | `omni_review.py --prompt-file <p> --image <png> --json`（一页一判据；图像用绝对路径）；氢不可用时在报告注明 |

> 调用前必看 memory `hardware-status.md`；本机模型通道可用性以 `dual-model-acceptance/SKILL.md` 实测为准。

## 2. 任务路由（按复杂度灵活裁剪，不要一律堆全队）

1. **轻量版式**（单一版本、模板现成）：氢设计（1 次）→ 混元实施 → 氢验收 + 程序校验。省时。
2. **标准多版本/新形态**（正文版+三行版、新开本）：氢 + fable-5.2 各出两版设计（并行）→ M4 融合 → 混元逐版生成 → 主代理修 bug → 氢验收（各版）→ verifier-deepseek → acceptance finish。
3. **视觉/审美争议或高端封面**：额外找 `consult-opus55` 做 A/B 裁决（只给结论与改法）。
4. **夜间/免费池优先**：实施固定走 `hy4flash-free`；单次超时 220–240s，失败再退 `hy4flash`；长任务拆小 prompt/分批；绝不并发多个 codebuddy 请求（僵尸 node 会拖垮免费池）。
5. **截止时间紧**：可跳过 fable 第二稿或 M4，直接“氢设计→混元→氢验收”，但验收闸门与程序核验不可省。

## 3. 标准流水线（SOP）

1. **数据清源**：先检查源数据污染（抽取文本混入注释/练习/无关文章），能重生成/重解析则清源；输出干净 dataset + 统计（篇/行/字数/entry 数）。
2. **写设计任务书** `out/design/design_brief.md`：体量、结构、黑白打印约束、允许/禁止项、目标（最少页数、可读性底线）、参考样张。
3. **并行设计**：氢 + fable 各一份方案（含方向对比、推荐、python-docx 参数表、JSON、页数推算、验证清单）。文件：`out/design/hydrogen_design*.md` / `fable_design.md`。
4. **M4 融合**：`longtask-m4` 读三文件写 `out/design/merged_design_m4.md`（唯一执行依据，含决策矩阵、硬约束、两版 JSON、实施清单、验收清单）。要求它校验 JSON 可解析与页数逐行装箱。
5. **混元实施**：给混元：M4 规格 JSON + 数据 schema + 现有可复用脚本；要求输出单文件完整脚本到 `src/build_*.py`。每版一个脚本。
6. **主代理校验 & 修复**：`py_compile` → 运行 → `soffice --headless -env:UserInstallation=file:///<home>/AppData/Local/Temp/lo_edu --convert-to pdf` → `pymupdf` 检查页数/文字/边框/字体色/页眉页脚 → 渲染 PNG 目检。修常见坑（见 §6）。
7. **两遍 TOC**：第一遍占位 `--` 渲染 PDF → 按“编号+篇名”扫描正文页生成 `data/toc_pages_<version>.json` → 第二遍回填 → 复验 100% 命中且无 `--`；需补 4 倍数时用 `--filler N`（自由笔记页）后再验页数。
8. **A4 骑马钉拼版**：`python src/impose_generic.py <A5.pdf> <A4拼版.pdf>`；公式 i 从 0 起：正面左=N-2i/右=1+2i，背面左=2+2i/右=N-1-2i；程序逐半面（去空白）核对 100% 一致。
9. **验收**：
   - 程序：内容段落级 0 缺失、原始文本逐字一致、最小字号 ≥7.5pt、行距/字号 ≥1.28、文字仅 #000000/#1A1A1A（或设计约定）、镜像边距、封面封底无页眉页码、稀有字 U+2B413 等、无 U+FFFD/□。
   - 氢验收：选 8 张边界样张（封面/目录/正文首/末/补白/拼版正背），prompt 明确样张性质与补白/拼版公式，要求 JSON verdict/score/issues；若 FAIL 按 issues 修一轮再验。
   - verifier-deepseek：给 nonce、判据、产物路径，只读复核；P0 全过才 finish。
   - `acceptance.py start/finish`：判据在 start 时锁定，finish 带 report+visual-report。
10. **上云与收口**：`wkycloud output push` 产物/设计文档/验收 JSON/报告/复盘；`wkycloud context save` 复盘；`wkycloud publish-memory` 新经验；`publish-skill` 本 skill。

## 4. 文件/目录契约（edu_pipeline 示例）

```
edu_pipeline/
  data/                      # 干净数据（parts/xlsx/json）
  src/build_<name>_a5.py     # 混元生成+主代理修复后的构建脚本
  src/impose_generic.py      # 通用 A5→A4 骑马钉拼版
  out/design/                # design_brief.md / hydrogen_design.md / fable_design.md / merged_design_m4.md
  out/vis_<version>/         # 渲染样张 PNG + hydrogen_acceptance.json + omni_visual_report.json
  out/<正式产物>.docx/.pdf/_A4拼版.pdf
  out/<版本>_交付报告.md      # 交付报告（参数/页数/验收证据/P1）
```

## 5. 提示词要点（复用模板）

- **设计任务书**：体量（篇/行/字数/词条数）、成品（A5/骑马钉/黑白/补白4倍数/拼版）、目标（最少页数+可读性底线+设计性）、硬约束（最小字号、行距比、颜色、边距、无纯黑填充）、要求（2 方向对比+推荐、参数表+JSON、页数推算、验证清单）。
- **M4 融合**：明确“唯一执行依据”；要求决策矩阵、可映射 JSON、逐行装箱页数推算、给混元的逐条实施清单（含 python-docx 1.2.0 坑）、验收清单。
- **混元实施**：给数据 schema + 全部字段、输出文件名、section 结构、逐元素参数、单文件可运行、只输出 ```python 代码块、禁止调用 soffice；把常见坑写成硬要求。
- **氢验收**：8 张样张（务必含封面/目录续页/末页/补白页/拼版正背），说明“样张非全量、补白页正常、拼版公式 i 从 0 起”；重点检查黑白可读性、颜色、边距、镜像、页眉页码、溢出/乱码、拼版页位。

## 6. 踩坑清单（实证）

1. **混元脚本路径**：`base = dirname(dirname(abspath(__file__)))`（工程根），不是 `dirname(__file__)`。
2. **python-docx 1.2.0**：无 `CT_PPr.get_or_add_pBdr` → 手动 `OxmlElement('w:pBdr')` + `insert_element_before` 按 schema 顺序；`w:sz` 单位 1/8pt。
3. **section 继承 w:cols**：`add_section` 会复制上一节栏设置，正文/封底会变双栏 → `configure_page` 每次删 `w:cols`；目录节再设 `num=2, space=283`。
4. **连续横线**：空段底边框会被 LibreOffice 合并成上下两条 → 用可见空格 run + `w:between` 边框；横格密度算好，别溢出成两页。
5. **补白页**：必须先 `page_break_before=True`，否则标题落在正文末页底；补白页在封底之前、带页眉页码。
6. **PAGE 域**：LibreOffice 渲染可能忽略 run 字号变 10pt（仍≥7.5 不阻断），可在报告注明。
7. **两遍 TOC**：每版 TOC json 分开命名（`toc_pages_text.json` / `toc_pages_3line.json` / `toc_pages_english.json`），避免互相覆盖；TOC 行数不能因页码位数改变而漂移（固定行距/悬挂缩进/Tab 前导）。
8. **表格行**：42 单元表各建一张表（表间插标题段）；固定列宽需设 `tblLayout=fixed` + `tblGrid`/cell width；每行 `cantSplit`。
9. **字体**：中文 run 同时设 ascii/hAnsi/eastAsia；IPA 用 Arial/DejaVu 保字符；等线=DengXian；生僻字 `ord>=0x20000` 单独 run 用 `SimSun-ExtB`（如 𫐓 U+2B413）。
10. **免费池**：`hy4flash-free` 会 100–200s 返回或超时；必须 `Popen` + 超时 `taskkill /T /F /PID` 杀进程树，避免遗留 node 拖垮队列；失败记 raw tail 并降级 `hy4flash`。
11. **样张/验收模型偏差**：多图 11 张时 omni/氢可能误读拼版方向/目录不全；用 7–8 张 + 明确标注样张性质与公式重跑；结论以程序核对为准。氢也有假阳性（如“教坊”读音），注释类修改须查教材/词典裁决并留驳回记录。
12. **词表抽取**：English word list parser 要处理 `▫/*/**` 标记、无词性/无音标的短语（belong to / end up）、词性换行（n. 与 adj. 分行）、行内/行尾原书页码；`parse_vocab_page` 原版会漏 ** 与无 pos 短语。每单元都要计数核对，不能只看抽样。
13. **三行对译增补模板**：补充篇目用模板 PDF 字体签名解析（SimSun 12 原文 / DengXian 10.4 译文 / KaiTi 10.4 注释），按 y 聚类 + x 排序合并同行碎片；同行 y 容差按实测（多字体基线漂移 ~3.4pt → 用 6pt，勿用 2–3pt）；原文/注释保留全部 span（提注常用 MS-PGothic/MicrosoftYaHei 异体字体，按白名单滤字体会静默丢 ⑳㉑等注码），圈码正则须覆盖 `①-⑳㉑-㉟`；侧注只在“含 DengXian 译文的正文页”扫描，防止把课后名句/赏析串入末条批注；记录彩色高亮（44783/47857）转黑白下划线/加粗。
14. **批注型版式（原文【n】↔右侧同号批注）**：用双列表格（主栏 90mm+侧栏 34mm），每行 `cantSplit`，**单元格内段落禁用 keep_next**（LibreOffice 会把整表链成不可分页，表前标题与整表被推到下一页留半页空白）；标题段保留 keep_next 指向表格；侧注按 `side_by_no[n]` 映射到 markers 所在行，不跨行重复。
15. **验收数字类判据**：篇数/行数/批注数等一律先由脚本从源数据统计再写入判据（手算易错，如 47 写成 46 会变假 P0）；若预注册判据有笔误且验证未开始，用 `acceptance.py cancel --reason` 留审计后更正重 start，禁静默改判据。
16. **视觉验收 prompt 分型**：封面/目录/内页/封底/拼版各自写专属客观清单（封面不要求目录、内页目录允许页眉页码），不要用一份多页通用清单验单页，否则会产生假 FAIL；封面篇名框多行时注意各行字数均衡。

## 7. 验收通过判定 & 已知非阻断项范例

- PASS 必须：全部 P0 有可复核证据（内容 0 缺失、页数 %4=0、目录页码全量一致（如 79/79）、拼版逐面 100% 匹配、字号/颜色/边距硬约束、omni 视觉验收 PASS（艺术稿另加氢全链路）、verifier-deepseek PASS、acceptance finish）。
- 可接受的 P1：目录长标题悬挂折行、17 行空 notes（无注留空）、PAGE 域渲染 10pt、带圈数字回退字体、模型调用无独立日志只能由产物推断、上云 sidecar 同步延迟（收尾补传并注明）。
