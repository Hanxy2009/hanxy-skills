---
name: zcode-mcp-process-hygiene
description: ZCode MCP 泄漏进程（chrome-devtools 堆积）的根因、三层根治方案（配置收敛+看门狗脚本+计划任务）与 ZCode 全进程树分析方法。杀泄漏进程/查内存占用/配 MCP 时使用。
metadata:
  type: project
---

# ZCode MCP 进程卫生（本地工作站根治配方）

2026-11-04 实机建成的根治方案。相关 skill：`zcode-guide:diagnosing-mcp`（官方 MCP 诊断）、`deepseek-harness-cli`（dsh 侧任务分配）。

## 现象与根因（当日实测证据）

- **现象**：chrome-devtools-mcp 的 node 进程按天堆积（一晚 7 对 ≈ 840MB；杀掉后宿主还会重生部分）
- **根因链**：ZCode 宿主（app-server 11168）**每次会话启动/恢复/重连**都为新会话 spawn 一套 MCP stdio 子进程（每会话 4-5 个服务器）；会话关闭时只发 `mcp.server.closed`（逻辑通道关闭），**OS 进程不退出**→父还活着（PPID=宿主）但会话层已遗忘→僵尸通道按天累积。当日日志：31 次 `mcp.startup.completed`、248 次 `connect.started`、199 次 `server.closed`
- **进程形态**：每个 MCP 服务器=1 对 node（launcher 父=ZCode宿主 + child）；宿主自己还会轮换活跃对（旧对自然死亡时重生新对）

## 三层根治（2026-11-04 已落地）

1. **配置收敛（治本）**：`~/.zcode/cli/config.json` → `mcp.servers.chrome-devtools.enabled: false`。效果：新会话不再自动 spawn（已实测：无头新会话零新增）。要用时 `/mcp connect chrome-devtools` 临时连。**已备份** `config.json.bak-mcpfix`。reaper（REAPER DAW 控制）未动，按需自行启用同样道理
2. **看门狗脚本（兜底）**：`C:\Users\WU\bin\mcp-stale-reaper.ps1`——每类 MCP 模式只保留"最新一棵树"（root=父不在匹配集内的进程；root+其匹配子孙=树），其余与死父孤儿全清。带 `-DryRun`；日志 `bin\mcp-stale-reaper.log`
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\WU\bin\mcp-stale-reaper.ps1 [-DryRun] [-Patterns chrome-devtools-mcp,reaper]
   ```
   ⚠️ 编写坑：PowerShell 5.1 按 ANSI 读 .ps1，脚本内**勿写中文**（UTF-8 无 BOM 会被读坏）；分组逻辑必须"先建树再分组"，按"父 PID"分组会把共父的多个 launcher 误归一组误杀
3. **计划任务（保活）**：`schtasks /tn McpStaleReaper` 每 30 分钟跑一次（查询/删除 `schtasks /query|/delete /tn McpStaleReaper`）

## 进程树分析方法（定位谁在吃内存）

```powershell
Get-CimInstance Win32_Process | ? { $_.Name -match 'ZCode|node' } |
  Select ProcessId,ParentProcessId,Name,CreationDate,WorkingSetSize,CommandLine
```
- **角色映射**：ZCode.exe 内含 `--type=renderer/gpu-process/utility`（窗口渲染/GPU/网络音频工具）；含 `zcode.cjs` = 会话宿主（**每个会话一个，140-153MB 是大头**）；node 含 `chrome-devtools-mcp` = MCP 对
- **父死=孤儿**（可杀）；**共父=宿主名下**（杀单个会触发宿主重生，须连配置一起改）
- 注意 `Get-CimInstance` 的 `WorkingSetSize` 才是内存（`Get-Process` 走 CIM 补查）；`CreationDate` 是 DateTime 或 WMI 字符串，两种都要兼容

## 内存释放潜力（2026-11-04 23:05 实测账本）

| 项 | 占用 | 释放方式 |
|---|---|---|
| ZCode 家族全量 | **≈4.9GB**（49 进程）+node 530MB | **重启 ZCode 桌面端**→回落到 ~1GB；约 40 个 zcode.cjs 会话宿主（140-153MB/个，当日 31 会话累积）是大头 |
| MCP chrome-devtools 多余对 | 165-470MB | 看门狗自动收敛到 1 对；配置禁用后新会话零新增 |
| 孤儿 node（如 server.js，父亡） | 16MB | 直接杀 |
| 宿主主进程 11168 自身 | 359→520MB 随天数增长 | 随重启归零 |

## 已知遗留

- chrome-devtools 浏览器"Target closed"未修（Edge 路径存在但自动化连不上）——禁用自动连接后影响为零，要用浏览器自动化时优先用 `browser-use` 插件
- 配置改动对**已连接会话不生效**，重启会话/应用后生效

## 内存根治第二阶段（2026-11-04 晚已落地）

**核心事实**：ZCode 家族全量 49 进程 ≈4.9GB+node 530MB，大头是 ~40 个 zcode.cjs 会话宿主（140-153MB/个，逐日累积）；本机总 RAM 仅 7.7GB → ZCode 一家吃掉 ~70%。**唯一安全的大额释放手段=重启应用**（会话宿主无法安全逐杀：杀活跃通道触发宿主重生，且无法判定哪些会话还活着）。

**重启可行性研究（已实测）**：
- ZCode.exe 是 **Electron 单实例锁应用**：已有实例时再 `Start-Process` 只唤起窗口不建进程（37→37 进程实测）；全杀后 `Start-Process` 即全新启动——重新唤起必然可行
- 会话持续落盘 `~/.zcode/cli/rollout/`（model-io-sess_*.jsonl），重启不丢会话（GUI 内 /resume 或重新打开即续）；**输入框未发送草稿会丢**
- 强杀只留 "not shut down cleanly" 提示（Electron 常规，无碍）

**两个调度任务（schtasks/注册表任务均 Interactive 桌面会话）**：
1. `ZcodeWorkdayRestart`：周一至周六 09:15 跑 `C:\Users\WU\bin\zcode-restart.ps1`（杀全部 ZCode.exe 树→清孤儿 MCP→Start-Process 重拉→90s 内确认 ≥5 进程回来；日志 `bin\zcode-restart.log`；带 -StartWhenAvailable 漏跑补偿）
2. `McpStaleReaper`：每 30 分钟跑 `mcp-stale-reaper.ps1`（默认双模式：chrome-devtools-mcp + twelvetake-reaper-mcp，每类保最新 1 棵树）

**reaper MCP 同样泄漏（当晚新发现）**：twelvetake-reaper-mcp.exe 是三层链树（exe→venv python→系统 python，每棵 ≈10-70MB），一晚 8-9 棵 ≈340MB——同一条会话 spawn 不回收路径，看门狗已覆盖。音乐工作时若遇通道断开，重连会话即自动 respawn 新树

**插件盘点（缓解潜力）**：16 插件 12+ 启用，其中 5 个带 MCP（documents/pdf/presentations/spreadsheets/image-search）——每会话 4-5 次 connect 就是它们+chrome-devtools+reaper。禁用不常用插件可减每会话连接数，但用户主用办公/ PPT 工作流，不动；android-emulator/ios-simulator 已 disabled

**已否决方案**：EmptyWorkingSet 定期修剪（页面进 standby 不减 committed，收益假象）；hooks 做 SessionEnd 清理（ZCode 无该事件，仅 7 种）

**RAM 升级建议**：7.7GB 对"ZCode+Defender+办公"偏紧，硬件升到 16GB 是根本解（软件侧已极限压缩）
