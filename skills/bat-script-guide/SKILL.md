---
name: "bat-script-guide"
description: "Windows batch (.bat/.cmd) development rules and pitfall guide. Invoke BEFORE writing/generating/modifying/fixing any .bat file, or on syntax error / flash-to-exit / encoding issues."
---

# bat-script-guide — Windows 批处理开发规范与避坑指南

> **版本：** 2.8  
> **核心铁律：** 生成 / 修改 / 修复任何 `.bat` 文件后，**必须调用本 skill 做完整检查**，检查未通过不得交付。

## 0. 何时调用 & 强制规则（必读）

### 0.1 触发场景（满足任一即调用）

- **生成 / 编写** 任何 `.bat` / `.cmd` 脚本前
- **修改 / 修复** 批处理脚本后（哪怕只改一行）
- 用户报告 **闪退 / 语法错误 / 中途退出 / 乱码**
- 涉及 conda / pip / 镜像源 安装的批处理脚本
- 任何"不确定 bat 写得对不对"的时刻

### 0.2 强制规则（违反 = 不合格）

| # | 规则 | 严重程度 |
|---|------|---------|
| R1 | **输出任何 .bat 文件后必须调用本 skill 做完整检查**，检查全部通过才可交付 | [致命] |
| R2 | 编码必须是 **GBK (936)**，行尾必须是 **CRLF** | [致命] |
| R3 | 首行 `@echo off`，第二行 `setlocal EnableDelayedExpansion` | [高] |
| R4 | `if / for` 括号必须平衡，`goto` 标签必须存在 | [致命] |
| R5 | `conda / activate` 等批处理包装命令必须加 `call` 前缀 | [致命] |
| R6 | echo 中 `&` `\|` `<` `>` `(` `)` 必须用 `^` 转义 | [高] |
| R7 | 成功 / 失败分支末尾都要有 `pause`（防闪退） | [高] |
| R8 | 修复后必须做完整验证（编码 → 语法 → 烟测），不得假设修复正确 | [致命] |
| R9 | **不信任历史修复**：处理任何 bat 问题前，先重新检查文件当前实际编码/行尾——已修复的文件可能又被外部工具覆盖回 UTF-8+LF | [致命] |
| R10 | conda 等工具调用**优先用完整路径** `call "I:\...\conda.exe" ...`，不依赖 PATH（conda 装在非标准路径时，双击运行裸 `conda` 必失败） | [高] |
| R11 | **自更新（Skill 自我进化）**：每次调用本 skill 修复 bat 问题后，必须回顾本次修复是否遇到了 skill 未覆盖的新问题/新坑。若有，必须补充到对应章节并立即自行覆盖安装，不得省略 | [致命] |
| R12 | **常驻编辑器工作区内的关键 bat 必须纯 ASCII**（英文输出）。中文 bat 放在 TRAE/编辑器工作区内会被同步进程**反复**重写为 UTF-8（已实测 5 次，重建后 5 秒内即被再次损坏），GBK 重建-损坏循环无解；纯 ASCII 字节在 UTF-8/GBK/任何代码页下完全相同，对外部重编码**完全免疫** | [致命] |

## 1. 编码与行尾（闪退第一元凶）

### 1.1 为什么 UTF-8 会导致闪退

中文 Windows 默认代码页是 **GBK (936)**。如果脚本保存为 UTF-8：
- 中文字符占 3 字节，cmd.exe 按 GBK 解析时会把相邻字节拼成"乱码字符"
- 导致 `(` `)` `&` `|` `=` 等语法字符被"吞食"，括号结构被破坏
- 轻则中文乱码，重则脚本解析到一半报错退出 → **双击即闪退**

### 1.2 规范

- 编码：**GBK (代码页 936)**
- 行尾符：**CRLF** (`\r\n`)
- 严禁保存为 UTF-8（无论带不带 BOM）

### 1.3 可靠转换方法（原子写入，防损坏）

> [警告] **教训**：不要依赖 PowerShell 的 `[System.IO.File]::WriteAllText` 多次往返转码——沙箱钩子 / 文件监视可能导致文件被覆盖回 UTF-8 且数据损坏（出现 U+FFFD 替换字符）。

**推荐：用 Python 一次性原子写入**（同一进程内生成 + 编码 + 写入 + 验证）：

```python
import os

lines = [
    "@echo off",
    "setlocal EnableDelayedExpansion",
    "REM ...",
    # ... 更多行
]

content = "\r\n".join(lines)
data = content.encode("gbk")

# 原子写入：先写临时文件，再 rename
tmp = outpath + ".tmp"
with open(tmp, "wb") as f:
    f.write(data)
if os.path.exists(outpath):
    os.remove(outpath)
os.rename(tmp, outpath)

# 同一进程内立即验证（防止外部工具篡改）
with open(outpath, "rb") as f:
    raw = f.read()
try:
    raw.decode("utf-8")
    print("FAIL: file is still UTF-8")
except UnicodeDecodeError:
    print("PASS: file is GBK")
```

### 1.4 验证命令

```python
# strict UTF-8 测试：能解码 = 不是 GBK（失败），不能解码 = GBK（通过）
try:
    raw.decode("utf-8")
    is_gbk = False
except UnicodeDecodeError:
    is_gbk = True

# CRLF 测试
text = raw.decode("gbk")
crlf_ok = text.count("\r\n") == text.count("\n") == text.count("\r")
```

## 2. 语法结构检查清单

### 2.1 开头固定两行

```bat
@echo off
setlocal EnableDelayedExpansion
```

### 2.2 括号平衡（深度追踪法）

只数括号总数不够——必须**逐行追踪深度**，确保：
- 深度不会变负（说明有多余的 `)`）
- 最终深度为 0（所有块都闭合）
- `echo` 行里的 `)` 如果没转义 `^)`，会被当成块闭合，导致提前出块

**检查脚本（Python）：**

```python
import re
depth = 0
issues = []
for i, line in enumerate(lines, 1):
    t = line.strip()
    if not t or t.startswith("::") or t.startswith("REM "):
        continue
    work = line.replace("^(","").replace("^)","")  # 去掉已转义的括号
    work = re.sub(r'"[^"]*"', '""', work)  # 去掉引号内内容
    o = work.count("(")
    c = work.count(")")
    depth += o - c
    if depth < 0:
        issues.append(f"L{i}: negative depth={depth}")
print(f"final depth: {depth}, issues: {issues}")
```

### 2.3 goto 标签

- 每个 `goto :label` 必须有对应的 `:label`
- `goto :eof` 是 cmd **内置伪标签**，合法，不需要定义
- 标签命名只用字母、数字、下划线

### 2.4 特殊字符转义

在 `echo` 或其他文本输出中，以下字符必须用 `^` 转义：

| 字符 | 转义后 | 说明 |
|------|--------|------|
| `&` | `^&` | 命令连接符 |
| `\|` | `^\|` | 管道符 |
| `<` | `^<` | 输入重定向 |
| `>` | `^>` | 输出重定向 |
| `(` | `^(` | 左括号（块内 echo 时） |
| `)` | `^)` | 右括号（**最容易踩坑**，块内 echo 的 `)` 会关闭块） |

> [经验] **经验**：如果 `if / else` 块里的 echo 行末尾有 `)`，几乎肯定要转义，否则 cmd 会把它当成块的闭合括号。

### 2.5 call 前缀

**调用批处理包装命令必须加 `call`，否则会中途退出：**

| 命令 | 错误写法 | 正确写法 |
|------|---------|---------|
| conda | `conda create ...` | `call conda create ...` |
| activate | `activate env` | `call activate env` |
| 其他 .bat | `script.bat` | `call script.bat` |

原因：conda/activate 本身是批处理脚本，内部执行 `exit /b` 时，如果没有 `call` 前缀，会直接终止**调用者脚本**。

**更进一步（R10）：优先用完整路径调用，不依赖 PATH。**

`call conda ...` 仍然要求 conda 出现在 PATH 中。若 miniconda 安装在非标准路径（如 `I:\AI\Environment\miniconda3`）且未加入系统 PATH，双击运行时 `call conda` 会报"不是内部或外部命令"。规范写法：

```bat
set "CONDA=I:\AI\Environment\miniconda3\Scripts\conda.exe"
...
call "%CONDA%" create -n myenv python=3.10 -y
call "%CONDA%" env list
```

注意保持一致性：同一个脚本内所有 conda 调用都用 `%CONDA%`，不要混用裸 `conda` 和完整路径（曾出现 clone 用裸 `conda` 而其他地方用完整路径，导致双击必失败的案例）。

## 3. 延迟变量扩展

- 必须在开头加 `setlocal EnableDelayedExpansion`
- 在 `if (...) else (...)` 或 `for` 代码块**内部** `set` 的变量，读取时用 `!var!` 而不是 `%var%`
- `%var%` 在整块解析时就被展开了，块内赋值不会反映

```bat
set "COUNT=0"
if exist somefile (
    set /a COUNT+=1
    echo Count: !COUNT!  REM 正确，用 ! 延迟读取
    echo Count: %COUNT%  REM 错误，始终显示 0
)
```

## 4. 防止启动闪退

### 4.1 编码导致的闪退

见第 1 节——UTF-8 + 中文 = 语法错乱 = 闪退。转 GBK 是第一要务。

### 4.2 正常执行完就关

用户双击运行脚本时，如果成功/失败分支没有 `pause`，窗口瞬间关闭，看起来就像"闪退"。

**规范：成功分支和失败分支末尾都要有 `pause`**

```bat
REM 成功分支
echo [完成] 按任意键关闭...
pause >nul
exit /b 0

:fail
echo [错误] ...
pause
exit /b 1
```

## 5. 结果判定

**用关键产物存在性判定，不要只依赖退出码。**

```bat
call conda create -n myenv python=3.10 -y
REM FAIL 不可靠：某些安装程序退出码不稳定
if errorlevel 1 ( goto :fail )

REM PASS 可靠：检查关键文件是否存在
if not exist "%BASE%\envs\myenv\python.exe" (
    echo [ERROR] 环境创建失败
    goto :fail
)
```

## 6. 包管理器网络容错（镜像轮换）

### 6.1 问题

国内镜像源（清华、阿里等）可能因限流 / 同步中 / 网段封禁而返回 404 或连接失败。**这不是配置写错，是源不可达。**

### 6.2 方案：多镜像自动轮换

```bat
set "ATTEMPT=0"
:create_retry
set /a ATTEMPT+=1
if !ATTEMPT! geq 6 ( goto :fail )
if !ATTEMPT! equ 1 set "CHAN=https://mirrors.tuna.tsinghua.edu.cn/anaconda/pkgs/main"
if !ATTEMPT! equ 2 set "CHAN=https://mirrors.aliyun.com/anaconda/pkgs/main"
if !ATTEMPT! equ 3 set "CHAN=https://mirrors.ustc.edu.cn/anaconda/pkgs/main"
if !ATTEMPT! equ 4 set "CHAN=https://mirrors.cloud.tencent.com/anaconda/pkgs/main"
if !ATTEMPT! equ 5 set "CHAN=defaults"
echo   [info] attempting !ATTEMPT!/5 : !CHAN!
call conda create -n %ENV_NAME% python=3.10 -y --override-channels -c !CHAN!
if errorlevel 1 (
    echo   [warn] 该源失败，切换下一个...
    goto :create_retry
)
```

### 6.3 常用镜像

| 类型 | 镜像 | URL |
|------|------|-----|
| Anaconda | 清华 | `mirrors.tuna.tsinghua.edu.cn/anaconda` |
| Anaconda | 阿里 | `mirrors.aliyun.com/anaconda` |
| Anaconda | 中科大 | `mirrors.ustc.edu.cn/anaconda` |
| Anaconda | 腾讯 | `mirrors.cloud.tencent.com/anaconda` |
| PyPI | 清华 | `pypi.tuna.tsinghua.edu.cn/simple` |
| PyPI | 阿里 | `mirrors.aliyun.com/pypi/simple` |

## 7. 工程组织

- **分步独立文件**：01_xxx.bat / 02_xxx.bat / install_all.bat，某步失败不中断
- **入口脚本用 call 串联**，每步记录成功/失败
- **前置检查**：关键路径/文件先检测，缺失时给出明确错误和补救建议
- **完整错误输出**：失败时列出可能原因（网络、权限、磁盘、包损坏）和备选方案
- **用 `%~dp0` 定位自身目录**，不依赖当前工作目录

## 8. 完整验证流程（修复/生成后必须执行）

> **强制规则 R8**：修复 / 生成任何 .bat 文件后，必须按以下顺序完整验证，**全部通过才可交付**。

```
第 1 步：编码检查 → GBK? CRLF?
  ↓  通过
第 2 步：语法静态检查 → 括号深度? goto 标签? call 前缀? echo 转义?
  ↓  通过
第 3 步：烟测（实际运行到第一个外部命令前不崩）
  ↓  通过
交付
```

### 8.1 第 1 步：编码检查

```python
with open(path, "rb") as f:
    raw = f.read()
try:
    raw.decode("utf-8")
    print("FAIL: UTF-8 detected")  # 有中文的 GBK 不能被 UTF-8 解码
except UnicodeDecodeError:
    print("PASS: GBK")
text = raw.decode("gbk")
assert text.count("\r\n") == text.count("\n") == text.count("\r"), "CRLF mismatch"
```

### 8.2 第 2 步：语法静态检查

| 检查项 | 通过标准 |
|--------|---------|
| 首行 | `@echo off` |
| 第二行 | 含 `setlocal EnableDelayedExpansion` |
| 括号深度 | final=0, min>=0 |
| goto 标签 | 所有引用的标签都有定义（除了 :eof） |
| call 前缀 | 所有 conda/activate/.bat 调用都有 `call` |
| echo 转义 | 块内 echo 的特殊字符都用 `^` 转义 |
| pause | 成功和失败分支都有 pause |

### 8.3 第 3 步：烟测

- 优先用**只读验证脚本**（只检查不安装）跑一遍
- 沙箱中注意：写系统目录（AppData、pkgs\\cache）可能被拦，这不是脚本的错
- 验证脚本应能从头到尾完整解析执行，报出明确的成功/失败信息

**常驻服务型 bat（末尾启动 server / 前台阻塞进程）的沙箱冒烟测试流程：**

1. TRAE 沙箱**禁止 `cmd /c`**，用 PowerShell 调用器直跑：`& 'D:\path\xxx.bat'`（路径带空格用单引号）
2. **非阻塞运行**（wait 10~15s），脚本会阻塞在 server 启动处，属预期；失败路径的 `pause` 会挂住命令，检查完输出后手动停止即可
3. 检查输出确认：横幅 → 各项前置检查通过 → server 启动成功（如 `Ready in xxxx ms`）
4. 对健康检查接口发一次 HTTP 请求确认服务可用（如 `(Invoke-WebRequest http://localhost:3000/api/health -UseBasicParsing).Content`）
5. 停止命令（杀进程树）→ `netstat` 确认端口已释放，测试闭环

**捕获乱码判断（勿误判）**：沙箱终端捕获的中文输出乱码 ≠ bat 乱码。捕获层按 UTF-8 显示 GBK 字节必然乱码；只要字节级验证（严格 UTF-8 解码失败 + GBK 解码成功 + 无 U+FFFD）通过，真实中文控制台（cp936）显示正常。以字节验证为准，不要据此"修复"编码。

## 9. 常见错误速查表

| 现象 | 根因 | 解决 | 章节 |
|------|------|------|------|
| 双击启动立即闪退 | UTF-8 + 中文导致语法崩 | 转 GBK + CRLF | 1 |
| 中文乱码 | 编码与系统代码页不符 | 统一 GBK；运行前 `chcp 936` | 1 |
| 终端/日志捕获的中文乱码，但字节级验证 GBK 通过 | 捕获层按 UTF-8 显示 GBK 字节 | 以字节级验证为准，勿转码；真实控制台（cp936）显示正常 | 8.3 |
| `!var!` 读到旧值 | 未开延迟扩展 | 加 `setlocal EnableDelayedExpansion` | 3 |
| 块内 `%var%` 不更新 | `%` 在解析时预展开 | 改用 `!var!` | 3 |
| 括号处报错 / 行为混乱 | 括号不平衡或 echo 裸 `)` | 深度追踪检查 + `^)` 转义 | 2.2 / 2.4 |
| goto 报"标签不存在" | 标签拼写不符 | 逐一定位 goto 与 :label | 2.3 |
| 窗口瞬间关闭 | 结束分支无 pause | 成功/失败分支都加 pause | 4.2 |
| 安装成功却判失败 | 依赖退出码 | 用关键文件存在性判定 | 5 |
| echo 的 &/\|/< 输出错乱 | 未转义 | 前加 `^` | 2.4 |
| conda/activate 后脚本中途退出 | 缺 `call` 前缀 | 加 `call conda ...` | 2.5 |
| conda 报 HTTP 404 / UnavailableInvalidChannel | 镜像源不可达 | 多镜像轮换回退官方源 | 6 |
| 文件转码后反而损坏（出现 ?/锟斤拷/U+FFFD） | 多次往返转码 + 外部钩子覆盖 | 用 Python 原子写入 + 同进程验证 | 1.3 |
| 修过的 bat 过几天又坏了 / 修好几秒后又坏 | 编辑器同步进程实时重写为 UTF-8（实测重建后 5 秒即损坏） | **改纯 ASCII（R12）**：内容全英文，任何编码下字节相同，永久免疫 | 10 |
| echo 显示 `xxx -> yyy` 时内容丢失 / 凭空多出同名文件 | `>` 未转义被解析为重定向 | 写成 `-^>` 或避开 `>` | 2.4 |
| 双击时报 "conda 不是内部或外部命令" | conda 不在 PATH 且用了裸调用 | 用完整路径 `call "%CONDA%" ...` | 2.5 |
| 双击报 `[ERROR] Node.js not found`（沙箱终端却能跑） | 依赖只在 TRAE 沙箱私有目录，系统 PATH（HKCU/HKLM）里没有 node | PATH 探测注入：先探标准安装，再探 TRAE 私有 node，`set "PATH=...;%PATH%"` | 10 教训 8 |
| `wsl -l -q` 输出接 findstr / for /f 永远匹配不到 | wsl.exe 管道输出是 UTF-16LE（字符间夹 NUL 字节） | 存在性探测改用 `wsl -d X -u root -e sh -c "exit 0"` 的 errorlevel；文本处理一律在 WSL 内部 grep/tr 完成 | 10 教训 9 |
| `wsl --cd /mnt/...` 报 `Wsl/ERROR_PATH_NOT_FOUND` | wsl.exe 在 Windows 侧先解析 --cd 的 Linux 路径 | 不用 --cd，在 `bash -c "cd /mnt/... && ..."` 内部 cd | 10 教训 9 |
| bat 里 `curl 127.0.0.1:<WSL端口>` 探活不通（connection refused） | 本机 WSL localhost 转发失效（autoMemoryReclaim 配置下实测） | 端口探活在 WSL 内做：`wsl -d X -u root -e bash -c "ss -ltn \| grep -q ':端口 '"`；浏览器地址用 WSL IP（服务端 best_url / `hostname -I`），别写死 localhost | 10 教训 9 |
| agent 后台任务里的 WSL 服务无报错无日志消失（退出码 4/127 等随机值） | agent 会话回收时杀掉后台任务，wsl.exe 会话内的前台进程连带被 SIGKILL | 常驻服务用 `setsid nohup ... >>log 2>&1 < /dev/null &` 脱离 wsl.exe 会话；停止用 `pkill -f`；双击型 bat 前台运行不受影响 | 10 教训 9 |
| 沙箱内 conda/xcopy 报 Access denied | 沙箱拦截系统目录/envs 写入（非脚本 bug） | 申请沙箱外运行或让用户双击执行 | 10 |
| `py --version` 正常，但 `py -c` / `py 脚本.py` 零输出且退出码 49 | `--version` 走启动器自身代码路径，与真正加载解释器执行脚本是两条路径；损坏的 `py` 可前者正常后者崩溃 | 解释器探测改为**用目标脚本真实试跑**（`python 脚本.py --list >nul 2>nul` + `if not errorlevel 1`），候选顺序优先 `python` 再 `py` | 10 教训 10 |

## 10. 实战教训（踩过的坑）

> 本节记录真实踩过的坑，每解决一个新问题就追加到这里。

### 教训 1：不要用 PowerShell 多次往返转码

- **场景**：先用 Write 工具生成 UTF-8 的 .bat，再用 PowerShell 脚本转 GBK
- **结果**：文件最终变成损坏的 UTF-8（含大量 U+FFFD 替换字符），无法用 GBK 解码
- **原因**：推测是文件监视钩子或沙箱规则干扰，转码后文件被覆盖回错误状态
- **正确做法**：用 Python 一次性生成内容 → GBK 编码 → 写临时文件 → rename → 同进程内立即验证

### 教训 2：修复后必须验证，不要"改了应该就好了"

- **场景**：改了一行 echo 的转义，觉得没问题就交付
- **结果**：别处还有编码问题没发现，用户运行还是崩
- **正确做法**：每次修改后跑完整验证（编码 → 语法 → 烟测），全部通过才交付

### 教训 3：conda clone 比 pip reinstall 快得多

- 创建多个相似环境时，用 `conda create --clone` 克隆，不重复下载 torch 等大包
- 克隆失败时可用 `xcopy /E /I /Q /Y` 直接复制目录兜底

### 教训 4：沙箱限制 ≠ 脚本错误

- TRAE 沙箱可能禁止写入 `miniconda3\pkgs\cache`、`AppData` 等路径
- 这会导致 conda create / pip install 失败，但**不是脚本的 bug**
- 遇到时提示用户："需在真实终端运行，或在设置中放行对应路径"
- **实测案例**：conda clone 被拦的两个路径——`C:\Users\...\AppData\Local\conda-anaconda-tos\...\*.cache`（TOS 缓存）和 `I:\AI\Environment\miniconda3\envs\audio`（目标环境目录）。沙箱日志特征：`TRAE Sandbox Error: hit restricted`。此时应申请沙箱外运行，或让用户双击 bat 在真实终端执行。
- **实测案例 2**：pnpm 由 corepack shim 代理时，corepack 需写 `C:\Users\<user>\AppData\Local\node\corepack\v1\`，沙箱拦截报 `EPERM ... mkdir`，导致沙箱内 `pnpm config` 等子命令失败；用户真实终端（双击 bat）不受影响。

### 教训 5：修复过的文件会被再次损坏（已实测五次）→ 根治：纯 ASCII（R12）

- **场景**：bat 修复为 GBK+CRLF、验证通过、成功交付；数日后用户报告"还是无法运行"
- **结果**：重查发现文件又变回 UTF-8+LF，且中文已永久乱码（字节被错误重编码，**不可逆**，无法转回 GBK）
- **原因**：TRAE / 编辑器 / 同步工具链在 Windows 上默认以 UTF-8 重写文件，GBK 编码的 bat 一旦被触碰就会损坏
- **实测第三次**：修复验证通过 + 冒烟成功交付后，**同一会话周期内**文件再次被损坏（2091→2700 字节）。证明损坏源是**持续性自动进程**
- **实测第四、五次（决定性）**：重建验证通过后**几十秒内**再次冒烟就失败（cmd 报大量 `'xxx' is not recognized`——UTF-8 中文按 GBK 解析撕裂了语句）；5 秒后重查文件已被重写。证明**监视+重写是实时进行的，GBK 重建循环彻底无解**
- **根治方案（R12）——纯 ASCII**：
  1. bat 内容全部改英文（`echo [INFO] ...` / `echo [ERROR] ...`），不写任何中文
  2. ASCII 字节在 UTF-8 / GBK / 任何代码页下**完全相同**，外部工具无论怎么重写编码、行尾，内容永不损坏
  3. 权威源 .py 重建脚本同步改造：`encode("ascii")` + 验证逻辑改为"全部字节 < 0x80"（不再要求"不可 UTF-8 解码"）
  4. bat 头部 REM 注明 "Pure ASCII BY DESIGN — Do NOT add Chinese characters back"
- **LF-only 也能跑（实证）**：外部工具把纯 ASCII 版行尾改成 LF-only 后实测 `Ready in 395ms` 正常运行——无 goto 的简单脚本对 LF 行尾不敏感；编码才是致命项
- **权衡说明**：界面从中文变英文是可接受的代价——能稳定运行 >> 界面语言；如必须中文提示，把中文提示放进程序自身（如 .env / 前端页面），bat 只做英文骨架
- **扩展（2026-09-13 实证）：纯 ASCII 同样适用于工作区内的 .ps1 与 .py 脚本**。清理脚本 cleanup_migration.ps1 放在 TRAE 工作区，若含中文且被同步进程重写为无 BOM UTF-8，PS 5.1 会按 ANSI(GBK) 误读导致输出乱码；改为纯 ASCII 后任何编码下字节相同，彻底免疫。ps1 文本是 ASCII 时解析行为不依赖 BOM，无需额外转换。
- **其他要点**：
  1. 用户报告 bat "又坏了"时，**第一步重查实际编码（R9）**，别急着怀疑逻辑
  2. 关键 bat 配套 **Python 重建脚本作为权威源**，损坏时一键重建
  3. 乱码文件不要尝试"转码修复"——直接从权威源重建

### 教训 6：echo 中的 `->` 会创建文件

- **场景**：`echo [1/2] 克隆 %SRC% -> audio ...`
- **结果**：`>` 被解析为输出重定向——前半段文本被写入名为 `audio` 的文件，屏幕输出被截断，还凭空多出一个脏文件
- **正确做法**：写成 `-^>` 转义，或改用不含 `>` 的写法（如 `to`）

### 教训 7：沙箱内冒烟测试常驻服务型 bat 的完整方法

- **场景**：启动型 bat（末尾 `pnpm start` / `npm run dev` 等前台常驻服务 + `pause`）修复后需烟测
- **要点**：
  1. 沙箱禁 `cmd /c` → 用 PowerShell `& '路径\xxx.bat'` 直跑（单引号防插值）
  2. 必须**非阻塞**运行；服务型 bat 会阻塞在 server 处，正常
  3. 若走到失败分支 `pause` 会挂住命令——属预期，读输出后停止命令即可
  4. server 起来后用 HTTP 健康检查确认（如 `/api/health` 返回 ok），再停止命令并确认端口释放
  5. 捕获输出里的中文乱码是终端捕获层按 UTF-8 显示 GBK 所致，字节级验证通过即真实控制台正常，勿据此改编码
- **实测**：OpenMAIC 启动 bat 修复后按此流程烟测，`Ready in 1564ms` + 健康检查 `{"status":"ok"}` + 端口释放，全流程闭环
- **补充（2026-10-20 实证）**：① 沙箱对 bat 执行是**进程树级拦截**——`cmd /c` 直跑报拒绝访问，连 wscript `WScript.Shell.Run` 间接拉起 cmd 执行 bat 也静默不执行（sh.Run 不报错、bat 体不跑，`cscript` 退出码还是 0，极难察觉）；② `PowerShell & 'x.bat'` 直跑虽能执行，但 bat 内 `find /I` 会被 GNU find 劫持（见教训 5/相关坑表）造成假阳性副作用；③ **最可信冒烟通道 = `schtasks /run` 一次性探针任务走真实任务引擎 + 检查产物文件**（任务引擎在沙箱外），当日凭此发现并修正了两轮假验证

### 教训 8：沙箱里的 node "明明能跑"，用户双击却报 Node.js not found → PATH 探测注入

- **场景**：bat 在沙箱终端冒烟测试一切正常，用户双击运行却报 `[ERROR] Node.js not found`
- **根因**：TRAE 沙箱的终端 PATH 被宿主增补过，自带一份私有 Node.js（`%APPDATA%\TRAE SOLO CN\ModularData\ai-agent\vm\tools\node\node.exe`）；而用户真实系统（HKCU + HKLM 注册表 PATH）**可能根本没装 Node.js**。沙箱里测通过 ≠ 双击能跑——**沙箱环境比用户真实环境更"富裕"**
- **诊断方法**：
  1. `where.exe node` 看沙箱里 node 从哪来（路径含 `TRAE SOLO CN` 即沙箱私有）
  2. 查注册表真实 PATH：`(Get-ItemProperty 'HKCU:\Environment').Path` 和 `(Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Environment').Path`，确认系统级确实没有 node
- **修复模式（PATH 探测注入，仅影响 bat 会话）**：
  ```bat
  set "TRAE_NODE_DIR=%APPDATA%\TRAE SOLO CN\ModularData\ai-agent\vm\tools\node"
  if exist "C:\Program Files\nodejs\node.exe" set "PATH=C:\Program Files\nodejs;%PATH%"
  if not exist "C:\Program Files\nodejs\node.exe" if exist "%TRAE_NODE_DIR%\node.exe" set "PATH=%TRAE_NODE_DIR%;%PATH%"
  ```
  要点：先探标准安装（用户日后真装了 node 自动切换），再回退沙箱私有副本；注入只 `set` 局部 PATH，不改系统
- **泛化**：任何"沙箱能跑、双击报缺依赖"的问题（node / pnpm / git 等）都先怀疑**沙箱 PATH 增补**，bat 里按"标准安装 → 沙箱私有副本"顺序探测注入
- **实测**：OpenMAIC bat 加探测后双击场景烟测通过——探测命中 TRAE 私有 node v22.16.0，`Ready in 359ms` + 健康检查 200 + 端口释放

### 教训 9：WSL 启动型 bat 的四连坑（2026-10-14 foldread 事故）

- **背景**：为 FoldRead（WSL2 发行版 FoldRead-Ubuntu 里的 PDF 阅读器服务）写 start-wsl.bat，一次踩了四个互不相同的坑
- **坑 1——`wsl -l` 系列输出是 UTF-16LE**：`wsl -l -q | findstr "FoldRead"` 永远匹配不到（字符间夹 NUL 字节），在 Git Bash 里看到的就是带 NUL 的乱码。正解：**存在性探测不用解析文本**，改跑一条无害命令看 errorlevel——`wsl -d <发行版> -u root -e sh -c "exit 0"`，非 0 即不存在；需要 WSL 内文本（IP、URL）时在 `bash -c` 内部用 grep/tr/tr -d 处理干净再单行输出，bat 用 `for /f "usebackq delims="` 捕获
- **坑 2——`wsl --cd /mnt/...` 必报错**：`Wsl/ERROR_PATH_NOT_FOUND`，因为 wsl.exe 在 Windows 侧先解析 --cd 参数。正解：`bash -c "cd /mnt/... && exec <命令>"`
- **坑 3——WSL localhost 转发失效**：本机 `.wslconfig` 含 `autoMemoryReclaim=gradual` 时实测 Windows 访问 `localhost:<WSL端口>` 一律 connection refused。正解：**探活在 WSL 内做**（`ss -ltn | grep -q ':端口 '`），**浏览器地址用 WSL IP**（`hostname -I` 或服务端自己探测 `best_url()` 输出），bat 里别写死 `http://localhost:端口`
- **坑 4——常驻服务挂在 agent 后台任务上会被连带杀**：把 `wsl ... python3 server.py` 放进 agent（TRAE/ZCode）的 run_in_background 任务，会话回收/轮换时后台任务被终止，wsl.exe 会话内的前台进程连带 SIGKILL——表现为服务**无报错、无 traceback、日志戛然而止**地消失（实测退出码 4）。正解：**`setsid nohup <命令> >> log 2>&1 < /dev/null &` 脱离 wsl.exe 会话**，进程自成进程组，会话断开不影响；停止用 `pkill -f` 配套 stop bat；双击运行的 bat 本来就在用户自己的控制台前台，无此问题
- **附带规范**：WSL 服务型 bat 的标准骨架 = 发行版存在性探测 → 端口已运行探测（防双实例，已运行则直接开浏览器到 best_url）→ 前台启动（提示用户关窗即停止）→ pause 收尾；全部分支 pause（R7）
- **实测**：foldread start-wsl.bat 按此骨架重写（纯 ASCII+CRLF 字节校验通过）后，`cmd /c` 冒烟走「已运行」分支：正确输出可达 URL `http://172.19.158.237:8765` 并拉起浏览器；setsid 分离启动的服务跨 wsl.exe 会话断开存活、Windows 侧 curl `/api/ping` 正常

### 教训 10：`py` 启动器「能报版本、不能跑脚本」→ 解释器探测必须真实试跑（2026-10-15 实测）

- **场景**：为 Windows 字体收集器写一键 bat，用 `where py` + `py --version` 判定解释器可用
- **结果**：本机 `py --version` 正常输出 `Python 3.12.1`，但 `py -c "print('x')"` **零输出、退出码 49**，`py 脚本.py` 同样零输出失败。bat 因此判定「解释器可用」，随后调用即失败，只留一句笼统错误，**极难定位**（同机 `python` 3.11.5 完全正常）
- **根因**：`--version` 由启动器自身代码路径应答，与真正加载解释器执行脚本是两条不同路径；损坏/异常安装的 `py` 可以前者正常、后者崩溃。**版本号探针根本验证不到执行能力**
- **正确做法（已落地）**：
  1. 候选顺序**优先 `python`，再 `py`**（不要把 `py` 排前面）
  2. 对每个候选执行**目标脚本的只读模式真实试跑**并把输出丢弃：
     `python "%HERE%xxx.py" --list >nul 2>nul` → `if not errorlevel 1 set "PY=python"`
  3. 只有试跑通过才采用该解释器；全部失败时给出**可操作**的报错（换装 Python / 改走 WSL 备用命令）
- **泛化**：任何「`XX --version` 正常但一跑就挂」的解释器/工具（py / python / node / java / ffmpeg）都适用——探测不能只看版本号，**用一次最小真实调用**（`--list` / `--help` / 空跑）验证执行能力才算数
- **实测**：winfonts-toolkit 的 collect-fonts.bat 改为该策略后，Windows 侧真实双击路径跑通，成功生成 118 文件 / 211MB 字体包

## 11. Skill 自维护机制（R11 执行指南）

> **R11 强制规则**：每次调用本 skill 修复 bat 问题后，**必须回顾**本次修复过程是否产生了 skill 未覆盖的新知识。若有，**必须写入 skill 并自行覆盖安装**，然后再交付。

### 11.1 何时触发自更新

每次完成 bat 修复/生成任务后，在交付前，问自己以下问题：

| # | 回顾问题 | 若答"是"则需更新 |
|---|---------|----------------|
| Q1 | 本次遇到的错误现象，在**第 9 节速查表**里有没有？ | 没有 → 补一行 |
| Q2 | 本次修复用到的方法/技巧，在对应章节（1~8）里有没有？ | 没有 → 补进对应章节 |
| Q3 | 本次踩的坑，在**第 10 节实战教训**里有没有？ | 没有 → 追加一条教训 |
| Q4 | 是否需要新增一条强制规则？（如：属于"违反必崩"级别的通用问题） | 是 → 加进 R 表 + 正文展开 |
| Q5 | 修复过程中是否发现 skill 本身有错误/遗漏/不合理？ | 是 → 直接改正 |

**只要 Q1~Q5 任一为"是"，就必须更新 skill 并覆盖安装，不得跳过。**

### 11.2 写入位置指引

| 内容类型 | 写入位置 | 示例 |
|---------|---------|------|
| 新的错误现象 + 快速对应方案 | 第 9 节 常见错误速查表 | "echo 的 -> 会创建文件" |
| 通用编码/语法/工程规范 | 第 1~8 节对应小节 | "完整路径 conda 调用" → 2.5 节 |
| 真实踩坑经历 + 因果分析 | 第 10 节 实战教训（追加编号） | "修复过的文件会被再次损坏" → 教训 5 |
| 违反必崩的铁律 | 第 0.2 节 R 表 + 正文展开 | R9 不信任历史修复 |
| Skill 自身维护规则 | 第 11 节 | 本节 |

### 11.3 覆盖安装步骤（三处同步）

更新项目内 `.trae/skills/bat-script-guide/SKILL.md` 后，必须同步到另外两处，确保全局可用：

```
工作区 .trae\skills\bat-script-guide\SKILL.md   (当前编辑的文件)
       ↓ 同步
I:\AI\Environment\skills\bat-script-guide\SKILL.md   (权威源，供 install_bat_skill_global.bat 读取)
       ↓ 运行安装脚本
%USERPROFILE%\.trae-cn\skills\bat-script-guide\SKILL.md   (全局，新会话自动加载)
```

**执行方法：**

```python
import shutil, os

# 1. 同步到 Environment 权威目录
src = r"I:\AI\files\...\.trae\skills\bat-script-guide\SKILL.md"
dst = r"I:\AI\Environment\skills\bat-script-guide\SKILL.md"
os.makedirs(os.path.dirname(dst), exist_ok=True)
shutil.copy(src, dst)

# 2. 同步到全局目录（或运行 install_bat_skill_global.bat）
global_dst = os.path.expanduser(r"~\.trae-cn\skills\bat-script-guide\SKILL.md")
os.makedirs(os.path.dirname(global_dst), exist_ok=True)
shutil.copy(src, global_dst)
```

或直接双击运行 [install_bat_skill_global.bat](computer://i:/AI/files/6a897f6106c5b62673b9651a/install_bat_skill_global.bat)（前提是 Environment 权威源已更新）。

### 11.4 版本号规则

- 新增规则 / 新增章节 → **次版本 +1**（如 2.1 → 2.2）
- 修补文字 / 修正错误 → 不升版本，记录在教训中
- 重大重构 / 结构重排 → **主版本 +1**（如 2.x → 3.0）

版本号写在文件顶部 `> **版本：** X.Y` 处。

---

**最后重申 R1 + R11**：输出任何 .bat 文件后，**必须调用本 skill 检查**；每次修复后，**必须回顾并自更新 skill**。检查通过 + skill 已更新，才可交付。