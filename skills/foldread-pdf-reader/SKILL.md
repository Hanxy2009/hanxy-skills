---
name: foldread-pdf-reader
description: FoldRead 双栏PDF拆屏阅读器的启动、测试、二次开发配方——双栏自动检栏拆单栏长卷+16:9左右双视口拼屏；含WSL localhost转发失效、headless截图、检栏算法参数等坑表
---

# FoldRead 双栏 PDF 拆屏阅读器

**应用位置**：`I:\AI\files\foldread`（服务端 server.py + 前端 static/ + 测试 tests/ + 详见该目录 README.md）

**它做什么**：把 A4 双栏 PDF 每页自动检测"装订沟"拆成左右两栏，按 [L1,R1,L2,R2,…] 纵向拼成单栏长卷；浏览器 16:9 全屏用左右双视口显示（左屏=[y,y+H)、右屏=[y+H,y+2H)，中央分隔线=折缝），滚轮/拖拽/翻页键都是挪视角 y。适合论文/试卷双栏文档的大屏连读。

## 启动（本机已部署环境）

- **一键**：双击 `I:\AI\files\foldread\start-wsl.bat`（自动探测发行版/已运行，已运行则直接开浏览器到可达 URL）；停止用配套 `stop-foldread.bat`
- **手动前台**（看日志用）：
  ```bash
  wsl -d FoldRead-Ubuntu -u root -e bash -c "cd /mnt/i/AI/files/foldread && python3 server.py --host 0.0.0.0 --make-demo"
  ```
- **agent/无人值守场景必须用 setsid 脱离会话**（否则 agent 会话回收时服务被连带 SIGKILL，日志戛然而止即此症状）：
  ```bash
  wsl -d FoldRead-Ubuntu -u root -e bash -c "cd /mnt/i/AI/files/foldread && setsid nohup python3 server.py --host 0.0.0.0 --make-demo >> cache/server.log 2>&1 < /dev/null &"
  ```
- 打开启动时**打印的 IP 地址**（形如 http://172.19.x.x:8765）。

## 硬坑表（2026-10-14 实测）

| 坑 | 正解 |
|---|---|
| 本机 WSL `localhost:<端口>` 从 Windows 访问 connection refused | 用 WSL IP 直连（`wsl -d FoldRead-Ubuntu -e hostname -I`）；server.py 的 `best_url()` 已自动探测并打印 |
| `wsl --cd /mnt/...` 报 Wsl/ERROR_PATH_NOT_FOUND | 别用 --cd，在 bash -c 内部 `cd` |
| 服务跑在 agent 后台任务里，某刻无报错无日志消失（exit 4 等） | 会话回收连带杀进程。用 `setsid nohup ... >>cache/server.log 2>&1 < /dev/null &` 脱离会话；停止 `pkill -f 'python3 server.py'`（stop-foldread.bat 已封装） |
| bat 里 `wsl -l -q` 接 findstr 匹配不到 | wsl.exe 管道输出是 UTF-16LE；存在性探测用 `wsl -d X -e sh -c "exit 0"` 的 errorlevel（start-wsl.bat 已示范） |
| 唯一预装发行版 docker-desktop 无 Python，`wsl --list --online` 被墙 | TUNA 镜像导 rootfs：`wsl --import FoldRead-Ubuntu I:\AI\wsl\FoldReadUbuntu I:\AI\wsl\jammy-wsl-rootfs.tar.gz --version 2`（tar 包已留存，可重导/复制） |
| Git Bash 传 Chrome `--screenshot=相对路径` 字节写丢 | 必须**绝对 Windows 路径** + `MSYS_NO_PATHCONV=1` |
| 本机无 Edge headless exe（未装 Edge） | 用 Chrome：`"C:\Program Files\Google\Chrome\Application\chrome.exe" --headless=new --disable-gpu --user-data-dir=<临时目录> --virtual-time-budget=20000 --window-size=1920,1080` |
| heredoc 里中文路径经 Windows Python 发请求被搅乱 | 验证脚本落盘成 UTF-8 文件在 WSL 内跑，别用 stdin heredoc |
| PyMuPDF 非线程安全 | 所有渲染/检测都持有 per-doc `threading.RLock`，临时文件写盘用 `os.replace` 原子替换 |

## 自动检栏算法（要调参看 server.py `detect_split`）

0.7× 灰度渲染（≈50DPI）→ 纵向中带（行 10%~90%）逐列统计暗像素（阈值 170）→ 暗像素 ≤ 中带高 0.8% 视为空白（容忍页眉横线）→ 横向 28%~72% 内最长空白带 ≥ 页宽 2% → 分栏=空白带中点；否则整页单段（大图表/扫描页自动回退）。前端有「分栏」滑杆可对单页手动微调，「自动」恢复检测值。

## 稳定性测试与验收

```bash
# Linux/WSL 内（自带临时服务端 :8831，不冲突）：
python3 tests/test_stability.py     # 23 项：功能/160并发/异常输入/300请求浸泡(RSS+14MB)
python3 tests/check_real_pdf.py <IP>  # 真实 CNKI 论文检栏抽查
```
- 视觉验收：`?demo=1&page=6&y=0.35` 等参数 + Chrome headless 截图，历史截图在 `foldread/shots/`
- URL 驱动参数：`?demo=1`、`?open=<路径>`、`&page=N`、`&y=0..1`（自动化验收入口）

## 二次开发提示

- 渲染 DPI 档位在 `server.py ALLOWED_DPI`；前端长卷模型在 `static/app.js`（`rebuildStrip` 锚定 segAt(y) 防版面刷新漂移；图片按 ±8 页窗口缓存+驱逐）
- 新接口加在 `Handler._route_get/_route_post`；错误一律 `raise ApiError(code, msg)`（前端 toast 显示）
- 单栏 PDF 直接用「整页连排」模式；加密/损坏 PDF 服务端明确 400 不做解密
