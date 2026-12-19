---
name: night-quota-dev-flow
description: 夜航额度开发预约流程——利用 GLM-5.3 体验套餐夜间免费额度（23:00 起），由 dev-flash/playtest-flash 子代理自主完成"进度速览→简单遗留→长程规划→分轮试点开发→独立验收→完善循环→晨间收尾"的整夜开发任务；适用于 warfront 等任何可无头验收的项目。触发条件：用户要求"夜间/额度/体验套餐/夜航开发某项目"或要求固化预约开发流程时加载。
---

# 夜航额度开发流程（night-quota-dev-flow）

> 实例首战：warfront 2026-11-10 夜（计划书 `<home>\agent-output\night-dev\2026-11-10-warfront-night-plan.md`）。本 skill 是通用流程，任何项目按"五要素"套用。

## 流程总览（四阶段 + 收尾）

```
[预约] CronCreate 一次性 23:00 触发（额度窗口开启）
  ↓
A 进度速览(≤30min)：读版本报告/SPEC/PROGRESS + 跑一次基线回归取证 + 云端 recall 补充 → 遗留任务分级表
B 简单遗留(≤1.5h)：每项一轮 dev-flash，轮限时 40min，改完必跑回归，不绿不进下一项
C 长程规划(≤1h)：dev-flash 起草 SPEC（PART 化：数值表/验收口径/非目标），主会话裁决
D 试点开发(至 06:30)：仅取 P0 的 1 个子系统拆 3-5 轮；每轮 dev-flash 开发→build→回归→新断言绿；每 1-2 轮 playtest-flash 独立验收
收尾(≤1h，硬停止线 09:00)：报告/PROGRESS/上云/资源清理
```

## 五要素（换项目时逐项替换）

1. **项目与验收基线**：项目路径 + 回归命令与全绿标准（warfront= testlab 19/19 + spectate 判据 + realTimeFactor 不退化；其他项目换对应测试）
2. **遗留任务来源**：PROGRESS/REPORT 遗留章节 + 云端 recall（版本号关键词）+ 本机 memory 待办
3. **分轮规则**：每轮一个子系统；提示写死改哪些函数/不许碰哪些 PART/测试怎么跑/限时；超时 pkill 掐轮开定向补丁轮（比硬等便宜）
4. **验收与完善机制**：独立口径复核（playtest-flash 或自写断言），**diff 测试文件红线**（防 AI 改测试迁就实现）；FAIL→定向补丁轮限 2 次→仍败回滚记录，不硬磨
5. **红线与停止线**：不碰生产环境、不部署、不付费/删数据；09:00 硬停止；额度耗尽或连续 3 轮无进展提前收尾

## 预约方法（固化操作，两种模式）

**模式①（标准，新聊天窗口）**：已有定时任务的会话无法 CronCreate（平台限制：会话绑定任务时报"Cannot create a scheduled task inside a session that already belongs to a scheduled task"）→ 让用户开新聊天，用：

```text
CronCreate:
  cron: "0 23 <日> <月> *"   （一次性, recurring=false；额度到点即开工）
  prompt: 指向计划书路径 + 五要素要点 + 子代理指派（dev-flash 开发/playtest-flash 验收）
计划书: agent-output/night-dev/<日期>-<项目>-night-plan.md（阶段ABC D+收尾+红线）
```

**模式②（任意会话直接发起，2026-11-10 已验证）**：从当前会话启动**后台 general-purpose 编排代理**（run_in_background=true），其职责=自等额度到点（sleep 300 循环）→ 冒烟探测 dev-flash 可用性（provider 可能 23:00 才激活，探测失败每 15min 重试至截止）→ 逐轮前台派 dev-flash/playtest-flash（run_in_background=false，单轮超 55min TaskStop 掐轮）→ 按红线收尾上云。编排代理自身保持轻量（只调度/验证/裁决），重活全在套餐内。

- **供应商探测要点**：体验套餐 provider（bigmodel-start-plan/GLM-5.3-Flash）在额度窗口外报 `provider-not-found`，属正常，不是配置错误
- 主会话只编排与裁决；错峰检查：与每周例行（周三/周日 20:00）、其他预约任务窗口比对
- **午夜错峰硬门（2026-12-16 起）**：多任务夜间批次必须按 skill `night-task-stagger` 排程（并发≤3、00:00-01:00 启动静默、23:30/23:45 各 1 个、01:00 起每 30 分钟 1 个、08:50 硬停）；单个任务也按槽位启动，不要跟其他午夜任务一起挤在 00:00-01:00（7-8 会话并发已实证触发 ZCode 共享运行时 watchdog 回收）
- "尽早发起"：额度到点前先把计划书建好、代理挂上等待

## 收尾清单（缺一不可）

1. `NIGHT-REPORT-<日期>.md`（状态/遗留分级/改动/回归与验收证据/realTimeFactor 或等价性能看板/未竟与下一步）
2. 项目 PROGRESS 追加；版本串不动（试点不上线，上线需用户确认）
3. `wkycloud context save --project <项目名> --title "夜航开发<日期>-..." --file 报告` + `output push`
4. 杀本夜启动的进程（node/playwright/子代理残留）、关窗口、资源快照对比
5. 上午向用户汇报：一句话结论 + 报告路径

## 坑表（持续补充）

- **【2026-11-10 用户新规·最高优先】不接手有专属会话的项目**：warfront（战争风云）有专门会话开发，永不接手/不催办/不安排夜航/不派子代理。任何夜航目标必须由用户当次指定项目，编排代理不得自行选题
- dev-flash/playtest-flash 为体验套餐子代理（不计 token），主会话模型照常计费——编排尽量轻；供应商窗口外报 provider-not-found 属正常（重试即可）
- AI 自测会"改测试迁就实现"：验收必须 diff 测试文件（warfront 已有先例：干扰光环几何断言）
- 长轮主动掐：`pkill -f "<代理命令特征>"` 后自跑测试判定，再开补丁轮
- 看海类验收必须记录 realTimeFactor（或等价性能列），否则性能退化不可见
- 与其他预约错峰：注意 20:00 例行先跑完再开夜航窗口
