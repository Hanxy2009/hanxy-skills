# Agent Team 交接文件（跨会话搬上下文只贴这一份）

```json
{
  "goal": "一句话目标",
  "constraints": ["硬规则1", "硬规则2"],
  "done": ["已完成事项 + 证据路径"],
  "todo": ["下一步（负责人/交付物）"],
  "artifacts": ["绝对路径列表"],
  "run_id": "teamflow run id（可选）",
  "handoff_at": "YYYY-MM-DD HH:MM"
}
```

用法：交付会话把本文件路径交给接收会话；接收会话先读文件再开工，不要在对话里复述长历史。
