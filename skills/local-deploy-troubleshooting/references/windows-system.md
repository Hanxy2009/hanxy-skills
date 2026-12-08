# Windows 系统层问题

## PowerShell 禁止运行脚本
**症状**：
```
...ps1 cannot be loaded because running scripts is disabled on this system.
+ CategoryInfo : SecurityError: PSSecurityException
+ FullyQualifiedErrorId : UnauthorizedAccess
```
（本机 agent 每次调 powershell 都会撞到 profile snapshot 加载失败）
**方案**：
```
powershell -NoProfile -ExecutionPolicy Bypass -Command "<命令>"
```
或改用 Git Bash 直接执行。

## DLL 加载失败
**症状**：`kaldifst` 等 native DLL 加载失败；程序闪退无堆栈。
**方案**：安装 **VC++ 2015-2022 Redistributable (x64)**（F:\DirectX修复工具 也可用）。

## Docker Desktop 启动失败
**症状**：
```
Virtualization support not detected
starting WSL engine: bootstrapping main distribution: ... exit status 7
```
**排查序**：
1. `wsl -l -v` 看 WSL 发行版状态；`wsl --update` + `wsl --shutdown` 后重启 Docker
2. BIOS 虚拟化（VT-x）是否开启——本机曾报 not detected
3. WSL2 内核 6.18 正常；仍失败时考虑 Docker Desktop 重装到非 C 盘（`install --installation-dir=D:\...`）
4. 替代：本机多数 AI 负载不需要 Docker（本地 pip/conda 直装更顺）

## 端口问题
- 查占用：`netstat -ano | findstr :<port>` → 任务管理器杀 PID 或换端口
- 服务"连不上"先确认在监听：`Get-NetTCPConnection -State Listen`
- Chrome CDP：需带 `--remote-debugging-port=9222`（远程访问还需 `--remote-debugging-address=0.0.0.0` + 防火墙放行）
- 本机常用端口：ComfyUI 8188/8189、Chrome CDP 9222、LM Studio 1234

## 长路径/中文路径
- Git/构建工具对 >260 字符路径报错：启用长路径支持或缩短目录
- 中文路径在部分 AI 工具链（ffmpeg 滤镜脚本、conda env）出过编码问题：项目目录用英文

## 防火墙/杀软拦截
- 本地服务监听 127.0.0.1 一般不拦；对外监听被拦时检查 Windows Defender 防火墙入站规则
- 下载的 exe/dll 偶被隔离：加入排除项前先确认来源可靠
