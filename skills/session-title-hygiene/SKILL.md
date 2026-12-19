---
name: session-title-hygiene
description: 会话标题卫生与项目分组：命名规范【项目域】核心动作(日期)、歧义判定四条、批量改名流程、分组清单与每日自动体检。任务涉及"会话改名/标题混乱/任务性质变了要改名/会话分组"时加载。
metadata:
  domain: agent
  triggers: 会话改名, 会话分组, 标题歧义, 任务性质改变, 批量改名, session rename
---

# 会话标题卫生（Session Title Hygiene）

## 命名规范
- 格式：**`【项目域】核心动作(MM-DD)`**，≤24 汉字，重点信息前置（域标签+动词短语）。
- 项目域标签与 GROUPED-ROSTER.md 分组一致（战争风云/曙音乐/教育内容/三体/视频/公众号/<cloud-nas><pi-node>/总控台/<phone>安卓NFC/网络/闲时任务/Agent体系/环境/希沃展台/工具链/MSI夜批/规则治理/NFC 等）。
- **两个特殊前置组（2026-12-18 起）**：`【定时】`＝定时/定期任务（cron、周期巡检、一次性定时执行，如【定时】每天14:00闲时额度派发）；`🔧运维管理`＝本机硬件运维+环境初装+希沃设备修复+链路探测。新定时任务会话一律以 `【定时】` 开头命名。
- 禁止：prompt 原文截断当标题；API key/口令/路径/URL 入标题；"只回复OK""/model"类裸指令名。

## 歧义判定（满足任一即改名）
1. **prompt 原文截断**：标题以"找到之前/帮我/必须使用/全面搜索"等开头或超长截断。
2. **无主语宾语**："只回复OK""/model""测试"类，看不出目的。
3. **敏感泄漏**：标题含 `sk-` 开头 key、口令、内网地址 → 立即改。
4. **任务性质大幅改变**：workspace 最新落盘产物/复盘与标题主旨不符（如标题"调研"实为"开发"、原始任务被新任务接管）。判定办法：`ls -t workspace | head` 看产物文件名，不读会话原文。

## 改名流程
1. `ListSessions(limit 200)` 全量列表落盘 → python 解析出 `sessionId/title/status/workspacePath` 紧凑表。
2. 按判定筛候选；**只读 workspace 顶层文件名**判断实际性质。
3. `RenameSession` 逐个改；running 会话仅在泄漏敏感信息时改；请求超时用 `retryOf` 重试同一 requestId（勿新发）。
4. 每次改名追加 `rename-log-YYYY-MM-DD.md`（旧名/新名/理由），落 `<home>\.zcode\workspace\session-title-hygiene\`。
5. 全量分组清单 `GROUPED-ROSTER.md` 同目录重新生成（脚本 build_roster.py 可复用改 SRC/RENAMES）。

## 自动体检
automation「每天09:30会话标题体检」按上述流程执行；只改 idle/unknown 且非 running；每轮 ≤25 个、≤15 次工具请求；无候选则一行汇报。

## 分组呈现
UI 文件夹=project（API 无移动会话接口，现仅"闲时任务运维"一个 project）。直观分组靠【项目域】前缀 + GROUPED-ROSTER.md（`wkycloud output push` 上云同步）。

## 已知坑
- ReadSession summary 只返回元数据不给内容摘要 → 用 workspace 产物判断。
- ListSessions 返回 >50KB → 先落盘再解析，别直接进上下文。
- 会话 ID 不能从截断显示拼凑，必须取完整 ID。
