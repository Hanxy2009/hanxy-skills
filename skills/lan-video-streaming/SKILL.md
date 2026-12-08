---
name: lan-video-streaming
description: 安卓→PC 局网实时视频回传管线（Agent 友好、零公网）：scrcpy 零安装主力 + MediaMTX 收流中枢，含选型决策树/实测命令/坑表；适用于"平板/手机往电脑推实时画面"类任务
---

# 安卓局网视频回传管线（2026-09-30 PC 侧全通；2026-10-01 小米 14 无线调试 E2E 三路全通）

## 选型决策树（先问"回传什么"）
1. **平板/手机屏幕** → scrcpy（`I:\AI\android\scrcpy\scrcpy.exe` 4.1）over ADB-over-WiFi，零安装；无窗口纯落盘用 `--no-video-playback --no-audio-playback --record=out.mkv`
2. **摄像头画面·快速** → 平板装 IP Webcam，OpenCV 直拉 `http://平板IP:8080/video`（MJPEG）
3. **摄像头画面·低延迟长跑/多路** → 平板装 Larix Broadcaster → 推 `srt://本机IP:8890?streamid=publish:名字` 或 `rtsp://本机IP:8554/名字` 到 MediaMTX，PC 侧拉 `rtsp://127.0.0.1:8554/名字`
4. **临时验证/应急** → `adb exec-out "screenrecord --output-format=h264 -"` 管道直通 ffplay（3 分钟/段自动续）
5. **免 ADB 屏幕备选** → ScreenStream App（MJPEG HTTP）

排除项勿再试：Termux 拿不到相机 HAL（只能单帧）；DroidCam PC 端无 CLI；小米互传是文件通道不是流。

## 本机已部署资产
- MediaMTX v1.21.1：`I:\AI\files\lan_video_work\mediamtx\`（exe + `mediamtx_local.yml`，RTSP 8554 / SRT 8890 / WebRTC 8889）
- **go2rtc v1.9.14**：`I:\AI\files\lan_video_work\go2rtc\`（Web dashboard :1984 + REST 动态加删流/抓帧/stream.mp4 拉流即录，2026-10-01 全部实测；启动必须 `go2rtc.exe -config "完整路径.yml"`）
- 一键脚本同目录：`receive_scrcpy_screen.cmd`、`receive_scrcpy_camera.cmd`、`screenrecord_pipe.sh`、`start_mediamtx.cmd`、`enable_firewall_mediamtx.bat`（管理员跑一次）、`pull_frames.py`（OpenCV 消费基准）
- adb 用 `<work-drive>:/AI/android/sdk/platform-tools/adb.exe`（系统 PATH 里 Intel 老 adb 1.0.35 别碰）

## PC 端客户端选型结论（2026-10-01 调研，详见报告《局网图传PC客户端GitHub资源调研.md》）
没有「桌面 GUI + headless」双全的单一客户端，按层组合：人工 GUI=escrcpy（11.9k★，参数最全但无 CLI/API）；Agent 控制面=scrcpy CLI 参数即 API；GUI+API 一体收流层=go2rtc（REST：`PUT /api/streams?name=X&src=rtsp://...` 动态挂流、`frame.jpeg` 抓帧、`stream.mp4` 拉流即录）；低延迟人看窗=mpv（`--profile=low-latency` + `--input-ipc-server=\\.\pipe\mpvsocket` JSON IPC）。Python 内嵌取帧/控制库选 MYScrcpy（115★，scrcpy 3.3 协议，`get_ndarray()` 无头取帧）。观察名单：ws-scrcpy-web（浏览器 WebCodecs + startStream() 可编程）。排除：Agent DVR（闭源+订阅墙）、设备农场（STF/Sonic 对单设备全是杀鸡用牛刀，Sonic 已归档）。分辨率/帧率的主控在推流端（scrcpy 参数/Larix App），收流端只能缩放转码损画质。

## 实测基准（2026-09-30 回环）
- ffmpeg 推 RTSP 720p30@4Mbps → MediaMTX → OpenCV `pull_frames.py`：**实测 32.8fps，帧间隔 30.5ms，抖动 10.5ms**
- SRT publish/read 全链路验证通过；ffprobe TCP/UDP 双路都通

## 坑表（都是实测踩出来的）
1. **MediaMTX 一启动就退**：任一端口 bind 失败整进程退出。本机 TCP **1935 落在 Hyper-V 保留区 1840-1939**，rtmp 必须关（查保留区：`netsh interface ipv4 show excludedportrange protocol=tcp`）。
2. **cv2 `DESCRIBE 404`** ≠ 协议不兼容，= 推流端已停、RTSP 路径为空。复测时推流时长必须覆盖消费窗口（先 `-t 600` 长推）。
3. OpenCV 强制 TCP 要在 `import cv2` **之前**设 `OPENCV_FFMPEG_CAPTURE_OPTIONS="rtsp_transport;tcp"`。
4. scrcpy 的 `--record` 落 **mkv 可被 OpenCV/ffmpeg 读增长中的文件，mp4 不行**（moov 在尾部）；Windows 上 scrcpy 没有 v4l2/stdout 流式出口——要真流式就走 screenrecord 管道或 MediaMTX 路线。
5. MediaMTX v1.21 配置弃用告警：`protocols` → `rtspTransports`。
6. Android 11+ 无 `adb connect ip:5555`（默认不存在），必须平板屏上「无线调试→配对码」`adb pair` 后 connect；scrcpy `--tcpip` 需先插一次 USB。
7. GitHub 直连下载 release 巨慢 → 用 gh-proxy 前缀秒下（27MB 几秒）。
8. **熄屏时 screenrecord 报 `INVALID_LAYER_STACK`**（小米14/Android 16 实测）——每段录制前 `input keyevent KEYCODE_WAKEUP`；scrcpy 不受熄屏影响。若输出只有几十字节，先 `od -c` 看是不是设备端报错文本，别误判成管道污染（Git Bash 下 exec-out 实测无二进制损坏）。
9. scrcpy 摄像头源暗光下只有 ~10fps 是传感器降帧（拉曝光），`--camera-fps` 可强制；屏幕流静态画面少帧同理（变化才出帧），都不是管线问题。
10. Git Bash 下 `adb pull /sdcard/...` 会被 MSYS 路径转换成本地盘符路径 → 必加 `MSYS_NO_PATHCONV=1`。
11. go2rtc 位置参数被忽略：`go2rtc.exe my.yml` 会**静默加载默认配置**（模块绑错端口、源报 `source not supported`）——必须 `go2rtc.exe -config "完整路径.yml"`。
12. go2rtc v1.9 改了 API 语义：`PUT /api/streams` 用 `src=源URI&name=流名`（旧教程 `src=名&url=源` 直接报错）；`frame.jpeg` 返回 0 字节=源已死，先确认活流。
13. go2rtc `rtsp: no` 会连 RTSP 客户端源一起禁——想挪端口别关模块：`rtsp: listen: ":8555"`。
14. **adb mDNS 的 A 记录会解析到错误作用域**（如泄漏到 WSL 虚拟网卡），SRV 端口才是真的：拿「已知端口扫本机真实网段」直连，别信 A 记录。
15. **HyperOS 锁屏页 10 秒熄屏**：熄屏时 screenrecord 起手即 INVALID_LAYER_STACK；常驻循环每段前 WAKEUP + 杀设备端僵尸 screenrecord（Android 同时只允许一个）即可自愈。
16. **MediaMTX runOnDemand 非交互进程**：bash.exe 报 0xc0000142（DLL 初始化失败）不可用；.bat 可用但必须纯 ASCII（UTF-8 中文注释在 GBK cmd 下变乱码）；`adb exec-out` 流式在非交互上下文停滞——**用 Python subprocess 管道最稳**（`lan_video_work/push_screen_lan.py`）。
17. go2rtc 生产者首连竞速：发布端就绪前第一个消费者读超时属预期，第二次请求即出帧。
18. 批量清理勿用 `taskkill /IM bash.exe` 或 PS CommandLine 字符串匹配——会误杀自己；用 PowerShell 祖先链排除法。

## runOnDemand 常驻推流架构（2026-10-01 实测定型）
MediaMTX 路径配 `runOnDemand: python <work-drive>:/AI/files/lan_video_work/push_screen_lan.py <serial> <size> <bitrate>` + `runOnDemandRestart: true` + `runOnDemandCloseAfter: 10s`：有读者才推流、闲置自动停、崩了自动重启。全链：go2rtc 抓帧触发 → mediamtx 拉起 python 循环 → adb screenrecord(180s/段+WAKEUP+僵尸清理) → ffmpeg x264 转码(修时间戳) → RTSP → go2rtc。改画质改 yml 参数重启 mediamtx 即可。实测：推流端 720p→抓帧 1280×720，360p→640×360，全链跟手。

## 安全边界
全部方案无公网依赖；入站防火墙规则限定 mediamtx.exe 单程序；MediaMTX 精简配置未开鉴权，不可信局网配 `authInternalUsers`；不用时 `taskkill /im mediamtx.exe`。

## 设备接入（小米 14 已验证，2026-10-01）
已配过对的设备：平板开无线调试后 PC 端 `adb mdns services` 发现 `_adb-tls-connect._tcp` → `adb connect ip:port` 直接用（无需重输配对码）；首次配对才需要屏上配对码 + `adb pair`。接入后跑两个 scrcpy 一键脚本即可；走 screenrecord 管道路线记得先唤醒屏幕（坑 8）。测试产物样例在 `lan_video_work/captures/`。

## 关联
[[android-dev-env]]（adb/scrcpy 位置）、[[oss-project-research]]（调研管线）、[[coding-plan-mcp]]（工具路由）
