---
name: win-shell-interop
description: Windows 下 Git Bash/MSYS、PowerShell(5.1/7) 与 OpenSSH 互操作的坑与修法——$变量被吞、PS5.1 转义与编码、chmod 无效、Copy-Item 嵌套、MSYS 路径/开关改写（含 schtasks）、heredoc 反斜杠被吃、SSH 公钥/空密码/host key、GBK 乱码。触发：powershell -Command 报「表达式或语句中包含意外的标记」或 ParserError、Add-Content 后文件多 BOM/编码垃圾、chmod 后权限不变、Copy-Item 后目录嵌套、schtasks /create 等开关异常、python 补丁 \uXXXX/\r 经 heredoc 匹配失败、ssh 报 Permission denied/host key 变更、/路径 被改写成盘符、控制台中文乱码。
---

# win-shell-interop — Windows Shell 互操作坑表

ZCode 的 Bash 工具在 Windows 上是 Git Bash（MSYS）。跨 shell 调用/权限操作前先过本表，所有条目均为实测（首条 2026-10-31 巡检；2026-11-07 巡检扩充至 8 条，多源会话归并）。

## 坑与修法

### 1. Git Bash 调 PowerShell：外层双引号吃掉 `$`（2026-10-31 实测）

- 触发：`powershell -Command "$os=Get-CimInstance ..."` → PowerShell 报「表达式或语句中包含意外的标记」「参数列表中缺少参量」，报错回显里 `$os/$mem` 全部消失
- 根因：外层双引号先被 bash 展开，`$os` 等被当成 bash 变量替换为空串
- 修法：**整条 PS 命令用单引号包裹，PS 内部字符串改用双引号**：

  ```bash
  powershell -NoProfile -Command '$os=Get-CimInstance Win32_OperatingSystem; Write-Host ("RAM: "+$os.FreePhysicalMemory)'
  ```

- 复杂脚本改用 `-EncodedCommand`（UTF-16LE base64）

### 2. Git Bash 的 `chmod` 对 NTFS 文件无效（2026-10-31 实测）

- 触发：`chmod 600 file` 返回成功但 `ls -l` 仍是 644；Python `os.stat().st_mode` 在 Windows 恒报 0o666
- 修法：真实权限用 NTFS ACL 看/改：`icacls <file>` 查看，`icacls <file> /inheritance:r /grant:r "<user>:F"` 收紧
- 连带规则：凡基于 `st_mode` 的权限告警（如 `wkycloud doctor` 的 0o666 告警）在 Windows 上一律是**误报**，用 icacls 确认实际 ACL 后忽略，勿反复 chmod

### 3. Git Bash 给 Windows 程序传 `/xxx` 会被改写（开关也中招）（2026-10-31 / 2026-11-07 两次实测）

- 触发①：`wkycloud ls /agent-cloud` 报路径不存在（`/agent-cloud` → `C:/Program Files/Git/agent-cloud`）
- 触发②（11-07 新增）：**`schtasks /create` 等斜杠开关同样被转成 Git 路径**，直调报错/行为异常
- 修法：前缀 `MSYS_NO_PATHCONV=1`；schtasks 用 `.bat` 或 PowerShell 包裹调用（见 [[exp-plan-dev-pipeline]] 坑 2）

### 4. 控制台 GBK/UTF-8 乱码 + 编码误判重写（2026-10-31 / 2026-11-07）

- 触发：PowerShell 中文输出经 Git Bash 管道变双重编码乱码（如「探活」→「鎺㈡椿」）；SSH 会话里 UTF-8 输出被 cmd GBK 代码页读成乱码
- 修法：机器采集类输出尽量英文/ASCII；必须中文时 `[Console]::OutputEncoding=[Text.Encoding]::UTF8`；远程读输出用 `decode('gbk','replace')`
- **11-07 追加**：接手"乱码"文件**先 `head -c 40 | xxd`（或 python `raw[:40].hex()`）验真实编码再动手**——UTF-8 被 GBK 读出的形态像乱码但文件本身没坏，直接重写反而毁内容（exp-plan 坑 4）

### 5. PowerShell 5.1 转义与编码（2026-10-29/31 部署实测 + 11-07 第三次命中）

- 触发①：ps1 里写 bash 风格 `\"` → PS5.1 直接 **ParserError**（字符串一律单引号包裹）
- 触发②：`Add-Content` 写入后目标文件多出 BOM/编码垃圾（authorized_keys 被污染 = 「公钥配了却仍 Permission denied」的常见根因）→ 关键小文件用 `Set-Content -Encoding Ascii` **覆盖重写**再验证无 BOM，不信任追加写入
- 触发③（11-07 新增）：**PS5.1 按 GBK 解析非 ASCII 注释即可 ParserError** → ps1 注释一律 ASCII only
- 复杂逻辑别在 SSH/cmd 会话里嵌套引号（cmd 还不认正斜杠路径）：**写 .ps1 文件 SFTP 推上去 `-File` 执行**

### 6. `Copy-Item -Recurse` 目标已存在时变成嵌套子目录（2026-10-29 实测）

- 触发：`Copy-Item -Recurse src dst` 而 dst 已存在 → 结果是 `dst\src\...`，不是合并
- 修法：目录合并/复制一律 `robocopy src dst /E`

### 7. Windows OpenSSH 公钥与空密码账号（2026-10-29/31 ×2 会话 + 2026-10-31 巡检；Pi 侧已于 11-04 修复，坑转知识）

- 空密码账号 password/keyboard-interactive 双双被拒（PermitEmptyPasswords 默认 no + Windows 空密码网络登录限制）→ **publickey 是唯一无密码通道**；确需网络登录可注册表 `HKLM\...\Lsa\LimitBlankPasswordAccount=0`（安全自担）
- 管理员组用户的公钥装在 `C:\ProgramData\ssh\administrators_authorized_keys`（**不是** `~/.ssh/authorized_keys`），且必须在**目标机本机**管理员 PowerShell 写入（无远程绕过路径）→ `icacls` 修权限 → 重启 sshd
- **私钥带 passphrase 且 ssh-agent 未起 = "Server accepts key → Permission denied"**（公钥明明配好也白搭）→ 新机一律配无 passphrase 专用密钥（如 `id_ed25519_<pi-node>` + `IdentityFile`/`IdentitiesOnly`）
- 报「host key 变更」= 设备重装过系统：`ssh-keygen -R <ip>` 清旧指纹再连
- 公钥配了仍 Permission denied 的排查序：私钥 passphrase/agent → authorized_keys 有无 BOM（坑#5）→ 文件 ACL（icacls）→ sshd 是否 Running

### 8. heredoc/命令行传 Python 补丁：反斜杠序列被工具链吃掉（2026-11-07 实测，R9 两连败）

- 触发：`python - <<'EOF'` 或内联补丁里的 `\uXXXX`、`\r` 到达 Python 时已被中间层解释，字符串匹配永远失败
- 修法：反斜杠用 `chr(92)` 构造；或**把补丁写成 .py 文件再执行**，不走 heredoc/命令行内联

## 相关

- [[bat-script-guide]]（.bat 文件专属坑，编码 GBK/CRLF）
- [[wky-agent-cloud]]（wkycloud 排障与多机路径差异）
- [[exp-plan-dev-pipeline]]（5.3-Flash 子代理管线 24 坑表；本表 #3/#4/#5/#8 与其坑 2/3/4/22 同源）

### 9. 零窗口启动分层 + VBS 纯 ASCII（2026-12-11 实测，MSI 开机自启）

- **层级**：`python.exe >> log`（有控制台）→ `wscript //B + WshShell.Run(...,0)`（多数场景隐藏，但计划任务/高完整性下仍可能闪或残留控制台）→ `pythonw.exe`（GUI 子系统，无控制台）→ `pythonw + subprocess.Popen(..., creationflags=CREATE_NO_WINDOW)`（绝对零窗，子进程也隐）。
- 常驻 Python 需保留 stdout 时用 `run_hidden_py.py`（pythonw + runpy.run_path + sys.stdout 重定向到日志），不要 `python.exe >> log`。
- `.vbs` **必须纯 ASCII**：UTF-8 中文注释会让 VBScript 解析器崩（典型报错 `缺少对象: 'sh'`），表现是计划任务 rc=0 但什么都没启动，桌面还留 "Windows Script Host" 错误框。中文注释改英文。
- **截图验收别用 PowerShell 任务**：PowerShell 控制台会把自己截进画面，误判"有黑框"。用 `pythonw + ctypes GDI BitBlt` 在交互会话截图（见 `I:\AI\files\llm_bench_20261206\capture_bmp.py`）。
- **防火墙 Block 规则优先于端口 Allow**：被取消的防火墙弹窗会给 `pythonw.exe` 留下 Block 入站规则，表现为本机 127.0.0.1 通、远程超时。排查 `Get-NetFirewallRule -DisplayName 'Python'` 的 Action，删 Block 再加端口 Allow。
- 计划任务改 action 用 `Set-ScheduledTask -Action (New-ScheduledTaskAction ...)` 最稳，`schtasks /change /tr "带空格的长命令"` 经 ssh/cmd 多层引号容易静默失败。
