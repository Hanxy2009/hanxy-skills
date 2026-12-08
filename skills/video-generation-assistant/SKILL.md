---
name: video-generation-assistant
description: 智能视频生成助手 — 当用户请求生成视频时，自动询问生成方式（Seedance 或 MiniMaxH3 MCP），并根据选择执行完整的视频生成流程。支持自然纪录片、创意短片、动画等多种风格。如需配音可搭配 TTS 助手生成语音。
metadata:
  tags: video generation, seedance, minimaxh3, comfyui, mcp, ai video
---

# 视频生成助手（Video Generation Assistant）

## 何时激活

当用户表达任何视频生成意图时立即激活，包括但不限于：
- "生成一个视频..."
- "帮我做一段关于...的视频"
- "创建一个...的短片"
- "制作...动画"
- "视频生成" / "生视频" / "文生视频"

## 核心原则：必须询问生成方式

**每次用户发起视频生成请求时，第一步必须询问用户选择哪种生成方式：**

```
你想要使用哪种方式生成视频？

1. 🎬 Seedance — TRAE 内置视频生成插件，快速便捷
2. 🦋 MiniMaxH3 MCP — 通过 ComfyUI 工作流生成，支持更多自定义参数

请选择 1 或 2。
```

> ⚠️ **绝对禁止**在未询问用户的情况下直接使用某一种方式生成视频。
> ⚠️ 即使用户之前选过某种方式，每次新请求仍需再次确认（除非用户明确说"用上次的方式"）。

---

## 方式一：Seedance（选项 1）

### 适用场景
- 快速生成视频
- 用户没有特殊的技术要求
- 创意性、艺术性视频

### 执行流程
1. 收集用户的视频主题、风格、时长偏好
2. 优化提示词（添加画面描述、镜头语言、光影等细节）
3. 调用 `GenerateVideo` 工具生成视频
4. 告知用户视频已生成，提供文件路径

### 提示词优化建议
为 Seedance 提示词添加以下元素以提升质量：
- **镜头语言**：特写 / 全景 / 航拍 / 推镜 / 拉镜
- **光影效果**：黄金时刻 / 蓝调时刻 / 逆光 / 侧光
- **画面风格**：电影感 / 纪录片风格 / 动漫风格 / 赛博朋克
- **画质描述**：4K / 8K / 超高清 / 高细节 / 电影级调色

---

## 方式二：MiniMaxH3 MCP（选项 2）

### 适用场景
- 需要更精细的参数控制
- 用户熟悉 ComfyUI 工作流
- 需要批量生成或程序化生成
- 自然纪录片风格（帝王蝶迁徙等预置工作流）

### 前置检查
在开始前，确认 ComfyUI 和 MCP 服务器正在运行：
- ComfyUI: `http://127.0.0.1:8188`
- MCP Server: `http://127.0.0.1:8189/mcp/`

如果服务器未运行，先启动它们：
- ComfyUI 启动脚本位于：`i:\AI\files\ComfyUI\`
- MCP Server 启动脚本：`i:\AI\files\start_comfyui_mcp_server.bat`

### 执行流程（严格按顺序）

#### Step 1：获取可用工作流列表
使用 Python 客户端调用 `get_workflows_catalog()` 获取所有可用工作流。

```python
import sys
sys.path.insert(0, 'i:/AI/files')
from comfyui_mcp_client import ComfyUIMCPClient

with ComfyUIMCPClient() as client:
    workflows = client.get_workflows_catalog()
    for wf in workflows:
        print(f"- {wf['name']}: {wf['description']}")
```

#### Step 2：向用户展示可用工作流并选择
列出所有工作流，让用户选择要使用的工作流。目前可用工作流：
- `monarch_butterfly_t2v` — 帝王蝶迁徙自然纪录片视频生成

#### Step 3：挂载工作流获取参数 Schema
调用 `mount_workflow(workflow_name)` 获取所有可配置参数。

```python
params = client.mount_workflow("monarch_butterfly_t2v")
```

#### Step 4：收集并优化用户提示词
根据工作流参数，收集用户的具体需求：
- **prompt**：视频内容描述（必须优化为英文、详细描述）
- **duration**：视频时长（秒），默认 5 秒
- **resolution**：分辨率，如 "768P"
- **ratio**：宽高比，如 "16:9"
- **seed**：随机种子，用于复现结果
- **watermark**：是否添加水印

#### Step 5：提交任务
使用 `queue_prompt` 提交异步任务。

```python
result = client.queue_prompt(
    "monarch_butterfly_t2v",
    {
        "3_prompt": optimized_prompt,
        "3_duration": 5,
        "3_resolution": "768P",
        "3_ratio": "16:9",
        "3_seed": 42,
        "3_watermark": False
    },
    is_async=True
)
prompt_id = result["prompt_id"]
```

#### Step 6：等待并获取结果
视频生成需要时间（通常 30-120 秒）。定期轮询结果：

```python
import time

while True:
    result = client.get_prompt_result(prompt_id)
    if isinstance(result, dict) and "outputs" in result:
        # 生成完成
        break
    time.sleep(10)  # 每 10 秒检查一次
```

#### Step 7：保存并通知用户
视频生成完成后，告知用户文件位置：
- 输出目录：`i:\AI\files\ComfyUI\output\`
- 文件格式：`.mp4`

---

## 提示词优化指南

### 中文转英文
MiniMaxH3 模型对英文提示词响应更好。将用户的中文描述翻译成地道的英文。

### 结构模板（自然纪录片风格）
```
[Cinematic style] [subject] [scene name], [setting/environment], 
[visual details], [camera movement], [lighting], [quality descriptors].
```

### 示例：帝王蝶迁徙
**原始**：帝王蝶迁徙的秋天森林
**优化后**：
```
Cinematic nature documentary of Monarch butterfly migration, 
Scene 1: Dawn Departure. Breathtaking golden hour sunrise over 
North American wilderness, vast ancient forests in fiery crimson 
and amber gold autumn colors. Soft morning mist rising from valleys. 
Thousands of monarch butterflies awakening on pine branches, wings 
catching golden sunlight. Slow sweeping aerial shot, cinematic lighting, 
god rays through canopy, National Geographic style, 4K ultra HD.
```

### 常用风格关键词
| 类别 | 关键词 |
|------|--------|
| 画质 | 4K ultra HD, 8K, photorealistic, highly detailed, cinematic quality |
| 镜头 | aerial shot, close-up, wide shot, slow pan, tracking shot, drone view |
| 光影 | golden hour, blue hour, dramatic lighting, soft diffused light, rim light |
| 氛围 | epic, majestic, serene, mysterious, ethereal, dreamy |
| 风格 | National Geographic, BBC Earth, cinematic, documentary style, film grain |

---

## 错误处理

### ComfyUI 未启动
- 提示用户先启动 ComfyUI
- 提供启动脚本路径

### MCP 服务器未连接
- 检查端口 8189 是否被占用
- 重启 MCP 服务器
- 检查 .env 配置

### 视频生成失败
- 检查 MiniMaxH3 API Key 是否有效
- 查看 ComfyUI 控制台错误信息
- 提示词可能包含违规内容，建议修改后重试

### 参数错误
- 重新挂载工作流获取正确的参数名
- 参数名格式：`{node_id}_{param_name}`（如 `3_prompt`）
- 确保参数值类型正确（字符串 / 数字 / 布尔）

---

## 完整示例对话流程

```
用户：帮我生成一个关于海洋的视频

助手：你想要使用哪种方式生成视频？

     1. 🎬 Seedance — TRAE 内置视频生成插件，快速便捷
     2. 🦋 MiniMaxH3 MCP — 通过 ComfyUI 工作流生成，支持更多自定义参数

     请选择 1 或 2。

用户：2

助手：好的，使用 MiniMaxH3 MCP 方式。目前有以下工作流可用：

     1. monarch_butterfly_t2v — 帝王蝶迁徙自然纪录片视频生成
        可自定义：提示词、时长、分辨率、宽高比、种子

     你想使用哪个工作流？或者有其他需求吗？

用户：就用帝王蝶那个吧，不过我想要海洋主题的

助手：没问题，我们可以用帝王蝶工作流，把提示词改成海洋主题。
     请告诉我以下信息：
     1. 视频具体描述什么场景？（如：深海珊瑚礁、鲸鱼跃出水面、日落海滩等）
     2. 视频时长？（默认 5 秒，可选 5-10 秒）
     3. 分辨率？（默认 768P）
     4. 还有其他特殊要求吗？

用户：深海珊瑚礁，各种热带鱼游过，5秒，720p就行

助手：好的，我来优化提示词并生成视频。
     正在生成中，请稍候...（大约需要 1-2 分钟）

     ...（生成完成后）

     ✅ 视频生成成功！
     📁 文件位置：i:\AI\files\ComfyUI\output\monarch_butterfly_00003_.mp4
     📝 使用的提示词：
     Cinematic underwater footage of a vibrant coral reef teeming with tropical fish...
```

---

## 可用工具

| 工具 | 用途 | 对应方式 |
|------|------|----------|
| `GenerateVideo` | Seedance 视频生成 | 方式一 |
| `comfyui_mcp_client` | MiniMaxH3 MCP 客户端 | 方式二 |

### MiniMaxH3 MCP 客户端方法
- `get_workflows_catalog()` — 获取工作流列表
- `mount_workflow(name)` — 挂载工作流获取参数
- `queue_prompt(name, params, is_async)` — 提交生成任务
- `get_prompt_result(prompt_id)` — 获取任务结果
- `get_system_status()` — 获取系统状态
- `list_models(type)` — 列出可用模型

---

## 配音 / 语音合成搭配

如果用户需要为视频添加配音或旁白，可以使用 **TTS 助手（tts-assistant）** skill。

### 搭配流程
1. 生成视频（按上述流程）
2. 询问用户是否需要配音
3. 如果需要，激活 tts-assistant skill 生成语音
4. 告知用户视频和音频文件位置，可使用剪辑工具合成

### TTS 能力
- 22 种音色可选（男/女声、精品版）
- 支持中/英/日/韩多语言
- 语速、音量、音调可调
- 自动添加自然停顿
- 长文本自动分段

详见 `tts-assistant` skill。
