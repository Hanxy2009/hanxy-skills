# Skill: android-lut-player-dev

## 名称
android-lut-player-dev — SLog3 LUT 播放器（Android 纯 Java/MediaCodec/GL 管线）开发与构建

## 适用场景
- 在无 Android Studio 的机器上用 CLI 构建安卓 APK（Gradle + AGP + cmdline-tools）
- 开发「视频解码 → OpenGL 3D LUT → 编码封装」的实时播放/转码应用
- 索尼 S-Log3 / XAVC 素材在安卓端的 LUT 套用、预览与导出
- adb 驱动 HyperOS 设备做 UI 自动化测试（SAF 文件选择等）

## 已部署环境（2026-09-25）
| 组件 | 位置 |
|---|---|
| 项目源码 | `I:\AI\files\SLogLutPlayer`（纯 Java 零第三方依赖，APK 175KB） |
| JDK / Gradle / SDK / scrcpy | `I:\AI\android\`（gradle-8.14.5、AGP 8.13.2、platform-tools 37.0.1、platforms;android-36、build-tools;37.0.0、cmdline-tools 16111833） |

## 构建命令（Git Bash）
```bash
cd /i/AI/files/SLogLutPlayer
export JAVA_HOME="<work-drive>:/AI/android/jdk/jdk-21.0.12.1+1" ANDROID_HOME="<work-drive>:/AI/android/sdk" \
       GRADLE_USER_HOME="<work-drive>:/AI/android/gradle-home" PATH="/i/AI/android/sdk/platform-tools:$PATH"
/i/AI/android/gradle/gradle-8.14.5/bin/gradle assembleDebug --no-daemon -q
# 产物: app/build/outputs/apk/debug/app-debug.apk
```

## 踩坑清单（核心价值，勿重蹈）
1. **dl.google.com 可直连**，但 Git Bash curl(schannel) 报 0x80092013 → 一律加 `--ssl-no-revoke`；TUNA/USTC/腾讯/华为镜像均无 cmdline-tools。Gradle 发行版走 `mirrors.cloud.tencent.com/gradle/`。
2. **sdkmanager 传 `platforms;android-36` 时 cmd/PowerShell 都会把 `;` 拆参** → 直接 `java -cp "...\cmdline-tools\latest\lib\*" com.android.sdklib.tool.sdkmanager.SdkManagerCli --install ...`（Git Bash 原生传参不吃分号）。
3. **MediaFormat 无 getObject/get(String)**（SDK 36 实测）：KEY_FRAME_RATE 可能是 Integer 也可能是 Float → getFloat/getInteger 双重 try-catch 回退。
4. **GL 封装类没有 16bit 归一化纹理常量**（ES3.0 本无）：走 `GL_EXT_texture_norm16` 扩展，自定义 `GL_R16_EXT=0x822A`、`GL_RG16_EXT=0x822C`，先 `glGetString(GL_EXTENSIONS)` 探测，不支持则降级 OES surface 路径。
5. **EGL_OPENGL_ES3_BIT = 0x0040**（不是 0x0080！写错会 "EGL config 失败"）。
6. **SurfaceTexture(OES) 路径的翻转由 getTransformMatrix 负责**，quad 纹理坐标用 Grafika 标准配对 `{0,0,1,0,0,1, 0,1,1,0,1,1}`；自写二次翻转 = 画面上下颠倒。**缓冲路径（YUV 平面）必须自己做 v 翻转**（uTexMat 设 [5]=-1,[13]=1）。
7. **高通解码器 YUV_420_888 是"伪平面"**：Image 报 3 平面但 U/V 平面 pixelStride=2（NV12 交错缓冲）。GL_UNPACK_ROW_LENGTH 只管行间不管行内 → 必须在 CPU 端 deinterleave（每 ps 字节抽一组）再上传，否则色度全花。判断规则：`pixelStride != 组件字节数(R8=1,RG8=2,R16=2,RG16=4)` 时抽。
8. **导出改帧率**：`EGLExt.eglPresentationTimeANDROID(dpy, surf, outUs*1000)` 后再 eglSwapBuffers，编码器完全尊重该时间戳（帧重复/抽帧天然实现）；分辨率用 GL MVP letterbox 缩放；码率 KEY_BIT_RATE。
9. **音频轨 addTrack 必须等编码器 INFO_OUTPUT_FORMAT_CHANGED**（带 csd-0），用 configure 时的格式提前加轨 → muxer.stop() 报 -1007。XAVC S 音频是 **LPCM**（c2.android.raw.decoder），导出需转 AAC；直通仅限 `audio/mp4a-latm`。
10. **KEY_PROFILE ≥ 2 判 10bit 不可靠**（AVC High 也可能被算进去），以解码输出 Image 平面 pixelStride 为准。
11. **MediaCodecList.findDecoderForFormat 抛 IllegalArgumentException = 设备不支持**（10bit 4:2:2 XAVC HS 多数设备不可解，软解也不支持 422）→ 提示用户换 4:2:0 或 PC 转码。
12. **HyperOS 安装**：`INSTALL_FAILED_USER_RESTRICTED` 需设备端弹窗确认（倒计时后才能点）；锁屏时弹窗无法出现且远程注入/截屏全被拦（需 USB调试(安全设置)）；`pm install` 同样被拦。
13. **adb UI 自动化坐标**：截屏是 3200x2136（Read 工具显示的是缩略图，别按显示坐标点！）。用 `adb shell uiautomator dump` + 解析 bounds 取中心坐标最可靠；HyperOS「安全访问」文件选择器的确定按钮在 [2076,1790][2252,1883] 附近，「最近」列表顺序每次会变，必须动态 dump。
14. **Git Bash adb 路径**：带 /sdcard 的参数要 `MSYS_NO_PATHCONV=1` + 本地路径用 Windows 风格 `<work-drive>:/...`（见 [[adb-mtp-file-transfer]]）。
15. 导出音频轨在 moov（文件尾），验证音轨别只读文件头部。

## 色彩管线原理（为什么这样做）
- S-Log3 在索尼文件里是**全范围**（18%灰=码值420/1023，黑≈95/1023），被当 limited 解码会黑位垫高发灰。
- 播放走 OES external（驱动做 YUV→RGB，快，兼容 10bit surface 解码）；导出优先走 Image 缓冲路径（自控范围/矩阵：KEY_COLOR_RANGE/COLOR_STANDARD，缺省按全范围+BT.709），硬解不吐 Image 时降级 OES。
- .cube 表序 = GL_TEXTURE_3D 内存序（r 最快），RGBA16F + 三线性采样；查表坐标 `t*(n-1)/n + 0.5/n`。

## 验收基线（2026-09-25 实测通过）
- a6700 真实素材 C0170.MP4（3840×2160 10bit AVC 25fps + LPCM 音频）：
  播放硬解 c2.qti.avc.decoder 零掉帧、LUT 实时生效；
  导出 2560×1440/25fps/约17Mbps 840 帧，画面色彩正确，音轨在。
- 回归测试素材：`I:\AI\files\索尼SLog3工具箱\_自检\模拟SLog3灰片.mp4`。

## ⚠️⚠️ 素材性质口径 v2（2026-09-25 XML 真值定版，最高优先级）
- **灰片/直出的权威真值 = 相机 XAVC XML（M01.XML sidecar）的 `CaptureGammaEquation`**：
  s-log3-cine=灰片，rec709=直出。全库（运动会/视频/）：灰片 23 个（C0111-C0122、C0125-C0128、
  C0136-C0139、C0155、C0166、C0167），直出 45 个（其余，**含 C0156、C0170**）。
- 历史教训：我曾两次搞错素材性质（先 C0156 后 C0170），均被用户纠正——**永远先查 XML 再下结论**。
- FootageAnalyzer 新判定（11 样本实测）：`srcSat<45 && p95<0.63 && fracDark<0.02 && fracBright<0.02`
  （灰片 sat 15-32/p95 118-152；直出 sat 54-123/p95 171-255，间隙充足）。
- 新阈值模拟器四路验证（2026-09-25 晚）：C0156 直出✓ / C0170 直出✓ / C0166 灰片套LUT✓ / C0155 灰片套LUT✓
  （C0155/C0166 校准：EV+0.1，对比 1.19-1.25，饱和 1.20-1.25）。
- 模拟器 4K 大文件会让 System UI ANR → uiautomator dump 卡死：截图改 `adb exec-out screencap -p`，
  UI 定位用 uiautomator dump 文本匹配而非估坐标（坐标估点连错两次，dump 前先等 ANR 恢复）。
- 未来方向：整目录授权后读 M01.XML 的 CaptureGammaEquation 实现零误判分类。
- **XML 真值通路已在平板实机打通（2026-09-25 晚）**：FootageAnalyzer.gammaFromSidecar
  （MP4 → 同目录 M01.XML 的 CaptureGammaEquation，file:// 与 SAF/任意 provider 双路径；
  后者经 DATA 列解析物理路径直读）。实机生效需要：①AndroidManifest 声明
  MANAGE_EXTERNAL_STORAGE（appops set com.slog.lut MANAGE_EXTERNAL_STORAGE allow 才能落上）；
  ②sidecar 与 MP4 同目录。平板四路验证：C0156/C0170→XML:rec709 直出✓，
  C0166/C0155→xml=s-log3-cine 套LUT✓。
- **VIEW intent 打开通道**（adb 实机验证利器）：manifest 需处理 intent data + onSurfaceReady
  真正消费 pendingUri（曾只 playItem(playIndex) 丢弃 URI 播旧文件——"四次结果相同"即此 bug）。
  用法：`adb shell am start -a VIEW -d "file:///sdcard/xxx.MP4" -t video/* -n com.slog.lut/.MainActivity`。
- **App 内部 sat 口径与 cv2 不同**（App srcSat 0-1 浮点≈cv2/255）：改阈值前先看
  FootageAnalyzer 的 analyze 日志（srcSat/p95/p98/fracDark/fracBright 全量输出）。
- **实机验证环境注意**：HyperOS 反复 force-stop 后会回锁屏；素材+sidecar 集中放
  /sdcard/A6700/（此目录整库 11+ 文件已备）。
- "标准片" = 灰片经 709800 还原的成片（PC 链：scale=in_range=tv:in_color_matrix=bt709,format=gbrp16le,
  lut3d,format=yuv420p）；直出片原样直出绝不套 LUT。ffmpeg 滤镜路径含盘符冒号需复制 cube 到本地相对路径。


- **C0156.MP4 = 相机直出的标准片，不是灰片**：它是基准本身，绝不能套 LUT（套 709800 = 完全过饱和）。
- **C0170.MP4 = 真 S-Log3 灰片**；"标准片"的正确定义 = 灰片经 709800 处理还原的成片。
- FootageAnalyzer 灰片判定已修：`sat<95` 会把 C0156（sat≈84）误判成灰片→自动套 LUT→过饱和
  （"过艳"的完整根因链）；新阈值 `srcSat<70 && meanY<0.50`（实测 C0170 sat=58.7 / C0156 sat=83.9）。
- 素材位置：`I:8班的照片视频（素材库）\高三2026运动会8班\`；ffmpeg 在 `I:\AI\Environment	oolsfmpegin\`。

## 色彩校准工作流（2026-09-25 "过艳"排查沉淀）
1. **先证管线、再看 Look**：用 ffmpeg 在 PC 复现同一帧的参考链（工具箱同款）：
   `scale=in_range=tv:in_color_matrix=bt709,format=gbrp16le,lut3d=file=...,format=yuv420p`
   （工具箱 `SLog3批量转709.py` 即此链；C0156/C0170 实测容器标签 `yuv420p(tv, bt709)`）
   再用 numpy 精确仿真 App shader 数学逐候选对照（双重扩展/601矩阵/U-V互换/V=U）。
   实测结论：**平板导出与 PC 参考链一致（平均差≈3/255）**——色彩管线无 bug。
2. **定量指标**：cv2 HSV 饱和度均值 + YUV 亮度均值 + RGB 通道均值；C0156@5s 实测：
   原始 S-Log3 sat=78.5｜709800+2EV sat=134.5（原内置，过艳元凶）｜
   709800_base sat=175.6（去掉加亮反而更艳！）｜官方 s709 V200 sat=115.2（最标准）。
3. **修复动作**：内置 LUT 换成 `Slog3-S-Gamut3.Cine_To_s709_V200.cube`（官方标准还原，
   也是用户 DaVinci 监看标准）；709800 家族仍可通过「LUT」按钮导入。
4. **对照陷阱**：导出画面有黑边时，黑边会拉低均值造成"偏暗"假象；必须先内容裁剪对齐，
   或干脆用 numpy 全帧仿真对比。同帧对齐：导出帧号 = 秒数×导出fps。
5. **MVP 黑边 bug**（已修）：NDC quad 是 [-1,1]，`min(viewW/cw, viewH/ch)` 均匀缩放会让
   同宽高比内容只占 67% 画面（导出黑边）且播放轻微变形；必须按内容宽高比非均匀缩放
   （sx=fw/viewW, sy=fh/viewH，fw/fh 为 letterbox fit 后的屏幕占位）。
6. **HyperOS 锁屏 = 自动化墙**：锁屏后截屏黑、input 注入无效、dismiss-keyguard 无效
   （需「USB调试(安全设置)」）；长任务中途设备自动锁屏会卡死流程——开跑前先
   `settings put system screen_off_timeout 600000` + 让用户解锁。

## v2.1 智能分析（2026-09-25 追加）
- **FootageAnalyzer**：开片后抽 5 帧（10%~90% 位置，keyframe seek，缓冲模式）统计 Y 直方图 + RGB 样本：
  - 灰片判定：`fracDark(<0.04)<2% && fracBright(>0.96)<2% && 饱和度均值<95` → S-Log3；
  - 灰片→套 LUT + 自动校准：对采样像素做「EV 候选×LUT 查表」预测，选成片均值最接近 0.47 的 EV；
    成片饱和>118 → 压到 118（不 过饱和）；亮度跨度<0.8 → 对比度撑到 0.82/span（不灰）；
  - 非灰片→`Grade.lutOff=true` 直出（亮度偏暗给 ≤0.18 的 brightness 补偿，饱和>130 才压）。
  - 用户在 LUT 对话框手动选 LUT = manualLut，自动旁路失效；"自动"选项恢复判定。
- **Image 生命周期坑**：`getOutputImage` 后必须先 accumulate 再 `releaseOutputBuffer`——先 release 会得到 "Image is already closed"。
- **SAF URI 打不开**：小米「安全访问/fileexplorer」provider 的 tree 文档 URI 直连 setDataSource 会 IAE →
  PlayerEngine.setSourceRobust 三级回退：uri 直连 → AssetFileDescriptor → 拷 cacheDir 临时文件按路径开。
- **批量导出**（v2.0+）：多选进播放列表 → 导出对话框选「批量导出全部」→ ACTION_OPEN_DOCUMENT_TREE 授权目录
  → DocumentsContract.createDocument 逐个建输出 → 探针 onInfo 拿分辨率 → 顺序导出。
  ⚠ 探针 onInfo 在 open() 调用栈内同步回调，startExport 里 stop() 探针必须 post 到主线程队列（running 竞态）。
  ⚠ HyperOS 禁止把 Download 根目录授权为 SAF tree → 引导用户新建子目录。
  ⚠ 播放列表持久化在 SharedPreferences（uriname...），重装保留、可自动续播。

## v0.7（2026-09-26）：播放器现代化 + GPU 导出 + 三个真 bug 修复

### 功能
1. **单击画面 = 播放/暂停，长按 = 控制层显隐**（preview 上加透明手势层）；按钮行新增「列表」「隐藏」。
2. **启动清空播放列表**（不再自动恢复）；**打开单视频 → 自动扫描所在目录生成列表**
   （MediaStore DATA LIKE 'dir%' 查询 → 0 结果时 File API listFiles 兜底——Android 10+ 扫描广播已失效，
   新推文件不进索引，File 兜底是平板场景主路径）。
3. **播放/导出共用 showPicker**（AlertDialog 单选，▶ 标当前；导出入口新增"选择视频导出…"）。
4. **GPU 导出优先**：surface 全链路（解码器直渲 OES→GL→编码器 surface，零 CPU 拷贝）为默认；
   失败对称降级 buffer（surface→buffer 与 buffer→surface 双向容错）；模拟器 goldfish 自动走 buffer。
5. 音频时钟停滞兜底：LPCM 解码异常致 audioClock 600ms 不推进 → 自动切墙钟（治"播放后画面冻结"）。

### 三个真 bug（都由模拟器验证抓出）
- **VIEW intent 的 picked 永远 0**：openAndScanDirectory 用 `f.getAbsolutePath().equals(dirOf(u))`
  拿文件路径跟目录路径比较（永假）→ 无论打开什么都播列表第 0 项。改为按文件名匹配（file 与 content 双路）。
- **onSurfaceReady 丢弃 viewUri**：v0.7 前的修复版本 playItem(playIndex) 续播覆盖 intent URI → 独立 viewUri 字段。
- **重播竞态**：ended 后 playItem 时旧解码器 native 释放未完成，新 decoder configure 同一 SurfaceTexture
  偶发 "Invalid to call at Released state" → stop() 后 sleep(150ms) 冷却。

### 平台限制（模拟器 goldfish）
- HEVC 播放/导出 surface 路径异步自毁（configure 成功、首帧 dequeue 即 "Pending dequeue cancelled"）→
  用 Build.FINGERPRINT 判 goldfish 自动走 buffer；**GPU surface 真机验证必须上平板**。
- 4K buffer 导出极慢（伪平面 deinterleave CPU 单字节循环）——正是 GPU 直通的价值证明。

### 验证记录（模拟器）
目录扫描 3 项 chips ✓｜列表对话框 ▶ 当前项 ✓｜隐藏沉浸 + toast ✓｜单击暂停（按钮变"播放"）✓｜
重播竞态修复后 0 错误 ✓｜VIEW 文件正确打开（picked 修复后标题/chips/解码器一致）✓
## Studio 全家桶 + 模拟器验证（2026-09-25 追加）
- **方案 A 早已部署**（skill `android-dev-env`）：Studio Quail4 2026.1.4.8 在 `I:\AIndroid\studio\`，
  Pixel7_API36 AVD 在 `I:\AIndroidvd\`——做模拟器验证前先查 skill，别重复下载（本人踩过）。
- **模拟器是无锁屏验证利器**：`emulator -avd Pixel7_API36 -no-snapshot -gpu host -memory 3072`，
  WHPX 加速 60s 开机，screencap/uiautomator 全程可用（真机锁屏会全拦）。
- 模拟器上验证通过的：灰片判定双向、s709 自动套用、分屏对比（灰片左灰右彩）、调节面板、批量队列。
- **模拟器解码/编码限制**（不是 app bug）：
  - High10 AVC 的分析/批量探针：`createDecoderByType` 默认 c2.android.avc 不支持 → 必须 `findDecoderForFormat`；
  - HEVC 源：goldfish/c2 解码器对 buffer↔surface 混合流程 configure 会 IAE，导出会失败 → 已做
    「buffer 失败→surface 回退（须把 COLOR_FORMAT 覆盖为 Surface）」+「HEVC 编码器不可用→回退 AVC」两级容错；
  - **软解实例数有限**：主播放器暂停≠释放，批量探针 startExport 前必须 `player.stop()` 释放解码器实例。
- **SAF 多选（AOSP picker）**：长按条目进入选择模式，再点选，右上角 "Select" 确认（无「确定」按钮）。
- **SAF tree 隐私拦截**：AOSP 与 HyperOS 都禁选 Download 根目录 → 引导新建子目录再授权。

## media3 引擎 PoC（v2.2 候选，2026-09-27）
- 调研结论+两方案利弊：`I:\AIiles\SLogLutPlayer\media3调研与方案对比报告.md`。选型 media3 1.11.1
  （唯一官方维护、内置 LUT/调色/导出三件套、Apache-2.0）。
- Media3Activity 已入 app（双启动入口，v2 自研引擎保留）。依赖：media3-exoplayer/ui/effect/transformer 1.11.1。
- **1.11 API 迁移踩坑（javap 验证过）**：
  - `Effect` 接口在 `androidx.media3.common.Effect`（不是 common.effect，也不在 effect 包）
  - Transformer 挂效果：`EditedMediaItem.Builder.setEffects(new androidx.media3.transformer.Effects(audio, video))`
    （`Transformer.Builder.setVideoEffects` 已移除）
  - `Transformer.Listener` 回调签名：`onCompleted(Composition, ExportResult)` / `onError(Composition, ExportResult, ExportException)`
  - `SingleColorLut.createFromCube(int[R][G][B] -> ARGB int)`：索引 cube[R][G][B]，HALD N×N²
  - 导出三件套：码率 `DefaultEncoderFactory+VideoEncoderSettings.setBitrate`、分辨率 `Presentation.createForHeight`、
    帧率 `EditedMediaItem.Builder.setFrameRate`
- **与 ExoPlayer 抢软解实例**：分析器必须先于播放器独占运行（先 release ExoPlayer 再 FootageAnalyzer.analyze，
  完成回调里再起播），并发会 "Invalid to call at Released state"。
- 平台限制（非 media3 缺陷）：模拟器不支持 HEVC Rext 4:2:2（XAVC HS）；真机无此问题。
- S-Log3 素材注意：media3 的 YUV→RGB 语义是标准 BT.709 limited；全范围 log 素材迁移方案一时
  需要自定义 RgbMatrix/GlEffect 前置校正（数学从 LutPass 平移）。

## 方案一真机实证（2026-09-27，决定性结论）
- **media3 色彩管线与 PC 参考链一致**：小米平板 Transformer 导出 C0156（强制 s709）1080p，
  抽帧 vs PC ffmpeg 链（in_range=tv+bt709+lut3d+s709）同帧对比：
  饱和度 114.1/114.2、亮度 155.8/157.9 —— media3 对 limited-range 容器素材的 YUV→RGB 语义正确，
  **无需自定义 RgbMatrix 校正**（先前担心的色彩语义风险排除）。
- **XAVC S 解码覆盖**：4K 10bit AVC High 真机硬解正常（与 v1 同走 qti 硬解）。
- **关键发现：素材元数据陷阱** —— a6700 部分"平直灰片"的 sidecar XML 写 `CaptureGammaEquation=rec709`
  （疑为 709(800%) 类模式）。sidecar 秒判会把这类素材判成直出、与用户预期（套 LUT）相反。
  对策已实装：LUT 对话框提供「强制开启/关闭」覆盖；判定仅作建议。判定阈值调优仍是待办。
- **media3 1.11 导出 API**：音频转码用 `Transformer.Builder.setAudioMimeType("audio/mp4a-latm")`
  （Builder 上没有 setTransformationRequest）；LPCM 直通 MP4 兼容性差必须转 AAC。
- **导出链**：Transformer 产物先写 cache 再 copyOut 到 SAF 目标；导出前 pause 播放器省解码器。
- **测试基建**：Media3Activity 支持 `am start --es path <文件>` 直开（应用内部存储文件，
  经 `adb push /data/local/tmp + run-as cp` 放入，绕过 SAF 与 HyperOS Android/data 限制），
  自动化测试全确定性。

## 后续优化方向（未做）
- 4K 10bit 缓冲路径（QTI 硬解 buffer 模式输出 8bit，10bit 精度需 P010 平面或 surface+float OES）
- 伪平面 deinterleave 目前 CPU 单字节循环（导出够用，实时预览可上 shader/rUSB）
- 内置 LUT 只打包了 709800+2EV 版，可加 LUT 缩略图选择器
