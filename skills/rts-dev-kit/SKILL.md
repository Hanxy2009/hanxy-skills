---
name: rts-dev-kit
description: RTS 游戏开发 12 件套路由入口——11 个上游 skill（Godot/Bevy RTS、寻路、AI、迷雾、经济、战斗、平衡、性能）+ 完整性校验；新建/重构 RTS、框选命令队列、群体移动、战争迷雾、AI 对手、数值平衡时加载
---

# RTS 开发套件路由 rts-dev-kit

2026-10-30 于 <hostname> 按 `context:rts-skill-kit/20261027-2256-RTS技能包调研安装` 记录的上游仓库与 commit 重建（原装于 DESKTOP-VKOAE16，云端无副本）。

## 路由表

| 需求 | 加载 |
|---|---|
| RTS 品类框架 / 数据流参考 | godot-genre-rts（Godot 参考）· bevy-genre-rts（Bevy 参考） |
| 寻路与群体移动 | godot-navigation-pathfinding |
| AI 寻路网格 | godot-ai-navigation |
| 战斗系统 | godot-combat-system |
| 经济系统 | godot-economy-system |
| 数值平衡（蒙特卡洛） | godot-monte-carlo-balancer |
| 大规模单位性能 | godot-performance-optimization |
| 战争迷雾（JS/TS 44 条规则，HTML5 可直接用） | fog-of-war-js-ts |
| 游戏 AI 总纲 | game-ai |
| 行为树 / 效用 AI | ai-behavior-trees-utility-ai |

## 校验与维护

- 完整性：`python ~/.zcode/skills/_rts-kit/verify.py`（按 manifest.json sha256 全量核对）
- 上游更新：整目录覆盖 → 重新生成 manifest → 更新来源 commit
- 来源与许可证见 `~/.zcode/skills/_rts-kit/README.md`

## 关键判断（沿袭 2026-10-27 调研结论）

- 没有现成 HTML5 Canvas RTS 完整开发 skill；Godot 参考实现需移植数据流，不能直接运行
- 《铁锈战争 Mini》项目主流程沿用 rustwar 三件套（dev-playbook / headless-debug / spectate-watch，在 DESKTOP-VKOAE16）——本 kit 只补通用 RTS 知识
