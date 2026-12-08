---
name: "safe-cleanup"
description: "Safely delete/clean files, folders, and caches on Windows PowerShell. Pre-measures sizes, uses correct wildcard deletion, handles sandbox-blocked paths gracefully, verifies after deleting, and confirms risky destructive actions. Invoke before any bulk file/folder/cache/temp deletion or cleanup task."
---

# Safe Cleanup (Windows File/Folder/Cache Deletion)

Durable workflow for deleting or cleaning files, directories, and caches **without breaking the system or silently failing**. Follow this skill whenever a task involves removing files, clearing caches/temp data, or bulk deletion.

## Golden Rules

1. **Deletion is destructive and mostly irreversible.** Before deleting anything beyond trivial temp files, get explicit user confirmation and report exact paths.
2. **Measure before, verify after.** Always record the size before deletion and the remaining size after, so the user sees what was actually freed.
3. **Prefer small, inline, idempotent commands.** In this Windows toolhost, complex multi-line scripts with `function` definitions, long `foreach` blocks, and non-trivial variable accumulation **frequently exit with code 1 and produce NO output, while the files may not be deleted**. Keep each deletion as a short pipeline.
4. **Never use `cmd /c` / `cmd.exe`.** Windows safety policy blocks it. Use native PowerShell cmdlets only.
5. **`-LiteralPath` disables wildcards.** `Remove-Item -LiteralPath "$p\*"` treats `*` as a literal character and silently deletes nothing. Use `-Path "$p\*"` for wildcards, or pipe items: `Get-ChildItem ... | Remove-Item -Recurse -Force`.
6. **Expect sandbox restrictions.** Paths such as package-manager metadata dirs (e.g. `pnpm-cache\...\registry.npmjs.org`) may be blocked by the sandbox ("TRAE Sandbox Error: hit restricted"). Silently skip what you cannot touch, then **tell the user** which items remain and how to finish them (manual deletion, or run outside sandbox / adjust sandbox rules).
7. **Occupied files are fine.** Files/dirs currently locked by running processes will fail to delete; use `-ErrorAction SilentlyContinue`, skip them, and report the leftover count — this is normal, not an error.

## Recommended Workflow

### 1. List targets and confirm (for risky/irreversible deletions)
Ask which items to delete (use AskUserQuestion with multi-select) and warn about side effects before executing, especially for: user document/data caches (WeChat/QQ/WPS/DingTalk), browser profiles (never delete the whole profile — only `Cache` subdirs), app data, system files.

### 2. Measure the target size
```powershell
$s = 0
Get-ChildItem -LiteralPath '<TARGET>' -Recurse -Force -ErrorAction SilentlyContinue | ForEach-Object { $s += $_.Length }
"{0:N2} MB" -f ($s/1MB)
```

### 3. Delete with a correct, short command
**Option A — pipe (preferred):**
```powershell
Get-ChildItem -Path '<TARGET>' -Force -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
```
**Option B — wildcard with `-Path` (never `-LiteralPath`):**
```powershell
Remove-Item -Path '<TARGET>\*' -Recurse -Force -ErrorAction SilentlyContinue
```

### 4. Verify leftover and report freed space
```powershell
$after = 0
Get-ChildItem -LiteralPath '<TARGET>' -Recurse -Force -ErrorAction SilentlyContinue | ForEach-Object { $after += $_.Length }
"remaining: {0:N2} MB, freed: {1:N2} MB" -f ($after/1MB), (($before - $after)/1MB)
```

### 5. Handle leftovers explicitly
- **Locked files (in use):** skip silently; report "N files still in use by running processes". This is expected.
- **Sandbox-restricted paths:** list them and either ask the user to delete manually, run the command outside the sandbox, or adjust sandbox rules (Settings -> Permission & Approval -> Custom Configuration).

## Example snippets

Clear pip cache dir contents (keep the directory itself):
```powershell
Get-ChildItem -Path "$env:LOCALAPPDATA\pip\cache" -Force -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
```

Clear a browser Cache subdir (NEVER the whole profile — would destroy passwords/bookmarks/login):
```powershell
Get-ChildItem -Path "$env:LOCALAPPDATA\Google\Chrome\User Data\Default\Cache" -Force -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
```

## Safety checklist
- [ ] Confirmed scope/irreversibility with the user for data-carrying caches.
- [ ] Used `Get-ChildItem | Remove-Item` or `-Path` wildcards (not `-LiteralPath`).
- [ ] Short inline scripts, no complex functions/`foreach`.
- [ ] Native PowerShell only (no `cmd /c`).
- [ ] Measured before, verified after, reported freed size.
- [ ] Flagged the user on any sandbox-blocked or in-use leftovers.

## 本机 C 盘清理实战清单（2026-09-25 实测， frees 9 GB 起步）

### 无争议可直接清（本机实测释放约 9 GB）
| 目标 | 路径 | 实测 |
|---|---|---|
| pip 缓存 | `%LOCALAPPDATA%\pip\cache` | 3579 MB |
| 用户 Temp | `%TEMP%` | ~940 MB |
| Firefox 缓存 | `%LOCALAPPDATA%\Mozilla\Firefox\Profiles\*\cache2` | 1018 MB |
| 企业微信升级包 | `%APPDATA%\Tencent\WXWork\upgrade` | 2004 MB |
| NuGet http 缓存 | `%LOCALAPPDATA%\NuGet\{http-cache,v3-cache,plugins-cache}` | 719 MB |
| Chrome/Edge/夸克缓存 | `...\User Data\*\{Cache,Code Cache,Service Worker\CacheStorage}` | ~500 MB |
| 钉钉日志 | `%APPDATA%\DingTalk\log` | 203 MB |
| TRAE 浏览器类缓存 | `%APPDATA%\TRAE SOLO CN\{Cache,CachedData,Code Cache,GPUCache}` | ~152 MB |
| WPS office6 缓存 | `%APPDATA%\kingsoft\office6\cache`（**勿动同目录 backup**） | 111 MB |
| 零碎 | CrashDumps / D3DSCache / NVIDIA DXCache / INetCache / C:\Windows\Temp | ~60 MB |

### 大户但需用户确认（AskUserQuestion，本机实测数字）
- `%APPDATA%\TRAE SOLO CN\ModularData\ai-agent` **11.1 GB** — Trae AI 模块，删后自动重下
- `%APPDATA%\kingsoft\{wps,wps_international}\addons` **5.8 GB** — WPS 组件缓存，按需重下
- `C:\hiberfil.sys` **6.5 GB** — 关休眠：管理员 `powercfg /h off`
- 腾讯系媒体缓存：`QQLive` 2743 / `WeMeet` 1191 / `QQMusic` 400 MB（离线下载会丢）
- 回收站 183 MB、`%LOCALAPPDATA%\ms-playwright` 701 MB、游戏数据（Battlefield V 等）~1.9 GB

### 不能当垃圾删
- `%APPDATA%\Python`（~5 GB，是 pip --user 装的包，删了坏环境）
- 微信 `WeChat`/`xwechat`、`Tencent\QQ`、`DingTalk\*_v2`、`NeatDM\数字` — 聊天记录/下载数据，引导用户在 App 内清理
- `%APPDATA%\kingsoft\office6\backup` — WPS 文档备份

### 踩坑
- 测目录大小时给 `Get-ChildItem` 加 `-File`，否则空目录/纯目录树会让 `Measure-Object Length` 抛 PropertyNotFound 噪音错误。
- `%LOCALAPPDATA%\Application Data` 是指向自身的 junction，PS5.1 递归会把它算成整个 AppData\Local（本机 31 GB 假象），列 top 目录时忽略它。
- 全盘递归找 `*.vhdx`（Packages 整树）会跑 10 分钟+ 直至超时；改用精准通配 `$env:LOCALAPPDATA\{Docker\wsl,wsl}\*.vhdx`、`$env:LOCALAPPDATA\Packages\*\LocalState\*.vhdx`，秒回。
- 汇报释放量最可靠的方法：清理前后各取一次 `Get-PSDrive C` 的 Free 差值，而不是逐项目录累加。

## WSL 崩溃转储事故：%TEMP%\wsl-crashes 单次 117GB（2026-11-20 实测，释放 118.6 GB）

- 症状：C 盘仅剩 0.7GB（0.3%），元凶是 `%TEMP%\wsl-crashes\wsl-crash-*.dmp` 单文件 117.4GB——WSL 内应用（本案为 WSLg 里跑的希沃 easicamera）崩溃时 WSL 把进程映射内存整份转储成 .dmp，且无自动清理机制；其余 Temp 内容都是正常量级，别急着全删。
- 删除前三验（全过则可直接删、无需再问用户）：① 按扩展名分组确认只有 .dmp/.tmp；② 文件名符合 wsl-crash-* 命名模式；③ 无 wslservice/wsl/vmmem/wslhost 进程在跑（排除"删后又长"的活跃崩溃循环）。
- WSL 磁盘防复发配方（用户已拍板）：不设硬配额；`.wslconfig` 加 `[experimental]` 段 `sparseVhd=true`（未来新发行版默认稀疏）+ `wsl --manage <发行版> --set-sparse true`（存量 vhdx 就地转换）。验证标志：`(Get-Item vhdx路径).Attributes` 含 `SparseFile`。注意：转换后已占容量不会立刻缩，guest 内删文件才自动回收；vhdx 本来就是按需增长，稀疏解决的是"只涨不缩"。
- robocopy 测目录大小在中文 Windows 上：汇总行是 `字节:` 不是 `Bytes:`，正则必须 `'\s*(Bytes|字节)\s*[:：]\s+(\d+)'`，否则所有目录静默报 n/a（不报错、只缺数，典型静默失败）。备用兜底：Get-ChildItem -Recurse -Force -File 累加 Length。
- robocopy /L /E /BYTES /NFL /NDL /NJH /R:0 /W:0 /XJ 列模式测速远快于 PS 递归 Measure，且 /XJ 自动排除 junction，天然躲开 `Application Data` 自引用陷阱。
- 内联 `powershell -Command` 的路径含 GUID 花括号 `{...}` 会触发 FormatError（索引(从零开始)...）；改用完整字面量单引号路径或干脆写 .ps1 文件。
- 批量删除后资源管理器「此电脑」容量条不会自动刷新，仍显示红色余量；远程 F5 刷新即可看到真实空间。Defender 扫刚删的大批文件时 CPU 瞬时冲高（实测 86%）后自动回落，不是残留负载。



## 应用目录搬家到非系统盘（junction 回链配方，2026-09-29 实测搬了 TRAE/WorkBuddy 共 27 GB）

1. 前置：`Get-Process` 确认应用没在运行；看目标盘空间；`Get-ChildItem -Path $env:USERPROFILE,$env:APPDATA,$env:LOCALAPPDATA,"$env:LOCALAPPDATA\Programs" -Directory -Force | Where Name -match "<app>"` 找齐所有相关目录（点开头目录、用户主目录下的目录都别漏）。
2. 逐目录迁移（先 /MOVE 后建链，跨盘 Move-Item 慢且不可续，用 robocopy）：
```powershell
robocopy "<SRC>" "<DST>" /E /MOVE /R:1 /W:1 /NFL /NDL /NP | Out-Null
if($LASTEXITCODE -lt 8){ Remove-Item -LiteralPath "<SRC>" -Recurse -Force -ErrorAction SilentlyContinue
  New-Item -ItemType Junction -Path "<SRC>" -Value "<DST>" | Out-Null }
```
   - Junction 不需要管理员权限；同名目录（如 Roaming/Local 各一个 WorkBuddy）目标端加后缀区分，映射写进 `I:\AI\junction-map.txt`。
   - **robocopy 码 ≥8 不代表数据丢**：实测码 9 时目标端 11,640 MB 与原大小分毫不差，错误出在删源阶段。先量 `DST` 大小对不对，齐了就补建 Junction，别盲目重跑。
   - 验收：遍历原路径查 `LinkType -eq "Junction"`（PS5.1 的 `.Target` 显示成 `System.String[]`，别当异常），再 `Get-ChildItem` 穿透读一下确认可见。
   - 提醒用户：以后删 I:\AI 下这些目录前必须先删 C 盘 Junction，否则穿透删除真实数据。
3. 关休眠释放 hiberfil.sys（本机 6.5 GB）：`powercfg /h off`，本机普通权限即成功（无需提权）；恢复用 `powercfg /h on`。