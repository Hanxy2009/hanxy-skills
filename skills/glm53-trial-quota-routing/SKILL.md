---
name: glm53-trial-quota-routing
description: "GLM 体验套餐（start-plan）路由与窗口规律（2026-12-20 起降为可选免费溢出；默认优先 GLM-5.4/5.3-Flash 个人套餐，见 AGENTS「模型优先级」与 skill glm-personal-priority）。含三机制路由、派发前三步验证 SOP、provider-not-found 死路处置、窗口规律与历史踩坑。"
---

# GLM 体验套餐路由（start-plan；2026-12-20 起为可选免费溢出）

> **规则变更（2026-12-20）**：默认主力已切 **GLM-5.3-Flash 个人套餐**（复杂/升级用 GLM-5.4 个人套餐）；`dev-flash`/`playtest-flash` 已换芯为个人套餐。`start-plan` 体验池仅保留给 `glm54-trial*` 等可选免费代理，不再是默认/唯一通道。先按 AGENTS「模型优先级」判断；只有个人套餐不可用/限流或用户明确指定体验池时才走本 skill。

**一句话（历史机制说明）**：体验套餐（start-plan，GLM-5.3-Flash / GLM-5.4）的合法通道 = `Agent` 工具派发 frontmatter 钉死 `account:bigmodel-start-plan/...` 的子代理（当前为 `glm54-trial` / `glm54-trial-curator`）；**派发前必须过三步验证 SOP**；通道不可用时按「模型优先级」回退，不私自切到未授权池。

## 一、三机制模型路由对照（2026-11-10 实测）

| 机制 | 模型由谁决定 | 模型池 | 能否真调体验套餐 |
|---|---|---|---|
| **会话定时任务** CronCreate | 无 model 参数 → 触发轮用**会话模型** | 当前会话=个人套餐（计费） | ❌ 本身不能；只能在触发提示词里再派 dev-flash（工作跑体验套餐，但编排轮烧个人套餐少量 token） |
| **后台编排代理** Agent(run_in_background, subagent_type=…) | **frontmatter `model:` 字段钉死**（`.zcode\agents\<type>.md`） | `glm54-trial*` = `account:bigmodel-start-plan/GLM-5.4` = 体验套餐（`dev-flash`/`playtest-flash` 已于 2026-12-20 换芯个人套餐，不再走本池） | ✅ 体验池直连通道（池可用时） |
| **闲时任务** OffPeakCreate | model 参数只收"闲时允许模型"，默认=闲时池 | `account:bigmodel-offpeak-idle-plan/GLM-5.3(-Flash)` = BigModel **Idle plan** | ❌ 体验套餐不在闲时白名单；"闲时不计套餐额度"≠"体验套餐额度"，**两个不同的池** |

## 二、派发前三步验证 SOP（不过全绿禁止派真任务）

1. **读定义**：`<home>\.zcode\agents\glm54-trial.md`（和 glm54-trial-curator.md）frontmatter 的 `model:` 行——确认仍指向 start-plan 池（2026-12-20 起 dev-flash/playtest-flash 已为个人套餐）。
2. **查目录**：`ListModels` 工具——确认 `account:bigmodel-start-plan/GLM-5.3-Flash` 仍在 23+ 模型目录中。**目录里没有 = 池已消失**。
3. **跑探针**：派一个 1 分钟小任务给 dev-flash（读自己的定义文件 + `echo` 探针 + 一行 JSON 汇报）。若返回 `Cannot start subagent: Provider unavailable / 供应商不存在或不可用 [reason=provider-not-found; selection=account:bigmodel-start-plan/GLM-5.3-Flash]` → **通道死路，禁止派任何真任务**。

三步全绿 → 后台派发（run_in_background: true）；任何一步红 → 按第四节禁令处置。

## 二·补、窗口激活前置条件与 Workflow 路由（2026-11-10/11 实测）

- **窗口规律**：GLOBAL BUILD 3亿=工作日夜 23:00→次日 09:00；WEEKEND BUILD 5亿=周五 23:00→周一 09:00（手机 Web Remote Control 的 Start Plan 卡片可见「待生效/过期」时间）。
- **激活前置条件（11-10 夜实测）**：窗口到了池也**不会自动供给**——须先在 Start Plan 卡片点 **「+添加模型」选 GLM-5.3-Flash**，否则 23:00 后目录仍缺席（实测缺席 22 分钟）。只加条目不等于绑定完成：目录会短暂出现又消失（抖动），**以 dev-flash 派发探针为最终判据**。
- **桌面端 `/model` 交互选择器**是套餐清单的权威实时视图（无头 CLI 锁百炼池看不到它；Electron 无障碍树不透明，UI 操作走视觉+坐标，斜杠命令在输入框可用）。
- **Workflow 路由**：`CreateWorkflow(subagent_model="account:bigmodel-start-plan/GLM-5.3-Flash")` 是体验套餐跑批量开发任务的正规通道（用户点名该池时使用）；跨套餐路由会弹确认窗——用户可预授权主会话用 computer-use 代点默认批准（点击器与提交调用**放同一消息并行执行**，否则提交阻塞无法点击）。
- **夜间长跑禁用会话定时任务**（触发轮烧用户套餐）；工作流长跑的触发用**一次性 Cron**（23:03 提前量）或后台 bash 定时器承载，实际长跑在 workflow 里跑。

## 三、通道死亡时的处置（2026-11-10 实测踩坑）

- 实测错误签名：`provider-not-found; selection=account:bigmodel-start-plan/GLM-5.3-Flash`——宿主**安全失败、不悄悄降级**（这是防线，别绕它）。
- **处置顺序**：① 任务冻结，向用户报告"体验套餐通道不可用"并等恢复；② 已排队的错误池任务（如闲时任务）提醒用户去 Automations 页面手动取消——**TaskStop 工具不认 OffPeak 任务 ID**（独立任务系统，实测无效）；③ 禁止以下列任何方式"完成任务"：个人套餐会话模型亲自跑、百炼 cli/token-plan、deepseek、minimax、闲时池、highspeed 卡——**除非用户当次明确授权**。
- **恢复条件**：start-plan 池重新出现在 ListModels 目录（账户恢复体验套餐/运营商侧恢复）→ dev-flash 自动复活 → 先跑第三节探针再派真任务。

## 四、历史坑位（勿重蹈）

0. **2026-12-20 池构成变化**：ListModels 中 start-plan 池**仅剩 `GLM-5.4`**，`GLM-5.3-Flash` 条目消失——钉死 5.3-Flash 的 dev-flash/playtest-flash 派发报 provider-not-found，属池条目动态变化不是配置故障。新通道实测可用：`CreateSession(project, model="account:bigmodel-start-plan/GLM-5.4")` 直接建体验套餐生产会话（夜跑知识库全量产出实测；2026-12-20 深夜云端资源库内容级整理再次实测，GLM-5.4 胜任策展/评估/索引写作）；若要 Agent 通道，把 agent frontmatter 改钉 GLM-5.4（改动新会话才生效）。三步 SOP 照常执行，只是探针目标改为现存条目。
   - **坑 0a（同日实测）**：本会话内**新建** agent 定义文件（frontmatter 钉 start-plan）后经 Agent 工具派发，实测仍跑**会话启动快照里的旧池**（探针自报 individual-coding-plan/5.3-Flash）——"新会话才生效"对新建文件同样成立，Agent 通道当会话内改池=死路，必须探针后弃用。
   - **坑 0b（同日实测）**：CreateSession 建的产品会话（项目默认权限）**Write/Bash 必卡无人审批**（Read/Glob/Grep 可用）。绕行=纯文本交付协议：LLM 每回合以 `>>>FILE: 名 分片 i/n` … `<<<END` 输出全文（**单条 ≤4-5KB，>8KB 会被丢弃成空文本**），调用方转录落盘/机械合并；产物上云由调用方做。
   - **坑 0c（同日实测）**：排队的 SendToSession 消息在其后回合被逐条处理，会造成**重复交付**——按内容判重取最新版，不重发已收妥的分片。
   - **坑 0d**：rollout jsonl 不一定有该会话的 model-io 文件；池归属证据以 ①会话首答自报 "You are powered by…" ②ListModels 目录条目 为准。

1. **2026-11-09**：夜间"IPv6 直连全链路配置"任务误用 OffPeakCreate——以为"闲时免费"="体验套餐"，实际走的是 offpeak-idle-plan 池（不同额度池，用户未授权）。任务创建后无法用工具取消（TaskStop 无效），需用户 Automations 页面手动撤。任务冻结未运行，无副作用。
2. **2026-11-10**：实测 start-plan 池已从宿主消失（当日上午会话还在用它，说明池是动态的、**随时会失效**——每次派发前都必须重新验证，不能拿上周的结论用这周）。
3. 识别要点：会话开头的 "You are powered by account:xxx" 与 ListModels 目录是**实时事实**；agent 描述里的"体验套餐不计 token"只是**配置意图**，池没了就死。
4. **2026-11-20 凌晨（Start Plan 池拥塞夜）**：工作日夜窗口池**拥塞**，三种症状依次出现：①`Agent failed: user concurrency limit exceeded`（连派 2 次同败）②代理 running 但 45 分钟只完成读题（每请求极慢）③`Start Plan is busy and automatic model stream recovery reached the maximum retry count`（流恢复重试上限，任务失败）。**处置**：等 10 分钟缓解后原任务书重派；长任务任务书必须加「落盘纪律」——每完成 1 小步立即落盘再继续，单请求失败重试一次，仍失败把已完成部分落盘后以 PARTIAL 汇报断点，主对话按断点续派。**副产品**：错误串 "Start Plan is busy" 直接证实池归属（此前 jsonl `"model":"auto"` 验证不到路由终点）。

## 五、正确姿势模板

**后台派发（唯一合法通道，验证通过后）**：
```
Agent(subagent_type="dev-flash", run_in_background=true,
  prompt="任务书：背景/基线事实/步骤/DoD/硬约束/回滚 —— 必须自包含，子代理无主对话上下文；
          要求断点续作：进度实时落盘到指定文件，完成写 STATUS: DONE")
```

**确需定时**（先接受编排轮烧会话模型少量 token）：
```
CronCreate(cron="…", prompt="只做一件事：按以下任务书派发 dev-flash 后台代理并立即结束本轮：<任务书自包含>。
            不要自己执行任务本身；不要调用其他任何模型兜底。")
```

**闲时任务**：不用于体验套餐场景（模型池不同）；若用户明确接受闲时池才可用。

## 六、Start Plan 套餐窗口规律（2026-11-10 用户实锤，附手机截图）

- **体验套餐 = Start Plan 账户计划**，按时段开池：
  - **ZCODE GLOBAL BUILD：3 亿 token，工作日夜 23:00 → 次日 09:00**（周二~周四夜、周日夜）
  - **ZCODE WEEKEND BUILD：5 亿 token，周五 23:00 → 周一 09:00**
- 窗口外 `account:bigmodel-start-plan/*` **从 ListModels 目录消失**、dev-flash 派发报 `provider-not-found`——**这是正常时段行为，不是故障**，别去修供应商配置（provider_config.json 里 `account:bigmodel-*` 池是账户级自动供给的，用户自加的只有 bailian/minimax/deepseek）。
- 手机端查看：ZCode Web Remote Control → 自定义模型供应商 → Start Plan 卡片显示「待生效 今天 23:00 / 过期时间 次日 09:00」。
- **验证套餐调用的多手段**：①ListModels 看 `[current]` 标记与池条目 ②会话 env 行 "You are powered by account:…" ③`/model` 斜杠命令回显 ④`~/.zcode/cli/rollout/model-io-sess_*.jsonl` 里的 model 字段 ⑤Automations/任务卡目检。

## 七、夜间长跑任务调度铁律（2026-11-10 用户规则，最高优先级）

1. **禁止用会话定时任务（CronCreate）承载夜间长跑任务**——即使提示词里转派 dev-flash，触发轮与编排仍按用户套餐（个人套餐）计费。
2. 允许通道：**方案一 = 后台编排代理**（Agent dev-flash/playtest-flash，窗口内 23:00-09:00 优先）；**方案二 = 闲时任务**（OffPeakCreate，走闲时池 offpeak-idle-plan，用户已明确授权可用）；**方案三 = 窗口内把其他会话的模型切换为 start-plan**（体验套餐直接承载该会话自身的任务，最优）。
3. 方案三实现路径：`zcode -p "/model <id>" --resume <sessionId> --cwd <该会话目录>`；先在草稿会话验证 `/model` 无头模式可持久化，再应用到真实会话；注意其他会话若开着 TUI 窗口，切换后其窗口内模型显示需用户重开/自行确认。
4. 发现调用池不对 → **立即叫停**（TaskStop/任务冻结），自行复测三步 SOP 后再继续。

## 八、当晚夜间任务会话清单（2026-11-10 实查 db.sqlite）

| 会话 | 任务 | 计划时间 | 工作区目录 |
|---|---|---|---|
| sess_223b64a4 | warfront v5.2.0 开发轮 | 今晚 23:00 | .zcode\workspace\1793767628969-653694b2-f0eb-493b-8328-2ebc2da7e4e8 |
| sess_2561a481 | 高考做题试点+扩科长跑 | 23:05 → 06:00 | .zcode\workspace\1794024546904-176469b5-6887-42a2-9ce4-fdfd3c2a77ab |
| sess_42c4e73b | 试卷App夜班看护（六班次） | 23/1/3/5/7/9 | 同 warfront 工作区 |
| sess_fd0521b1 | 知识专题周更 | 周三/周日 20:00 | .zcode\workspace\draft-61b9913b-… |

会话模型持久化不在 session 表/本地 local_setting——走 `/model` CLI（无头验证路径见第七节方案三）。

## 相关

- [[exp-plan-dev-pipeline]]（分工：本 skill 管「派发前能不能派」——三机制路由/三步验证/死路处置；它管「派发后怎么编排」——断点纪律/并发探测/坑表 24 条）
- [[night-quota-dev-flow]]（夜航额度开发预约流程，直接消费本 skill §6 的窗口规律：工作日夜 23:00-09:00 / 周末 5 亿）
- [[opus-model-routing]]（分工：本 skill 管 **ZCode 内部模型池**——5.3-Flash 体验套餐/闲时池/会话定时任务三分辨；它管 **外部中转模型**——<upstream> 优先/喵牛全禁，2026-11-15 用户定版。两套路由互补，涉及「调外部 opus/gemini/gpt」走它）
