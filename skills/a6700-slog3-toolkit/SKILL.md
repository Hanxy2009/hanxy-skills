---
name: a6700-slog3-toolkit
description: 索尼 a6700 S-Log3 视频在 Windows 的查看与转换：三条监看路线（PotPlayer/Catalyst Browse/Resolve）+ 本机 s709 批量转换工具箱。Invoke when 用户要查看/播放/还原/转换 S-Log3 或其他 Log 素材、批量转 Rec.709。
---

# 索尼 a6700 S-Log3 查看 / 转换（Windows）

S-Log3 直看是灰的（Log 曲线正常形态）。按需求路由：

| 需求 | 用什么 |
|---|---|
| 快速翻素材、看构图曝光 | PotPlayer（已装 `C:\Program Files (x86)\PotPlayer`，内置解码 HEVC 10bit 4:2:2；画面发灰属正常，勿手动调色"还原"） |
| 正常色监看 + 素材管理 + 官方批量转 | Catalyst Browse（索尼官方免费，2026.1.1；**2026-08 起与 Catalyst Prepare 合并**，官网 sony.com 搜 "Catalyst Browse" 无需登录下载） |
| 调色级监看/精修 | DaVinci Resolve（Studio 21 在 `I:\AI\DaVinci Resolve`；官方 s709 LUT 已装 `C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\LUT\SonyCine\Slog3-S-Gamut3.Cine_To_s709_V200.cube`，2026-09-23 已全链路渲染验证） |
| 批量还原转码 | **`I:\AI\files\索尼SLog3工具箱\`**（2026-09-24 建箱，自检 PASS） |

## 工具箱用法

- 拖拽：文件/文件夹拖到 `拖入即转709.bat`（s709，输出 `_709`）或 `拖入即转709800.bat`（709(800%)，输出 `_709_800`）——两后缀不同防互相跳过
- 命令行：`py -3.12 SLog3批量转709.py <输入...> [-o 目录] [--hevc10] [--cpu] [--cq N] [--lut FILE|none] [--suffix NAME] [--recurse] [--overwrite]`
- 自检：`--selftest`（内置模拟 Log 灰片 HEVC 10bit 4:2:2，端到端量化判定）
- 引擎：NVENC（h264_nvenc/hevc_nvenc）失败自动回退 libx264/libx265；AAC 音频直拷；输出打 bt709 标签 + faststart
- ffmpeg 引擎=imageio v7.1 精简版（无 ffprobe，脚本内解析 `ffmpeg -i`；其 libx265 为 **10bit-only** 构建）；放完整版到 `bin\ffmpeg.exe+ffprobe.exe` 会自动优先（bin 升级口）

## 踩坑实录（当日实测）

1. **signalstats 数值按输入位深给刻度**：10-bit 源 YAVG/SATAVG 是 0-1023，与 8-bit 输出直接比值必错。先 `format=yuv420p` 归一再统计（曾致自检假 FAIL 两次）
2. **合成"Log 样片"不能用 eq=contrast/brightness**（画面挤进亮部窄带，LUT 无从还原）；用 curves 全码域锚点 `0/0.03 0.25/0.28 0.5/0.50 0.75/0.72 1/0.94` + `eq=saturation=0.45`
3. **LUT 生效判据**用「挂 LUT vs 不挂 LUT」`blend=all_mode=difference` 帧差（实测 28.2/255）+ 饱和度增益（实测 46.0→94.5，2.05x）；亮度幅度对比不是好判据（S-Log3 与 709 都是近全码域编码，幅度差不大）
4. **lut3d 滤镜路径**含中文/空格：先拷 `%TEMP%\slog3_lut\`（ASCII）再转义 `file='C\:/...'`（脚本已内置）
5. **bat 里写中文注释/中文路径字面量必踩雷**（UTF-8 bat 经 chcp 65001 仍解析出错："命令语法不正确"）。解法=纯 ASCII bat + 通配符 `for %%f in ("%~dp0SLog3*.py")`，中文路径运行时展开；脚本输出编码跟随控制台，测试通道用 `SLOG3_UTF8=1`
6. XAVC 是 **limited range + bt709 矩阵**：滤镜链 `scale=in_range=tv:in_color_matrix=bt709` 前置，输出补 `-color_primaries/trc/colorspace bt709`
7. HLG 素材**不要**挂 s709 LUT；a6700 无 RAW 视频；NVENC 失败特征串 `nvcuda/nvenc/OpenEncodeSession` → 自动回退软编
8. 2026-09-24 当日 gh-proxy/ghfast 下载 BtbN 完整版 ffmpeg 全挂（超时/TLS 吊销 0x80092013，`--ssl-no-revoke` 也只过部分）——不影响工具箱，imageio 版能力已够
9. **NVDEC 与 4:2:2 的硬边界**（格式实验 C0026-32 当日实测）：XAVC S-I（All-I H.264）与 XAVC HS 4:2:2 全是 10bit 4:2:2，RTX 3060（Ampere）NVDEC 不支持任何 4:2:2——h264_cuvid 报 Invalid argument、hevc_cuvid 直接挂起、`-hwaccel cuda` **静默回退软解不报错**（判据：GPU 进程列表无 ffmpeg）；对照组 XAVC S（4:2:0 8bit）NVDEC 正常（4K50 实测 1.61×）。故 422 素材转码=软解+NVENC 编码（工具箱现行管线即正确答案）；i5-10400 软解实测：1080p25 6.7× / 4K25 1.9× / 4K50 1.15× / HEVC 4K50 0.96×（不足实时，播放会卡，宜 MPC Video Renderer 多线程软解或先转 420 代理）

## 想换 Look

索尼官方 LUT 包（709(800%)、s709m 等）在 sony-cinematography.com/luts（直链藏页面源码，zestyio CDN 需带浏览器 UA，参考 `I:\AI\files\lut_resources\`），下载放入 `LUT\` 后 `--lut` 指定。

## 709(800%) 专项（2026-09-24 实战补充）

- **官方不发布 709(800%) cube**：pro.sony 的 BURANO LUT 包只含 4 个创意 Look，页面原文明确 s709 与 709(800) 属"established"机身内置 Look；Sony Cine 站只有 s709/sP3DCI/sP3D65 V200；Alister Chapman 的 709(800) LUT 是给外录机 legal-range ProRes 用的"Legal In"补偿版，**不能**用于机身内录 data-level XAVC（会二次扩展）
- **工具箱标准版已按直出片亮度校准为 +2.0EV**（2026-09-24，基准=C0145 直出片 YAVG142 → C0155 转出 YAVG121）：`LUT\Sony_709_800.cube`，未提亮原版留档 `Sony_709_800_base.cube`；调整用 `make_exposure_cube.py --ev N`（S-Log3 码值域平移法，对 shipped cube 三线性重采样，+1.0=亮一档）
- **为什么用码值平移法而不是重算公式**：shipped cube 与 cameraluts 仓库 HEAD 生成器在暗部行为不一致（第 3 格点 shipped=0.0026 vs 公式=0，疑为旧版产物），对角线一致但全网格偏差大——**shipped cube 是唯一真源，变换它而不是重算它**；对角线采样是判"公式对不对"的诀窍（灰轴与轴序无关）
- 曝光校准数据（C0155@30s 全帧 YAVG）：0EV=57.4 / +0.8=79.7 / +1.2=92.8 / +1.6=106.4 / **+2.0=120.8**；色相零畸变，阴影自然打开
- **运动会素材是混拍**：S-Log3 仅 C0111-122/125-128/136-139/155/166-167，其余全是 rec709 直出（直出片**不要**挂 LUT）；真伪以 M01.XML `CaptureGammaEquation` 为准，一行 grep 即可普查
- **首次真实交付**：C0155.MP4（a6700 4K25，S-Log3 录进 8-bit 4:2:0 + pc 误标）→ `C0155_709_800.mp4`：时长零偏差、79.2Mbps≤105.5 源、YAVG 95→121、SATAVG 3.48→11.6
- **注意 a6700 特例**：S-Log3 可以录成 8-bit 4:2:0（别断言"Log 必是 10bit 422"）；XAVC 实为 limited range，容器 pc 标记是误标，转换器 `in_range=tv` 正确
- **长片才暴露的坑**：ffmpeg `-progress` 首帧前输出 `out_time_ms=N/A`，进度解析必须 try/except 兜住（曾致转换中途崩溃+孤儿 ffmpeg 进程 1.3GB 内存）；崩溃后先 `taskkill //F //IM ffmpeg*` 再删半成品重转
- 批量转换整个运动会 S-Log3 素材：`py -3.12 SLog3批量转709.py "I:\18班的照片视频（素材库）\高三2026运动会\视频\C0111.MP4" ...`（逐个列出 Log 片段，或放临时目录批量）

## 批量压缩流水线（2026-09-24 运动会 29 条全量交付）

`运动会压缩流水线.py`（工具箱内）：增稳 → 灰片挂 709(800%) → HandBrake 1080p HEVC 20Mbps AVE → 各源文件夹 `压缩\` 子目录 → 自动验证。规则：只增稳索尼原片（`C####.MP4` 命名）；非灰片不挂 LUT；同一视频多变体（`_709/_709_800/_stabilized` 后缀）只取原片输出一个文件；`--only 片号` / `--overwrite` 可选。实测 20.2 分钟素材 34 分钟跑完，29/29 验证 PASS。

- **vidstab 两遍法在本机 imageio ffmpeg v7.1 里就有**（vidstabdetect+vidstabtransform）；在 1080p 域做稳定（4K 先缩再 stab，输出 1080p 时质量足够、快 3-4 倍）；参数 shakiness=6:accuracy=12 + smoothing=25:zoom=2:optzoom=0
- **trf/中间片路径必须 ASCII 且相对**，ffmpeg 子进程 `cwd=WORK` 运行（vidstab 是 C 库，中文/盘符冒号路径直接失败）
- gamma 判定：素材旁无 XML 时用母本文件夹同名 `C####M01.XML` 建映射表（片号唯一可信）；运动会素材混拍（S-Log3 仅 5/26）
- HandBrake：`-e nvenc_h265 -b 20000 -E av_aac -B 192 --maxWidth 1920 --maxHeight 1080 -O`（maxWidth/Height 只降不升，小分辨率源不会被放大）；成功标志 `Encode done!`
- **验证脚本两个单位/大小写坑**：ffmpeg `-i` 输出是 `bitrate:` 小写；该值是 kbps，除以 1000 后才是 Mbps（码率合格区间 8-35 **Mbps**，别用 kbps 数值比）——曾致 29 条全部误报 WARN
- 中间片用 libx264 CRF14（对最终 20Mbps HEVC 双压损失可忽略），完成后即删；20.2 分钟素材约需 170GB 空间中的峰值 ~3GB
