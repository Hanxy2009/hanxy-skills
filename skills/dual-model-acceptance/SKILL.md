---
name: dual-model-acceptance
description: 双模型验收机制（执行与审查分离）。任务开始前对"叫不准"的选项咨询 opus-5.5 / GLM-5.4，视觉设计与音频审听加 gemini-4-hydrogen（不可用自动降级 qwen3.8-omni-flash）；任务完成时自动调用 deepseek-flash 独立验收，视觉/音频产物再加 qwen3.8-omni-flash 多模态验收。触发词：双模型验收、独立验收、开工咨询、叫不准、验收闸门、PASS/FAIL、视觉验收、音频审听。
metadata:
  version: 1.0.0
  updated: 2026-12-08
---

# 双模型验收机制（执行与审查分离）

> 基线：验收管线 v5（2026-12-06，六段角色分工）+ 音频审听定版（2026-12-01，氢默认、omni 双评）
> + 视频验收 V4（2026-12-02，7 维、客观+双模型+假 FAIL 仲裁）。
> 本 skill 把「开工咨询」与「完工验收」固化成可执行状态机，并用 Stop hook 做防漏闸门。

## 0. 一句话原则

**执行者不自证；生成与审查分离；叫不准先问，做完必验；PASS 才收尾。**

四条铁律：

1. **验收者只读不改**：不得修改产物、不得替作者修 bug；发现 P0 只报证据。
2. **证据可复核**：每条结论必须带 `file:line`、命令输出、截图或时间戳；"看起来对"不算证据。
3. **预注册判据**：验收标准在开工时写死（`acceptance.py start --criteria`），禁止事后改判据凑 PASS。
4. **降级要显式**：通道不可用必须记录 `fallback_reason`，不得静默跳过；无法验证的 P0 判 `UNCERTAIN`，不得当 PASS。

## 1. 任务分级

| 级别 | 判定 | 开工咨询 | 完工验收 |
|---|---|---|---|
| T0 | 一句话问答、纯查询、换算 | 不需要 | 不需要 |
| T1 | 单文件小改、低风险、可即时回滚 | 叫不准才问 | 自检；可选轻验收 |
| T2 | 实质产出：代码/文档/PPT/设计/音频/视频/数据/调研报告 | 有叫不准项必须先问 | **必须** deepseek-flash 验收；视觉/音频加 omni |
| T3 | 高风险/不可逆/对外发布/花钱/跨设备/物理层操作 | 双问（opus+GLM） | 双验收 + 用户确认 |

> T2 的"实质产出"以**是否交付文件/代码/可感知作品**为准，不以对话轮数或字数判断。

## 2. 开工前咨询（Pre-flight）

### 2.1 什么叫"叫不准"

命中任一条即视为叫不准，先咨询再动手：

- ≥2 个可行方案，且取舍差异是实质性的（成本/风险/工期/体验），不是风格偏好。
- 选择不可逆，或返工代价高（架构、数据模型、发布节奏、物理设备操作）。
- 主观判断占主导：视觉设计、UI 风格、配色/字号/构图、音频听感/混音方向。
- 需求有歧义，猜错会导致大返工。
- 既有 memory/skill 之间结论冲突，或通道/模型首次使用。
- 涉及用户偏好但用户未明说（例如"学术风但不要模板感"）。

**不叫不准**：有明确默认值、有既有基线可照做、错了也能低成本改回的，不要为了流程而咨询。

### 2.2 路由表

| 问题类型 | 首选 | 备选/交叉 | 说明 |
|---|---|---|---|
| 视觉设计、UI/UX、审美、构图、配色、字号层级 | **opus-5.5**（`consult-opus55`） | qwen3.8-flash 视觉（`ui-critic-qwen38`）；氢/omni 只看图描述 | opus 出方向与裁决；感知模型只提供像素事实 |
| 音频审听、音色、混音、响度、听感 | **gemini-4-hydrogen（氢）** | **qwen3.8-omni-flash**（当前 WU 可用） | 氢不可用自动降级；BPM/调性/频率一律 DSP |
| 架构、技术选型、逻辑、算法、成本 | **GLM-5.4**（`consult-glm54`） | `scorer-glm54zai`（zai 付费通道） | 必须给可调常数、回退开关、验收判据 |
| 跨域/高风险/双方可能分歧 | **opus + GLM 双问** | 用户裁决 | 分歧不平均，列两方理由与证据 |

### 2.3 小 turn 契约（省 token，防跑偏）

- 输入 ≤2KB（或 ≤4 张压缩图 / ≤30s 音频摘要）；输出 ≤12 行，结论先行。
- 只给**事实、选项、约束、判据**；不要给执行者的自我辩护或完整思维链。
- 视觉/音频感知模型只做"描述/听感"，**判定权在 agent**；数值以 DSP 为准。
- 要求模型末尾给一行 JSON：`{"choice":"...","confidence":0-1,"reversible":true|false}`。

### 2.4 调用姿势

**文本决策**（Agent 工具，干净上下文）：

```
subagent_type: consult-opus55   # 视觉/审美/高难取舍
subagent_type: consult-glm54    # 架构/技术选型/成本
prompt: |
  背景（≤2KB）：...
  选项：A ... / B ...
  约束：...
  判据：...
  请给：结论 + 3 条理由 + 最大风险 + 回退方案 + 一行 JSON。
```

**视觉/音频感知**（脚本直连，不经宿主模型池）：

```bash
SKILL=~/.zcode/skills/dual-model-acceptance
python "$SKILL/scripts/hydrogen_review.py" --prompt "描述这张图的构图/配色/字级问题" --image shot.png --json
python "$SKILL/scripts/omni_review.py"     --prompt "这段配音有没有爆音/齿音/响度问题" --audio take.wav --json
```

氢返回 `HYDROGEN_UNAVAILABLE` 时：改用 omni，并在记录里写 `fallback_reason: "hydrogen model_not_found (<upstream> max group)"`。
氢与 omni 都失败时：视觉回退 `ui-critic-qwen38`（ZCode 内视觉模型），音频回退纯 DSP 指标并判 `UNCERTAIN`，明确告知用户。

## 3. 完成验收（Post-flight）

### 3.1 开工即登记（T2+ 必做）

在动手写产物前登记，判据一次写死：

```bash
SKILL=~/.zcode/skills/dual-model-acceptance
python "$SKILL/scripts/acceptance.py" start \
  --kind general \
  --task "教材第 3 章练习 PPT" \
  --criteria "1) 16:9；2) 题目与答案顺序动画；3) 文本可编辑；4) 答案逐题正确；5) 无溢出遮挡"
```

- `--kind general|visual|audio|visual+audio`；视觉/音频会自动要求多模态复验。
- `start` 会在**会话项目根** `$ZCODE_PROJECT_DIR/.zcode/acceptance/`（无 env 时当前目录）创建 `pending.json` 与 `<task_id>.criteria.md`，并打印 `task_id`、`nonce`、判据文件 sha256。`nonce` 是验收绑定令牌，下一步必须原样交给验收员。
- 判据文件在开工时锁定（sha256）；中途改动会让 `finish`/Stop hook 判 `CRITERIA_TAMPERED`，验收无效。
- 一个工作区同一时间只保留一个 active 任务；新任务先 `status`，旧的用 `cancel` 或 `finish` 收口。任务降级为 T1 时用 `cancel` 收口，不要留 pending。

### 3.2 默认验收：deepseek-flash 独立验收

调用 `verifier-deepseek`（clean context，不是作者）：

```
subagent_type: verifier-deepseek
prompt: |
  原始需求：<用户原话/任务书路径>
  预注册判据：<criteria 文件路径>
  产物路径：<绝对路径列表>
  可运行命令：<测试/校验命令>
  nonce：<start 输出的 nonce>
  请逐项验证并给 JSON verdict（必须原样带 "nonce":"<nonce>"）；不得修改任何文件。
```

验收员输出的 JSON 末尾必须包含 `"nonce":"<nonce>"`；PASS/FAIL 的原始输出要保存为报告文件（见 3.4），`finish` 会校验 nonce 与判据哈希，缺一不可。

验收员规则（已写入 agent，调用方也要守）：

- PASS 仅当**所有 P0 都有证据通过**；任一 P0 无法验证 → `UNCERTAIN`；有 P0 失败 → `FAIL`。
- 不得用作者的解释、总结、注释当证据；必须回到产物本身。
- 不得修改产物；需要修复时只输出问题清单，由执行者改。

### 3.3 多模态验收（视觉/音频/视频）

**视觉设计**：

1. 截图/导出关键帧（全页 + 重点区域），必要时用 `ffprobe`/PIL 核对尺寸、色彩模式。
2. 调 `omni_review.py --image` 逐图描述（构图、配色、字级、溢出、遮挡、风格一致性）。
3. 客观项先判：尺寸/比例/安全区/文字是否被截断/颜色对比度；主观项再判。
4. `verifier-multimodal` 汇总为 PASS/FAIL/UNCERTAIN。

**音频审听**：

1. `ffprobe` 拿时长/采样率/声道/峰值；`librosa` 或 `ffmpeg loudnorm` 拿 BPM/调性/响度（数值只信 DSP）。
2. 调 `omni_review.py --audio` 做语义审听（内容、噪声、爆音、齿音、剪辑点）。
3. 氢可用时加一路双评（氢+omni），不一致时以客观指标仲裁；氢不可用则 omni 单路 + DSP，并在报告中注明。
4. 长音频 >10min 必须分块，时间戳用相对时间。

**视频**：

1. `ffprobe` 核对时长/分辨率/帧率/码率/音轨。
2. 抽关键帧（每 2-5s 或场景切换）走视觉验收；抽音轨走音频验收。
3. 画面/声音分别判，任一 P0 失败即整体 FAIL。

### 3.4 判定、修复与收口

| 结果 | 动作 |
|---|---|
| PASS | `finish --verdict PASS --report <含 nonce/verdict 的报告>`，可宣布完成 |
| FAIL（P0） | 修复 → 复验，最多 2 轮；每轮记录 `round` 与证据；FAIL 仍会阻断 |
| UNCERTAIN | 补证据或明确列为"未验证"；不得改写成 PASS；可 `finish --verdict UNCERTAIN --report ...` 留痕，但仍阻断 |
| SKIPPED | 仅当通道/环境不可用：`finish --verdict SKIPPED --fallback-reason "<原因>"`，并告知用户 |

两轮 FAIL/UNCERTAIN 后不再自动放行：第 3 次必须由用户决定 `cancel` 或明确要求继续（`finish ... --human-override "<用户原话>"`，agent 不得自行填写）；不得用 SKIPPED/cancel 自行穿越闸门。

报告最小内容（PASS/FAIL 必须）：

```
nonce: <start 输出的 nonce>
verdict: PASS|FAIL
P0: ...
证据: ...
```

`--notes` 不能替代报告；`finish` 会拒绝缺少 nonce 或 verdict 的报告。

**最终答复必须包含**：验收结论（PASS/FAIL/UNCERTAIN）、验收模型、P0/P1 数量、未验证项、降级原因（如有）。

```bash
python "$SKILL/scripts/acceptance.py" finish \
  --task-id <task_id> --verdict PASS \
  --report .zcode/acceptance/<task_id>.report.md
```

`finish` 后 Stop hook 才放行收尾；它会复核 verdict 的 `task_id`/`nonce`/`criteria_file_sha256`/`report_sha256`，FAIL 或哈希不符继续阻断。`--verdict FAIL` 也会留痕，但只有下一轮 PASS（或两轮后经用户授权的 SKIPPED）才能结束。

### 3.5 落账与上云

- 验收记录落 `.zcode/acceptance/<task_id>.verdict.json` + `.report.md`。
- 实质任务的验收报告按「及时上云」规则 `wkycloud output push`；复盘按 `wkycloud context save`。
- 不把密钥、完整对话、未脱敏的用户数据写进验收记录。

## 4. 自动闸门（Stop hook）

- 脚本：`~/.zcode/hooks/acceptance_gate.py`；事件：`Stop`；超时 5s；fail-open。
- 触发条件：当前 cwd（或上溯 4 层）存在 `.zcode/acceptance/pending.json`，且没有通过校验的 PASS/SKIPPED verdict。
- 行为：输出 `{"decision":"block","reason":"..."}`，让模型继续执行验收；`stop_hook_active` 为真时放行，避免循环（内置最多 3 次）。
- 校验链：verdict 的 `task_id`/`nonce`/`criteria_file_sha256`/`report_sha256` 必须与 pending/报告一致；判据文件或报告被改动直接阻断（`criteria_tampered` / `report_tampered`）。
- 不阻断：pending 过期（默认 8h）、`acceptance.py cancel` 已显式取消、跨会话（session_id 不同）。
- 需要问用户时：在 continuation 里问；**不要**用"最后一句是问号/取消措辞"逃逸。取消任务必须走 `acceptance.py cancel` 留审计。
- 排查：`~/.zcode/hooks/acceptance_gate.log`（JSONL）；`acceptance.py status`。
- **禁止**为绕过闸门删除 `pending.json`、改判据文件或伪造 verdict；这属于验收造假。
- **已知边界**：同一 OS 用户下的执行进程理论上仍可伪造 nonce/verdict；本闸门是"防误 + 留痕 + 提高伪造成本"，不是对抗性安全边界。T0/T1 免检由执行 agent 自判也是残余风险——有文件/代码/设计/音频/视频产物默认 T2，免检理由必须写进最终答复。

## 5. 通道与降级（2026-12-08 实测）

| 角色 | 模型 ID | 通道/密钥 | 状态 |
|---|---|---|---|
| 默认验收 | `deepseek/deepseek-flash` | ZCode 当前模型（agent `verifier-deepseek`） | ✅ 可用 |
| 视觉/高难咨询 | `<upstream>-claude/claude-opus-5-5` | ZCode <upstream> provider（agent `consult-opus55`） | ✅ 可用 |
| 架构咨询 | `account:bigmodel-individual-coding-plan/GLM-5.4` | ZCode coding plan（agent `consult-glm54`） | ✅ 可用 |
| 架构备选 | `zai-standard-api/GLM-5.4` | ZCode zai provider（`scorer-glm54zai`） | ✅ 可用 |
| 视觉备选 | `<upstream>/qwen3.8-flash` | ZCode <upstream>（`ui-critic-qwen38`） | ✅ 可用 |
| 音频首选 | `gemini-4-hydrogen` | <upstream> **性价比分组** key：`EIGHTSTOKEN_API_KEY` 或 `<cred-dir>/<upstream>_key.txt` | ⚠️ WU 当前只有 max 分组 key，`model_not_found`；有性价比 key 即自动启用 |
| 视觉/音频复验 | `qwen3.8-omni-flash` | DashScope 兼容端点；key `~/.config/dashscope/api_key` | ✅ 文/图/音实测全绿 |

**2026-12-08 探针事实**：

- `~/.config/<upstream>_max/api_key` 的 `/v1/models` 只有 32 个 Claude/GPT 系模型，**无 gemini、无 qwen**；氢请求返回 `model_not_found: 可用分组未配置模型 gemini-4-hydrogen`。
- `qwen3.8-omni-flash`：文本 1.8s、纯色图 3.4s、5s 440Hz 纯音 6.3s（1024 tokens）/21.8s（4096 tokens，含 reasoning），均正确描述内容。
- omni 的频率读数不可信（440Hz 报"约 1000Hz"）；数值必须走 librosa/ffprobe。
- `bl` CLI 已装（`bl omni --help`），可作为 omni 的备用调用方式。

**降级顺序**：

- 音频：氢 → omni → DSP-only（判 UNCERTAIN）→ 告知用户。
- 视觉：氢（若可用）→ omni → `ui-critic-qwen38` → opus 仅评审文字描述（不看图则判 UNCERTAIN）。
- 咨询：opus 失败 → `ui-critic-opus55`；GLM coding plan 失败 → `scorer-glm54zai`。

## 6. 坑表

1. **氢 `model_not_found` 不是模型名错**：是当前 key 的分组没配该模型；先 `GET /v1/models` 看真实可用列表，再决定降级或换 key。
2. **"听到了"≠真听见**：探针必须要求描述具体内容并与已知真值对照；prompt 禁写"听不到就直说"的逃逸条款（qwen3.8 会顺杆答"听不到"造成假死）。
3. **<upstream> `usage.audio_tokens` 恒为 0**：不能当"真听了"的证据；用真值探针或内容描述验证。
4. **omni 数值不可信**：BPM/调性/频率只做语义旁证；权威值用 librosa/ffprobe/频谱。
5. **omni 偶发空对象/缺字段**：校验 `choices[0].message.content` 非空；空则重试一次，仍空判 UNCERTAIN。
6. **长音频 >10min 严重退化**：必须分块 + 相对时间戳；不要整段硬塞。omni 的 reasoning 会吃 token（5s 音频实测约 1.4K completion），默认 `--max-tokens 4096`，长音频分块后再调大。
7. **验收员改产物 = 污染证据**：verifier 只读；修复由执行者做，修完重新验。
8. **Stop hook 的输出必须严格 JSON**：多一个键都会校验失败；脚本只往 stdout 写一个 JSON 对象，日志写文件。
9. **Stop hook 要 fail-open**：任何异常 exit 0，不得因为闸门 bug 卡住会话。
10. **新 agent 需重启会话**：新建的 `consult-*` / `verifier-*` 在下次会话才出现在 `subagent_type` 列表；当前会话可先用既有代理或脚本。
11. **Windows 中文路径**：脚本统一 UTF-8；音频先转 MP3 192k；ffmpeg 用绝对路径回退。
12. **不要在验收记录里放密钥**：key 只从环境变量/`~/.config` 读，不落盘、不回显。
13. **判据/verdict 绑定**：`start` 输出 `nonce` 与 criteria sha256；验收员 JSON 必须带 nonce；`finish` 报告必须含 nonce+verdict；改判据文件会判 `CRITERIA_TAMPERED`。这是防误/留痕/提高伪造成本，不是对抗同用户进程的安全边界。
14. **T0/T1 免检自裁是残余风险**：有交付文件/代码/设计/音频/视频默认 T2；免检理由必须写进最终答复，否则视为漏检。

## 7. 快速命令

```bash
SKILL=~/.zcode/skills/dual-model-acceptance
PY="/c/Program Files/Python312/python.exe"

# 开工登记（T2+；输出 task_id 与 nonce）
"$PY" "$SKILL/scripts/acceptance.py" start --kind general --task "任务名" --criteria "判据1；判据2"

# 查看状态
"$PY" "$SKILL/scripts/acceptance.py" status

# 完工收口（报告必须含 nonce 与 verdict；PASS/FAIL 不接受 --notes 代替）
"$PY" "$SKILL/scripts/acceptance.py" finish --task-id <id> --verdict PASS --report .zcode/acceptance/<id>.report.md

# 报告最小内容：
# nonce: <start 输出的 nonce>
# verdict: PASS
# P0: ... / 证据: ...

# 取消（任务放弃/改期）
"$PY" "$SKILL/scripts/acceptance.py" cancel --reason "用户改期"

# 多模态审听/看图
"$PY" "$SKILL/scripts/omni_review.py" --prompt "审听这段配音" --audio take.wav --json
"$PY" "$SKILL/scripts/omni_review.py" --prompt "检查这张海报" --image poster.png --json

# 氢（有性价比 key 时）
"$PY" "$SKILL/scripts/hydrogen_review.py" --prompt "审听这段音乐" --audio mix.mp3 --json
```
