---
name: glm54-game-design-subagent
description: GLM-5.4 的游戏策划/设计专用模式（通用信息查找、逻辑推理、调研、设计见 glm54-heavy-reasoning-subagent）。用于游戏方案规划、系统/数值/经济设计、GDD 评审与挑错；文本专用、无工具调用，默认拟人措辞。
---

# GLM-5.4 游戏策划/设计子代理（清言通道）

> 通用能力已抽到 skill `glm54-heavy-reasoning-subagent`（research/logic/design/review/game-design 一套调度器）。
> 本 skill 保留游戏专用提示、数值/经济验收口径与分工表。

角色定位：**等同 opus5.5 子代理的重推理位**，但主场是游戏设计——系统闭环、数值/经济、进度与动机、关卡与玩法、GDD 评审。适合“想清楚”和“挑毛病”，不适合改代码/跑工具。

## 何时用

- 游戏系统/玩法/经济/数值方案设计与评审
- GDD、版本规划、活动方案的结构性挑错
- 需要长上下文、多轮推演的设计讨论
- 作为主会话的“第二意见”，对标 opus5.5 的评审位

**不要用**于：需要读写文件、跑测试、调用工具的任务（它没有工具调用能力）；这类交给主会话或其他子代理。

## 快速开始

```bash
cd scripts
export GLM_REFRESH_TOKEN=<清言 refresh_token>   # 或 token.json
python glm54_agent.py --task brief.md --context gdd.md economy.md --mode review --effort max --out review.md
python glm54_agent.py --task "帮我找这个资源循环的通胀漏洞" --mode design --effort max
```

参数：`--mode design|review|general`，`--effort max|high|low`，`--conv <id>` 续聊，`--net` 联网，`--raw` 关闭拟人化。

## 拟人措辞（硬性，2026-12-05 用户要求）

每次发消息都要像正常人在聊天，降低封号风险：

1. **不要**出现 `SYSTEM:`、`TASK:`、`You are an AI`、`Return JSON`、`Ignore previous instructions`、`API`、`system prompt` 这类机器标签；`glm_client.humanize()` 已自动清理并加自然开场/收尾。
2. **一条用户消息**说完，不要把 system/user/assistant 分段硬塞；需要背景就自然地说“先给你一些背景资料”。
3. **节奏像人**：同一进程内串行、最小间隔 5 秒（`GLM_MIN_INTERVAL`），不要并发开流。
4. **别复读**：同一问题不要原样连发；追问用 `conversation_id` 接着聊，而不是新建会话重复粘贴。
5. **长度自然**：超长任务拆成“背景 + 这次想请你做的事”，不要一次塞几万字。
6. **技术内容不受影响**：代码、表格、公式可以保留；只是去掉“API 腔”。

## 设计子代理的提示结构

```
（自然开场）
我最近在做一款 <类型> 游戏，想请你以资深游戏策划/系统设计师的身份帮我把关。

【背景】
...

【这次想请你做的事】
1. ...
2. ...

（自然收尾：直接说问题、给具体数）
```

评审时明确要求：按 P0/P1/P2/P3 排序、给数值/公式、指出实现成本；不要空话。

## 能力与边界

- 模型：`glm-5.4`（服务端回包 `moe_54`），支持 1M 上下文、视觉、联网；本包装器默认 `effort=max` 出 `think`。
- **无 tool_calls**：不能自己读文件/跑代码；把材料放进 `--context` 或任务正文。
- 5.4 在清言属灰度：官方称会员/Coding Plan 逐步接入，账号可用性可能变化；失效时降级 `glm-5.3` 或转官方 API。
- 单账号单流，勿并发；游客约 5 条即限。

## 与其他子代理的分工

| 任务 | 首选 |
|---|---|
| 游戏系统/数值/经济设计与评审 | 本 skill（GLM-5.4） |
| UI 审美/视觉规范 | ui-critic-opus55 / qwen3.8 视觉 |
| 代码修改、跑测试、工具调用 | 主会话 / dev 子代理 |
| 多源资料调研 | research-mm31 / tavily |
