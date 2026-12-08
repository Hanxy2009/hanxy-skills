---
name: qq-napcat-pipeline
description: QQ聊天记录自动获取与定时分析全配方（NapCat-QCE v5.5.64 实测）：免扫码自启、token轮换、fetch/export/scheduled-exports 三路取数、毫秒时间坑、群名文件名坑
metadata:
  type: project
---

# QQ NapCat-QCE 聊天记录管线（2026-10-05 全自动化投产）

**落点**：管线 `I:\AI\files\qq_group_pipeline\`；NapCat-QCE `I:\夸克下载\NapCat-QCE-Windows-x64-v5.5.64\NapCat-QCE-Windows-x64\`；账号 669333824；API `http://127.0.0.1:40653`。

## 历史消息滚动同步（突破"只有本地库"限制，2026-10-05 实测 +34MB/83min）

QCE/NapCat 取数 API **只读本地 nt_msg.db**；要更早历史必须让 QQ 客户端从服务器拉。配方（原版 QQ 路线）：
1. **票据 trick**：NapCat 快速登录（autoLoginAccount）与原版一键登录票据独立 → 先跑 NapCat 刷票、干净退出，再起原版 `I:\QQNT\QQ.exe`，一键登录才落在 669333824（否则报"登录状态已过期"且切不到号）。
2. **输入通道**：QQNT 是 Chromium——点击/滚轮一律 `PostMessage` 到 `Chrome_RenderWidgetHostHWND` 子窗口（lParam=客户区坐标）；**真实 SendInput 会被隐形夸克窗（无标题 Chrome_WidgetWin_1，WindowFromPoint 可验）吞掉**，先 SW_HIDE 它。NapCat 注入的 QQ 主窗口 ShowWindow 后黑屏死渲染，别修，直接换原版。
3. **灌库**：`scroll_sync.py`（后台 SendInput 滚轮 12格/1.3s，`nt_msg.db*` 体积增长计量，8 分钟平台期自动触底停止）；实测 ~0.4MB/min。
4. **收尾**：`finish_sync.py`（关原版QQ→NapCat 快速登录→全量导出含图片→合并报告）。
5. **归类分析**：`classify_digest.py` → `analysis/`（digest/问答配对 767 对（reply 线 referencedMessageId 精准挂接）/公告/资源/精选图片 300 张按语境打分）。

## 三路取数（按需选）

1. **轻量分页** `POST /api/messages/fetch` body=`{peer:{chatType,peerUid}, filter:{startTime,endTime}, page, limit}` → 返回 NapCat 原始消息（msgTime 秒级字符串/sendMemberName/elements）。**⚠️ filter 时间单位=毫秒**，传秒静默返回 0 条。
2. **落盘导出** `POST /api/messages/export` body=`{peer, format:"JSON|TXT|HTML|EXCEL", filter:{timeRange:{start,end毫秒}}, options}` → 异步任务，产物落 `~\.qq-chat-exporter\exports\`；超大群用 `/api/messages/export-streaming-jsonl`。
3. **定时自动** `POST /api/scheduled-exports` body=`{name(以群名开头!), peer, scheduleType:"daily", executeTime:"HH:mm", timeRangeType:"last-7-days", format:"JSON", backupMode:"incremental", options:{skipFileDownload:true}}` → 进程内执行**不依赖 token**，持久化重启不丢；`POST /:id/trigger` 手动补跑、`GET /:id/history` 查历史。

## 鉴权与登录（自动化的命门）

- 所有端点（含 `/api/system/status`）要 `Authorization: Bearer <token>`；token 在 `%USERPROFILE%\.qq-chat-exporter\security.json`，**7 天过期，服务启动时自动重新生成落盘** → 脚本规则：先等端口通，再读文件。
- **判活用 TCP connect 127.0.0.1:40653**，别用 HTTP 探测（401 会被 urllib 当异常）。
- 免扫码：`config/webui.json` 设 `autoLoginAccount:"669333824"`（备份 webui.json.bak_20261005）→ 快速登录缓存数周有效；失效时手动 launcher-user.bat 扫一次码。

## 本机已配置的自动化（勿重复建设）

- HKCU Run `QQNapCatAutoboot` → `autoboot_napcat.py`（pythonw 无窗口，登录自启，已在运行则跳过；**自启别用 bat——含中文目录名/chcp 会解析错位，纯 ASCII bat 又引用不了中文路径，正解是 py**）
  - **2026-10-20：控制台从 SW_MINIMIZE 改为全隐藏 + QQ 主窗自动最小化**。launcher 经 `I:\AI\files\bin\run_hidden.vbs`（`wscript //B run_hidden.vbs "<绝对路径>\launcher-user.bat" --cwd "<NapCat目录>"`，CREATE_NO_WINDOW + 相对目标/中文 cwd 以 Unicode 参数传递）——任务栏不再出现最小化黑窗；随后 `minimize_process_windows("qq.exe", timeout=240)` 轮询 qq.exe 的可见窗口，出现即 `ShowWindow(SW_MINIMIZE)`，每个句柄只处理一次（用户可手动还原），出现首窗后 30s 无新窗提前结束。验证：py_compile + 记事本实测（可见窗→iconic True）；启动命令已干跑核对；**真机验证待下次开机**（live 启动会登录 QQ，不在 agent 会话里做）
- 计划任务 `QQ群管线_每日分析`：**双触发（每日 04:00 + 登录后 15 分钟）+ StartWhenAvailable 错过补跑**，跑 `sync_daily.py 700983536 --trigger`（等 API→触发导出→合并全部增量+全量按消息 id 去重 → archive_群*.json → reports/ HTML 报告，保留 14 份，日志 sync_log.txt）。改任务用 schtasks /XML：**LogonTrigger 必须带 UserId 否则非管理员注册被拒（0x80070005）**
- QCE 定时任务 `scheduled_1791159956416_ti9oetep6`：每日 03:30 增量导出哈工大群（PC 开着才跑，漏了由计划任务补触发）

## 结构坑表

- `/api/groups` 返回 `data.groups[]`；`/api/exports/files` 返回 `data.files[]`（不是裸数组）
- **export 与 fetch 的时间过滤都是 `filter.startTime/endTime`（毫秒）**；`filter.timeRange` 会被静默忽略导出全量
- 定时导出**文件名=任务名（群名），不含群号** → 管线用 `groups.json`（群号→群名）映射 + 读 chatInfo.name 匹配
- chatType：1=好友私聊 2=群聊
- peerUid 传群号字符串即可（源码 resolvePeerUid 自动转 uid）
- 勿与官方 QQ 客户端同账号同开（注入冲突）
- 历史/整月导出：`/api/messages/export` + `filter:{startTime,endTime}` 毫秒窗，实测 89s 导出 3771 条；本地库只存登录期间缓存的记录（本群 2026-08-24 起）

## How to apply

- 新群接入：`python export_group.py --list`（刷新 groups.json）→ 仿照现有任务 POST /api/scheduled-exports → 计划任务里加一行 `sync_daily.py 群号`
- 全部配方与运维命令：`I:\AI\files\qq_group_pipeline\NapCat聊天记录获取深挖与自动化方案.md` + README.md

相关：[[trae-legacy-project-inventory]]
