# _rts-kit 元数据

- 安装：2026-10-30 @ <hostname>（本地工作站），按云端 `context:rts-skill-kit/20261027-2256-RTS技能包调研安装` 记录的上游仓库与 commit 原样重建
- 校验：`python verify.py`（manifest.json 内逐文件 sha256）

## 来源（上游文件原样复制，未做本地修改）

| 上游 | commit | 许可证 | 安装的 skill |
|---|---|---|---|
| thedivergentai/GD-Agentic-Skills | db004d74c406 | LGPL-3.0 | godot-genre-rts, godot-navigation-pathfinding, godot-ai-navigation, godot-combat-system, godot-economy-system, godot-monte-carlo-balancer, godot-performance-optimization, bevy-genre-rts |
| pproenca/dot-skills | cf93c57cac89 | MIT | fog-of-war-js-ts（原路径 skills/.experimental/） |
| gamedev-skills/awesome-gamedev-agent-skills | 184b72be0288 | Apache-2.0 | game-ai, ai-behavior-trees-utility-ai（原路径 skills/disciplines/） |

更新流程：重新下载上游新 commit → 整目录覆盖 → 重新生成 manifest.json → 跑 verify.py → 更新本表 commit。
