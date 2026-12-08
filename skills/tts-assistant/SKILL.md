---
name: tts-assistant
description: 智能语音合成助手 — 当用户需要生成语音/音频/配音/TTS时，默认直接用本地 Qwen3-TTS-1.7B-CustomVoice 合成（9内置音色+instruct风格控制，断句情感综合最佳，2026-10-01 用户指定默认），快速草稿/GPU占用时用 edge-tts CLI，需要音色克隆/长文本多说话人时切换 VibeVoice 等（见tts-infer），明确要求高品质云端时用 MiniMax TTS MCP，自动校验结果。职责边界：本 skill 是 TTS 意图路由入口与结果校验，引擎选择/命令细节见 tts-infer，两者勿同时全量加载。
metadata:
  tags: tts, text-to-speech, 语音合成, minimax, audio, 配音, 朗读, emotion, 情感合成
---

# 语音合成助手（TTS Assistant）

## 何时激活

当用户表达任何语音合成/文本转语音意图时立即激活，包括但不限于：
- "帮我读一下这段文字"
- "生成一段语音"
- "文字转语音"
- "TTS"
- "配音" / "朗读" / "有声书"
- "把这段话转成语音"
- "做一个语音文件"

## 核心原则：默认 Qwen3-TTS，特殊需求才询问（2026-10-01 更新）

**用户 TTS 首选项已设定：默认直接使用本地 Qwen3-TTS-1.7B-CustomVoice（断句/情感综合最佳），无需每次询问。**

```powershell
# 常规 TTS 默认路径（默认音色 serena 温暖女声；stdout 末行 JSON 含输出路径）
I:\AI\Qwen3-TTS\venv\Scripts\python.exe I:\AI\Qwen3-TTS\qwen_tts_cli.py -t "文本" -o out.wav
I:\AI\Qwen3-TTS\venv\Scripts\python.exe I:\AI\Qwen3-TTS\qwen_tts_cli.py -t "文本" -v Uncle_Fu --instruct "用沉稳亲切的语气" -o out.wav
```

**仅在以下情况换模式：**
- GPU 被占用 / 需要秒级快速草稿 → edge-tts CLI（`python I:\AI\files\edge-tts\edge_tts_cli.py -t "文本" -o out.mp3`）
- 音色克隆、长文本多说话人一次成型 → 见 tts-infer skill（VibeVoice 等）
- 用户明确要求高品质云端合成 → MiniMax 云端模式（见下）
- Qwen3-TTS 报错且重试无效 → 询问用户改用何种模式

> 历史变更：2026-09-15 用户指定 edge-tts 为首选；**2026-10-01 用户改指定 Qwen3-TTS 为默认**（edge-tts 降为快速草稿/无 GPU 备用）。

---

## 模式一：云端模式（MiniMax TTS MCP）

### 适用场景
- 高质量语音合成
- 需要多种音色选择
- 多语言支持（中/英/日/韩）
- 有声书、配音、朗读等

### 前置检查
确认 MiniMax TTS MCP 服务器正在运行：
- MCP Server: `http://127.0.0.1:8190/mcp/`

如果服务器未运行，先启动它：
- 启动脚本：`i:\AI\files\MiniMax-TTS-MCP\start_server.bat`
- 或命令：`cd i:\AI\files\MiniMax-TTS-MCP && python -m src --transport streamable-http --port 8190`

### 执行流程（严格按顺序）

#### Step 1：检查服务状态
调用 `get_status()` 确认服务可用。

```python
import sys
sys.path.insert(0, 'i:/AI/files')
from minimax_tts_client import MiniMaxTTSClient

with MiniMaxTTSClient() as client:
    status = client.get_status()
    if status.get("status") != "ok":
        # 提示用户服务未启动
```

#### Step 2：询问音色偏好
向用户展示可选音色，询问偏好。**必须询问用户的音色偏好**，不能直接用默认值。

```python
# 获取所有女声
female_voices = client.list_voices(gender="female")

# 获取所有男声
male_voices = client.list_voices(gender="male")
```

**推荐话术**：
```
你想要哪种音色？

🎤 女声（11种）：
  1. 少女 - 年轻女声
  2. 御姐 - 成熟知性女声（推荐）
  3. 成熟女性 - 沉稳女声
  4. 甜美女性 - 甜美女声
  5. 女性主持人 - 专业播报
  6. 女性有声书1/2 - 讲故事风格
  7. 精品版少女/御姐/成熟/甜美 - 更高品质

👨 男声（11种）：
  1. 青涩青年 / 精英青年 / 霸道青年 / 青年大学生
  2. 男性主持人 - 专业播报
  3. 男性有声书1/2 - 讲故事风格
  4. 精品版各音色 - 更高品质

请选择（输入编号或音色名）。
```

#### Step 3：询问语速和其他参数
收集用户的参数偏好：
- **语速**（speed）：0.5-2.0，默认 1.0。0.7-0.8 适合有声书，1.2-1.5 适合快节奏内容
- **音量**（vol）：0.1-10.0，默认 1.0
- **音调**（pitch）：-12 到 12，默认 0
- **输出格式**：mp3（默认）、wav、flac

如果用户没有特殊要求，使用默认值即可。

#### Step 3.5：高级参数（情感、音色微调）— 按需询问

根据用户需求和场景，判断是否需要询问以下高级参数：

**情感语气（emotion）**：
- 当用户提到"要有感情地读"、"开心的语气"、"悲伤一点"、"严肃点"等时，需选择情感
- 7 种情感可选：`happy`（高兴）、`sad`（悲伤）、`angry`（愤怒）、`fearful`（害怕）、`disgusted`（厌恶）、`surprised`（惊讶）、`calm`（中性/平静）
- 支持模型：`speech-01/02-hd/turbo` 与 `speech-2.8-hd/turbo`（官方文档示例确认 2.8 支持 emotion，2026-09 实测通过）；`speech-2.6` 系列不支持
- 教学/讲解类内容推荐 `calm`（平静沉稳）

**语气词标签（仅 speech-2.8 系列，直接写入文本）**：
19 种：`(laughs)` `(chuckle)` `(coughs)` `(clear-throat)` `(groans)` `(breath)` `(pant)` `(inhale)` `(exhale)` `(gasps)` `(sniffs)` `(sighs)` `(snorts)` `(burps)` `(lip-smacking)` `(humming)` `(hissing)` `(emm)` `(sneezes)`
- 教学场景可用 `(breath)` / `(clear-throat)` 增加真实感

**音色微调（voice_modify）**：
- 当用户说"再低沉一点"、"更温柔"、"声音浑厚些"等时，使用微调参数
- `voice_modify_pitch`：音高 -100~100，越低越低沉，越高越明亮
- `voice_modify_intensity`：强度 -100~100，越低越刚劲，越高越轻柔
- `voice_modify_timbre`：音色 -100~100，越低越浑厚，越高越清脆
- 建议每次微调幅度不超过 ±20

**模型选择**（全部经过实测验证）：
| 模型 | 特点 | 情感支持 | 适用场景 |
|------|------|----------|----------|
| `speech-2.8-hd` | 最新高清，情绪渲染融合语气词 | ✅ | 中英混说首选（实测比 02-hd 快约 12%，英文术语更利落） |
| `speech-2.8-turbo` | 最新快速版 | ✅ | 快速 + 语气词 + 情感 |
| `speech-02-hd` | 高清多语言，韵律好 | ✅ | 纯中文高质量（默认） |
| `speech-02-turbo` | 快速多语言 | ✅ | 实时对话、批量生成 |
| `speech-2.6-hd/turbo` | 多语言 | ❌ | 备选 |
| `speech-01-hd` | 中文高清，复刻相似度高 | ✅ | 纯中文、复刻音色 |

**多语言与发音控制**：
- `language_boost`：`"auto"` 或指定语言名。中英混说文本**强烈推荐 `auto`**，英文术语发音更准
- `pronunciation_dict`：自定义发音，如 `{"tone": ["重/(zhong4)"]}`，支持拼音声调或 IPA
- `text_normalization`：数字/符号规范化朗读（默认 true）

**音效（sound_effect）**：
- `spacious_echo`（空旷回音）、`auditorium_echo`（礼堂广播）、`lofi_telephone`（电话失真）、`robotic`（机械音）

#### Step 4：规划停顿
**自动为文本添加自然停顿标记**（默认开启，除非用户要求不添加）。

停顿规则：
- 句号/感叹号/问号后：0.5 秒停顿
- 逗号/分号后：0.2 秒停顿
- 段落之间：0.5 秒停顿

使用 `add_pauses=True` 参数（默认即为 True）自动处理。

#### Step 5：生成语音
使用 `synthesize()` 方法生成。

```python
result = client.synthesize(
    text=user_text,
    voice_id="female-yujie",
    model="speech-02-hd",
    speed=1.0,
    vol=1.0,
    pitch=0,
    emotion="calm",          # 情感语气（可选）
    voice_modify_pitch=-5,   # 音高微调（可选）
    voice_modify_timbre=-3,  # 音色微调（可选）
    output_format="mp3",
    add_pauses=True,
    filename_prefix="tts_output"
)
```

**可用高级参数**：
- `emotion`：情感（happy/sad/angry/fearful/disgusted/surprised/calm）
- `voice_modify_pitch`：音高微调 -100~100
- `voice_modify_intensity`：强度微调 -100~100
- `voice_modify_timbre`：音色微调 -100~100
- `sound_effect`：音效（spacious_echo/auditorium_echo/lofi_telephone/robotic）
- `model`：模型选择（speech-02-hd 等 8 种）

#### Step 6：校验结果
生成完成后，检查以下内容：
1. ✅ `success` 是否为 `true`
2. ✅ 是否有 `filename` 和 `filepath`
3. ✅ 文件大小是否合理（非零）
4. ✅ 音色是否正确
5. ⚠️ 如果失败，显示错误信息并建议重试

#### Step 7：告知用户结果
```
✅ 语音生成成功！

📁 文件位置：I:\AI\files\MiniMax-TTS-MCP\output\tts_output_xxx.mp3
🎤 音色：御姐 (female-yujie)
⏱️ 语速：1.0x
📝 字数：XXX 字
📦 文件大小：XX KB
```

---

## 模式二：本地模式

### 适用场景
- 无网络环境
- 隐私敏感内容
- 已有本地 TTS 引擎配置

### 当前状态
本地模式需要用户自行配置本地 TTS 引擎（如 edge-tts、vits、coqui-tts 等）。

**如果用户选择本地模式且未配置**，提示：
```
本地 TTS 模式目前需要您自行配置本地引擎。
推荐方案：
1. edge-tts — 免费、基于 Microsoft Edge，需要网络
2. VITS / Coqui TTS — 完全本地，需要 GPU

是否切换到云端模式？云端模式已配置好，可以直接使用。
```

如果用户已有本地 TTS，可以按照用户的具体配置进行调用。

---

## 音色快速索引

### 女声推荐
| 音色 ID | 名称 | 风格 | 适用场景 |
|---------|------|------|----------|
| `female-yujie` | 御姐 | 知性成熟 | 新闻、解说、纪录片 |
| `female-tianmei` | 甜美女性 | 甜美可爱 | 广告、儿童内容 |
| `female-shaonv` | 少女 | 年轻活泼 | 年轻化内容 |
| `female-chengshu` | 成熟女性 | 沉稳 | 有声书、教育 |
| `presenter_female` | 女性主持人 | 专业 | 播报、新闻 |
| `audiobook_female_1/2` | 女性有声书 | 讲故事 | 有声书、小说 |

### 男声推荐
| 音色 ID | 名称 | 风格 | 适用场景 |
|---------|------|------|----------|
| `male-qn-jingying` | 精英青年 | 专业干练 | 商务、科技 |
| `male-qn-qingse` | 青涩青年 | 年轻 | 年轻化内容 |
| `presenter_male` | 男性主持人 | 专业 | 播报、新闻 |
| `audiobook_male_1/2` | 男性有声书 | 讲故事 | 有声书、小说 |

### 精品版音色
所有音色都有对应的 `-jingpin` 精品版本，音质更高。
示例：`female-yujie-jingpin`（御姐精品版）

---

## 长文本处理

MiniMax 同步 TTS API 单次限制 500 字符。**超过 500 字的长文本会自动分段处理**，每段分别生成音频文件。

- 分段策略：按句子边界（句号、感叹号、问号）分割
- 每段最大 480 字符（留安全余量）
- 输出多个音频文件，文件名带 `_part1`、`_part2` 等后缀

> 💡 提示用户长文本会生成多个音频文件，如果需要拼接，可以使用 ffmpeg 等工具。

---

## 完整示例对话流程

```
用户：帮我把这段文字转成语音

助手：你想要使用哪种模式生成语音？

     1. ☁️ 云端模式 — MiniMax TTS API，22种音色可选，支持多语言，质量高
     2. 💻 本地模式 — 使用本地 TTS 引擎（如已配置）

     请选择 1 或 2。

用户：1，云端模式

助手：好的，使用云端 MiniMax TTS。你想要哪种音色？

     🎤 女声（推荐）：
       1. 御姐 - 知性成熟（默认推荐）
       2. 甜美女性 - 甜美可爱
       3. 少女 - 年轻活泼
       4. 成熟女性 - 沉稳
       5. 女性主持人 - 专业播报
       6. 女性有声书 - 讲故事风格

     👨 男声：
       1. 精英青年 - 专业干练
       2. 男性主持人 - 专业播报
       3. 男性有声书 - 讲故事风格

     请选择（输入编号或音色名）。

用户：就要御姐吧

助手：好的，御姐音色。还有几个参数需要确认：
     1. 语速？（默认 1.0，范围 0.5-2.0，0.8 偏慢适合朗读，1.2 偏快）
     2. 音量？（默认 1.0，范围 0.1-10）
     3. 输出格式？（默认 mp3，可选 wav/flac/aac）
     
     或者直接用默认值也行。

用户：默认的就行

助手：好的，使用默认参数生成。我会自动添加自然的停顿标记。
     正在生成中...

     ✅ 语音生成成功！
     📁 文件位置：I:\AI\files\MiniMax-TTS-MCP\output\tts_output_xxx.mp3
     🎤 音色：御姐 (female-yujie)
     ⏱️ 语速：1.0x
     📝 字数：128 字
     📦 文件大小：74 KB
```

---

## 错误处理

### MCP 服务器未连接
- 检查端口 8190 是否被占用
- 重启 MCP 服务器
- 提供启动脚本路径

### API Key 无效
- 检查 `.env` 中的 `MINIMAX_API_KEY`
- 提示用户确认 API Key 是否正确

### 文本过长
- 自动分段处理，告知用户会生成多个文件
- 建议用户如果需要单文件，可以使用音频拼接工具

### 音色不存在
- 提示用户输入的音色名不正确
- 列出可用音色供选择

### 生成失败（API 错误）
- 显示具体错误信息
- 建议：检查文本是否包含违规内容、更换音色重试、缩短文本长度

---

## 可用工具

### Python 客户端（推荐）
`minimax_tts_client.MiniMaxTTSClient`

主要方法：
- `synthesize(text, voice_id, model, speed, vol, pitch, emotion, voice_modify_pitch, voice_modify_intensity, voice_modify_timbre, sound_effect, pronunciation_dict, language_boost, text_normalization, ...)` — 生成语音
- `list_voices(gender, quality)` — 列出音色
- `list_emotions()` — 列出可用情感
- `list_models()` — 列出模型
- `get_status()` — 检查服务状态

### MCP 工具
- `minimax_tts_synthesize` — 文本转语音合成（支持情感、音色微调、音效等）
- `minimax_tts_list_voices` — 列出可用音色
- `minimax_tts_list_emotions` — 列出可用情感语气
- `minimax_tts_list_models` — 列出可用模型
- `minimax_tts_get_status` — 检查服务状态

---

## 输出目录
- 默认输出目录：`i:\AI\files\MiniMax-TTS-MCP\output\`
- 文件命名格式：`{prefix}_{timestamp}.{format}`
- 示例：`tts_output_1788355778.mp3`
