---
name: dsh-desktop-management
description: DeepSeek Harness (dsh/dsharness) Desktop 桌面端在本机的安装、插件 CLI 通道、配置文件与调试配方。安装/升级/装插件/排查插件冲突时使用。
metadata:
  type: project
---

# DSH Desktop 本机管理配方

> 本 skill 内容基于 远程工作站（I: 盘）。本地工作站 CLI 版部署/headless/web 远控/任务分配见 `deepseek-harness-cli`。

## 本机现状（2026-10-06 装成）

- **版本渠道**：stable 2.0.17（内嵌上游 dsh v0.2.0-rc.2，Node 24.18.1）
- **安装位置**：`I:\AI\DSH\DSH Desktop\DSH Desktop.exe`（安装器记住 I 盘；注册表卸载键可查 InstallLocation）
- **数据目录**：`~/.dsh/`（profiles/desktop、sessions、storages）；Electron userData 在 `%APPDATA%\DSH Desktop\`（日志在 logs/host/*.log，按天）
- **Host Web**：随机端口监听 127.0.0.1（本机当前 43120），对无 Origin 请求一律 403（回环栅栏，不是故障）
- **插件**（bundles 已启用）：dshmarket、@liustack/modlens、@liustack/modsearch、dsh-ppt、dsh-win-notify

## 静默安装（Windows）

```bash
# Git Bash 必须 MSYS_NO_PATHCONV=1，否则 /S 被路径转换吃掉变成弹交互窗口
MSYS_NO_PATHCONV=1 ./DSH-Desktop-2.0.17-x64-Setup.exe /S
```
- 下载走 gh-proxy：`https://gh-proxy.com/https://github.com/anywhere-labs/dsh-desktop/releases/download/v2.0.17/...`；务必核对官方 SHA256SUMS.txt
- 三渠道：stable / beta / NEXT（`-next` 后缀）；上游版本节奏≈每周一版

## 插件 CLI 通道（核心配方）

普通 `@deepseek-ai/dsh/lib/bin.js` 会拒 desktop profile（"managed exclusively by the Electron application"）。官方同款通道：

```bash
export PATH="/i/AI/files/node-v22.19.0-win-x64:$PATH"   # 系统 Node 22.19+ 即可
cd "<work-drive>:/AI/DSH/DSH Desktop/resources/app/lib"
ELECTRON_RUN_AS_NODE=1 node desktop-cli.js plugin --profile desktop add <pkg>
ELECTRON_RUN_AS_NODE=1 node desktop-cli.js plugin --profile desktop remove <pkg>
```
- 原理：desktop-cli.js 调 `runCli({manageDesktopProfile:true})` 跳过 desktop 拒绝；先跑裸 bin.js 必被拒
- npm registry 直连可用，pnpm 3-15s/个；装完 **重启 Desktop** 生效
- 版本不兼容时 CLI 拒装并列出豁免命令（`allow-version … --accept-risk`）——peer 锁上游版本的插件别强装

## 配置文件语义（可直接编辑，改完重启）

`~/.dsh/profiles/desktop/package.json`：
- `dependencies` = 已安装插件
- `dsh.profile.bundles` = **启用**清单（插件面板开关就是增删这里；面板 Toggle 经 UIA 操作后 UI 显示不刷新，信文件不信 UI）
- 默认模型在 `cordis.patch.yml` 的 `agent-default-model`（deepseek-official/deepseek-v4-pro/high）

## 排障

- 插件激活失败看 `logs/host/dsh-YYYY-MM-DD.log` 搜 `did not activate`：典型=上游 API 漂移（如 better-sidebar 的 SessionLogOffset 被 0.2.x 重构）和工具撞名（office-tools 与 dsh-ppt 撞 `ppt_create`，二选一）
- 闪退/异常：`"DSH Desktop.exe" --export-diagnostics` 导出诊断 zip；向导状态按 profile 记录在 userData/profile-setup/
- 优雅退出走托盘；taskkill 强杀只留 "not shut down cleanly" 提示，无碍

## UI 自动化要点（Chrome 内容层）

- 合成鼠标（SetCursorPos/mouse_event）与 UIA TogglePattern 对 Chromium 内容**无效**；`InvokePattern` 对普通按钮有效
- 窗口名 = **DeepSeek Harness Desktop**（进程名是 DSH Desktop.exe，AppActivate 按进程名会失败）
- 想点开关类控件：直接改 package.json + 重启，别硬点 UI

## IM 桥与 Vision 桥（2026-10-06 二轮已部署）

**QQ 桥（已全线打通）**：`dsh-qq-onebot-bridge` v0.6.3 本地目录安装于 `I:\AI\DSH\dsh-qq-onebot-bridge`，对接本机 NapCat-QCE(669333824)：

```bash
# 不在 npm 的插件通用装法：clone → 只装运行时依赖 → 本地 add
git clone --depth 1 https://gh-proxy.com/https://github.com/<owner>/<repo> <dir>
cd <dir> && npm install --omit=dev --legacy-peer-deps   # 官方 peer 由宿主提供，必须 --legacy-peer-deps 绕 ERESOLVE
ELECTRON_RUN_AS_NODE=1 node "<work-drive>:/AI/DSH/DSH Desktop/resources/app/lib/desktop-cli.js" plugin --profile desktop add "<dir>"
```

- 配置：`cordis.patch.yml` 追加 `id: dsh-qq-onebot-bridge`（port 6700 / accessToken / botQq 669333824 / allowGroups [700983536] / allowUsers []=拒绝私聊 / replyOnlyWhenMentioned true）
- NapCat 侧：`config/onebot11_669333824.json` 的 `websocketClients` 加 `{enable,url:ws://127.0.0.1:6700,token,messagePostFormat:"array"}`（备份 .bak_dshbridge），重启 NapCat 走 `autoboot_napcat.py`
- 验证：host 日志 `OneBot bot connected (1 active)` + 6700 ESTABLISHED；群里 @机器人才回（安全默认）
- ⚠️ 一台机器只允许一个 profile 托管 QQ 桥（共用 cwd 会互写）；web 与 desktop 都装会抢 6700

**Vision 桥（已部署等 GLM Key）**：`dsh-vision-proxy-route`（GUI 贴图自动转译，日志见 `deepseek-vision registered over deepseek-official`）+ `dsh-vision-free-eyes`（vision 工具+skill），npm 直装，免费 glm-4v-flash 降级链。待用户 `setx GLM_API_KEY`（open.bigmodel.cn 免费申请，格式 id.secret）后重启生效；与 modlens 分工：modlens=结构化证据、route=贴图自动看、free-eyes=路径主动看。

**选型教训**：「最近更新」≠「兼容最新上游」——dsh-ocr-local 09-28 刚更新但 peer 锁 `<0.2.0`，装前必查 peerDependencies（CLI 会拒并打印豁免命令）。

## 与 ZCode 一体化（2026-10-10 已建成）

- **技能共享**：`C:\Users\MSI\.dsh\skills` = junction → `C:\Users\MSI\.zcode\skills`（热加载免重启；skill-filesystem 对缺失根会探测直至出现）。同名冲突原生优先。
- **知识共享**：DSH 全局 `~/.dsh/AGENTS.md`（2.9KB）指向统一知识库 `I:\AI\agent-knowledge\INDEX.md`（101 条记忆 12 领域索引+端口表+路由表）；记忆真源在 ZCode 侧只读不写。
- **机制要点**：全局 AGENTS.md 预算 65536 字节（宽泛文件先丢弃，故保持精炼）；新会话才加载全局 AGENTS.md，运行中会话不受影响；QQ 桥会话 cwd 不定，全局层是唯一保证注入的层。
- 桥接 skill：`agent-knowledge-hub`（ZCode skills 内，junction 自动同步）；完整架构与维护约定见记忆 `agent-knowledge-hub-integration`。

## 观望清单（适配后再装）

- dsh-better-sidebar（等 0.2.x 适配）、dsh-comfyui（peer 锁 0.1.7）、dsh-hold-to-talk/dsh-funasr-voice（SenseVoice 语音输入，与 CapsWriter 同栈）、cheesehaqi/dsh-qq-onebot-bridge（QQ 桥，与 NapCat 管线重叠慎用）

## 生态入口

- 插件精选：github.com/awesome-dsh-plugin/awesome-dsh-plugin（4600 行 23 类，投稿逐条核验）
- 完整调研报告：`I:\AI\files\dsh_setup\DeepSeek_Harness_调研报告.md`
