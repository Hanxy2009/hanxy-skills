# Skill: handbrake-cli — HandBrake 命令行转码

用 HandBrakeCLI 做视频转码/压制（质量模式、硬件加速、批量处理）。本机 GUI 无 CLI，CLI 已单独安装。

## 环境事实（2026-09-24 实测）

- GUI 安装：`C:\Program Files\HandBrake\`（1.11.1）**只有 HandBrake.exe + hb.dll + Worker，无任何命令行接口**；`HandBrake.Worker.exe` 是 GUI 内部编码进程，不可脚本化
- CLI 已装：`I:\AI\files\handbrake-cli\HandBrakeCLI.exe`（1.11.1，单文件 74MB 静态链接，不依赖 hb.dll）
- CLI 版本应与 GUI 大版本一致；GUI 升级后到 GitHub Releases 下载对应 `HandBrakeCLI-<ver>-win-x86_64.zip` 覆盖即可
- 硬件：RTX 3060 → `nvenc_h264`/`nvenc_h265` 可用（含 `_10bit`），`nvdec` 硬解可用；Intel 核显 `qsv_h264/qsv_h265` 也可用；无 AMD（vcn 不可用）
- 本机**无独立 ffmpeg**，探测/生成测试源用 GPT-SoVITS 自带的：`I:\AI\GPT-SoVITS\GPT-SoVITS-v4-20250529\ffmpeg.exe`（n4.3.2，有 lavfi+mpeg4+aac，**无 libx264**）；BiliTools 那个是阉割版（无 lavfi 无 264），别用

## 核心规则

1. **所有日志/进度走 stderr，stdout 只有 `--json` 模式输出**。普通模式务必 `2>&1` 合并后再 grep；成功标志 = `Encode done!` / `libhb: work result = 0`
2. `-Z` 预设名**大小写敏感**，含空格加引号；`-z` 列出全部预设（输出也在 stderr）
3. 质量模式用 `-q`（RF 值，x264 22 / nvenc_h264 22 / nvenc_h265 26 附近），与 `-b` 码率模式二选一
4. NVENC 速度档：`--encoder-preset fastest|faster|fast|medium|slow|slower|slowest`（x264/x265 是 ultrafast…placebo）；`--encoder-tune-list` / `--encoder-profile-list` 可查同族参数
5. `--preset-import-gui` 可导入 GUI 建的预设（存于 `<home>\AppData\Roaming\HandBrake\presets.json`），之后 `-Z "我的预设"` 直接用

## 常用命令模板

```bash
HB=/i/AI/files/handbrake-cli/HandBrakeCLI.exe

# 1) 用官方预设（最省心）
"$HB" -i in.mp4 -o out.mp4 -Z "Fast 1080p30" 2>&1 | tail -3

# 2) NVENC 硬编 + 硬解（RTX 3060 最快路线，10s 1080p30 实测 nvenc_h264 3.7s / h265 2.8s）
"$HB" -i in.mp4 -o out.mp4 -e nvenc_h265 -q 26 -E av_aac -B 128 --enable-hw-decoding nvdec 2>&1 | tail -3

# 3) 压制高质量 x265（慢但省体积）
"$HB" -i in.mkv -o out.mkv -e x265 -q 22 --encoder-preset slow 2>&1 | tail -3

# 4) 缩放 + 截段 + 快速启动优化
"$HB" -i in.mp4 -o out.mp4 -e nvenc_h264 -q 23 -X 1280 -Y 720 --start-at seconds:10 --stop-at seconds:60 -O 2>&1 | tail -3

# 5) 批量（bash）
for f in /path/*.mp4; do "$HB" -i "$f" -o "${f%.mp4}_web.mp4" -Z "Fast 1080p30" 2>&1 | tail -1; done
```

## JSON 进度解析（脚本化监控）

`--json` 时 stdout 输出**多行美化 JSON，每条前有 `Version:` / `Progress:` 标签，行尾 CRLF**。解析法：按 `^[A-Za-z]+:` 切分记录，去标签后 json.loads。结束标志 `{"State":"WORKDONE","WorkDone":{"Error":0}}`（Error=0 成功）；进度事件含 `Progress`(0-1)、`Speed`(fps)。

## 踩坑记录

- GUI 目录里没有 CLI 是官方设计（Windows 安装器不附带），必须去 Releases 单独下 zip
- GitHub 直连下载 24.5MB 会卡到 ~2min（能下完但慢）；github-downloader skill 的 jsdelivr 通道**只适用仓库文件，不含 release 资产**，下 release 二进制只能直连或镜像
- mpeg4/mkv 混装源、VFR 源都能正常处理（默认 --vfr 保留时间戳）；需要恒定帧率才加 `--cfr -r 30`
- 帮助信息 `--help` 全部走 stderr，`| head` 看不全时先 `2>&1`
