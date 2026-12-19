# hanxy-skills（238 个技能包）

个人维护的 AI Agent 技能（Skills）合集：**238 个**可直接投入使用的 `SKILL.md` 技能包，覆盖 Blender 3D、达芬奇后期、Godot 游戏、AI 协作、教育内容生产、云服务工具、文档处理等方向。

每个目录含一个 `SKILL.md`（开放格式 frontmatter：`name` + `description`），兼容 Claude Code / ZCode 等支持 Skills 规范的 Agent 环境。把需要的目录放进你的 skills 目录即可使用（`_rts-kit` 为多文件工具包，无 SKILL.md）。

## 目录总览

按场景浏览：[SCENARIOS.md](SCENARIOS.md)（游戏开发 / 3D / 视频 / 音频 / Agent 工程 / 教育 ...）

完整清单：[SKILLS.md](SKILLS.md)。

## 使用方式

1. 克隆本仓库
2. 将 `skills/<name>/` 整个目录复制到你的 Agent skills 目录（如 `~/.claude/skills/` 或 `~/.zcode/skills/`）
3. Agent 会按 frontmatter 的 `description` 自动决定何时调用

## 说明

- 所有技能均为方法论与工具流程，不含任何私有数据、密钥或内部网络信息
- 教育类技能（`gaokao-*`、`exercise-*`、`yuwen-*` 等）只封装"如何生成/批改"的流程，教材与题目内容由使用者自行提供
- 部分技能源自实践踩坑总结，附有排障表与验证清单

## License

[MIT](LICENSE)
