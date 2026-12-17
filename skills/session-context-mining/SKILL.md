---
name: session-context-mining
description: 会话上下文增量挖掘与用户痛点固化——只读扫描本机 ZCode 会话库，抽取真实用户消息，统计用户反复强调的事项/agent/约束词/不满意信号，产出增量摘要供规则与 skill 固化，减少用户反复叮嘱。触发：全面搜索对话上下文、盘点用户痛点、重复提示词、减少用户负担、周巡检（skill 审计）的会话侧内容、用户总在说的要求有没有写进规则。
---

# 会话上下文挖掘（用户痛点 → 规则/skill 固化）

来源：2026-12-16「全面搜索有关对话上下文…」会话（sess_5679ab44）的做法固化而成；该会话用过的一次性提示词见 `references/summary-prompt.md`。

## 边界（避免重复劳动）

- **只管会话/提示词/规则侧**：用户高频强调、反复纠正、常提 agent、未固化要求。
- **不做**硬件实测/硬件状态写回 → 已由硬件巡检会话（`wu-hardware-stability-audit`）接管，只读 memory `hardware-status.md`。
- **不做**云资源资产整理（outputs/产物库/高中资源实体文件）→ 归 `cloud-asset-curation`。
- 不做 skill 目录治理/矛盾裁决 → 归 weekly skill-audit 主流程。

## 用法

```bash
# 增量（默认读 ../state/checkpoint.json，从上次扫到的位置继续；首次默认近 7 天）
python <home>\.zcode\skills\session-context-mining\scripts\mine_sessions.py \
  --out-md <workspace>\session-digest-YYYYMMDD.md \
  --out-json <workspace>\session-digest-YYYYMMDD.json

# 指定窗口 / 试跑（不推进 checkpoint）
python ...\mine_sessions.py --no-state --since "2026-12-09" --until "2026-12-16" --out-md digest.md
```

- 脚本只读打开 `~/.zcode/cli/db/db.sqlite`（`mode=ro`），约 5 秒/窗口；不把全量消息读进上下文，只输出统计与截断样本。
- 已过滤：子代理会话（`sess_subagent_*`）、系统提示块、task-notification、验收钩子噪声、纯"继续/OK"。
- 增量状态：`skills/session-context-mining/state/checkpoint.json`（`last_ts`）。周巡检定档时自动推进。

## 流程（周巡检/手动通用）

1. **先读现状**：`AGENTS.md`、`skill-registry`、相关 memory，确认已有条款（防把已固化项再写一遍）。
2. **跑脚本**（增量窗口），得 digest MD/JSON：约束词频、agent 提及、主题、重复短语（跨消息 4-gram）、不满/纠正短消息样本、AGENTS 覆盖缺口。
3. **核对高信号候选**：只对 top 项回查原始消息（`--out-json` 里 msg_id；或 sqlite 按 message_id 精确查，勿全表 dump），判断是否"真重复、真痛点、尚未固化"。
4. **映射落点**：
   - 已在 AGENTS/skill 中 → 不动，记录"已覆盖"；
   - 缺失且普适 → 提候选条款（写清触发→正确做法→验证日期）；改动前备份（`AGENTS.md.bak-*`）、走独立验收；
   - 场景化流程 → 更新对应 skill 的坑表/步骤；新 skill 须登记 `skill-registry`。
5. **周巡检融合（automation-d8c6c709 的 e 节）**：每轮跑增量 digest，产出「新增候选/已覆盖/待拍板」三栏；不重复硬件与云资产职责。
6. **收尾**：digest/复盘 `wkycloud output push`，经验 `wkycloud context save`；变更的 skill `publish-skill`。

## "减轻用户负担"落地要点

- 用户只需一句触发（如「跑一次会话上下文巡检」），脚本+流程自动产出候选，不再要用户自己回忆/翻对话。
- 周巡检自动增量跑；同一要求被重复提出 ≥2 轮仍未固化 → 升级为 P1 候选，必须处理或写明不固化理由。
- 高频短要求（"每次…""默认…""不要…"）优先做成规则/默认路由/skill 触发词，而不是靠用户反复提醒。

## 坑表

1. **噪声混入**：验收 Stop hook 提示、"The following skills…"、task-notification 都在 user 角色里，必须过滤（脚本已内置 NOISE_SUBSTR，新增噪声源要补进去）。
2. **子代理会话**：`sess_subagent_*` 是任务书回声，统计会重复放大；排除为主，必要时单列。
3. **大文件**：db ~1.1GB，禁全表扫描/把消息整段塞进上下文；按 session 索引取窗口，输出只留统计+截断样本。
4. **Git Bash 引号/反斜杠**：内联 python 含 `\U`/引号易炸，脚本写文件后运行；路径优先正斜杠。
5. **规则不是自动改的**：脚本只产出候选；改 AGENTS 必须备份+验收，禁止静默覆盖。
6. **重复 ≠ 要改**：有些要求已固化但用户仍提，应核对是否执行不到位（→ 进模型错误频次表/规则收紧），而不是重复写条款。
7. **时段**：周巡检 03:00 夜间轻 IO 可跑（5s，只读）；09:00 重启前 08:50 收口。

## 关联
`skill-registry`、`wu-hardware-stability-audit`（硬件，已移交）、`cloud-asset-curation`（云资产，勿重复）、`dual-model-acceptance`、`wky-agent-cloud`
