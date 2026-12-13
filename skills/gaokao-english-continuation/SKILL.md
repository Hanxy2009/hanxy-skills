---
name: gaokao-english-continuation
description: Use when an AI agent writes or revises Gaokao English 读后续写 (continuation writing) or 应用文 (practical writing) answers — specifically when running the blind-write → self-assess → material-based upgrade → recheck loop, scoring drafts on the official 7-band (续写25分) or 5-band (应用文15分) scale, or verifying whether sentence-pattern upgrades actually raise band. Not for reading comprehension or cloze items.
---

# 读后续写/应用文 自评自改 Playbook（v1，多题位验证版）

## Overview
四阶段闭环：**盲写 v1 → 七档自评 → 素材句式升格 → 升格回检+复评**。多题位实测：升格收益随基线递减（v1≈19时素材净增量+0.5；v1≈17时可+5跨档）；**升格可能引入新瑕疵，回检不可省**。

## When to Use
- agent 要写高考英语读后续写（25分，两段各~75词，段首句给定）或应用文（15分，80词左右）
- 要对已有续写/应用文做自评、升格、复评或批量评分
- 要验证写作指导材料的实际提分效果

## 核心协议（四阶段，全部落盘同一文件）

**阶段一 盲写 v1**：只读题目卡。禁读范文/素材库。按自然水平写。

**阶段二 v1 自评**：按**官方七档制**（第五档15-17/第六档18-21/第七档22-25，低档见 references）估分+逐维度短评+弱点（每条引用v1原句）。**自评对外部可见缺陷（语言/格式）校准好，对内部质量（立意深度）校准差**——弱点清单优先列可观察项。

**阶段三 素材升格 v2g**：现在且只允许读句式素材库。规则：情节骨架不变；每段融入≥2处素材句式（无灵主语/强调句/倒装/动作链/动作定格）；主旨句放第二段末且前面有动作铺垫；词数仍约150（应用文80左右）。

**阶段四 升格回检+复评**（不可省）：回检清单——①题设事实一致（日期/时间/人称与题干相符，实测升格曾引入日期错误被降档）；②新增句式无语法/主语滑动（实测出现过）；③无超纲词堆砌；④格式完整（应用文称呼落款/发言稿标题称呼）。回检后按七档复评并记录变化。

## Quick Reference
| 场景 | 去处 |
|---|---|
| 官方量化细则（七档/五档+扣分项） | references/评分与素材指引.md + 评分标准全文指针 |
| 句式素材库 | 本机 `<home>/gaokao-resources/02_英语写作素材/读后续写/句式库/` |
| 应用文框架语料 | 同目录 `../应用文小作文/` |

## Common Mistakes
- 自评阶段提前看素材→失去对照意义。
- 升格顺手改情节→融洽度掉档。只动语言层。
- 主旨句无动作铺垫直接贴标签→压档主因。
- **省略回检**→升格引入的日期/语法错误反扣分。
- **高基线（≥20/25）继续堆句式**→收益≈0，此时应转攻内容铺陈与波折设计（评分员最常扣"P2无波折/心理转变偏快"）。
- 用旧五档制（21-25/16-20/11-15…）评档→口径错误，官方执行口径为七档制。

## Real-World Impact
5题位7篇实测（3评分员盲评）：v1≈17时可+5跨档（Gunter）；v1≈19-20时素材净增量+0.5、复写效应+1.1；应用文 v1≈13（第五档）时句式升格收益≈0；评分员多数档一致率100%、篇均极差11%。完整数据见 gaokao-resources/05_产物/写作实验报告_20261114.md。
