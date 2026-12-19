---
name: token-budget-hygiene
description: Token 预算与会话交接纪律的可执行流程（AGENTS「Token 纪律」细则）——开工估预算、~150k 主动 compact/换会话、账本交接、请求保险丝、回灌上限、夜批一子任务一新会话、首包缓存保稳定、每周 token_kpi 复盘。触发：token 预算、省 token、compact、上下文太大、换会话交接、账本交接、首包过大、请求次数超限、夜批模板、token_kpi。
---

# Token 预算与会话交接（2026-12-19 固化）

真源：`AGENTS.md`「Token 纪律」节（硬性）；工具与模板：`<home>\bin\tokenopt\`（`token_kpi.py`、`ledger-TEMPLATE.md`、`night-batch-TEMPLATE.md`、`logs\`）。本 skill 是把散在 AGENTS 与 token-opt 文档里的**可执行步骤**收口，避免每会话重走弯路。

## 一、开工（预算先行）

1. 非一句话任务先估预算：默认 **≤1.5B tokens/会话**；估超即拆为子任务 + 子会话。
2. 复制 `<home>\bin\tokenopt\ledger-TEMPLATE.md` 到任务 workspace 为 `LEDGER.md`，开工写死：目标 / 预注册验收判据 / 预算 / 禁止项。
3. 每完成一项立刻更新账本（已完成 + 证据 file:line/命令摘要；下一步按序）。

## 二、运行中闸门

| 项 | 阈值/做法 |
|---|---|
| 主动 compact/交接 | 上下文 ~150k（可调 120~250k）或任务分界点；优先 turn 边界；turn 内硬顶 200k 且距上次 ≥8 次请求 |
| 请求保险丝 | 每 turn ≤35 次模型请求；每会话 ≤200 次；触顶写账本换会话 |
| 机械检查合并 | 多条检查合并成一条 Bash；长输出先落文件再 grep/tail |
| 回灌上限 | 子代理返回 ≤2k token（结论+失败项+file:line）；单次工具输出 ≤3k（头+尾），全量落盘 |
| compact 后 | 先跑构建/测试重落地，不重读历史 |
| 保缓存 | 系统提示/AGENTS 前缀字节级稳定（静态在前、账本/时间戳在后）；首包中位目标 ≤35k |

## 三、交接（新会话唯一携带物 = 账本）

1. 交接前刷新 `LEDGER.md` 的「下一步」（含每项预估）与「已验证事实」。
2. 新会话只读账本 + 账本显式列出的文件，**不读历史对话**。
3. 定时任务绑定长会话时：每触发一子任务即按账本断点续作；150k 交接、每触发一子任务折衷（preinject 提示词已覆盖 5 个核心工作区）。
4. 夜批：长循环会话禁止跨夜复用——**一子任务=一新会话+账本交接**；机械轮询用无 LLM 脚本状态机，LLM 仅在决策点唤醒短会话；模板 `tokenopt\night-batch-TEMPLATE.md`。

## 四、每周复盘（周日）

```bash
python <home>\bin\tokenopt\token_kpi.py --days 7
```
输出日均 token、DSF 成本、首包、5h 峰值；异常（首包变胖/某类任务暴涨）→ 查是否新增了每会话注入项或长回灌，写进周巡检简报。

## 五、坑表

1. **定时任务绑定长会话 vs 跨夜不复用**：调度侧未改前，用「每触发一子任务 + 账本断点」折衷；不要把整夜循环塞进同一会话。
2. **预注入/AGENTS 前缀**：特异状态（今天日期、实时 PID）别写进高频前缀，会破缓存；特异事实去状态化。
3. **compact 后直接开干**：不重跑测试就继续写，会基于错误状态推进；先重落地。
4. **输出回灌**：Bash 全量 stdout（平均 9KB+）直接进上下文是最大浪费源之一；落文件+grep/tail。
5. **子代理返回冗长**：不收口/不给行数上限会撑爆主上下文；回传必须 ≤2k。
6. **会话预算 ≠ 输出预算**：涨的是重复上下文（cache read）；压缩优先砍重复注入与历史重读，不是砍结论。
7. **记忆/规则冲突**：Token 纪律以 AGENTS 为准，本 skill 只展开步骤；改了模板/阈值记得同步回写本 skill 与 AGENTS。

## 六、关联
`zcode-model-prompt-adaptation`（提示词分层/预注入）、`offpeak-relay`（闲时票账本）、`qwen4-local-dispatcher`（本地 Qwen 调度）、`night-task-stagger`、`agent-team-flow`（flow 账本）
