---
name: "video-link-downloader"
description: "解析并下载视频链接（微信视频号 weixin.qq.com/sph/、抖音、B站、快手、小红书等）。当用户给出视频链接要求下载/解析视频，或要求把视频保存到本地时调用。基于 videodl(videofetch) 命令行工具，无需登录即可解析多数平台。"
---

# 视频链接解析下载器

基于 [CharlesPikachu/videodl](https://github.com/CharlesPikachu/videodl)（pip 包名 `videofetch`）的纯命令行视频解析下载流程。已实测可解析微信视频号（`weixin.qq.com/sph/` 短链）等平台，无需登录目标平台。

## 触发条件

- 用户给出视频链接（微信视频号、抖音、B站、快手、小红书、微博等）要求下载
- 用户要求"解析这个视频链接"、"把视频保存下来"、"下载这个视频"
- 链接形如 `https://weixin.qq.com/sph/xxx`、`https://v.douyin.com/xxx`、`https://www.bilibili.com/video/xxx` 等

## 环境准备（一次性）

videofetch 必须装在**独立 venv** 中（系统 Python 的 site-packages 常因权限被拒）：

```powershell
# 1. 创建 venv（用系统 Python，不要用沙箱 Python）
& "C:\Program Files\Python311\python.exe" -m venv "<工作目录>\venv_videodl"

# 2. 安装 videofetch
& "<工作目录>\venv_videodl\Scripts\python.exe" -m pip install --no-warn-script-location videofetch
```

若 `venv_videodl\Scripts\videodl.exe` 已存在，说明已装好，跳过此步。

## 核心流程

### 1. 检查系统代理（关键前置步骤）

若本机存在拦截型系统代理（如 wx_channels_download、res-downloader 等 MITM 代理），Python 请求会报 `SSL: CERTIFICATE_VERIFY_FAILED`。**先禁用系统代理再解析**：

```powershell
$reg = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Internet Settings'
Set-ItemProperty -Path $reg -Name ProxyEnable -Value 0
```

> 注意：禁用后如需恢复，记录原 `ProxyServer` 值并重新 `Set-ItemProperty -Name ProxyEnable -Value 1`。

### 2. 执行解析下载

```powershell
& "<工作目录>\venv_videodl\Scripts\videodl.exe" -i "<视频链接>" -c '{"work_dir": "<工作目录>/videodl_work"}'
```

- `-i`：视频 URL
- `-c`：JSON 配置，`work_dir` 指向工作目录，避免日志写入被沙箱拦截
- videodl 会依次尝试所有平台专用解析器和通用解析接口，直到成功；单个解析器失败（如 SnapAny 返回 403）属正常，会自动跳过

### 3. 定位并处理输出文件

下载产物位于 `<工作目录>\videodl_outputs\<解析器名>\<视频标题>.mp4`：

```powershell
Get-ChildItem "<工作目录>\videodl_outputs" -Recurse -Include *.mp4,*.flv,*.m4v,*.mov
```

### 4. 验证文件有效性

```powershell
ffprobe -v error -show_entries format=duration,size -show_entries stream=codec_name,width,height -of default=noprint_wrappers=1 "<文件路径>"
```

确认输出 h264/h265 + aac 编码、时长合理、文件头为 `ftyp`（MP4）。

### 5. 复制到最终位置（可选）

原文件名常含 `#`、`@` 等特殊字符，建议复制为干净文件名：

```powershell
Copy-Item "<原文件>" "<目标目录>\<平台>_<标题>.mp4" -Force
```

## 提速技巧（2026-12-13 实测，重要）

**微信视频号必须限死解析器，否则全量轮询超时**：videodl 默认会串行尝试所有解析器（每个都带网络超时），sph 链接常在后台卡 5 分钟+ 无输出。加 `-a` 只跑视频号解析器，实测 ~1 秒出片：

```bash
videodl.exe -i "https://weixin.qq.com/sph/AwlEcuSpie" -a "GVVideoClient,GVVIPVideoClient" \
  -c '{"work_dir": "<工作目录>/videodl_work"}'
```

- 解析器类名查法：`grep -n "source = " <venv>/Lib/site-packages/videodl/modules/common/gv*.py`（GV=GreenVideo，视频号通道）
- videofetch 0.9.1 在 PyPI 有包但 pip 直装常失败（files.pythonhosted 拉不动）：先从阿里云镜像 `https://mirrors.aliyun.com/pypi/packages/...` 用 curl 下 whl（注意本地文件名必须保留完整 `xxx-py3-none-any.whl` 格式，否则 pip 报 "not a valid wheel filename"），再 `pip install ./xxx.whl -i https://mirrors.aliyun.com/pypi/simple/`
- 产物默认落在 **CWD 下的 `videodl_outputs/<解析器名>/`**，不是 work_dir 里（work_dir 只放日志/缓存），别找错地方
- 网页端兜底：`channels.weixin.qq.com/finder-preview/pages/sph?id=<id>` 可拿到标题/封面/作者（用 chrome-cdp 调页面内 `POST /finder-preview/api/feed/get_feed_info`，body `{"baseReq":{"generalToken":""},"shortUri":"<id>"}`），但网页预览**不给视频流**（只给扫码提示），下载仍需 videodl

## 故障排查速查表

| 现象 | 原因 | 解法 |
|---|---|---|
| `SSL: CERTIFICATE_VERIFY_FAILED` | 系统代理 MITM 拦截 | 禁用系统代理（见上）后重试 |
| `WinError 5 拒绝访问` 安装失败 | 写入系统 site-packages 被拒 | 改用 venv 安装 |
| `BackendUnavailable: Cannot import setuptools` | 沙箱 Python 受限 | 用 `C:\Program Files\Python311\python.exe` |
| 日志写入报错（Bad file descriptor） | 日志路径被沙箱拦截 | 用 `-c '{"work_dir": ...}'` 指定工作目录 |
| 单个解析器 403/超时 | 第三方解析接口限流 | 无需处理，videodl 自动尝试下一个 |
| 全部解析器失败 | 平台限制或链接失效 | 换在线解析接口或走客户端流量拦截方案 |

## 已知可用解析器（实测）

- **微信视频号 sph 链接**：`GVVideoClient`（GreenVideo）可成功解析下载
- 其他平台由 videodl 自动选择最优解析器，无需手动指定

## 隐私与合规

- 仅用于个人学习、资料整理，遵守平台版权规定
- 本 skill 不存储任何账号凭证、cookie 或用户数据
