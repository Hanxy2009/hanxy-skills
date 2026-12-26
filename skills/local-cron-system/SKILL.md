---
name: local-cron-system
description: 本地工作站稳定定时任务体系（2026-12-19 投产）——L1本地schtasks(0token)/L2无头短会话(预算帽)/L3 ZCode automation/L4外派 四层路由；重启后存活三重保障；同会话反复设置=1条创建+N次CronUpdate；防无限循环七军规+创建前机检 lc.py validate；登记簿 registry.json 唯一事实源+看门狗每30min自检。触发：定时任务、计划任务、cron、automation、自动化任务、定时提醒、周期任务、防止循环烧token、任务重启后没跑。
metadata:
  type: project
---

# local-cron-system：本地工作站定时任务体系

> 背景：云端 automation 每次 fire = 一次 LLM 会话（token 成本），且 ZCode 每日 09:00 定时重启会收割一切。
> 本体系把**确定性工作揽到本地零 token 层**，LLM 只留决策点；登记簿+机检+看门狗防无限循环。
> 事实源：`<home>\bin\localcron\registry.json`；工具：`<home>\bin\localcron\`。

## 一、平台事实卡（动手前先看）

| # | 事实 | 依据 |
|---|---|---|
| 1 | **一个 ZCode 会话只能绑 1 条定时任务**，第 2 条 CronCreate 报 `Cannot create a scheduled task inside a session that already belongs to a scheduled task` | 2026-12-17、12-19 三次实证 |
| 1b | **绑定型 automation fire = prompt 注入绑定会话继续跑**（消耗该会话上下文与模型，上下文随 fire 增长）；无绑定条目（UI 建）才每次新开会话；一次性条目 fire 后自动 `completed/enabled=false` | 12-19 冒烟全链路实证（00:14:00.796 触发→00:14:15 心跳落盘） |
| 2 | 同会话内对已绑任务 **CronUpdate 可反复修改**（时间/prompt/标题） | 12-19 实测 13→14 分 |
| 3 | UI「自动化→创建定时任务」建的条目**无会话绑定**（target_task_id=None，每次按项目工作区新建会话）；工具路径默认模型，UI 才能选模型 | offpeak-relay §15 |
| 4 | automation prompt **必须全绝对路径**——运行会话工作区与建单会话无关，相对路径=静默失败 | §15 实证 |
| 5 | ZCode.exe 由 HKCU Run 开机自启 → 重启后 automation 自动恢复；**app 不运行=不触发；错过的点不补跑**，靠下次周期触发 | 12-19 实测注册表 |
| 6 | schtasks `StartWhenAvailable` 补跑**仅当当前时间仍在触发器窗口内**；一次性触发器起点设在过去且无重复=永不补跑 | MS 文档+网采 12-19 |
| 7 | 每日 09:00 `RW_DailyReboot_0900` 重启收割一切后台任务；03:30 `BackupLocalZCode` 重 IO，避开放大磁盘 IO 的任务 | hardware-status |
| 8 | `zcode -p` 无头单提示支持 `--resume <sess>` 续会话、`--disallowed-tools` 剥工具、`--mode build|yolo|...`、`--cwd` | 0.18.4 --help |
| 9 | 闲时轮/automation 内自我建票建自动化=契约禁止（CronCreate 工具文档明文） | offpeak-relay §五 |

## 二、四层路由表（新定时任务先选层）

| 层 | 载体 | token | 重启存活 | 硬杀 | 适用 |
|---|---|---|---|---|---|
| **L1 确定脚本** | schtasks + Python/PS 脚本 | **0** | ✅ StartWhenAvailable 补跑 | taskkill / `schtasks /change /disable` | 心跳/巡检快照/日志轮转/提醒播报/错峰门禁——**默认首选** |
| **L2 无头短会话** | schtasks → `lc_run_l2.py` → `zcode -p` | 有帽（timeout+窄prompt） | ✅ 同 L1 补跑 | timeout 整树击杀 | 周期性需要一点模型判断的决策点 |
| **L3 应用内 automation** | CronCreate/CronUpdate | 每 fire 一次会话 | ⚠ 依赖 ZCode 自启（已配） | 仅 CronPauseSelf/CronDelete（无进程杀） | 必须用产品内工具链（OffPeak/SendToSession/CronList/文档面板）的任务 |
| **L4 外派** | `dispatch.py --target any\|pi\|msi` / msi_heavytask / 闲时票 | 对端 | 服务端留队 | 服务端拒绝 | 本地工作站 之外的算力 |

**降层判据**：审查一条 L3 automation 的 fire 实际在干什么——80% 是 Bash/文件操作 → 降 L1；需要模型判断但不需要产品工具 → 降 L2；必须产品工具链 → 留 L3。频率 <30min 的 L3 一律降 L1。

## 三、设置流程（同一会话反复设置的标准动作）

1. **选层**（按上表）→ 写任务书。
2. **机检**（L3 必过，L2 prompt 也建议过）：
   `python <home>\bin\localcron\lc.py validate --prompt-file <文件>` → `VALIDATE-OK` 才许创建。
3. **创建**：
   - L1：`python <home>\bin\register_onetask.py every <名> <脚本.py> <分钟>`（或 `once <名> <脚本.py> <HH:MM>`；内置 StartWhenAvailable+电池豁免+注册后硬校验 Action 拆分）。
   - L2：`python <home>\bin\localcron\mk_l2_task.py every|once <名> <prompt文件> <分钟|HH:MM> [--timeout 600]`（自动生成 spec+wrapper+注册，内置防循环三闸）。
   - L3：**CronList 查重 → 无重名才 CronCreate**；本会话已绑 1 条则改走 UI（无绑定）或降层，**不换会话硬试**。绑定的宿主会话应为**专用轻量会话**——每次 fire 都向它注入 prompt，绑到主工作会话会上下文滚雪球。
4. **登记**：`registry.json` 加一行（layer/carrier/schedule/预算/停止条件/review_by）——登记簿是唯一事实源，会话死了下个会话靠它接管。
5. **修改**：L3 一律 **CronUpdate**（工具契约禁止删了重建）；L1 改 `power_policy.json` 式参数源或重注册；两边同步改登记簿。
6. **删除**：L3 = CronDelete + 登记簿移除；L1 = `schtasks /change /tn <名> /disable` 或删除 + 登记簿移除。
7. **核对**：`python <home>\bin\localcron\lc.py list`（登记簿+schtasks 实时状态+L3 心跳）。

## 四、防无限循环七军规（token 浪费防线）

1. **创建前机检**：`lc.py validate` 拦截禁词（创建/新建任务与自动化、CronCreate/OffPeakCreate、重新安排/建票、下一票/留给后面）+ 必备段（【目标】【停止条件】【预算】【禁止段】）+ 绝对路径检查。否定句（不得/禁止/不重试）不误报。
2. **禁自繁殖**：任何 automation/L2 prompt 不得创建、修改、调度任何新任务（一跳原则：可派子代理干活，不得再调度）。
3. **有限性默认**：非明确长期任务一律 `recurring=false`+maxRuns；周期任务必须带【停止条件】（满足条件 CronPauseSelf / 到期未续期 CronPauseSelf）+ 登记簿 `review_by` 日期。
4. **失败不自愈**：prompt 禁写「失败则重试/重新安排/另开任务」——那是给自己装无限循环引擎；失败直接结束，等下次自然触发或人处理。
5. **频率下限**：L3 ≥30 分钟；更高频一律 L1（行业事故首因=2 分钟级 cron×8h=243 次无人察觉）。
6. **预算三闸**（L2 内置）：`--disallowed-tools CronCreate,OffPeakCreate,Agent`（物理断繁殖）+ timeout 硬杀 + `--mode build`（非 yolo）。
7. **周审计**：`lc.py check`（看门狗每 30min 自动跑）+ 每周 `token_kpi.py --days 7` 对照登记簿——心跳行数/会话数异常即清理孤儿。

**心跳链**：L3/L2 prompt【收尾】强制追加一行到 `logs/hb-<id>.jsonl` → 看门狗按 `period_min×3` 阈值验活 → 过期写 `logs/ALERT-latest.md`。L3 automation 无本地硬杀，心跳+ALERT 就是它的「监控电极」。

## 五、重启后存活设计（三重保障）

1. **L1**：register_onetask.py 已内置 `StartWhenAvailable`（错过即补，前提触发窗未过期）+ 电池豁免；关键任务可加启动触发器（延迟 1-2min 等系统就绪）。
2. **L3**：ZCode.exe HKCU Run 自启（已配，勿删）→ automation 随 app 恢复；错过的触发点不补跑，所以**关键 deadline 任务不许只放 L3**。
3. **看门狗**：`LocalCron_Watchdog` 每 30min 跑 `lc.py check`（零 token）：L1 全 Ready？ZCode.exe 活着？L3 心跳新鲜？异常写 ALERT，09:00 重启后由 StartWhenAvailable 自动补跑。

## 六、工具速查

```bash
python <home>\bin\localcron\lc.py check                    # 看门狗单轮（无参同效）
python <home>\bin\localcron\lc.py list                     # 登记簿+实时状态
python <home>\bin\localcron\lc.py validate --prompt-file <f>  # L3 创建前机检
python <home>\bin\localcron\lc.py heartbeat --id <id> --note "结果"  # 运行尾写心跳
python <home>\bin\localcron\lc.py status --json --all      # 全量快照(93任务分类态,中控台数据源)
python <home>\bin\localcron\lc.py toggle <任务名> on|off    # 白名单开关(名字必须完整登记于 registry)
python <home>\bin\localcron\lc.py cleanup --json           # 僵尸盘点(只列命令不执行)
python <home>\bin\localcron\mk_l2_task.py every <名> <prompt文件> 60   # 注册 L2
python <home>\bin\register_onetask.py every <名> <脚本.py> <分钟>      # 注册 L1
# 模板: templates\l3-prompt-template.md  templates\l2-headless-template.md
# 日志: logs\watchdog-<日期>.jsonl  logs\ALERT-latest.md  logs\hb-<id>.jsonl  logs\l2-runs.jsonl
```

### 模型切换 SOP（2026-12-19 实战：全量切 GLM-5.3-Flash 个人套餐）
- **CronUpdate 不能改 model（工具契约明文）**——唯一路径=ZCode 桌面 UI 编辑页：自动化 → 点任务卡 → 编辑页右下「选择模型」→「个人」分组 → GLM-5.3-Flash → 保存。
- CUA 要点：①卡片 AX 点击不稳（描述文本/容器混在一起），点后必须验证「选择模型」按钮出现，没出现就试下一个匹配元素或坐标路径；②**保存后列表回顶**——滚动定位必须与改模型同 cell 完成；③先点筛选「**进行中**」：它=当前会 fire 的全集（通常远比全部少，本机 26 会话只对应 7+1 条），已完成/暂停卡不 fire 无需改；④周期任务处于「已失败」态同样可改模型，改完等下次触发验证；⑤闲时任务 Tab 不动（免费池，切个人套餐反而烧额度）。
- **动态重建型任务**（每晚/每天由派发器或人工新建一次性，如 0800/1000 巡检、行健交棒）：旧卡已完成不可改，模型由**建单方**决定——把建单方（14:00/20:00 派发巡检）切到目标模型即继承。
- 验证：改完后下一次 fire 查 model_usage 的 provider/model（sqlite 只读聚合）；UI 卡片模型值只在编辑页可见。
- 失败排查路径：UI 卡「已失败」但宿主会话无对应 model_usage 行 = **fire 层失败**（未达模型调用，常见=午夜资源门禁 zcode_procs>72/dispatch 被拒）；有 model_usage 但 status 非 completed = 执行层失败。
- **⚠ 无头 zcode -p 默认模型坑（2026-12-20 实战）**：CLI 无头会话不按 defaultModelSelection（个人 GLM），按 `provider_config.json → config.providerOrder` 首位取可用 provider——混元桥本地常驻永远"可用"，排第一时无头任务全部落到 hy4flash-free → `Model does not support tool calls` 一发即断（混元不支持 ZCode 工具协议）。修复=providerOrder 把个人套餐置首、混元挪末位（备份 `.bak-*`）；验证=无头探测"输出模型id"看 model_usage 归属。**凡 schtasks/脚本驱动的 `zcode -p` 无头任务，先确认 providerOrder 首位不是混元**（agent_check.py/hourly_agent.py 已受害；lc_run_l2 同机制受益）。
### 中控台统一管理面（2026-12-19 接入）
- 入口：总控台第 6 Tab「定时」（本机 `http://127.0.0.1:18820`，tailnet `https://wu-<pi-node>.<tailnet>.ts.net:10003`）——健康芯片总览/L1 家族卡(可开关)/L3 只读卡/未登记任务/僵尸区(只给复制命令不执行)。
- 链路：前端 → `GET /api/v1/crons` + `POST /api/v1/crons/toggle`（control 级：WRITE_ENABLED+cross-site 403+audit intent/outcome 双写）→ `zongkongtai/crons.py`（120s 缓存，失败回退旧缓存标 stale）→ `lc.py status/toggle`（唯一采集/操作器）。
- 安全边界：toggle 白名单=任务名必须**完整**出现在 registry.json（未登记一律拒绝）；不提供删除只给命令；L3 产品托管只读。
- ⚠ 登记名精度坑：registry members 里写缩写名（如 `本地工作站_Runner_30min` 漏 `WP_` 前缀）→ 已登记任务 toggle 被白名单误拒。登记名必须与真实 schtasks 任务名全字一致（WP_本地工作站_Runner_30min 实测教训）。
- 截图回归：`python <home>\bin\zongkongtai\scripts\crons_shot.py`（390 视口断言 fam/auto/toggles/overflow/console-error）。

## 七、坑与边界

- **validate 误报**：机检是行级否定词白名单，绕不过语义级伪装——机检过了仍需人/会话一眼复核；这是第一道门不是唯一一道。
- **绑定型 fire 是会话注入不是新会话**：宿主会话上下文随每次 fire 滚雪球——用专用轻量会话承载绑定，或多条任务走 UI 建无绑定条目。
- **PowerShell `-in` 数组**必须 `@('a','b')` 形式，JSON 风格 `["a","b"]` 解析失败（12-19 实测，症状=全部 MISSING）；ConvertTo-Json 会把枚举序列化成数字，需 `@{n='State';e={$_.State.ToString()}}`。
- **register_onetask.py 不支持脚本参数**——L2 用 mk_l2_task.py 生成的 wrapper 包装。
- **Git Bash 调 schtasks `/query` 被路径转换吃掉**（`C:/Program Files/Git/query`），用 PowerShell Get-ScheduledTask 或 `cmd //c`。
- L3 fire 在共享运行时上跑，夜间高峰并发受 night-task-stagger 硬门约束——automation 排期避开 00:00-01:00 启动静默区与 ≥3 会话时段。
- 本 skill 不改 14:00/20:00 两条既有 automation（别的 workspace/项目管）；它们已登记为迁移候选（纯派发可降 L2 省 token）。

## 八、相关

- `night-task-stagger`（午夜错峰硬门）、`offpeak-relay`（闲时票协议与 automation 平台事实）、`night-quota-dev-flow`（夜航预约两模式）、`token-budget-hygiene`（预算纪律）、`degenerate-loop-guard`（会话内退化循环止损）
- night-batch 模板：`<home>\bin\tokenopt\night-batch-TEMPLATE.md`（模式 A 无 LLM 脚本/B 账本交棒/C 一子任务一会话）
- 全网调研（2026-12-19）：StartWhenAvailable 窗口坑（MS Learn）、agent cron 防循环=max-steps/预算帽/熔断/告警/去重冷却（行业共识）
