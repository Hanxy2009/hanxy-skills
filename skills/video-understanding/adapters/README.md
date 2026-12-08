# 云端多模态适配器（预留接口，当前未启用）

## 定位

零成本链路（agent 读档案）已满足日常需求。适配器是**可选增强**：当遇到以下场景时再启用——

- 关键帧数量巨大（>300 帧），agent 逐张读图上下文吃紧
- 需要批量细读画面细节（密集表格、手写板书），全分辨率回帧太多
- 需要真正的时序视频理解（动作、镜头语言分析）

## 输入/输出约定（与主链路对接）

适配器只消费主链路产物，不重复抽帧：

```
输入: <dossier>/thumbs/*.jpg 或 frames_at/*.jpg   （关键帧图）
      <dossier>/transcript.json                    （对齐时间轴的转写）
输出: <dossier>/vision_notes.md                    （逐帧/分段的视觉理解笔记，
                                                     由 agent 与 dossier.md 一起阅读）
```

## 启用步骤（待有 API key 后实施）

1. 在用户环境变量或 `.env` 中配置 key（国内可直连的候选，按性价比排序）：
   - 智谱 `GLM-4V-Flash`（bigmodel.cn，有免费额度）
   - 字节豆包 video-understanding（火山方舟）
   - 阿里 `qwen-vl-max` / `qwen2.5-vl`（DashScope，支持视频文件直传）
   - Gemini API（原生视频输入最长约 2 小时，但需代理，国内网络不稳定不推荐）
2. 新建 `vision_adapter.py`：读 `frames_index.json` 中的 `keyframe_times`，逐帧（或 4-6 帧一组）调 API，输出带时间戳的 `vision_notes.md`
3. 更新 SKILL.md「核心流程」，在步骤 2 之后加入可选的适配器步骤

## 设计约束

- 适配器**只做视觉描述**（每帧 1-3 句客观描述），不做总结——总结仍由 agent 汇总转写+视觉笔记完成，保持单一理解入口
- 失败降级：API 不可用时打印警告并退出 0，主链路不受影响
- 成本护栏：默认只送缩略图（480px）；`--full-res` 才送原图
