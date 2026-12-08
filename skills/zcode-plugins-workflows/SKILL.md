---
name: zcode-plugins-workflows
description: Use when 在 ZCode 中安装/启停/排查插件、插件装了但不生效、需要按任务选插件补能力、或用户点名要用 workflow/工作流 编排多子代理任务时
---

# ZCode 插件与工作流速查

## Overview
两大扩展体系：**插件**（skills + MCP + hooks + 面板 UI，装了就给 Agent 添能力）与 **dynamic-workflows**（TypeScript 脚本编排多个子代理并行/流水线/门控）。本页是速查；插件排障细节见官方 skill `zcode-guide:diagnosing-plugins`，工作流完整契约见 `dynamic-workflows`（bundled skill，写脚本前必读）。

## 插件管理速查

| 操作 | 命令/位置 |
|---|---|
| 列出已装 | `zcode plugins list`（`--json --available` 连市场目录一起出） |
| 启用/禁用 | `zcode plugins enable/disable <name>@zcode-plugins-official` |
| 卸载 | `zcode plugins uninstall <name>`（内置插件只能禁用） |
| 刷新市场 | `zcode plugins marketplace update` |
| 装新插件 | **首选**：桌面应用 设置→插件管理→发现页→Get；**CLI `plugins install` 在 0.17.1 静默空转（缺陷）** |
| 市场源 | 官方 68 个：`https://cdn-zcode.z.ai/zcode/official-plugin/marketplace.json` |

**CLI install 无效时的手动落盘**（亲测有效，2026-11-10）：
1. 从市场 JSON 取 `source.url` 下载 plugin.zip，校验 `sha256`；
2. 解压剥掉首层 `<name>/` 前缀，落到 `~/.zcode/cli/plugins/cache/zcode-plugins-official/<name>/<版本>/`（`.zcode-plugin/` 直接在该目录下）；
3. `installed_plugins.json` 加一条记录（照抄 github 插件条目的形状）；
4. `config.json` → `plugins.enabledPlugins` 加 `"name@zcode-plugins-official": true`。
5. 动这两个 JSON 前先备份；**会话中途安装要重启会话才挂载**。

## 按任务选插件（本机 21 个已装）

| 任务 | 插件 |
|---|---|
| Word / PPT / Excel / PDF 产出与查看 | `documents` / `presentations` / `spreadsheets` / `pdf` |
| 教学/讲解示意图（Agent 画→侧栏共编→导出 .excalidraw/PNG/SVG） | `excalidraw`（2026-11-10 新装实测通过） |
| 对话内交互图表/网页预览 | `visualize` |
| 浏览器自动化 / 桌面 UI 自动化 | `browser-use` / `computer-use` |
| 配图搜索 | `image-search` |
| 视频剪辑管线 / 录屏转代码复刻 | `video-agent-kit` / `video2code` |
| GitHub 操作 / 建站发布 | `github` / `zcode-site` |
| 阿里云 CLI | `alibaba-cloud-cli` |
| 开发插件/skill 本身 | `plugin-creator` / `skill-creator` / `zcode-mcp-app-dev` |
| Node 运行时宿主（底层依赖，勿动） | `node-repl-host` |

## dynamic-workflows 要点（动手前先读 bundled skill 全文）

- **只有用户点名 workflow/工作流才用 `CreateWorkflow`**；否则用 Agent/自己做。点名后是硬性路由，再小也建工作流。
- 脚本=纯 TS（strict），无 import/fs/fetch/Date.now；`agent().ask<T>()` 子代理、`phase()` 必需且每个 phase 至少一个 ask 或 `world.run`、`world.run` 是确定性门控（命令名必须字面量）。
- fan-out 用 `Promise.all` + 每项唯一名（`` agent(`评审-${p}`) ``）；修订已有跑批用 **`AmendWorkflow` + `path`**（按子代理名缓存，别重跑全量）；结构未知的任务用 **尾部 `hole`** 边跑边长。
- 固定逻辑先用 `EvalWorkflowSnippet` 演练；诊断=没跑起来，改文件用 `path` 重投，别再内联粘贴。
- 交付：`return` 四字段报告（conclusion/findings/verified/notCovered）+ `artifact.markdown/file` 发布用户留存的产物（`primary: true` 给主交付物）；`report()` 边跑边吐结果防崩丢。
- 已存工作流先查 `ListSavedWorkflows`，别从零重写。

## 实测技巧与坑

| 坑 | 处理 |
|---|---|
| 插件启用了但会话里没有其工具 | 会话启动早于安装——重启会话；临时要用可手动拉起其 MCP server 实测 |
| 手动测插件 MCP（如 excalidraw） | `node <插件目录>/dist/server.mjs` stdio 起新进程，换行分隔 JSON-RPC：initialize → tools/list → tools/call；env 给 `ZCODE_WORKSPACE_ROOT`；可直接改用本 skill `scripts/plugin-mcp-smoke.mjs` |
| excalidraw `export_diagram` 报缺 `expectedRevision` | 带上 `read_scene`/create 返回的 `document.revision` |
| 市场克隆/下载失败 | 代理只认 `ZCODE_HTTP_PROXY`，裸 `http_proxy` 无效 |
| config.json 手改被覆盖 | 应用运行中改配置先备份 `.bak-*`；改完用 `zcode plugins list` 落盘验证 |
| 判断 node 进程是不是插件服务/该不该杀 | 查父进程：父为 ZCode.exe=宿主托管，**勿杀**（2026-11-11 实测：装插件后宿主自动挂载 MCP，excalidraw 曾累积 10 实例约 470MB 属应用泄漏，重启应用回收） |
