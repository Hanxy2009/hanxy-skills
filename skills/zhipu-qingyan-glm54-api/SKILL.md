---
name: zhipu-qingyan-glm54-api
description: 用智谱清言 App 的登录态稳定调用 GLM-5.4（文本/深度思考/联网/视觉/多轮）。当需要免官方 API Key、以个人账号低成本调用 GLM-5.4，或需要逆向清言 App 协议、抓 Flutter 流量、搭 OpenAI 兼容网关时使用。含签名算法、真实端点、请求体、SSE 解析、图片上传格式与全部实机坑。
---

# 智谱清言 GLM-5.4 稳定调用（App 协议）

2026-12-05 在 Redmi <phone>（root）+ 清言 3.9.0 上实机验证。**仅限个人自用**，不要对外提供服务；账号可能被限流/风控。

## 一句话流程

登录 App 拿 `refresh_token` → `POST user-api/user/refresh` 换 `access_token` → `POST agent-api/chat/stream`，`meta_data.selected_model="glm-5.4"` → 解析 SSE（`parts` 是累积快照）。

## 快速开始

```bash
cd scripts
export GLM_REFRESH_TOKEN=<refresh_token>   # 或写 token.json
python glm_client.py "你好" --model glm-5.4 --effort max --net
python glm_gateway.py --port 8099          # OpenAI 兼容 /v1/chat/completions
```

## 协议要点

- **签名**：`X-Sign = md5(f"{ts}-{nonce}-8a1317a7468aa3ad86e997d08f3f31cb")`；ts 为 13 位毫秒，倒数第二位替换为各位数字和的校验位（`(sum(digits)-digit[-2])%10`）。
- **端点**：`https://chatglm.cn/chatglm/agent-api/chat/stream`（**不是** `agent-api/stream`，也不是 `engine/stream`）。
- **模型**：`meta_data.selected_model`：`glm-5.4`→回包 `moe_54`；`glm-5.3`→`moe_53`；`glm-5.3-flash`→`moe_5turbo`。
- **思考**：`reasoning_effort:"max"` 才出 `think`；`deep_thinking`/`thinking` 在该端点返回空。
- **联网**：`meta_data.is_networking=true`，回包带 `【turnNsearchM】` 引用。
- **多轮**：传回上一轮 `conversation_id`。
- **视觉**：先 `POST productivity-api/file/chat_upload`（multipart 字段 `file`），消息内容用
  `{"type":"file","file":[{file_id,file_url,file_name,file_type}]}`；`image_url` 等格式无效。
- **认证**：游客 `POST user-api/guest/access`（约 5 条后限流）；正式 `POST user-api/user/phone_login`；刷新 `POST user-api/user/refresh`（Bearer refresh_token）。

## SSE 解析铁律

`parts` 是**累积快照**。按 `part.id` 覆盖取最后一份全文；直接 append 会得到 `OKOKOK`。`chat_stream()` 已按增量 diff 实现。

## 抓包（Flutter 专用）

清言的聊天流走 Dart，**不吃系统代理**：

1. `iptables -t nat -A OUTPUT -m owner --uid-owner 10259 -p tcp -d <chatglm IPv4> --dport 443 -j REDIRECT --to-ports 9443`
2. `ip6tables -A OUTPUT ... -d <chatglm IPv6> --dport 443 -j REJECT`（该内核无 ip6 nat）
3. `adb reverse tcp:9443 tcp:9443`；主机 `mitmdump --mode reverse:https://chatglm.cn --listen-port 9443`
4. 系统 CA 以 `<hash>.0` 放进 `/system/etc/security/cacerts`（root + tmpfs bind，免重启）
5. 收尾：删规则、清 `http_proxy`、`adb reverse --remove-all`、卸载 CA、停 frida

## 拟人措辞（硬性，2026-12-05 用户要求）

每次向清言发消息都要像正常人在聊天，降低封号风险：

1. 不要出现 `SYSTEM:`/`TASK:`/`You are an AI`/`Return JSON`/`Ignore previous instructions`/`API`/`system prompt` 这类机器标签；`glm_client.humanize()` 已默认清理并加自然开场/收尾。
2. 一条用户消息说完，不要硬塞 system/user/assistant 分段；背景用“先给你一些背景资料”自然引出。
3. 串行 + 最小间隔 5 秒（`GLM_MIN_INTERVAL`），不要并发开流。
4. 同一问题不要原样复读；追问用 `conversation_id` 续聊，不要新建会话重复粘贴。
5. 超长任务拆成“背景 + 这次想请你做的事”，不要一次塞几万字。
6. 代码/表格/公式可保留，只去“API 腔”。

需要原始提示词时用 `--raw` 关闭拟人化。

## 游戏策划/设计子代理

把 GLM-5.4 当 opus5.5 级重推理位用时，用 `scripts/glm54_agent.py`：

```bash
python glm54_agent.py --task brief.md --context gdd.md economy.md --mode review --effort max --out review.md
```

详见 skill `glm54-game-design-subagent`。它没有 tool_calls，材料要走 `--context` 或正文。

## 坑表

| 坑 | 解 |
|---|---|
| `engine/stream` 传 model 无效，永远 `moe_5turbo` | 换 `agent-api/chat/stream` + `meta_data` |
| `model`/`model_type`/`model_name` 都被忽略 | 用 `meta_data.selected_model` |
| `deep_thinking` 返回空 | 用 `max` |
| 图片被当成没上传 | 用 `{"type":"file","file":[ref]}` |
| 删会话 POST 405 | `DELETE` + `{"conversation_ids":[...]}` |
| UI 自动化点位不准 | 以 `uiautomator dump` 的 bounds 为准，截图可能滞后 |

## 可用性/风险

- 5.4 在清言属灰度：App 弹窗称会员/Coding Plan 逐步接入，实测本账号可调 `moe_54`，但随时可能收紧。
- 游客 token 约 5 条即 500“请登录后继续使用”；换 device_id 只能少量续命。
- 单账号单流，勿并发；需要并发用多账号池。
- 官方 API 已上线 GLM-5.4（输入 8 元/M、输出 28 元/M），追求长期稳定优先用官方。

## 验证记录

5.4 文本 2.3s；深度思考 4.9s（10 段 think）；联网 6.2s；视觉 4.0s；多轮 1.7s。详见同目录报告《智谱清言-GLM5.4-稳定调用方案.md》。
