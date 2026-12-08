---
name: windows-default-browser-guard
description: Windows 11 默认浏览器/文件关联的受支持改法与防篡改闭环（UCPD 封锁、UserChoiceLatest、设置页 UIA 驱动、夸克抢关联拆解、browser_guard 巡检）。触发条件：要改默认浏览器/文件关联、被国产浏览器（夸克/360 等）反复抢回、或要排查"注册表改了没生效"的关联问题。
---

# Windows 11 默认浏览器与关联防篡改（本地工作站实测 2026-11-28，build 26300）

## 结论先行（选型）

本机只装了 **Edge 158 + 夸克 7.5.4**（无 Chrome/Firefox，7.7GB RAM）。
选定 **Microsoft Edge** 作默认浏览器，理由：

| 维度 | Edge | 说明 |
|---|---|---|
| Agent 无头调用 | ✅ 同 Chromium/CDP | `msedge --headless=new --remote-debugging-port=9222` 实测可用；Playwright `chromium.launch(channel="msedge")` 实测出页面 |
| 免安装/资源 | ✅ 已装 | 不新增第二个 Chromium（本地工作站内存吃紧），无下载依赖 |
| 用户体验 | ✅ | Bing 国内可用、PDF 阅读器、睡眠标签页省内存 |
| 工具链兼容 | ✅ | Puppeteer/CDP/DevTools MCP 全兼容，仅 Playwright 需 `channel="msedge"` |

> Chrome 才是 Playwright 默认目标，但本机未装、且与 Edge 同内核同协议，收益仅是"少写一个 channel 参数"，不值得为默认浏览器再装一套。

## 硬事实（别再用老方案）

1. **UCPD.sys 在内核层拦截**：本机 `UCPD` 驱动 Running。直接 `New-ItemProperty` 到
   `HKCU\Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice`
   报「尝试执行未经授权的操作」；`.pdf` 报「不允许所请求的注册表访问权」。
   → **SetUserFTA / SetDefaultBrowser / 手算 Hash / reg add 全部失效**，不要再试。
2. **Win11 24H2+ 用 `UserChoiceLatest`**：Settings 写入的是它（只有 Hash 值），旧的 `UserChoice`
   ProgId 会**残留旧值**（本机残留 QuarkHTM），只读它会被误导。
3. **有效关联的唯一判据**：`AssocQueryString`。
   - `ASSOCSTR_FRIENDLYAPPNAME (4)` → 应用显示名（打包应用如照片/媒体播放器也能解析）。
   - `ASSOCSTR_EXECUTABLE (2)` 对 Store 应用返回 `0x80070483`，**不能用来判断"没关联"**（本条是本任务最大的误判坑）。
4. **唯一受支持的写入路径**：`ms-settings:defaultapps` 设置页（UIA 驱动可行，见下）。

## 设置默认浏览器的可脚本化流程（已验证）

```powershell
Start-Process 'ms-settings:defaultapps'
# 设置窗口属于 ApplicationFrameHost（不是 SystemSettings.exe），按 Name='设置' 找根窗口
$win = RootElement.FindFirst(Children, Name='设置')
# 1) 应用列表里点 'Microsoft Edge'（Button，Name 精确等于 'Microsoft Edge'）
# 2) 页内点 '*设置为默认浏览器*'（Button，Name 形如 '将 Microsoft Edge 设置为默认浏览器, 设置默认值'）
# 两者都用 InvokePattern.Invoke()
```

效果：http/https/.htm/.html → Edge。**不覆盖** .pdf/.svg/图片/视频。
本机实测：点一次后 `.pdf/.svg` 也归了 Edge（浏览器"设为默认"会连带文档类型），图片/视频仍是 Quark。

### 一键清掉夸克抢的 22 类
`设置 > 应用 > 默认应用 > 重置所有默认应用 > 确定`
→ 清空所有 UserChoice，Windows 按推荐重派：网页/PDF/SVG→Edge，图片→照片，视频→媒体播放器。
本机实测 22 类（.html/.htm/.xht/.xhtml/.shtml/.pdf/.png/.jpg/.jpeg/.gif/.webp/.bmp/.svg/.ico/.tif/.tiff/.jfif/.mkv/.mov/.webm/.ts + http/https）。代价：用户自定义关联也会被清（本机只有 Quark 这几类，无损失）。
**注意**：`.shtml` 重置后变成"选取应用"（无关联），需要在设置页手工选 Edge，或接受双击弹选择框。

## 夸克（Quark 7.5.4）抢关联的解剖

| 入口 | 位置 | 处理 |
|---|---|---|
| 自启 | `HKCU\...\CurrentVersion\Run` 值 `quark` = `quark.exe --launch-from=loginitem` | 已删除（备份在 `bin\browser-guard\backup\quark-run-*.json`） |
| SYSTEM 更新服务 | `QuarkUpdaterService1.0.0.23` / `QuarkUpdaterInternalService1.0.0.23` | **已 Disabled（2026-11-29 用户拍板根治）**；更新器正是复活根因：应用完升级包后以 `--launch-from=loginitem` 参数拉起主程序 |
| 检测弹窗 | 独立窗口「来自夸克的提示」：`检测到你的默认浏览器有变更，是否恢复为夸克浏览器`（按钮 忽略 / 恢复） | **不要点"恢复"**；点"忽略"只消失一次 |
| 信息条 | 浏览器内 `QuarkDefaultBrowserTipsView`：「把夸克设置为默认浏览器」+ 好的 | 点"关闭"可临时去掉 |
| 保护开关 | `quark://quark-settings/defaultBrowser` → 默认浏览器保护（本机实测为**关**）；同页还有 图片格式保护 / PDF 保护 / 电子书保护 / 视频播放器保护，本机均为关 | 若被打开会在检测到变更后自动抢回 |
| 偏好落点 | `%LOCALAPPDATA%\Quark\User Data\Default\Preferences`：`browser.quark.weak_protect_browser_had_set.enable`、`browser.quark.protect_default_image_type`、`browser.quark.default_image_format_protection_state.*`、`quark.default_player_protection.*` | 改前必须退出夸克，否则被覆盖；`Secure Preferences` 有 MAC，乱改可能被拒 |

**实测回抢结论**：杀光夸克 → 按登录项参数重启 → 等 65s，22 类关联**全部未被改回**（UCPD 拦住了它的写入）。
它的"抢"只发生在安装/用户在弹窗点"恢复"/保护开关打开时，不是随时后台改。

## 防篡改闭环（browser_guard）

`C:\Users\WU\bin\browser-guard\browser_guard.ps1`

```powershell
... browser_guard.ps1 status    # 期望 vs 实际（AssocQueryString 友好名）
... browser_guard.ps1 watch     # 巡检一次：漂移→写 logs\guard-YYYY-MM.log + 右下角 Toast
... browser_guard.ps1 repair    # 网页类漂移时自动走设置页 UIA 点回 Edge
... browser_guard.ps1 snapshot  # JSON 快照，便于改动前后 diff
```

计划任务：`BrowserGuard-Watch`（每 15 分钟，`/sc minute /mo 15 /it`，无需管理员）。
登录触发：`%APPDATA%\...\Startup\BrowserGuard-Watch.lnk`（`/sc onlogon` 要管理员，故用启动项替代）。

## 坑表

1. **脚本必须存 UTF-8 with BOM**：Windows PowerShell 5.1 按 ANSI 读 .ps1，中文注释会乱码并抛语法错误。用 `[IO.File]::WriteAllText($p,$txt,(New-Object Text.UTF8Encoding($true)))`。
2. **Git Bash 会吞掉 `schtasks /create` 的斜杠**：先 `export MSYS_NO_PATHCONV=1`。
3. **Register-ScheduledTask 拒绝访问**（受限令牌），改用 `schtasks /create ... /it`。
4. **设置窗口句柄归属 ApplicationFrameHost**：computer-use 绑定 SystemSettings.exe(pid) 会报 "no tree"；绑 ApplicationFrameHost 才拿到 200+ 控件。
5. **调用点索引会失效**：Settings 每次导航重建窗口，必须"取一次 elements() → 立刻点"，不要跨调用复用 index。
6. **`assoc`/`ftype` 不可用**：它们读 HKCR 默认，不反映用户级 UserChoice；一律用 AssocQueryString。
7. **`reset all` 后立刻查可能短暂无关联**：等 1-2s 再查，或到设置页看 `.png, 照片, PNG 文件` 确认。
8. **非提权 `schtasks /query` 有盲区（假阴性）**：看不到 `\QuarkUpdaterSystem\` 等 SYSTEM 任务文件夹。夸克复活的真通道是隐藏计划任务 `QuarkUpdaterTaskSystem1.0.0.23{GUID}`（2026-11-29 已提权删除，验证以二次 query 为准）。排查"删了又回来"必须提权差分查询。
9. **夸克有进程保护**：`taskkill /F /T /PID` 对主进程报"成功"但进程仍在；提权 `Stop-Process -Force` 才彻底。提权运行的 `clouddrive_desktop_widget.exe` 在 WMI 里 Owner/Path/CommandLine 全返回空（查询受限≠进程异常）。
10. **夸克全家桶复活三通道全断（2026-11-29 现状）**：更新计划任务已删 + 两更新服务 Disabled + 网盘挂件进程已清；`DailyReboot-WU-PostCheck`（SYSTEM，onstart+3min）每次开机自动处置复活（杀进程/删任务/禁服务）并写 `C:\Users\WU\bin\daily-reboot\logs\`。

## 验收清单（改完必跑）

```powershell
browser_guard.ps1 status           # 22 项全 True
# 功能面
msedge --headless=new --dump-dom about:blank        # 有 HTML 输出
python -c "from playwright.sync_api import sync_playwright as s; p=s().start(); b=p.chromium.launch(channel='msedge',headless=True); pg=b.new_page(); pg.goto('https://www.baidu.com'); print(pg.title()); b.close(); p.stop()"
start https://example.com          # 必须落到 Edge
```
