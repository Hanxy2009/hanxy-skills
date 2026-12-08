---
name: gaokao-knowledge-index
description: 高中六科知识点索引库（C:\Users\WU\gaokao-resources\06_知识库）的查询、维护与补缺流程。当任务涉及六科按知识点找资源、查某考点有没有题/讲义、统计缺口、组卷补源、重建索引时使用。
---

# 高中六科知识点索引库

## 何时用

- 要按知识点（而非按文件/按学校）找六科资源；
- 要判断某个考点"有没有讲义、有多少题、缺什么"；
- 要批量组卷补缺、给缺口排优先级；
- 新增了一批资源，要刷新索引。

不适用：单份试卷的 OCR/切题（用 `question-bank-studio`）、单题解题（用 `gaokao-solving-playbook`）。

## 库的位置与结构

```
C:\Users\WU\gaokao-resources\06_知识库\
├── README.md                     入口
├── 00_总索引\
│   ├── 六科知识树_v1.yaml        52 L1 / 249 L2（ID 规则 <科>-<L1>-<L2>[-<L3>]）
│   ├── 六科知识点索引_v1.md      总览 + P1 缺陷
│   ├── 知识点覆盖矩阵_v1.csv     每个 L2 的资源/试卷/标签/状态
│   ├── 知识点缺陷清单_v1.csv     优先级 + 建议题量 + 建议动作
│   ├── 资源清单_v1.csv           659 文件逐条（含重复标注）
│   ├── 题目标签统计_v1.csv       1088 标签 → L2
│   ├── L1覆盖汇总_v1.csv
│   ├── L3索引_v1.csv             试跑栏目的 104 个 L3
│   └── 组卷下载清单_v1.csv       16 套 / 656 题
├── 01_试跑_物理力学\             63 个 L3（资源型样本）
├── 02_试跑_生物遗传进化\         41 个 L3（题源型样本）
├── 试跑报告与晚间实施方案.md      W0–W6 流水线 + 复盘 + 实施结果
├── 10_夜间运行\2026-11-17\        实施产物（断点续作看 state.json / LOG.md）
│   ├── L3知识树_<科>.yaml         六科 909 个 L3
│   ├── L3索引_v2.csv              909 行：资源绑定 + 证据类型 + 状态
│   ├── 资源映射_<科>.csv          分科版
│   ├── 话题标签索引_v1.csv        语文/英语"话题·文体"第二轴
│   ├── 物理题库打标_v3.csv        2289 题草稿（精度未达门槛，仅候选）
│   ├── 题库切片.json              按 L2 抽出的真实题（题干/答案/解析/来源）
│   ├── 讲义\讲义_<L2>.md          20 份 P1 讲义
│   ├── 验收报告.md                硬指标结果
│   └── state.json / LOG.md        波次状态与日志
└── _scripts\
    ├── kb_rules.py               归类规则（六科共用，改规则只改这里）
    ├── scan_kb_v11.py            全量扫描（docx 直读 document.xml）
    ├── build_master.py           总索引 MD + 缺陷 CSV
    ├── build_l3_index.py         L3 × 资源/标签绑定
    ├── build_topic_index.py      语英话题轴
    ├── extract_questions.py      按知识点抽题
    ├── lecture_content.py        讲义正文库
    ├── gen_jiangyi.py            生成讲义
    ├── tag_qbank_v3.py           题库打标（加权计分+实验优先+去重）
    ├── validate_l3.py / validate_run.py   校验与验收
    ├── md_l3_to_csv.py           试跑 MD → CSV
    └── kb_query.py               查询 CLI
```

## 查询（最常用）

```bash
cd <home>/gaokao-resources/06_知识库/_scripts

python -I kb_query.py --l2 MATH-02-07      # 某 L2（含是否有讲义）
python -I kb_query.py --l3 PHYS-01-04      # 下钻到 L3（资源+标签证据+状态）
python -I kb_query.py --kw 传送带           # 关键词
python -I kb_query.py --status 空缺 --p1    # P1 空缺
python -I kb_query.py --file 力学压轴        # 反查文件
python -I kb_query.py --tag 板块模型         # 原始标签
python -I kb_query.py --l3 PHYS-01-04      # 试跑 L3
```

直接读 CSV 也行：`知识点覆盖矩阵_v1.csv` 筛 `状态`，`知识点缺陷清单_v1.csv` 筛 `优先级`。

## 状态口径

| 状态 | 含义 | 动作 |
|---|---|---|
| 完备 | 资源+标注题双足 | 维护 |
| 缺讲义 | 有题无讲义 | 生成知识清单 |
| 缺题 | 有讲义但标注题少 | 切题/组卷 |
| 薄弱 | 仅综合卷/零散标签 | 补 5–8 题 |
| L1级 | 资源停在栏目级 | 拆文件/拆章节 |
| 空缺 | 两者皆无 | 组卷+讲义（P3 可缓） |

语文/英语按题型建树：L1=题型，L2=能力点；"空缺"多为未下钻，补法是拆现有题型资源，不按 L2 组卷。

## 重建索引（新增资源后）

```bash
cd <home>/gaokao-resources/06_知识库/_scripts
python -I scan_kb_v11.py "<home>/gaokao-resources" "<home>/gaokao-resources/06_知识库/00_总索引"
python -I build_master.py
python -I md_l3_to_csv.py
python -I build_l3_index.py       # L3 绑定（依赖 00_总索引 的矩阵/标签 + 10_夜间运行 的 L3 树）
python -I build_topic_index.py    # 语英话题轴
python -I validate_run.py         # 验收（写 10_夜间运行/…/验收报告.md）
```

顺序不能反：scan → build_master → build_l3_index → validate。规则改动只改 `kb_rules.py`（RULES / RULES_EXTRA），扫描器与打标脚本共用它。

## 新增知识点

1. 先改进 `六科知识树_v1.yaml` 的 L2/L3，**不要手改 CSV**（会被覆盖）；
2. L3 ID 用点号：`PHYS-01-04.02`；
3. 跑一遍重建；
4. 上云：`wkycloud output push ... --project edu`。

## 组卷补缺

1. 按 `组卷下载清单_v1.csv` 在组卷网按栏目组卷（16 套 / 656 题）；
2. 下载 DOCX 放 `07_组卷下载/<日期>/`；
3. `zujuan_docx_enrich.py <docx> --inspect` 看匹配，再 `--apply`；
4. 重新跑 scan，标签数应上升。

**铁律**：组卷网详情页不显示答案解析，唯一通道是"组卷→下载 DOCX"；滑块验证码必须人工拖，不能留到无人值守时段。

## 踩坑表（都验证过）

- **PDF 中文文本层缺失**：`pdftotext` 只出数字/字母；看到"能提取"也要检查中文是否为空。按知识点切 PDF 必须 OCR（TurboOCR :19527）。
- **python-docx 报 BadZipFile ≠ 文件坏**：改用 `zipfile` 读 `word/document.xml` 即可绕过（本库 18 份如此）。
- **L1/L2 截取**：`BIO-01-02` 不能用 `[:7]` 取 L1（会得到 `BIO-01-`）；用 `^[A-Z]{3,4}-\d{2}`。
- **L1 级资源的假空缺**：文件名不含 L2 关键词时（如"数列求和讲义 part1"），L2 会全判空缺；必须引入 `L1级` 状态。
- **标签多义重复**：一个标签可命中多个 L2，覆盖判断可用，题量统计要先按题干去重。
- **qbank.db 不可用**：拷出后无表（疑 WAL/损坏），用 `物理题目.json`；其 `chapter` 全空，题库按知识点调用需先打标。
- **重复文件**：353 份镜像里有 35 份重复，用"文件名+大小"判重，勿只按名字。
- **泛化词毁掉打标**：用"速度/位移/力"这类高频词做关键词，2289 题里 1636 题被误标成"运动的描述"。必须改成**加权计分 + 主标签唯一 + 与次高拉开差距**，实验题单独优先判给 PHYS-06。
- **打标精度必须定量抽检**：v3 覆盖 49.9%，随机 20 题人工判读 L2≈75%、L3≈60%，低于 85% 门槛 → 只能当候选提示，不能写进权威索引。
- **语英标签属于另一根轴**：组卷网给语文/英语打的是话题/作家/文体（陆游、学校活动、申请/请求/建议），硬塞进题型树永远"未映射"；正确做法是另开 `话题标签索引`，而不是无限加规则。
- **规则扩充会改变状态口径**：规则从 130 条加到 190 条后，"完备4/缺讲义23/缺题13/薄弱83/L1级54/空缺53"变成"完备7/缺讲义28/缺题11/薄弱92/L1级52/空缺59"——不是资源变多，而是原来漏挂的题被正确挂上了。报告数字时必须同时标注规则版本。

## 云库

```bash
wkycloud recall "六科知识点" --limit 5
wkycloud show <id>
```
已上传：总索引、知识树、两个试跑、数据包、复盘上下文（2026-11-17）。
