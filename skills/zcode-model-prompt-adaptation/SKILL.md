---
name: zcode-model-prompt-adaptation
description: ZCode 提示词分层结构与分模型定制（qwen3.8 系 / MiniMax-M3.1-Flash）。任务涉及「ZCode 系统提示词怎么组成、为什么模型表现差、给某模型单独调提示词、收敛工具面、SessionStart hook 注入、model-io 取证」时加载，勿重复调研。
---

# ZCode 分模型提示词适配

## 0. 一句话
ZCode 的"固定提示词"= 3 条 system 消息（cli_prefix / identity-stable / dynamic）+ meta_user 附件通道 + 独立 tools 字段；
**规则文字只占固定前缀 2%**，71% 是工具 schema、22% 是技能索引。定制只改文字收益有限，正确顺序是：**收敛工具面 → hook 注入模型契约 → 子代理绑定 → 代理改写**。

## 1. 结构事实（源码锚点，bundle=`resources/glm/zcode.cjs`）
- `ContextBuilder.build()`（`I7e`）：section 统一形状 `{name, source, injectionTarget: system|meta_user, cacheHint: stable|dynamic, chars, tokens, content, preview}`。
- `assembleSystemMessages()`：
  - sys#1 = cli_prefix（35 字符）
  - sys#2 = system+stable（identity / custom_system_prompt），带 `cache_control: ephemeral`
  - sys#3 = system+dynamic（dynamic_behavior / session_guidance / memory / context_management / total_tokens），带 `cache_control: ephemeral`
- meta_user 通道：env_info、model、session_context(git)、request_user_context(AGENTS.md+MEMORY.md)、current_date、desktop_context、hook_context、skills_listing、agent_listing_delta、todo/silent reminders → 以 `<system-reminder>` 随用户轮注入。
- 生命周期表 `W2n`/`LFa`：`channel: current_turn|mid_turn_event|history_continuity` + `resumeHistory`，决定 resume/compact 后是否重放。
- token 估算 `_f`：`ceil((2×CJK + 非CJK)/3)`（中文≈0.67 tok/字，英文≈0.33 tok/字符）。
- 模型能力开关：`supportsMidConversationSystem`（决定 Harness 措辞二选一）、`requiresMfjsToolSchema`、`systemMessageMode(system|developer|remove)`、`toolSearchMode`。

## 2. 实测体积（2026-11-22，本地工作站，263 工具主会话）
| 组成 | 字符 | 占比 |
|---|---:|---:|
| 工具 schema 263 个 | 178,953 | 70.7% |
| └ `mcp__reaper__*` 180 个 | 83,561 | 46.7% |
| └ 内置 37 个 | 65,344 | 36.5% |
| 技能索引 232 条 | ≈56,747 | 22.4% |
| AGENTS.md（用户级） | 11,658 | 4.6% |
| 三条 system 文本 | 5,151 | 2.0% |
| 合计 | ≈255k | ≈62k–85k tokens |

**缓存实测**：同会话跨轮三条 system 的 MD5 与长度恒定，`cacheRead/input ≈ 99.6%`。
→ 固定前缀每会话只付一次；砍提示词的收益是**注意力/上下文余量/工具选择精度**，不是省钱。
→ 任何插入 system 前缀的定制都会当轮把整个前缀（含历史）打成 cache miss。

## 3. 四条落地路径（按投入产出）
| 层 | 手段 | 覆盖主会话 | 能换身份段 | 说明 |
|---|---|---|---|---|
| L0 | 关无关 MCP / 插件（`scripts/zcode_mcp_profile.py`）+ `--disallowed-tools` + `toolSearchMode` | ✅ | — | 收益最大，先做。ZCode **没有用户级工具黑名单**，`toolAllowlist/toolDisallowlist` 只来自 CLI 参数或任务请求，所以只能用 server/插件级 `enabled` 开关做档位 |
| L1 | SessionStart hook `additionalContext` 注入模型契约 | ✅ | ❌ 只能追加 | 原生、自动、升级安全；见 `hooks/` |
| L2 | Agent profile（frontmatter `model` + 正文=systemPrompt + `tools` 白名单） | ❌ 仅子代理 | ✅ | 唯一原生按模型绑定的完整提示词；见 `agents/` |
| L3 | provider `api.baseUrl` 指本地代理，按 `body.model` 改写 | ✅ | ✅ | 需处理 SSE 透传与 tool_result 顺序 |

实测：`general` 档（关 reaper/remotion/soundcraft）把工具面从 263 → 64 个、schema 从 179k → 88k 字符（≈-30k tokens），且配置热重载，当前会话下一轮即生效。

否决：改 `zcode.cjs`（升级失效）；`ZCODE_DATA_BASE_DIR` 多档（settings 无 `systemPrompt` 字段，换不了身份段，还分裂历史/凭据）。

## 4. 关键机制：为什么只有 SessionStart 能分模型
`hookRunner.run({...})` 共 6 个触发点：PreToolUse / PermissionRequest / PostToolUse / PostToolUseFailure / SessionStart / UserPromptSubmit / Stop。
**只有 SessionStart 传 `model: "providerId/modelId"`**，其余都没有。
hook 配置（用户级）：`~/.zcode/cli/config.json` 顶层 `hooks`，格式
`{enabled:true, timeoutMs, maxOutputBytes, events:{SessionStart:[{matcher?, hooks:[{type:"process", command, args, timeoutMs}]}]}}`。
输出必须是严格 JSON：`{"hookEventName":"SessionStart","additionalContext":"..."}`（多余键会校验失败）。
`SessionStart` 的 matcher 匹配 `startup|resume|clear|compact`；省略即全匹配。
坑：配置文件 hooks 默认关闭，必须 `enabled:true`；`command` 的 `timeout` 单位是秒，`process` 的 `timeoutMs` 是毫秒；Windows 用 `type:"process"` + `args` 避免 shell 解析。

## 5. 装法（本 skill 自带可运行件）
```bash
# L0 档位器
python scripts/zcode_mcp_profile.py --status
python scripts/zcode_mcp_profile.py general   # 关 reaper/remotion/soundcraft
python scripts/zcode_mcp_profile.py music     # 开 reaper+soundcraft

# L1 hook
mkdir -p ~/.zcode/hooks ~/.zcode/model-packs
cp hooks/model_prompt_patch.py ~/.zcode/hooks/
cp packs/*.md ~/.zcode/model-packs/
# 把 hooks/config-snippet.json 的 events 段并入 ~/.zcode/cli/config.json
# 自测：
echo '{"hook_event_name":"SessionStart","model":"<upstream>/qwen3.8-flash"}' | python -I ~/.zcode/hooks/model_prompt_patch.py

# L2 agent
cp agents/*.md ~/.zcode/agents/
```
脚本行为：按 model 正则选 pack（qwen3.8|qwen4 → qwen38；minimax m3.1 → minimax-m31flash），未知模型默认不注入（`--fallback generic` 可兜底）；`agent_type` 非空（子代理）跳过；任何异常 exit 0 静默放行。

**端到端验证法（hook 成功不写日志，必须用这个）**：临时给 hook args 加 `--fallback generic`，新会话问「把你收到的 `<model_patch>` 标签内第一行原样输出，没有就回复 NONE」；模型回读出补丁首行 = hook 已注册且 additionalContext 真实到达；测完撤销参数。

## 6. 取证与验收
- 取证：`probe/scan_io.py`（有哪些模型记录）、`analyze_prompt.py`（system 分段）、`analyze_tools.py`（按 MCP 分组体积）、`calibrate.py`（字符 vs 真实 usage）。
- 数据源：`~/.zcode/cli/rollout/model-io-*.jsonl`（含 request.body.system、tools、response.usage；messages 被剥离，所以 meta_user 体积只能估）。
- 验收指标：工具名/参数错误数（↓≥30%）、同参重复调用（↓≥50%）、轮数（不增）、输出行数（↓且正确率不降）、验证执行率（↑）、cacheRead/input（≥99%）。
- 日志：`~/.zcode/cli/log/zcode-YYYY-MM-DD.jsonl` 查 hook 执行记录。

## 7. 坑表
1. `--disallowed-tools` 只认工具名，不支持 `mcp__x__*` 通配；要按组禁只能关 MCP server 或用 agent `tools` 白名单。
2. 配置文件 hooks 默认 disabled，忘写 `enabled:true` 就完全不触发。
3. hook stdout 严格 JSON：多一个键就整条被丢弃，且不报错到会话。
4. Windows 下 `type:"command"` 走 shell，POSIX 语法会挂；用 `type:"process"`。
5. SessionStart 在 `resume`/`compact` 会重放 additionalContext，属预期；不要写成每轮变化的内容（会破坏尾部缓存）。
6. 三条 system 在某些 OpenAI 兼容层只认第一条 → 动态规则静默丢失；需要时用 L3 代理合并为一条。
7. 会话中途 `/model` 切换不重触发 SessionStart → 契约滞后；建议切模型后新开会话。
8. 别用"省钱"论证砍工具面：缓存命中 99.6%，省不下多少；要论证注意力与上下文余量。
9. ZCode **没有用户级工具黑名单**：`toolAllowlist/toolDisallowlist` 只来自 `--disallowed-tools` 或任务请求；持久收敛只能开关 MCP server / 插件，或用 agent `tools` 白名单。
10. hook **成功执行不写日志**（只记 failed），不能用 grep 日志证明装好了；用 §5 的回读法做功能测试。
11. MCP/插件 `enabled` 改动会**热重载**，当前会话下一轮工具面就变（已实测 263→64）；但切档后音乐任务会立刻缺 reaper 工具，切回 `music` 即可。
12. 子代理会话 `agentName` 为 `zcode-<agentType>`，会带 `agent_type` 字段；hook 必须据此跳过，否则与 agent 自带 systemPrompt 重复注入。

## 8. 自更新
每次使用后若发现：模型名/正则变化、hook 字段变化、ZCode 新增原生 per-model 提示词配置、缓存命中率异常、pack 触发指标不达标 → 就地修正本文件 §1/§3/§5/§7 并追加更新记录。

## 更新记录
- 2026-11-22 首建：源码级结构（3 system + meta_user + tools）、体积归因（固定前缀 ≈255k 字符）、缓存 99.6% 实测、SessionStart-only 带 model、hook 可运行件与三份 pack（qwen38 / minimax-m31flash / generic）。
- 2026-11-22 落地 L0/L1/L2：档位器（工具面 263→64，-90.7k 字符）、hook 装入并端到端实证（回读法）、两个 agent profile（dev-qwen38 / research-mm31）已识别；补 4 条坑（无用户级黑名单 / hook 不记成功日志 / 配置热重载 / 子代理跳过）。
