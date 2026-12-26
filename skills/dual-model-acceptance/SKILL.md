---
name: dual-model-acceptance
description: 双模型验收机制（执行与审查分离）。任务开始前对"叫不准"的选项咨询 opus-5.5 / GLM-5.4，视觉设计与音频审听加 gemini-4-hydrogen（不可用自动降级 qwen3.8-omni-flash）；任务完成时调用 verifier-deepseek（名称保留，实际模型 GLM-5.3-Flash 个人套餐）独立验收；执行者=个人 Flash 且命中 P0/不可逆/凭据/首轮 FAIL 复验/OCR 教材类时改调 verifier-glm54（GLM-5.4 个人套餐）；视觉/音频产物再加 qwen3.8-omni-flash 多模态验收。触发词：双模型验收、独立验收、开工咨询、叫不准、验收闸门、PASS/FAIL、视觉验收、音频审听。
metadata:
  version: 1.1.0
  updated: 2026-12-10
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
| T2 | 实质产出：代码/文档/PPT/设计/音频/视频/数据/调研报告 | 有叫不准项必须先问 | **必须** verifier-deepseek 验收（GLM-5.3-Flash 个人套餐）；高 stakes 升 verifier-glm54；视觉/音频加 omni |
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
| 艺术设计生产（海报/封面/PPT视觉/UI风格/插画） | **gemini-4-hydrogen**（`hydrogen_review.py --text-only`） | opus-5.5 选稿/裁决；omni 客观测量 | 氢出 2–3 方向/稿；opus 主审；氢只做副审不独签 |
| 纯 UX/交互/审美取舍（非艺术生产） | **opus-5.5**（`consult-opus55`） | qwen3.8-flash 视觉（`ui-critic-qwen38`） | opus 裁决；感知模型只提供像素事实 |
| 音频审听、音色、混音、响度、听感 | **gemini-4-hydrogen（氢）** | **qwen3.8-omni-flash** | 氢默认；不可用降级 omni；BPM/调性/频率一律 DSP |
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
  --kind art \
  --task "教材第 3 章练习 PPT" \
  --criteria "1) 16:9；2) 题目与答案顺序动画；3) 文本可编辑；4) 答案逐题正确；5) 无溢出遮挡"
```

- `--kind general|visual|audio|visual+audio|art`；visual/audio/art 在 `finish` 时必须附回执（art=视觉+氢+设计决策），否则拒绝收口。
- `start` 会在**会话项目根** `$ZCODE_PROJECT_DIR/.zcode/acceptance/`（无 env 时当前目录）创建 `pending.json` 与 `<task_id>.criteria.md`，并打印 `task_id`、`nonce`、判据文件 sha256。`nonce` 是验收绑定令牌，下一步必须原样交给验收员。
- 判据文件在开工时锁定（sha256）；中途改动会让 `finish`/Stop hook 判 `CRITERIA_TAMPERED`，验收无效。
- 一个工作区同一时间只保留一个 active 任务；新任务先 `status`，旧的用 `cancel` 或 `finish` 收口。任务降级为 T1 时用 `cancel` 收口，不要留 pending。

### 3.2 默认验收：verifier-deepseek 独立验收（GLM-5.3-Flash 个人套餐）

调用 `verifier-deepseek`（clean context，不是作者；名字保留，实际模型=GLM-5.3-Flash 个人套餐）；**执行者=个人 Flash 且命中 P0/不可逆/凭据/首轮 FAIL 复验/OCR 教材类 → 改调 `verifier-glm54`（GLM-5.4 个人套餐，只读，只喂 diff+判据）**：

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
| PASS | `finish --verdict PASS --report <含 nonce/verdict 的报告>` + kind 回执，可宣布完成 |
| FAIL（P0） | 修复 → 复验，最多 2 轮；每轮记录 `round` 与证据；FAIL 仍会阻断 |
| UNCERTAIN | 补证据或明确列为"未验证"；不得改写成 PASS；可 `finish --verdict UNCERTAIN --report ...` 留痕，但仍阻断 |
| SKIPPED | 仅当通道/环境不可用：`finish --verdict SKIPPED --fallback-reason "<原因>" --evidence <失败探针/错误 JSON>`，并告知用户 |

**kind 回执（`finish` 强制）**：

- `visual`：`--visual-report omni.json`（qwen3.8-omni-flash 输出）
- `audio`：`--audio-report audio.json`（氢/omni 审听）
- `visual+audio`：两者都要
- `art`：`--visual-report` + `--hydrogen-report` + `--design-decision`（强模型选稿 JSON，含 `choice`）

缺回执 → `*_RECEIPT_REQUIRED`；报告 verdict 必须**精确匹配**（`VERDICT_MISMATCH` 拒 `[pass]` 冒充）；`SKIPPED` 首轮也不能只凭 `--notes`。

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
- 不阻断：pending 过期（默认 8h）、`acceptance.py cancel` 已显式取消、跨会话（session_id 不同）、**子代理会话**（`sess_subagent_` + `agent_type`）。子代理放行是为了避免验收员/咨询代理被主会话的 pending 卡住；测试脚本直接调用（无 `agent_type`）仍走闸门。
- 需要问用户时：在 continuation 里问；**不要**用"最后一句是问号/取消措辞"逃逸。取消任务必须走 `acceptance.py cancel` 留审计。
- 排查：`~/.zcode/hooks/acceptance_gate.log`（JSONL）；`acceptance.py status`。
- **禁止**为绕过闸门删除 `pending.json`、改判据文件或伪造 verdict；这属于验收造假。
- **已知边界**：同一 OS 用户下的执行进程理论上仍可伪造 nonce/verdict；本闸门是"防误 + 留痕 + 提高伪造成本"，不是对抗性安全边界。T0/T1 免检由执行 agent 自判也是残余风险——有文件/代码/设计/音频/视频产物默认 T2，免检理由必须写进最终答复。

## 5. 通道与降级（2026-12-20 更新：个人套餐优先）

| 角色 | 模型 ID | 通道/密钥 | 状态 |
|---|---|---|---|
| 默认验收 | `account:bigmodel-individual-coding-plan/GLM-5.3-Flash` | ZCode 个人套餐（agent `verifier-deepseek`，名称保留） | ✅ 可用 |
| 高 stakes 验收 | `account:bigmodel-individual-coding-plan/GLM-5.4` | ZCode 个人套餐（agent `verifier-glm54`；执行者=Flash 且 P0/不可逆/凭据/复验/OCR 教材类） | ✅ 可用 |
| 付费兜底 | `deepseek/deepseek-flash` | ZCode DSF 官方按量（仅在个人套餐不可用/额度耗尽/显式指定时） | 备用 |
| 视觉/高难咨询 | `<upstream>-claude/claude-opus-5-5` | ZCode <upstream> provider（agent `consult-opus55`） | ✅ 可用 |
| 架构咨询 | `account:bigmodel-individual-coding-plan/GLM-5.4` | ZCode 个人套餐（agent `consult-glm54`） | ✅ 可用 |
| 架构备选 | `zai-standard-api/GLM-5.4` | ZCode zai provider（`scorer-glm54zai`） | ✅ 可用 |
| 视觉备选 | `<upstream>/qwen3.8-flash` | ZCode <upstream>（`ui-critic-qwen38`） | ✅ 可用 |
| 音频首选 | `gemini-4-hydrogen` | <upstream> **性价比全分组** key：`<cred-dir>/<upstream>_key.txt`（env `EIGHTSTOKEN_API_KEY` 优先） | ✅ 2026-12-10 打通：66 模型/16 gemini，文/图/音全绿 |
| 视觉/音频复验 | `qwen3.8-omni-flash` | DashScope 兼容端点；key `~/.config/dashscope/api_key` | ✅ 文/图/音实测全绿 |
| 创意一审备选 | `gpt-6.3-astra` | <upstream> 性价比/满血/codexpro | ⚠️ 文本/图片快（1.3–2.1s）；**音频不可用**（Chat 静默丢、Responses 报不支持）；仅文本/视觉一审，非 opus 同级 |

> **满血订阅 key 音视频矩阵（2026-12-13）**：仅 `gemini-4-neon` 真支持音频+视频——Chat `input_audio` 有 `audio_tokens=224`，视频走原生 Gemini `inlineData`（`VIDEO 526`，1s 红→1s 蓝正确）；`claude-opus-5-5` 音频 400 `Claude Messages does not accept input_audio`、视频静默忽略；`claude-fable-5-2` 当前 503 `No available accounts`（账号池），协议层也无音视频；`gpt-6.3-astra` 在此订阅 key 仅文/图（Responses 音频 `subscription sharing` 限制、`input_video` 非法），官方音视频需官方 OpenAI key。

**2026-12-10 氢通道打通（本地工作站）**：

- 本机 6 把 <upstream> key 中，只有 `<upstream>_key_性价比.txt`（fp `b44e74e27b`，51 chars）的 `/v1/models` 有 **66 个模型、16 个 gemini**，含 `gemini-4-hydrogen`/`neon`/`argon`/`carbon`；已复制到 `<cred-dir>/<upstream>_key.txt`。
- `<upstream>_key.txt`/`Server` 是 29 模型 Claude 组；`B7FM` 13 模型；`codexpro` 8 个 GPT；`满血`=`~/.config/<upstream>_max/api_key` 32 模型；均无 gemini。**不要用 max/满血 key 请求氢。**
- OpenAI 兼容 `api.<upstream>.com/v1/chat/completions`：text 42.6s、image 20-24s、audio mp3 30-36s / wav 34s，内容正确（5s 音频：0-3s 440Hz 纯音、3-5s 静音）；m4a 返回 400 `mime type is not supported by Gemini`。
- 原生 Gemini `<upstream>.com/v1beta/models/gemini-4-hydrogen:generateContent?key=…`：text 16.3s、image 15.4s、audio mp3 24.5s / wav 25.4s，同样正确；`api.<upstream>.com/v1beta` 也可用，但 image/audio 延迟波动更大（10-62s，个别音频把 5s 说成 4s）。
- 氢的 440Hz/时长识别本次准确，但仍按纪律：数值用 librosa/ffprobe，模型描述只做语义旁证。
- **usage 的 audio_tokens 不可靠**（可能 0，或只在 `prompt_tokens_details`）；不能作为唯一“真听了”的证据。

**2026-12-08 omni 探针事实**：

- `qwen3.8-omni-flash`：文本 1.8s、纯色图 3.4s、5s 440Hz 纯音 6.3s（1024 tokens）/21.8s（4096 tokens，含 reasoning），均正确描述内容。
- omni 的频率读数不可信（440Hz 报"约 1000Hz"）；数值必须走 librosa/ffprobe。
- `bl` CLI 已装（`bl omni --help`），可作为 omni 的备用调用方式。

**降级顺序**：

- 音频：氢（性价比 key，默认）→ omni（氢 key 缺失/通道失败）→ DSP-only（判 UNCERTAIN）→ 告知用户。
- 视觉：氢 → omni → `ui-critic-qwen38` → opus 仅评审文字描述（不看图则判 UNCERTAIN）。
- 咨询：opus 失败 → `ui-critic-opus55`；GLM coding plan 失败 → `scorer-glm54zai`。

## 6. 坑表

1. **氢 `model_not_found` 不是模型名错**：是当前 key 的分组没配该模型；先 `hydrogen_review.py --list-models` 看真实可用列表。2026-12-10 实测：性价比全分组 key 有 16 个 gemini；max/满血/Claude 组没有。
2. **"听到了"≠真听见**：探针必须要求描述具体内容并与已知真值对照；prompt 禁写"听不到就直说"的逃逸条款（qwen3.8 会顺杆答"听不到"造成假死）。
3. **<upstream> usage 的 audio_tokens 不可靠**（可能 0，或只在 `prompt_tokens_details`）：不能当唯一“真听了”的证据；用内容描述 + 真值探针。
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
15. **verdict 必须精确解析**：`finish` 只认独立的 `verdict:` 行或 JSON `verdict` 字段；FAIL 报告里出现 `[pass]` 行会触发 `VERDICT_MISMATCH`，不能用子串冒充 PASS。
16. **SKIPPED 必须带证据**：`--fallback-reason` + `--evidence <失败探针/错误 JSON>` 缺一不可；首轮也不能只凭 `--notes` 跳过。证据文件会 hash 进 verdict，Stop hook 复核。
17. **kind 回执必须真实**：visual/audio/art 收口时分别要 omni/音频/氢+设计决策回执；缺回执 `*_RECEIPT_REQUIRED`。回执文件 hash 进 verdict，报告被改会 `*_tampered`。
18. **<upstream> Astra 音频是假听**：Chat Completions 返回 200 但 `prompt_tokens` 无 audio_tokens，模型会编造声音；Responses API 直接报 `Audio input is not supported by this model`；满血 subscription 只支持 text/image/file。官方支持音视频 ≠ <upstream> 可用；音频请求先查 audio_tokens，0 即判不可用。
19. **多轮验收报告：最终 verdict JSON 必须置顶**：`extract_verdict` 取报告中**第一个**机器可读 `verdict` 字段（首匹配）。修复轮报告若把历史轮 JSON（如第 0 轮 UNCERTAIN）放在前面，`finish --verdict PASS` 会报 `VERDICT_MISMATCH`。合规写法：最终轮原始 JSON 放报告最前；历史轮 JSON 完整保留但判决字段改名（如 `"第0轮结论"` + `"round":0`）防机读歧义；历史原文另存代理输出归档，不得删除。2026-12-19 第01期实测。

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

# 氢（性价比 key；先查分组再调用）
"$PY" "$SKILL/scripts/hydrogen_review.py" --list-models --json
"$PY" "$SKILL/scripts/hydrogen_review.py" --prompt "审听这段音乐" --audio mix.mp3 --json
```

## 8. 全局验收方案（2026-12-10 提炼，v2.1）

> 一句话：**执行者不自证；模型调用设计必问强模型；艺术设计氢全链路；视觉验收必用 omni；音频氢+omni+DSP；通用 verifier-deepseek 终验（个人 GLM-5.3-Flash；高 stakes 升 verifier-glm54）；PASS 才收尾。**

### 8.1 三条强制触发（相对 2026-12-08 版新增）

1. **模型调用设计 → 强制咨询强模型**：凡新造/改模型路由、agent 分工、prompt 链、回退链、eval 判据，先问 GLM-5.4（架构/成本）或 opus-5.5（产品/审美），跨域双问；记录 `consult.json`。仅“使用已批准路由”不触发。
2. **视觉验收 → 强制 qwen3.8-omni-flash**：任何截图/海报/PPT/封面/UI/视频帧，至少跑一次 omni 看图 + 客观断言（尺寸/安全区/对比度/溢出/字级）。
3. **艺术设计 → 强制 gemini-4-hydrogen 全链路**：海报/封面/PPT 视觉/UI 风格/插画/视频美术，必须氢出 2–3 方向/稿 → 强模型选稿/裁决 → 实现 → omni 客观 + 氢主观复验 → `verifier-deepseek` 终验（个人 GLM-5.3-Flash；高 stakes 升 `verifier-glm54`）；氢缺位则任务 blocked/SKIPPED，**不得用 omni 冒充**。

### 8.2 判型决策树（开工 30 秒）

```
T0 一句话问答 → 直接答
模型调用/路由/agent 分工/eval 设计？ → 强制强模型 consult → 记录 → 执行
艺术设计？ → 氢全链路（见 8.4）；氢不可用 → blocked/SKIPPED
视觉验收？ → omni 看图 + 客观断言；氢可作第二耳
音频审听？ → 氢默认 + omni 双评 + DSP；氢不可用 → omni 单路 + DSP（标注）
通用 T2 交付 → 有叫不准先咨询；完工 verifier-deepseek 终验（高 stakes 升 verifier-glm54）
```

### 8.3 角色矩阵

| 阶段 | 主责 | 产出 |
|---|---|---|
| 开工判型 | 主会话 | criteria + nonce |
| 强模型咨询 | GLM-5.4 / opus-5.5 | `consult.json`（choice/confidence/reversible） |
| 艺术方向 | **gemini-4-hydrogen** | 2–3 方向/稿（色板/网格/字级/图形语言） |
| 选稿/裁决 | opus-5.5 | `design_decision.json`（选稿+3 处必改） |
| 执行 | 主会话/开发代理 | 可编辑源 + 预览图 |
| 视觉测量 | **qwen3.8-omni-flash** + 脚本 | `visual_report.json`（数字+描述） |
| 艺术复验 | **gemini-4-hydrogen** | `hydrogen_report.json`（主观风格/美感） |
| 音频验收 | 氢 + omni + librosa/ffprobe | `audio_report.json` |
| 终验 | `verifier-deepseek` | `verdict.json`（P0/P1） |
| 闸门 | `acceptance.py` + Stop hook | nonce/判据哈希/报告哈希 |

> 创意一审备选：`gpt-6.3-astra` 仅文本/图片快筛；音频/视频 <upstream> 未开，不能进音频审听或终审位。opus-5.5 独立咨询判 `co-reviewer`，不与 opus 同级。

### 8.4 艺术设计全链路（氢强制）

1. 登记 criteria：尺寸/比例/安全区/字级/色板/风格/文件格式/可编辑源。
2. opus-5.5 出 brief（网格/字号/色板/3 个必避免点）。
3. 氢出 2–3 方向/稿：`hydrogen_review.py --text-only`；需要参考图时加 `--image`。
4. opus-5.5 选 1 稿 + 3 处必改；落 `design_decision.json`。
5. 主会话实现可编辑源（SVG/HTML/PPTX/代码）+ 预览 PNG。
6. 客观断言：尺寸/安全区/对比度/文本边界/无溢出（脚本）+ omni 看图。
7. 氢主观复验：风格/美感/题材；与 omni 分歧按 8.5 仲裁。
8. `verifier-deepseek` 终验文件、criteria、consult/design/visual 报告；PASS 才 finish。

### 8.5 判定与仲裁

- PASS：所有 P0 有可复核证据；FAIL：任一 P0 失败；UNCERTAIN：任一 P0 无法验证，不得写成 PASS。
- **omni FAIL + 氢 PASS → 信 omni**（像素测量不可主观）；**omni PASS + 氢 FAIL → opus 看原图终裁**；**氢 vs opus 主观分歧 → opus 为准**，但必须给可执行修改点。
- **氢只做副审，不独签**：审美终裁 opus，客观终签 deepseek / verifier-multimodal；氢的生产者身份不能给自己签发终验。
- 同一判据连续 3 轮不改判 → 停止循环，升级用户；仲裁记录落盘。

### 8.6 防过度咨询、降级与人工门

- 只有“设计变更”触发 consult；已批准路由的日常使用不问；小 turn ≤2KB/≤12 行；一个决策最多 1 次主咨询 + 1 次仲裁；优先 <upstream>，禁喵牛。
- 强模型：GLM coding plan → `scorer-glm54zai`；opus → `ui-critic-opus55`；两路都挂 → UNCERTAIN/用户。
- 艺术氢：修通道 → 仍不可用则 blocked/SKIPPED；禁止 omni 冒充。
- 视觉 omni：omni → 氢 + 客观断言（标注）；禁止静默跳过。
- 音频氢：氢 → omni + DSP（标注）；数值只信 librosa/ffprobe。
- 两轮 FAIL → 用户决定 `cancel` 或 `--human-override`；禁止自动 SKIPPED/cancel 穿越。

### 8.7 试跑

2026-12-10 用 16:9《全局验收方案》说明卡跑通：氢 3 方向 → opus 选方向 2（Rational Slate）→ 主会话实现 → omni 客观/视觉 FAIL（底部对齐）→ 修复 → 氢+omni 复验 → deepseek 终验。记录见 `全局验收方案-2026-12-10.md` 与 `验收试跑-2026-12-10/`。

### 8.8 verifier 喂食瘦身（2026-12-25，7d 实测 44.7M 过肥后的硬规则）
- **禁内联**：verifier-glm54/deepseek 的 prompt 只允许：判据文件路径、产物路径/目录、抽样清单（页码/条号）、判定标准、失败项 diff（复验场景）。产物全文/diff 全量一律落盘给路径。
- **机器预筛先行**：判据可脚本化（正则/schema/计数/sha256）→ 先跑 python 硬校验，verifier 只看脚本输出摘要+抽样件。
- **verifier 内部 ≤8 工具调用**：读产物一次，多项核对合并单响应；禁止逐条 round-trip。
- **抽样**：P0 全查；P1 抽 30%；P2 抽 10-20%；复验只喂失败项。
- **通道**：教材类大验收优先 glm54-trial 免费池（过三步 SOP 后），个人 5.4 留给 P0/不可逆/凭据终审。
