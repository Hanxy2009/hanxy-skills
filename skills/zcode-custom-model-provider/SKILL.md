---
name: zcode-custom-model-provider
description: 给 ZCode 桌面端/CLI 添加自定义模型 provider（含 MiniMax 实例）；覆盖配置真源、schema 陷阱、thinking 兼容与 app-server 连通性验证
---

# 给 ZCode 添加自定义模型 Provider

## 何时用

用户要求在 ZCode 模型选择器里新增某个厂商/模型（如 MiniMax、DeepSeek、第三方 Anthropic 兼容端点），或"模型加了但选不到/报错"。

## 第一步：确认配置真源

ZCode 桌面端读取 `provider_config.json`，路径由 `dataBaseDir` 决定：

- 默认：`C:\Users\<user>\.zcode\v2\provider_config.json`
- 远程工作站（2026-10 起）：`setting.json` 里 `dataBaseDir = I:\AI` → 真源是 `I:\AI\.zcode\v2\provider_config.json`
- 本地工作站（2026-10-31）：无 dataBaseDir 重定向，真源即默认 `<home>\.zcode\v2\provider_config.json`
- 判断方法：看 `.zcode\v2\runtime\provider\windows-x86_64\` 最新版本号目录在哪个盘、`logs\YYYY-MM-DD.log` 是否在更新

`<home>\.zcode\v2` 里的旧副本改了不生效。改前先备份。

headless CLI 默认按 `~/.zcode/v2` 解析，测试时要显式指定：

```bash
ZCODE_BUILTIN_PROVIDER_CONFIG_FILE="<dataBaseDir>\\.zcode\\v2\\runtime\\provider\\<平台>\\<版本>\\endpoint-*\\zcode-builtin.json" \
ZCODE_PERSONAL_PROVIDER_CONFIG_FILE="<dataBaseDir>\\.zcode\\v2\\provider_config.json" \
node "C:\Program Files\ZCode\resources\glm\zcode.cjs" app-server --stdio
```

## 第二步：找内置模板，不要手写端点

`zcode-builtin.json` 的 `providerConfigRules.templateRules` 里有一批现成模板（minimax / deepseek / moonshot-kimi / openai / anthropic / openrouter / qwen-* …），含 logo、access、api type、baseUrl。

先看模板的 `builtinModelIds` 是否已含目标模型；**不含**时把它加进 `providerConfigRules.providerRules[]` 的 `personalModelIds` + `modelOrder`。

provider 规则示例（MiniMax）：

```json
{
  "providerId": "minimax",
  "templateId": "minimax",
  "providerName": "MiniMax",
  "enabled": true,
  "config": {
    "group": "standard-personal",
    "logo": {"type": "builtin", "key": "minimax"},
    "access": {"type": "api-key", "apiKey": "..."},
    "api": {"type": "anthropic-messages", "baseUrl": "https://api.minimaxi.com/anthropic"},
    "personalModelIds": ["MiniMax-M3.1-Flash"],
    "modelOrder": ["MiniMax-M3.1-Flash"]
  }
}
```

并把 `providerId` 加进顶层 `config.providerOrder`。

**MiniMax 双模板**（3.17.1 起）：`minimax`（按量，`api.minimaxi.com/anthropic`，key 管理页 `platform.minimaxi.com/console/access?tab=api-keys`）与 `minimax-m-plan-cn`（M Plan 订阅中国站，`api.minimax.cn/anthropic`，key 管理页 `platform.minimax.cn/console/plan`）。订阅 key `sk-cp-` 开头、按量 `sk-api-` 开头（126 字符），不通用。`MiniMax-M3.1-Flash-Preview` 仅订阅模板有且默认 disabled，需在 `providerModelRules` 里 `enabled:true`；按量模板 M3.1-Flash 默认 enabled，`modelConfigRules` 可整体留空。

## 第三步：模型能力写 providerModelRules

```json
"modelConfigRules": {
  "providerModelRules": [{
    "providerId": "minimax",
    "modelId": "MiniMax-M3.1-Flash",
    "config": {
      "enabled": true,
      "properties": {"contextWindow": 1000000,
        "inputFormat": {"supportsImage": true, "supportsVideo": true, "supportsPdf": false}},
      "optionSpecs": {
        "reasoningLevel": {"values": ["low","medium","high","xhigh","max"],
          "map": "{\"thinking\": {\"type\": \"adaptive\"}, \"effort\": reasoningLevel}"},
        "maxOutputTokens": {"max": 524288}
      }
    }
  }],
  "manualProviderModelRules": []
}
```

**硬性坑**：不要用 `manualProviderModelRules`。它的 config 是"稀疏必填" schema，缺 `properties`/`optionSpecs` 等子字段会让**整份个人配置解析失败**，所有个人 provider 一起消失（日志 `Personal Provider Config 加载失败…以内存空配置降级`）。UI 添加个人模型写的也是 `providerModelRules`。

## 第四步：处理厂商 thinking 兼容

- ZCode 对没有推理声明的 Anthropic 模型默认发 `thinking:{type:"disabled"}`。
- MiniMax M3.1-Flash 必须 adaptive，否则返回 2013；用上面的 `reasoningLevel.map` 输出 adaptive + `effort`。
- 有些端点（opencode zen 的 minimax-m3）用 `values:["disabled","enabled"]` + 三元表达式映射 `thinking.type`，见内置 `providerSiteRules` 示例。

## 第五步：验证

用 app-server 自定义 JSON 行协议（**不是 JSON-RPC**，不要 `jsonrpc` 字段）：

```js
{ id: 1, method: 'provider/testModelConnectivity', params: {
    workspace: { workspacePath: 'I:\\AI\\files', workspaceKey: 'probe' },
    selection: { providerId: 'minimax', modelId: 'MiniMax-M3.1-Flash' } } }
// 成功：{ id: 1, result: { success: true } }
```

再直连厂商 API 验证：流式、图像输入、`tools` + `tool_use`、`max_tokens` 上限。

**account 类 provider 探不出来（重要）**：独立起 app-server 时 `account:*` provider 必然报 `Provider Registry 中不存在 Provider: account:xxx`，因为账号状态是桌面端 host 通过 `provider/updateAccountConfig` 注入的，独立进程拿不到；只有自带 apiKey 的个人 provider 能这样探。验 account provider 改看桌面端日志 `v2\logs\YYYY-MM-DD.log` 里 `[zcode-agent-service] ... 收到 ZCode provider runtime headers 请求 {"modelId":...,"providerId":...}`，那行就是**实际生效**的 provider+model。

## 第六步：切换会话模型（`/model` 的真实机制）

`/model` 是**客户端内置命令**（usage `/model [list|provider/model]`），永远不经 agent 手。

- **CLI/TUI 会拦截**：`createTuiSubmitPrompt` 里 `sendInput` 特判 `model`/`effort`，解析成 `session/setModel` 调用后才发消息。
- **桌面端 composer 不拦截**：直接打的 `/model xxx` 会当普通用户消息发给 agent（表现为"agent 收到一串 `/model ...` 原文"）。桌面端切模型靠**输入框旁的模型选择器**：renderer → host RPC `switchModelConfig` → `zcodeAgentService.setModel` → app-server `session/setModel`。

协议方法与载荷：

```js
{ id: 1, method: 'session/setModel', params: {
    sessionId: 'sess_...',
    model: { providerId: 'account:bigmodel-start-plan', modelId: 'GLM-5.3-Flash' },
    expectedRevision: undefined,
    persistAsWorkspaceLastUsed: true } }
```

关键机制：

- `modelSelectionMode` 决定模型选择存在哪：CLI（headless 与 TUI 都传 `modelSelectionMode:"cli-default"`）走 `cliDefaultSelection`，桌面端没有它，落到 `runtime.sessionModelSelection`——**进程内字段，会话创建时钉死**，只能靠 `session/setModel` 改。
- **account-plan provider 会被改写**：`resolveEffectiveModelSelection` 里，若 provider 被判定为 account-plan，实际生效的 provider 换成"当前唯一已连接的 account-plan provider"；连了多个直接 `account-connection-unavailable`（该回合没模型）。
- 初始模型来源优先级：`provider_config.json` 的 `defaultModelSelection` → 否则 registry 回退（第一个非 hidden provider 的第一个模型）。改 `defaultModelSelection` 只影响**新会话**，不影响已开的会话。
- agent 侧够不到活着的 app-server：desktop 起的 `zcode.cjs app-server --stdio`（`--surface desktop`）只跟 Electron renderer/host 走 stdio + Electron IPC，没有对外端口，`provider/testModelConnectivity` 之类只能对**自己新起的**实例用。

## 第七步：把整套模型配置同步到另一台机器（MSI 等）

**真源**：`%USERPROFILE%\.zcode\v2\provider_config.json` —— provider 的 API key **内联**在该文件
（`providerConfigRules.providerRules[].config.access.apiKey`），不在凭据管理器；
`credential-source=os` 只管 bigmodel 那类 OAuth 账号项。脚本/技能另用 `~/.config/<vendor>/api_key`。

**同步三件套**（`server-stack\cloud\` 下，幂等、自动备份目标机原配置）：
1. `sync_models_msi.py`：合并 provider 规则（保留目标机独有 provider）→ 原子替换；
   同步 `~/.config/{<upstream>_max,dashscope,stepfun}` 与 `model-packs`；远端只回计数不回密钥。
2. `sync_skills_msi.py`：按清单补缺失 skill（已存在的跳过，避免覆盖目标机本地改动）。
3. `verify_models_msi.py`：**在目标机本机**用其自己的密钥做最小真实调用（/models、1-token chat、
   Anthropic messages、生图/生视频供应商模型列表），只打印 PASS/FAIL 与模型名。

**生效条件**：目标机的 ZCode 必须重启才加载新 provider_config；运行中的 ZCode 会在退出时回写，
若发现被回写，用同目录 `.bak-<时间戳>` 恢复或重跑同步。

**密钥只留一台的替代方案**：在持钥机起 OpenAI/Anthropic 兼容网关（按模型名前缀路由+注入 key），
目标机只配 1 个 provider 指向网关；适合"高价值 key 不出主机"或需要集中配额/审计时。

## 常见报错对照

| 报错 | 原因 | 修法 |
|---|---|---|
| `Provider Registry 中不存在 Provider: X` | 配置路径错 / 个人配置解析失败 | 确认真源路径；检查是否用了 manualProviderModelRules |
| 2013 `requires adaptive thinking` | 发了 `thinking.type=disabled` | 加 reasoningLevel.map 输出 adaptive |
| `401 invalid api key` | Key 区域不匹配（如 MiniMax 中国 key 打 api.minimax.io） | 换 `api.minimaxi.com` |
| 401 `login fail: Please carry the API secret key in the 'X-Api-Key' field` | 对「缺 header」和「key 无效/贴错」返回**同一文案**，多半是 key 本身死了或混入断行空格 | `GET /v1/models`（Bearer）交叉验证：同 401 即重新生成 key；贴 key 先去空白再验长度 |
| `Unsupported reasoning effort: <lvl>`（`requireRegistryThoughtLevel`，切档即报、**一个包都不发**） | 档位不在该模型 `optionSpecs.reasoningLevel.values` 白名单里 | 把 UI 会用到的档位补进 `values` |
| `reasoning-level-not-supported`（派子代理 / `model$level` 后缀时） | 同上，校验发生在 selection 解析阶段 | 同上 |
| 400 `'reasoning_effort' must be 'none' when 'enable_thinking' is false` | map 对某档位算出 `enable_thinking:false` + 非 none 的 effort | "仅思考"模型永远发 `enable_thinking:true`；关思考另开 `thinking:{type:"disabled"}` 分支 |
| 400 `The value of the enable_thinking parameter is restricted to True.` | 给"仅思考模式"模型（百炼 `auto`、glm-5.3 等）发了 `enable_thinking:false` | 该键要么 true 要么不发 |
| 切档后 rollout 里是 `{"headers":{},"toolCalls":[],"usage":{}}`（不报错也没输出） | **静默失败**：请求实际 400/空流 | 按 `request.body` 硬指标核对，别把"没报错"当成功 |

## 4.0.0 思考深度不可用案例（2026-12-01，百炼 token-plan `auto`，本地工作站已修复验证）

切「高/极高/最高」不工作时，**有两个独立拒绝点**，只修一个会留半个 bug：

1. **ZCode 侧（本地，不发请求）**：源码 `if (o===void 0 || !i.values.includes(o)) throw …reasoning-level-not-supported` —— `values` 是硬白名单。`auto` 原值 `["disabled","enabled","high","xhigh","max"]` 缺 `low`/`medium`，实测 `session/setThoughtLevel low|medium|minimal|none` → `Error: Unsupported reasoning effort: low`（`requireRegistryThoughtLevel`）。
2. **服务端（发出去了被 400）**：`auto` 原 map 的 `enable_thinking` 用 `reasoningLevel == "disabled"||"enabled"||"low"||"high"||"max"` 逐值枚举，**漏了 `xhigh`/`medium`** → 算出 `enable_thinking=false` + `reasoning_effort="low"` → 400。

正确写法（顶层三元增删字段，已实测全档 200）：

```
reasoningLevel == "disabled" || reasoningLevel == "none" || reasoningLevel == "off"
  ? { "thinking": { "type": "disabled" } }
  : { "thinking": { "type": "enabled" }, "enable_thinking": true,
      "reasoning_effort": reasoningLevel == "enabled" ? "high" : reasoningLevel == "ultra" ? "max" : reasoningLevel }
```
配 `values: ["disabled","enabled","low","medium","high","xhigh","max"]`。

要点：

- **别照文档阉割档位**：文档口径 effort 只有 `low/high/max`，但实测 `enable_thinking:true` 时 `xhigh`/`medium`/`minimal` 服务端一律接受（reasoning_tokens 64/20/21）。所以修 map 而不是砍 values。
- `auto` 关思考**只能**用 `thinking:{type:"disabled"}` 且**不带** `enable_thinking`/`reasoning_effort`；带 `enable_thinking:false` 必 400。
- **`auto` 是路由模型，档位深度不可信**：鸡兔同笼单题 reasoning_tokens low=294/medium=221/high=51/xhigh=47/max=37，非单调。修好的是可用性，不是"越高想得越多"。
- **429 会伪装成参数错误**：连发触发 `limit_burst_rate`，探针必须只重试 429 并加 6–15s 间隔。
- **跨机"一边好一边坏"先 diff 配置**：本轮 MSI 与 WU 的 `auto` 规则逐字节相同，且 MSI 真源不是 `I:\AI` 那份（里面没有 bailian）——结论是两边都错，只是另一台没在 GUI 点过。

取证与验证脚本模式：

- 取本机实际发出的载荷：`~/.zcode/cli/rollout/model-io-<sessionId>.jsonl` 的 `request.body`（`enable_thinking`/`reasoning_effort`/`thinking`），比翻日志直接。
- 不重启 GUI 做 A/B：spawn 独立 `zcode.cjs app-server --stdio`，env 指 `ZCODE_PERSONAL_PROVIDER_CONFIG_FILE` 到「新版」和「`.bak` 旧版」各跑一遍 `session/create` + 逐档 `session/setThoughtLevel`。**`session/create` 会回调客户端 `session/requestRuntimePreferences`，必须回 `{nativeSearchEnhancementsEnabled:false}`**（少回就 -32022 超时，回错键名撞 ZodError strict），否则卡在 create。参数形状：`{workspace:{workspacePath,workspaceKey}, model:{providerId,modelId,options:{reasoningLevel}}}`。
- `provider/testModelConnectivity` **忽略 reasoningLevel**（再次复现确认），验档位只能用上面两条路。

## 3.17.2 实战补充（2026-11-11，喵牛中转 miaoniuai.cn 案例，本地工作站验证）

### schema 变化：zcode-builtin.json 结构与 3.17.1 不同

3.17.2 的 `zcode-builtin.json`：`config.providerConfigRules.{templateRules, providerRules}` + `config.modelConfigRules` 五个子键：`modelRules`（83 条，按 modelId 全局匹配，实测目标模型命中率 0，别指望它）、`modelApiRules`、`providerSiteRules`、`templateModelRules`（316 条，**按 templateId+modelId 匹配**，选对 templateId 即免费继承现成模型规则）、`builtinProviderModelRules`。没有空 `builtinModelIds` 的模板。

### templateId 选取策略（借模板白嫖模型规则）

- 借 builtin 模型与目标重叠最大的模板（如 claude 模型借 `anthropic`，其 templateModelRules 已含 8 个 claude 模型的 max_tokens map），再在 providerRule 的 `config.api` 整体覆盖为 `{type:"openai-chat-completions", baseUrl:中转站}`——api 覆盖后模板模型规则仍然生效（百炼先例同此）。
- 模板 builtinModelIds 注入的、中转站没有的模型（如 `claude-haiku-5-5`）：在个人配置 `providerModelRules` 里写 `{enabled:false}` **禁用兜底**（builtin 的 openai 模板对 gpt-5.6-sol 就用这招），防"选了就 404"。
- 显示列表跟 `modelOrder` 走；`providerOrder.insert(0, ...)` 让新 provider 排最前。

### providerModelRules 新认识（与 manualProviderModelRules 的差别）

- `providerModelRules` 的 config 是**稀疏可选**：裸 `{enabled:true}` 就合法（deepseek/kimi/glm 系最小启用实测通过）。严格 schema 只是 `manualProviderModelRules` 的坑（见上文硬性坑）。
- openai-chat-completions 协议下推理参数两种写法中转站普遍兼容：标准 `reasoning_effort`（map 写 `"{\"reasoning_effort\": reasoningLevel}"`）与 responses 风格 `reasoning:{effort}`。maxOutputTokens map 在 chat-completions 下要用 `"{\"max_tokens\": maxOutputTokens}"`（builtin openai 模板是 responses 协议的 `max_output_tokens`，**不能照抄**）。

### OpenAI 中转站（如喵牛 AI）接入判定流程

1. `GET /v1/models`（Bearer）拿全量模型与真实 modelId；
2. `POST /v1/messages`（x-api-key）探 Anthropic 协议——喵牛 404 `No route`，只能 `openai-chat-completions`；
3. 带 `tools` + `tool_choice:"auto"` 实测 **tool_calls 是否吐出**（Agent 宿主命门，喵牛 claude/gpt 系均正常）；
4. 实测 `reasoning_effort` 兼容性；中转响应可能很慢（gpt-5.6-sol 非流式 >60s），curl `-m` 给足 200s+；
5. 中转默认流式（不带 stream:true 也吐 SSE chunk），属正常。

### app-server 探活脚本模式（修 stdin EOF 坑）

`timeout N node zcode.cjs app-server --stdio < requests.jsonl` 会因 stdin 读尽即 EOF 而在响应返回前退出（报 `Protocol input closed`），`(cat ...; sleep N) |` 也可能因 grep 过滤踩空。**可靠做法**：node 子进程 spawn，等 4s ready 再按 id 发请求/等响应（见工作区 `probe_client.mjs`，用法 `node probe_client.mjs <modelId>...`，多模型顺序探活，实测三模型各 ~30-60s）。本地工作站脚本留存：`<home>\.zcode\workspace\1794409783392-9999bcbb-3834-428d-a24b-e0520a9ce4c4\probe_client.mjs`。

### Git Bash curl 中文乱码坑（本机）

Git Bash 里 curl `-d '{"content":"中文"}'` 发出的 UTF-8 会被模型端判为乱码（模型自述"garbled bytes"）。**中文请求体一律先写 UTF-8 文件再 `-d @file.json`**。

## <upstream> 使用策略（2026-11-15 定稿，硬性，本地工作站默认模型）

**默认模型 = `claude-opus-5-5` @ <upstream>-claude provider（毛子满血低价 5.5，与 Claude满血 0.6x 同渠道）**。三 provider 已接入：`<upstream>-claude`（13 claude）/ `<upstream>`（46 模型全分组，剔 gemini）/ `<upstream>-codex`（8 gpt）。key 存 `bench/<upstream>_key_*.txt`。

### 默认 + 2 个回退（附实测数据，2026-11-15 终极对决 35+ 发）

| 优先级 | 模型 @ 分组 | 价格（每M） | 实测数据 |
|---|---|---|---|
| **默认** | `claude-opus-5-5` @ Claude满血 0.6x | $2.4/$12，缓存读 $0.2 | TLOGIC ✅（蓝盒）· TARTE 同 1.2x 档（Canela/Söhne 厂商级）· TMUSIC ✅ · TMUSIC2 三要点✅ · T7 121字✅ · TIMG 3/3✅ · 延迟 2.6-13s（缓存命中 0.5s）· 注入 5tok 干净 |
| **回退 1**（推理/批量） | `glm-5.3` / `qwen3.8-max` / `deepseek-v4.1-flash` @ 国产聚合 0.5x | 0.5x | TLOGIC 全 ✅ · 真身验证（glm 报智谱 1213 错误码 / qwen 自报 Qwen3.8 / deepseek 讲冷笑话）· 延迟 2-28s · deepseek ct=2 直答最快 |
| **回退 2**（编码长任务） | `gpt-6.1-sol` @ Codex-Pro 0.25x（codexpro key） | 0.25x | TLOGIC ✅（ct=36）· 延迟 3s · **⚠️ 每请求注入 ~4.2-4.4K tok（Codex 官方提示词），碎片调用成本×10，只适合长会话** |

回退触发条件：默认模型连续 2 次 ERR/超时 → 切回退 1（推理类）或回退 2（编码类）；回退仍败 → 喵牛备用通道（先 omni 探针）。

### 避雷清单（实测钉死）

- **Gemini-Anti 0.5x 组：Antigravity 逆向渠道，鉴权挂（403 auth missing project_id）——gemini 任务勿走性价比 key**；gemini 需求走 Server key 的 Google-official 1.8x 或不用
- **Grok特惠 0.15x**：TLOGIC 能过但 T0 全 rejected（Upstream rejected）+ 13-43s 慢——仅备用
- gpt 系碎片问答不划算（见回退 2 注入）
- 喵牛 opus-5-5 掺水降级（thinking 被剥/effort 无效/伪流式/写通道挂），只应急

### 分组路由机制（实测）

请求固定走路由第一命中分组，`@分组` 语法不支持；不同模型名自动分流（claude→Claude满血0.6x、国产→国产聚合0.5x、grok→Grok特惠、gemini→Gemini-Anti、gpt→Codex-Pro）。多分组 key = 天然降级链。

### 判分题设计教训（TLOGIC 三盒题冤案）

三盒题唯一解=**蓝盒**（红/黄都是 2 真）。曾误设「红盒」导致喵牛 opus「4/4 全错」冤案——**设计判分题必须三方独立推导验证答案**。TARTE 题干 "real typeface names" 有引导性（各模型都答 Canela/Söhne 系），区分度有限——审美差异需无引导题或实际执行任务验证。

## 喵牛通道使用策略（2026-11-14 定稿，硬性，每次任务自动适用）

> **2026-11-15 下午复验（本地工作站）**：喵牛 opus-5-5 文本 9 探针 **8 个空文本**（TLOGIC/T8/T7/tfont 全空——200+空文本=上游死，勿当模型答错）、effort 无效（low 126.9s 空 / max 240s 挂）、stream 0 chunk 伪流、2×`upstream_circuit_open` 熔断——**文本能力全挂，仅视觉偶通，喵牛整体降级为应急**。opus 需求主用源改 **<upstream>**（B7FM/0.6x 性价比 key：Veridrop 81/100 通过，本机 TLOGIC 蓝盒/T7 健康/T8 自报干净/审美 3/3·批评最具体/tfont 不点自透 Fraunces+思源宋，2.7-13.5s 稳定；BASE `https://<upstream>.com/v1/chat/completions`，key 在 `1794409783392…/bench/<upstream>_key_*.txt`；坑：纯文本消息 content 必须纯字符串，dict 格式报 `all messages have empty content`）。

- **默认模型 = `deepseek-v4.1-flash`，不是 opus-5-5**：掺水检测实锤 deepseek-v4.1-flash 是喵牛质量最好的经济通道（真身疑似 Claude 3.5 Sonnet，omni/审美/代码全绿、8.3s 最快、注入仅≈47 tok）；opus-5-5 已判定掺水降级（逻辑题 4/4 错、thinking 被剥、effort 无效、写通道挂），只用于短聊天/短代码。数学/逻辑推理用 `glm-5.3-flash` 补位（无注入）。
- **每次调用先做 omni 探针（例行）**：套壳后端随时会换（11-11→11-14 opus 通道就被换过一次），每次会话**首次**调用喵牛前，先发固定小图 `bench/omni_test.png`（本地工作站 workspace）问「蓝框里的数字是多少？只答数字」——
  - 答 `47` = 视觉/后端通道存活，继续任务；
  - 答错、空响应、报「协议不支持」= 套壳后端已变，**当场停用该通道并报告用户**，不要在错误后端上跑长任务烧 token。
  - 纯文本任务可退化为 1-token 探针：`Reply with exactly: OK`，同时看 `prompt_tokens` 是否暴涨（>100 即注入量异常）。
- 分工：验真六件套（上文）用于**新站接入/月度复检**；本 omni 探针用于**日常每次调用前**，两层防掺水后端漂移。

## 中转站掺水验真方法论（2026-11-14 喵牛实测沉淀，本地工作站）

### 判掺水的六件套（对任意中转站，改 BASE+KEY 即跑 `bench/bench_miaoniuai.py`）

1. **T1 注入检测**：固定 ~43 token 文本看 `usage.prompt_tokens` 膨胀量（喵牛 gpt 系 +4378、kimi +455、glm/deepseek/claude 干净）——注入=按注入计费+污染上下文。
2. **T8 自报+cutoff 交叉验证**：要求只输出 JSON `{model, knowledge_cutoff, confidence}`。喵牛 deepseek-v4.1-flash 自报 "Claude 3.5 Sonnet"/2024-04=套壳实锤；opus 自报混乱（gpt-4/Claude 不知版本）。cutoff 与名义身份年代不符即高度可疑。
3. **TLOGIC 约束逻辑题（杀手锏）**：三盒一真题唯一解「红盒」，三句话恰一真。套壳/中端后端 4 个 effort 档全错（甚至推理过程正确、最终答案错——截断特征）。真旗舰不会错。
4. **TIMG 几何图 omni**：PIL 画红圆(内字母A)+蓝框(内数字47)+绿三角，问三问。纯文本模型过=套壳多模态老模型送的；细节（圆内字母）是真视觉分水岭。
5. **T7 写通道**：500 字散文非流式。喵牛 opus 187s upstream_unavailable（曙项目写通道故障根因）。
6. **T9 流式 chunk 数**：2K 字文章 chunk 数 >300=真流式；喵牛仅 51=伪流式（后端非流式拼包）。

### effort/思考深度可控性判定

`reasoning_effort` 从 none 到 xhigh 跑同一题，看 reasoning_content 长度与行为差异。喵牛 opus 全档无差异且 reasoning 恒空=参数被忽略+思考被剥，**"甜点思考深度"不存在**，给这种通道在 providerModelRules 配 reasoningLevel map 无意义。对比：11-11 同通道有 reasoning_content、11-14 无=后端被换过，**验真结论有时效性**。

### 中转站行业常识（选站）

- 真实价 = 模型倍率 × 分组倍率 × 充值汇率，三者叠加；缓存正常 0.1 倍，0.3+ 倍=黑店。
- 45.83% 中转站掉包（APIRanking 86 家探针）；逆向 CC Max/AWS-Q/Kiro 渠道便宜(≈2折)但官方风控一升级集体失效。
- 评测源：GitHub `zzsting88/relayAPI`（30+ 站横评）、APIRanking、HowToken、linux.do。
- 2026-11 候选：云渡 yundu.lol（Claude 稳定/微注/顶级三分组）、ToTokens（容灾+秒级切换）、SudoCode（可退款可开票兜底）；避雷哈基米（标注掺水）、AI派（缓存 0.52 倍）、大肘子、闲鱼无名站。
- 切勿大额充值；新站先跑六件套全 PASS 再转主用。

### 测试工程坑（Windows/Git Bash）

- **Cloudflare 1010 按 TLS 指纹封客户端**：python-urllib、Node-undici 都被封，**curl 能过** → 测试框架用「python 编排 + curl subprocess + JSON 写 UTF-8 临时文件 `--data-binary @file`」。1010 是持久指纹封禁，等不会解。
- **ZCode/Bash 工具调用的 JSON 层吃 `\\`**：shell 内联 python patch 源码里的路径（`r"\results.jsonl"`）会被吃成 `\r`（CR）写坏文件 → 含路径/反斜杠的源码修改一律用 Edit 工具或 python 字节操作（`b'\x5c'`）。
- GBK 控制台 print 特殊字符（`x₁` 下标）抛 UnicodeEncodeError 且杀死后台脚本 → 脚本头部强制 `sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')`。
- 中转上游随机 ERR/60s 网关超时 → 测试脚本必须断点续跑（跳过已成功 case），失败 case 后补；多后台任务可能双写同一 jsonl → 统计按 (model,case) 取最新成功记录。

## 百炼 Token Plan 模型清单刷新（2026-11-15，qwen4-max-preview 案例，本地工作站验证）

- **刷新清单不用爬文档**：Token Plan 端点自带 OpenAI `GET /compatible-mode/v1/models`，用 provider_config.json 里 bailian-token-plan 的 key 一条 curl 拿全量真实 modelId（help.aliyun.com 文档页是 JS 渲染，webReader 拉不到正文）。
- 2026-11-15 实测 22 项：对话类较 11-03 的 13 个**新增 `qwen4-max-preview`**（Qwen4 旗舰预览版）；`decision-model-preview` 打 compatible-mode/chat 全 400 `url error`，**非对话模型不挂**；其余新增是音频（qwen-audio-3.0-asr/realtime/tts）、图像（qwen-image-3.0-pro、wan2.7-image*）、视频（wan3.0-video），ZCode 不挂。
- qwen4-max-preview 探针全绿：GENERIC map 直接可用（reasoning_effort:"none" / enable_thinking:false / thinking:disabled 三关全过）、tool_calls ✅、图片 ✅（≥10×10 PNG）、json_schema 输出 ✅；上下文 1M、最大输出 393216（官方口径）。reasoningLevel values `["disabled","enabled"]`，map 与 qwen3.7-max 同款。
- **预览期 2026-11-11 10:00 → 11-25 24:00 UTC（北京 11-26 08:00）**，期后预览版退役（模型 404，届时删对应 manual 条目即可）；预览期积分按标准价 **20%** 计。
- 落地：备份 → personalModelIds+modelOrder 置顶 + manualProviderModelRules **全量字段**条目 → 宿主 ~4s 自动归一化（丢 requiresMfjsToolSchema/outputFormat/supportsToolCall/inputFormat.supportsText/maxOutputTokens.map 属预期）→ ListModels 46→47 且其余 provider 无损即成功，**热重载生效，无需重启**。
- 中转响应 12~146s 抖动、curl `-m` 要给足 200s+；单模型渠道可能整体劣质（喵牛 gemini 随机「协议不支持」），别把渠道故障误判为模型能力。
