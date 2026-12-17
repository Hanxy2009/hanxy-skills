# 总结提示词（固化版）

来源：2026-12-16 会话「全面搜索有关对话上下文，盘点最近用户经常在提提示词中强调的事项和agent，经常做不好让用户不满意的地方…」（sess_5679ab44）。原句已固化为 skill `session-context-mining` 的触发词 + 本模板。

## 一、用户原话（保留原文，作为触发词/语义锚点）

> 全面搜索有关对话上下文，盘点最近用户经常在提提示词中强调的事项和agent，经常做不好让用户不满意的地方，把这些经常犯的错误，提炼成具有普适性的规则，写到规则里面。

## 二、标准执行提示词（复制即用，或直接说「跑一次会话上下文巡检」）

```text
执行「会话上下文巡检」（skill: session-context-mining）：
1) 先跑 scripts/mine_sessions.py 增量扫描（不传 --since 用 checkpoint；输出 digest MD/JSON 到当前 workspace）。
2) 读 digest：约束词频 / 高频 agent / 高频主题 / 重复短语 / 不满意短消息样本 / AGENTS 覆盖缺口。
3) 对 top 候选回查原始消息核实（不 dump 全量消息），判断：已固化已覆盖 / 缺失需固化 / 执行不到位。
4) 输出三栏清单：① 已覆盖（不动）② 新候选条款（触发→正确做法→验证日期）③ 待拍板。
   规则改动须备份 AGENTS.md 并走独立验收；新 skill 登记 skill-registry。
5) 收尾：digest 与复盘 output push / context save；变更的 skill publish-skill。
边界：不做硬件实测/写 hardware-status（wu-hardware-stability-audit 负责）；不做云资源资产盘点（cloud-asset-curation 负责）。
```

## 三、短触发词

- 「跑一次会话上下文巡检」
- 「全面搜索对话上下文盘点痛点」
- 「用户重复强调的要求还有哪些没固化」

## 四、周巡检融合口径（automation-d8c6c709）

每次周巡检在完成 skill 目录治理后执行一次增量扫描，结果并入简报的「会话痛点」小节；同一要求被用户重复提出 ≥2 轮仍未固化 → 列 P1 候选并写明处理结论。checkpoint 随扫描自动推进，不重复扫旧会话。
