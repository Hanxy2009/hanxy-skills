---
name: memory-recall-hint
description: 跨会话事实自动召回体系 v2——hook 强词门控注入全局事实索引（facts/），治「新会话忘历史测试数据→编数幻觉」。入库=自动替代/会话去重/开关/修剪全流程。
---

# 跨会话事实自动召回（memory-recall-hint）v2

## 解决什么问题

ZCode 记忆按 workspace 项目隔离（`memories/projects/<id>/memory/` 互不可见，hardware-status.md
实测 5 份副本各自演化），AGENTS.md 引用的 memory 文件在新项目是**死链**；wkycloud recall 靠
模型自觉 → 新会话丢历史测试数据 → 编造数字出幻觉（实例：<local-llm>会话忘 decode 基线，云端明明有
2026-12-07 权威报告）。

## 机制（v2，2026-12-20 GLM-5.4 咨询后修订）

1. **读侧自动注入**：UserPromptSubmit hook `~/.zcode/hooks/memory_recall_hint.py`，对
   `~/.zcode/facts/fact_index.json` 做匹配，注入 top3 事实指针（≤600 字符，含来源+日期）：
   - **强词门控**：`keywords`（强词）命中 ≥1 才注入候选；ASCII 强词按词边界匹配
     （防 "git commit" 误中 commit）；`weak_keywords`（弱词）仅排序加分，**纯弱词永不注入**
     （防 "GLM 套餐 token 用量" 误注入 qwen4 档案）。
   - **会话去重**：同一事实每会话只注 1 次（`facts/seen/<session_id>.json`，>36h 自动清理；
     无 session_id 时保底注入）。
   - fail-safe：索引缺失/损坏/坏 JSON/空输入一律静默 exit 0；实测 ~0.1-0.3s。
2. **写侧一条命令**（撞前缀=自动替代，数值更新不丢失）：
   ```bash
   python <home>/.zcode/hooks/fact_add.py --keywords "qwen4,decode" \
     --weak "基线,变慢" --hint "一句话事实≤120字含关键数字" \
     --source "file:line 或 wkycloud show <已验证路径>"
   ```
   同前 40 字视为更新 → 旧条打 superseded_by 后入库新条（输出 SUPERSEDED->ADDED）；
   hint>200 字拒绝；id 为时间戳；写前自动备份 .bak；>200 条 exit 3 提醒修剪。
3. **轻量时序**：被取代的旧条 hook 不再注入；手动替代 `--supersede <old> --by <new>`。

## 什么该入库 / 来源纪律

跨会话复用的事实：**测试基线/性能数据、硬件正常态、参数纪律、云端报告指针**。
source 必须是**已验证可取**的路径（file:line / `wkycloud show` 路径 / skill 路径）——
wkycloud show 语法注意：memory 类用 `agent-cloud/memory/<域>/<名>.md`，outputs 类用裸
`outputs/<项目>/<文件名>`（均不带前导斜杠，Git Bash 会转义污染）。

## 维护

- 查看：`python ~/.zcode/hooks/fact_add.py --list`；修剪：直接编辑 fact_index.json
- 开关：`touch ~/.zcode/hooks/memory_hint.off` 停用 / 删除恢复
- 回归最小集：误注入三探针（git commit / hy4flash-free / GLM套餐token 用量）应零注入；
  「<local-llm> decode」应注入；同 session 二跑应去重

## 边界与演进

- **子代理不触发 UserPromptSubmit**：派子代理须在任务书里带上命中事实指针（铁律 8）；
  其他机器（如 MSI）的 ZCode 会话不经过本 hook，需另行部署。
- 二期：SessionStart 一次性注入 ≤5 条常青基线（兜语音同音错词）；云端 embedding 语义召回；
  Stop hook 会话末自动沉淀。

设计全文与两轮验收记录：`references/design-2026-12-20.md`
