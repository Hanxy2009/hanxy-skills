---
name: agent-team-flow
description: 本地 Agent Team 总控（借鉴 TRAE Agent Team）：Super Agent 单一入口 + 角色子代理上下文隔离 + Agent Flow 状态机/白板 + 项目 profile + Mentor 角色笔记 + 卡片式汇报。触发词：Agent Team、团队助理、Super Agent、Agent Flow、流程编排、多角色协作、单入口、任务看板、发版流程、更新日志、内容交付流程、调研流程、开发轮流、战争风云开发、行健风云开发、Qwen4 任务分配、定期维护、减少手动调配。
---

# agent-team-flow — 本地 ZCode 版 Agent Team（三省六部）

> 灵感：2026-12-14 TRAE Agent Team（Super Agent 单一入口 + 角色 Agent 分工 + 可视化 Agent Flow + IM 入口 + Mentor）。
> 本地映射原则：**ZCode 已有能力优先，不造平台**。Super Agent = 主会话；角色 = 既有 subagent + 专属技能包；Agent Flow = `flows/*.md` + `scripts/teamflow.py`；Mentor = `roles/*.md` 的「Mentor 笔记」；看板 = 每次推进自动重写的静态 HTML。
> 唯一目标：把用户从「上下文搬运工」里解放出来，减少手动开会话/搬上下文/盯流程；卡片只给结论与产物路径。

## 1. TRAE → 本地映射

| TRAE Agent Team | 本地 ZCode 复现 |
|---|---|
| 团队助理（Super Agent） | 主会话 + 本 skill 协议：唯一交互入口，只做拆解/派发/集成/裁决 |
| 角色子 Agent（产品/研发/测试/运营） | 既有 subagent 按 `roles/*.md` 映射；上下文隔离靠「任务书自包含 + 只给文件路径」 |
| 按工种配专属 Skill（上下文硬隔离） | `roles/<role>.md` 的「专属 Skill 包」；派发时把包名写进任务书，子代理不加载包外 SKILL.md（≤3 个） |
| Agent Flow 白板（步骤/责任人/交付物/人工门、7×24） | `flows/*.md`（SOP 定义）+ `teamflow.py`（状态机/看板/卡片）；flow 可反复实例化 |
| 一个 Session 里并行、聊天不打断 | Agent 工具后台派发（默认 background）；Super Agent 不等子代理，继续响应用户；看板记状态 |
| 卡片式汇报（无推理 Slop） | 进度卡/决策卡/交付卡：状态 + 决策摘要(≤20字) + 交付物路径；默认 ≤6 行 |
| Mentor 数字工牌 | `roles/<role>.md` 的「Mentor 笔记」：用户口径/踩坑/验收标准，派发时自动摘录进任务书 |
| 飞书 IM 入口 / 云端 7×24 | 本机暂不复刻；已有定时任务/Cron/闲时票承担「自动触发」；通道未接入时明确标注 |
| 真人协作/共享团队 | 单人场景不复刻；跨会话交接用 `templates/handoff.md` 结构化文件 |

## 2. 开工 60 秒（Super Agent 每任务）

1. **判型**：T2+ 先按 `dual-model-acceptance` 登记（`acceptance.py start --criteria-file ...`）；有叫不准先咨询（架构/成本→`consult-glm54`，产品/体验→`consult-opus55`，跨域双问并落 `consult.json`）。
2. **选 Flow**：`python scripts/teamflow.py list`。命中已注册 flow → `start <flow> --title "<任务>"`；未命中 → 现场拆 3–5 步（步骤/负责人/交付物/依赖），重复 ≥2 次再固化进 `flows/`。
3. **读角色包**：派发前只读对应 `roles/<role>.md`，摘录：子代理选择 + 专属 Skill 包 + 交付契约 + Mentor 笔记。
4. **跑循环**（见 §3）：每次状态变化都 `advance`；完成/卡住只给卡片。
5. **收口**：全部步骤 done → 按硬规则验收/上云/复盘（见 §7），输出交付卡。

## 3. 调度协议（Super Agent 行为准则）

- **派发即后台**：用 Agent 工具（默认 background）。一条消息里可并行派多个互不依赖的步骤（如同一步骤的 `research_a` / `research_b`）。主会话不 await 子代理长文，继续响应用户。
- **任务书自包含**：只给（1）brief 文件路径（2）产物路径与命名（3）接口/约束/验收口径（4）角色技能包名（5）≤8 行返回契约。**不灌主会话历史**，不粘贴前序任务总结。
- **产物走文件**：交付物是路径不是长文；主会话只读关键行。子代理返回的 `<result>` 不直接转给用户。
- **防重复派发**：派发前用 `claim <run_id> <step> --by <role> --agent-type <subagent>` 原子认领（写 `locks/<step>.lock`，TTL 默认 60min，被占用 exit 9）；`in_progress` 且有 `agent_id` 的步骤不重派（续作用 `SendMessage` 找原 agent）；失败重试 ≤2 次（attempts 达 3 拒绝再 claim，exit 10），仍失败则升级为用户决策卡。
- **人工门就绪提醒**：gate 步骤依赖满足时脚本自动写 `runs/<id>/inbox.md`，完成后自动移除；Super Agent 看到 inbox 就把决策卡推给用户（`--by user` 放行）。
- **只读子代理不落盘**：`consult-*` / `verifier-*` 无 Write 工具；它们的返回由 Super Agent 写入 artifact 文件后再 `advance --artifact`。
- **人工门**：flow 里 `gate=yes` 的步骤必须 `--by user` + `--note`/`--artifact`；Super Agent 不得代签。人工门默认 ≤2 处/flow，只在不可逆操作前（发布/删除/上云对外）或跨领域范围确认处设置。
- **异常**：子代理返回 `STATUS: ESCALATE` 或 BLOCKED → 读 artifact 判断，必要时升级模型/拆小/问用户；不硬磨。
- **恢复**：上下文压缩后先读 latest board（`teamflow.py status`），以看板为准，不信记忆。

## 4. 卡片规范（用户只读这三行核心）

进度卡（进行中回报，≤5 行）：
```
[Agent Team] <任务> · <flow> · 进行中 2/6
当前: <步骤>(<角色>)  下一步: <步骤>(<角色>)
卡点: 无
```

决策卡（人工门/叫不准，≤8 行）：
```
[决策] <问题一句话>
A. <选项> — <利/弊一行>
B. <选项> — <利/弊一行>
推荐: <A/B>，因为 <一行>
需要你确认: 回复 A/B 或补充要求
```
选项用 `AskUserQuestion` 呈现时保持同样口径（推荐项放第一）。

交付卡（收口，≤6 行）：
```
[完成] <任务> · 验收 <PASS/FAIL/UNCERTAIN>（<模型>）
产物: <路径 1>、<路径 2>
未验证项: <无/列表>
上云: <已推/失败原因>
```

## 5. 角色与 Skill 隔离

| 角色 | 主责 | 默认子代理 | 专属 Skill 包 |
|---|---|---|---|
| product | 拆解/判据/方案/成稿/卡片 | consult-glm54、consult-opus55（只读）；落盘用主会话/dev-flash | 本 skill + writing-plans / brainstorming + 领域 1 个 |
| dev | 实现/调研/回归/制作 | dev-flash、dev-qwen38、qwen4-local、qwen4-runner、research-mm31 | 本 skill + 项目域 1 个 + 路由 1 个 |
| test | 独立验收/回归证据 | verifier-deepseek、verifier-multimodal | 本 skill + dual-model-acceptance + 领域验收 1 个 |
| ops | 上云/归档/发布/通知 | 主会话、qwen4-runner | 本 skill + wky-agent-cloud + storage-routing |
| harness | flow/角色/prompt/路由维护 | consult-glm54、consult-opus55、bench-glm53f | 本 skill + skill-registry + writing-skills |

- 角色细节与 Mentor 笔记见 `roles/<role>.md`；派发时把「专属 Skill 包」写进任务书，声明「只加载这些 SKILL.md，单任务 ≤3 个」。
- 模型路由沿用现有铁律：`glm53-trial-quota-routing`（体验套餐）、`qwen4-local-dispatcher`（本地 Qwen4 单槽）、`opus-model-routing`（外网 <upstream>）、`decision-search-routing`（搜索）。

## 6. 现有 Agent Flow

| flow | 何时用 | 步骤骨架 | 人工门 |
|---|---|---|---|
| `research-report` | 调研/评估/选型 | plan → research_a ∥ research_b → synth → verify → publish | 无 |
| `dev-round` | 开发轮/夜航/闲时接力 | plan → impl → regress → verify → ledger | 无 |
| `content-delivery` | 试卷/PPT/文档/资料包 | brief → build → verify → publish | 无 |
| `release` | 发版/更新日志/部署 | test → version → changelog → gate_deploy → deploy → notify → feedback | gate_deploy |
| `game-dev-round` | 战争风云 / 行健风云开发轮（读 profile） | recon → impl → regress → verify → deploy → ledger | 常设自动部署；停用/改红线需人工门 |
| `qwen4-dispatch` | MSI 本地 Qwen4 任务分配（单槽） | intake → triage → local_exec → cloud_overflow → verify → report | 无（电源/停 runner 例外） |
| `maintenance` | 定期维护（基础设施+知识库，去重既有维护员） | collect → triage → infra_fix ∥ knowledge → verify → report | 停用/删除旧任务需人工门 |

### 项目 Profile（`profiles/*.json`）

| profile | 用途 | 关键事实（2026-12-14 实测） |
|---|---|---|
| `warfront` | 战争风云开发轮 | 账本 `v5/cloud/v520/R37-ledger.md` 文末已到 R43b(5.8.19)；**头部/哨兵 `R37 done=false` 与账本不一致**，recon 先对账；专属会话 `sess_223b64a4…` 不抢占 |
| `xjfy` | 行健风云开发轮 | `GENSHIN-LEDGER` ALL-DONE + SEG-9 复测；`GENSHIN-PART2-TASKBOOK.md` 未开工等用户口令；**禁 MSI Qwen4/贵通道** |
| `qwen4` | MSI Qwen4 任务分配 | 网关 :18805 / frontdoor :18807 / tasks :18806；MSI Strata 单槽 128K；`WP_WU_RunnerD_5min` 批量 runner；`qwen4_route.py` 分诊 |
| `maintenance` | 定期维护 | `WP_DailyCheck_0645/0800/1000` + `WP_AgentCheck_0800/1000`（唯一 DSF 维护员，clean 时不启动）；flow 只消费报告不重复派单 |

- `teamflow.py profile <name>` 查看 profile；flow 前先读，把其中路径/红线摘要写进任务书。
- 加新 flow：复制 `flows/_template.md` 为 `<id>.md` → 写 frontmatter(`id/name/description/triggers`) + 7 列表格 → `teamflow.py validate` 通过后可用。
- 固化门槛：同一 SOP 重复 ≥2 次才建 flow；建完登记 `skill-registry`。
- 迁移 runbook/用户侧动作见本工作区交付物 `agent-team-migration/`（分阶段、回滚、DoD）。

## 7. 与硬规则衔接

- **双模型验收**：T2+ 任务开工前 `acceptance.py start`；flow 的 `verify` 步骤调 `verifier-deepseek`，报告带 nonce；PASS 后才 `finish` 收口。
- **及时上云**：flow 的 `publish`/`ledger` 步骤必须落 `wkycloud output push` / `context save` 或 `publish-skill` / `publish-memory` 记录；失败重试一次后仍失败要在卡片里写明。
- **skill 选层**：开工先看 `skill-registry`；单任务 SKILL.md ≤3 个。
- **红线**：不改凭证/power_policy/AGENTS.md 硬规则；<phone> 严禁重启；MSI 电源走工具闸门；夜间 23:30–06:40 非开发重负载不主动发起。
- **夜间**：flow 的 `dev-round`/`research-report` 可夜间跑；渲染/本地大模型批量等遵守 `night-cpu-quiet-mode`。

## 8. 命令速查

```bash
PY="/c/Program Files/Python312/python.exe"
TF="<home>/.zcode/skills/agent-team-flow/scripts/teamflow.py"

"$PY" "$TF" validate                              # 校验所有 flow 定义 + profile
"$PY" "$TF" profile warfront                       # 查看项目/工作流 profile（warfront/xjfy/qwen4/maintenance）
"$PY" "$TF" list                                  # flows + profiles + 当前项目 runs
"$PY" "$TF" start research-report --title "评估 XX"   # 新建 run（输出 run_id 与 board.html 路径）
"$PY" "$TF" start game-dev-round --title "warfront R44 开发轮"   # 游戏开发轮（先读 profile）
"$PY" "$TF" start qwen4-dispatch --title "本地 Qwen4 晚间批次"  # MSI Qwen4 任务分配
"$PY" "$TF" start maintenance --title "每日维护分诊"            # 定期维护（去重既有维护员）
"$PY" "$TF" status [run_id]                        # 步骤状态
"$PY" "$TF" claim <run_id> <step> --by dev --agent-type research-mm31   # 原子认领（防重复派发）
"$PY" "$TF" advance <run_id> <step> --status in_progress --by dev --agent-id agent_xxx
"$PY" "$TF" advance <run_id> <step> --status done --artifact .zcode/team/.../plan.md
"$PY" "$TF" advance <run_id> gate_deploy --status done --by user --note "用户确认上线"
"$PY" "$TF" card [run_id]                          # 用户卡片（≤6 行）
"$PY" "$TF" board [run_id] [--print-md]            # 看板文件路径/内容（board.html/md/json）
"$PY" "$TF" cancel <run_id> --reason "改期"
```
run 数据落在 `<项目根>/.zcode/team/runs/<run_id>/`：`board.json` / `board.md` / `board.html`（静态白板，按依赖分阶段展示并行步骤与人工门）/ `journal.jsonl`（追加式日志）/ `locks/` / `inbox.md`（人工门就绪时生成）。
交接文件模板：`templates/handoff.md`（目标/约束/已完成/未完成/产物路径；跨会话搬上下文只贴这个）。

## 9. 反模式（坑表）

1. **看板过重**：不要每步找用户确认；默认卡片三字段，人工门 ≤2 处。看板是状态材料，不是审批流。
2. **只读子代理写文件**：`consult-*`/`verifier-*` 无 Write，必须主会话落盘后再 advance，否则 `--artifact` 报产物不存在。
3. **灌历史**：任务书粘贴前序总结 = Super Agent 退化成上下文搬运工；只给路径与接口。
4. **缺交付物放行**：`advance --status done` 会校验 artifact 存在；不要用 `--note` 冒充产物（gate 步骤除外）。
5. **重复派发**：上下文压缩后先看 board；`in_progress` 步骤不重派，避免重复烧 token。
6. **伪造人工门**：gate 步骤必须 `--by user`，Agent 不得代签；用户没确认就保持 pending 并在卡片里问。
7. **把 Flow 写死成代码**：flow 定义是 markdown 表格，由主会话解释执行；只有状态机/看板由脚本固化。
8. **一次改多个 flow 不验证**：改完先 `teamflow.py validate`。
