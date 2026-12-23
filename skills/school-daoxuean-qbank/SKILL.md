---
name: school-daoxuean-qbank
description: 学校导学案专属题库建设与差异化补充习题产出（主体=学校导学案，补课班/真题改编为补充）。覆盖：命题趋势调研→缺陷分析配额→题库schema条目化→混元免费池批量生成补充题→主代理独立验算→必刷题式学生版/解析版PDF（A4黑白窄边距）→omni+verifier双模型验收→上云。任务涉及"导学案题库""补充习题""难题创新题""学生版解析版""必刷题格式"时加载。与 `xuean-compare-dedup`（补课班主体旧流向）方向相反，本 skill 为 2026-12 起的主体流程。
---

# 学校导学案专属题库建设（混元主体 agent team 流程）

## 一、资产与路径（首例 L90 试点，2026-12-22 PASS）
- 试点工作区：`1797869958678-…/`（LEDGER.md 为账本；00_research/01_spec/02_corpus/03_bank/04_supp/05_pdf/99_review）
- 题库底座：`draft-f4cf82bf/TJTJ/` 金考卷体例 JSON（9讲257题：id/type/qtype/stem/answer/kaodian/solutions）→ `scripts/convert_L90_bank.py` 升级为 schema v1
- schema：`01_spec/题库schema_v1.md`（bid/source.kind/tier/difficulty/ability/verify 等字段；分层 basic/boost/hard/zhenti）
- 版式规范：`01_spec/必刷题式版式规范_v2.md`（GLM-5.4 评审冻结版）
- 验收判据模板：`01_spec/试点轮验收判据.md`（P0/P1 分级+omni 视觉断言，开工预注册）

## 二、流程七步（每轮一个讲次/专题）
1. **调研对齐**：六科命题趋势报告 `00_research/调研报告_*.md` 已有（2026-12-22 v1）；新轮次只需核对数学节 C 节"选题启示"，不必重调研
2. **缺陷分析**：从 bank JSON 统计 qtype/tier/难度/情境分布 → 对照新高考II卷结构（8单+3多+3填+5解、概率压轴化、新定义三问递进）→ 写配额表（`04_supp/<讲次>/gap_analysis_draft.md`）
3. **条目化**：旧金考卷 JSON → convert 脚本 → `03_bank/<模块>/<讲次>_bank.json`（机械转写，脚本做，不派混元）
4. **生成**（混元免费池）：每批 4 题、任务书窄（规格表+硬性要求+输出 JSON schema）；**可验证性红线**：概率题必须有限离散样本空间（总体≤12、阶段≤4步）或分数可递推
5. **独立验算**（主代理，禁混元自证）：`scripts/verify_prob.py` 工具箱（精确分数枚举/加权枚举/markov_step/蒙特卡洛交叉）+ 逐题独立建模脚本；每题答案必须复算一致才 verify.status=verified
6. **PDF**：`05_pdf/build_qbank_pdf.py`（学生版单栏+解析版单栏；详见坑表）
7. **验收**：acceptance.py start（预注册判据）→ 机检（build 内置）→ omni 视觉（DashScope 直连 `scripts/omni_visual_check.py`）→ verifier-glm54 → finish

## 三、混元生成坑表（2026-12-22 实测）
- **长笔记内嵌任务书 → "Max turns exceeded"**：任务书控制在 ~4KB 内（放提炼要点，不塞全文）；`--max-turns 4` 不够时用 `--max-turns 10`
- **CLI 无写文件权限**：正文从 stdout 提取后由桥接代理用 Write 落盘；stdout 重定向文件可能为空/含错误行，必须验产物（字数+结构标题）
- 档位降级顺序 hy4flash-free→hy4flash；每批任务重试 ≤2 次；回传必须带 STATUS/MODEL 行，缺=失败
- **中文参数须经 GBK 编码传递给 CLI**（UTF-8 会乱码）；**hy4std 档幻觉率显著偏高**（物理节实测编造事实，整批弃用）——降级链实际可用档=free/flash，std 慎用并强制抽检
- **合稿/下游构建前核对源文件 mtime**：桥接代理可能在合稿后覆写最终版（物理节曾滞后合稿），合稿脚本幂等、重跑一次保平安
- 概率题质量实测良好（含陷阱选项设计），但仍须逐题独立验算——首例 12 题全对属幸存者偏差样本，勿免检

## 四、PDF 管线坑表（build_qbank_pdf.py）
- **pymupdf `insert_textbox` 文字放不下时静默不渲染**（页脚页码曾整本丢失，omni 首轮 FAIL 才发现）→ 居中文字一律 `insert_text` + `get_text_length` 手工算 x
- Chromium 无 @page margin boxes → 页眉（左库名/右讲次+细线）页脚全靠 PyMuPDF 盖章；先取 page_count 再盖一次（二次盖章会重叠）
- 解析版**单栏**（GLM-5.4 裁决：双栏下贝叶斯三项分母占栏 83-91% 必溢；回退开关 COLS=2 仅溢出=0 时可用）；长公式拆行阈值学生版46/解析版60
- 作答区 8mm/行×tier（basic4/boost6/hard8）；题干+首16mm 答区 `break-inside:avoid` 绑定
- 选项固定栅格：≤11 CJK 等效字 4 列 / ≤24 2×2 / 其余单列；多选题尾自动加（多选）
- 速查表：选择/填空给答案、解答/长答案给"见P.x"（两遍渲染：首遍渲染后 find_item_pages 定位页码）
- pandoc fancy_lists 坑：解法体行首 `(N)` 前加 `<span></span>` 空标签；换行压 `<br>` 单段化
- 机检口径：乱码裸LaTeX=0、缺题=来源角标计数、学生版无【答案】/解法一泄漏、右界溢出块≤3、页眉覆盖100%
- omni 视觉验收用 DashScope 直连（verifier-multimodal 代理的 <upstream> 通道可能 reasoning 档位报错）；首轮 FAIL→修复→必须复检

## 五、验收与上云
- 判据预注册（P0 一票 FAIL；P1 列明可收口）；执行者≠验收者：补充题验算=主代理独立建模，终验=verifier-glm54（只读，喂判据+证据汇总），视觉=omni 客观断言
- 交付物：bank JSON×2、PDF×2、调研报告、规范×2、判据、证据汇总（`99_review/验收证据汇总_*.md`）→ 当次 output push/context save 上云
- 补课班讲义并入：待源件（手机 WPS 缓存 uuid 目录）→ 用 `xuean-compare-dedup` 判据（考察关键点比对）筛补缝题 → 走本流程第 4 步起
