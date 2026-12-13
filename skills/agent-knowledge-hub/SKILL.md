---
name: agent-knowledge-hub
description: 本机 Agent 一体化知识库入口——查询 101 条项目记忆、135 个技能、端口服务表、硬件底牌、资产健康报告。任何涉及本机环境、已投产管线、历史交付物、工具路径的问题先加载本 skill。
metadata:
  type: reference
---

# 本机 Agent 一体化知识库

## 入口

读 `I:\AI\agent-knowledge\INDEX.md` —— 它是全部知识的导航层，包含：

1. **一体化架构**（ZCode 真源 ↔ DSH 消费，junction 关系）
2. **双 Agent 工具路由表**（ZCode 术语 → 当前环境对应物）
3. **服务端口总表**（8317 题库★ / 19527 OCR★ / 6700 QQ 桥 / 5283 Immich…，★=按需启动先探活）
4. **101 条记忆的 12 领域分类索引**（TTS/视频/数字人/教育/相机/安卓/桌面Agent/资源获取/家庭基建/调研归档/规则/硬件）
5. **资产健康报告**（2026-10-10：39 项 37 PASS）

## 检索流程

1. read `I:\AI\agent-knowledge\INDEX.md`，按领域定位条目
2. 条目内含记忆原文的 `file:///<home>/.zcode/cli/memories/.../xxx.md` 绝对链接，read 打开获取配方细节（命令、坑表、参数）
3. 需要全文搜索时 grep 记忆目录：`<home>\.zcode\cli\memories\projects\files-29df2273b6e3ae0a\memory\`
4. 技能本体在 `<home>\.zcode\skills\<skill-name>\SKILL.md`（DSH 侧经 `~/.dsh/skills` junction 同源可见）

## 维护约定

- 真源 = ZCode 记忆目录 + skills 目录；本 skill 与 INDEX.md 是导航层，**不在导航层复制正文**。
- 新记忆落盘后：ZCode 侧同步更新 MEMORY.md 索引 + INDEX.md 对应领域行。
- DSH 侧只读；发现过时内容报告用户，由 ZCode 修正（2026-10-10 已修：无Node/zread待配Key/TTS=VibeVoice 三处过时规则）。
