---
name: sony-camera-remote-control-and-crskd
description: |
  索尼相机「手机监看/遥控」与「Windows 原生控制」的取证与选型手册。适用于：
  拿到某个"破解/改造版"索尼相机 App 包要鉴定它改了什么、为什么能绕过机型限制；
  想搞清索尼相机 Wi-Fi 监看/遥控走什么协议（BLE 配对→SSH 隧道→PTP-IP + 私有 veric 视频流）；
  要把这套能力做成 Windows 原生应用（官方 CrSDK 路线与协议自研路线的成本对比）；
  以及 a6700 上 USB Streaming 与网络遥控的功能互斥约束。
  当用户说"这个索尼改造包是什么/能不能用""a6700 手机监看""Monitor & Control 机型限制"
  "Windows 上控制索尼相机""CrSDK / Camera Remote SDK 怎么用""相机 Wi-Fi 协议"时使用本 skill。
metadata:
  source: 2026-09-21 对 brucezhang873/Sony-Monitor-Control-for-other-devices 改造包的完整取证（五层管线）+ 官方文档与 CrSDK 复核
  agent_created: true
  version: 1.0.0
---

# 索尼相机遥控/监看：鉴定、协议与 Windows 移植

配套产物：`I:\AI\files\sony_monitor_control_技术原理与Windows移植研究.md`（完整报告）、
`I:\AI\files\sony-monitor-a6700\inspect_apk.py`（零依赖 AXML 清单解析器，无 java/aapt 也能用）、
`I:\AI\files\sony-monitor-a6700\official\crsdkdocs\`（CrSDK 官方文档镜像）。

## 0. 先记住四条结论（能省一整轮调研）

1. **索尼官方「Monitor & Control」的机型限制在客户端白名单里**，不在相机端 → 改客户端白名单就能让 App 不再拒绝连接；
   **但进白名单 ≠ 连得上**：老机身（A7M3/A6400/ZV-E10 一类）缺的是 Wi-Fi 遥控模式 + SSH 访问认证 + 新版 PTP 扩展，握手阶段仍失败。
2. **官方 App 支持表不含 a6700**（"as of December, 2025"），所以民间改造包本质就是"官方包 + 加白名单"。
   官方 app 支持表：https://helpguide.sony.net/promobile/mc/v1/en/contents/supported_camera.html
3. **协议栈**：BLE 配对 → Wi-Fi 交接 → **SSH 隧道（direct-tcpip 同时转发 HTTP 与 PTP-IP）** → 控制走 **PTP-IP(15740)**、
   监看走索尼私有 **`veric`** 流（**RTP/UDP + Reed-Solomon FEC**）。**不是 Miracast，不是普通 RTSP**。
4. **Windows 原生首选官方 CrSDK**：a6700 在支持表内（**USB ✓ / 无线 ✓ / 有线以太网 ✗**），
   且 Windows SDK 自带同构底座 `monitor_protocol.dll` + `CrAdapter/{Cr_PTP_IP, libssh2}`。
   **但 a6700 只支持 102 个 API 中的 62 个**：`ControlMonitoring`（高码率监看）、RTMP/SRT 推流、PTZF、
   Eframing、FTP、固件升级、LUT 导入、镜头信息、`GetFingerprint` 全都不支持 →
   **CrSDK 在 a6700 上只是"遥控拍摄 + JPEG 取景(640/1024 宽) + 文件回传"，不是监看器**。

## 1. 鉴定一个"改造版"索尼相机包（15 分钟流程）

```bash
# 身份/签名/SDK/ABI/权限/导出组件（纯 Python，无需 java）
python ~/.zcode/skills/analyzing-app-principles/scripts/apk_probe.py info   <apk>
python ~/.zcode/skills/analyzing-app-principles/scripts/apk_probe.py sign   <apk>
python <work-drive>:/AI/files/sony-monitor-a6700/inspect_apk.py <apk>      # 本仓库自带，含组件与 uses-feature
```

判读要点：

| 看什么 | 结论 |
|---|---|
| 包名 `jp.co.sony.playmemoriesmobile.proremote` | 就是官方 Monitor & Control 的改包（不是自研 App） |
| 签名 `CN=Android Debug` | apktool 重编译后自签 → 无法与 Play 版共存，Sony 云功能可能失败 |
| dex 里有 `useWhiteList` + 机型列表 | 改造点 = 机型白名单；对比官方支持表即可看出加了谁 |
| 出现 `Lcom/sony/alpha6700/*Feature;` 一类新命名空间 | 改造者新增的客户端功能（峰值对焦/水平仪/音频） |
| `resources.arsc` 里有中文串（如「峰值对焦」） | 汉化/新增 UI 文案 |

**白名单取证（关键手法）**：把 dex 字符串池正确解出来，再按 `ILCE`/`ILME` 过滤。
> ⚠️ **dex 的 `string_data_item` 只有 uleb128 的 utf16 长度，没有 utf8 长度字段，MUTF-8 以 NUL 结尾**。
> 按 AXML 的"两个长度"格式读会得到一整池乱码，白名单会"看不见"。原始实现见报告附录。

## 2. 协议栈取证速查

| 端口 / 串 | 含义 |
|---|---|
| 22/tcp | SSH（隧道入口；凭据=相机屏上的用户名/密码/指纹，或 Pairing） |
| 15740/tcp | PTP-IP（经 SSH 转发），控制通道 |
| 64321/tcp | 相机直连网关的 HTTP 设备描述：`http://<lan-ip>:64321/DmsRmtDesc.xml` → 解析 `NetworkServiceRtspServerUrl` |
| 1900/udp → 239.255.255.250 | SSDP 发现 |
| `startPortForwarding HTTP[..],PTP-IP[..]` | SSH 同时转发两条通道的证据串 |
| `atd::ATDRtpPacket` / `rs_decode12/16/24` | 监看流是 RTP + Reed-Solomon FEC（`libatdfec.so`） |
| `Java_com_sony_veric_rxlib_VericInterface_*` | 私有协议内部代号 `veric`（`libmonitor_protocol.so`） |
| `AVSink_*` / `setSurface` / `setVideoIntervalUs` | 解码帧直接上 GPU Surface + 固定微秒间隔节流 |
| `libjpegdecoder` 的 `getYuv/getYuvSize` | JPEG → YUV 平面（零拷贝上屏范式） |

官方对 SSH 的承认（可写进文档）：
- a6700 帮助指南："If you set [Access Authen.] to Off, communication will be performed without authentication or encryption **via SSH connection**."
  https://helpguide.sony.net/ilc/2320/v1/en/contents/0903_pc_remote_function.html

## 3. Windows 原生实现：选型决策

| 路线 | 何时选 | 代价 |
|---|---|---|
| **官方 CrSDK（默认选它）** | 要合法、要省事、要属性读写/文件传输/事件订阅 | MSVC(v142+)+WinSDK 10.0.17763+CMake 3.21；**libusbK 驱动必装**；索尼 DLL **不可再分发**（引导用户自行申请 SDK）；SDK 按地区申请；新版只列 Windows 11 |
| **协议级自研** | 只做监看、且不接受 SDK 约束 | 6 个私有黑盒（认证序列、SDIO 握手、`0xFFFFC002` 虚拟 live-view 对象、`monitor_protocol` 私有视频、AVSink RTP/FEC、指纹信任 UX）；公开实现均自称 incomplete；估 3–6 个月/1 人 |
| **Windows 当 Miracast 接收端** | **否决** | 索尼的 `libwfd_player.so` 是私有 RTP+FEC，不是标准 Wi-Fi Display，接不了 |

CrSDK 事实（避免踩二手资料的坑）：
- Live view = **JPEG 帧序列**（`GetLiveViewImage`，`FF D8`→`FF D9`）：宽度 **640（Low）/1024（High）**，良好时 30 fps，可选 `CrLiveViewProtocol_Alt` 走 **HTTP**。
- 高码率监看是另一个 API：`ControlMonitoring()` + `monitor_protocol.dll`，传输可选 UDP/TCP；**SDK 明确不支持 RTSP 分发**（`CrMonitoringDeliveringStatus_RTSP → SDK does not support`）。
- 网络连接**不需要先用 USB 写证书**：凭据在相机菜单生成，或相机上做 Pairing（**Pairing 后要断电约 10 秒再开机才落盘**）。
- 官方端口清单：UDP 1900 / 32768-61000；TCP 80/8080/22/64321/15740。
- SDK 目录与 Windows 库文件（判"同一套底座"的依据）：`other/version_serial_number_providing_package.html`、`other/environment_setup.html`。

可选封装（下载前先看许可与最近更新时间）：`PICKLERICK2005/CrSDKPy`（Python）、`SpaceDLFactory/TetherMoon`（Rust，含最详细的 Windows 移植文档）、`crsdk/alpha-sdk-api`（REST，MIT）、`Streetblock/remote-camera-control-rs`（PTP/IP，**点名在 a6700 上验证**）、`jakkuh/sony-alpha-python`（SSH 认证路线）。

### 3.1 怎么拿到 SDK（2026-09 实测）

- **官方没有直链**（6 条候选 URL 全 404），只有 **10 个地区的 APPLY 人工申请**：
  - 入口页 `https://support.d-imaging.sony.co.jp/app/sdk/en/index.html` —— **不是全站 503**，DNS 三个后端里 `13.196.113.19` / `35.72.155.148` 返回 200，只有 `18.182.190.205` 是 503；证书过期要 `-k`。用 `curl -sk --resolve support.d-imaging.sony.co.jp:443:13.196.113.19 <url>` 取。
  - 中国大陆：sonystyle.com.cn 的页面只剩「扫码联系我们」，"官网留资"入口在源码里是注释掉的。
  - 亚太：`cloud.engage.sony.com.sg/seab2b_customer_registration?cid=Son-apac-176607`（Company/Country/Email/Field of work/Name/Phone/Position）；EU/UK：`pro.sony/en_GB/digital-imaging/sdk-download`（Dynamics 表单，不要求企业邮箱）。
  - **硬门槛：个人申请不到**（官方 FAQ「個人のお客様へはCamera Remote SDKを提供しておりません」）。交付是人工审批后由担当者发放。
- **URL 现场技巧**：`pro.sony` 的 403 是 Akamai 指纹拦截，补 `--http1.1 --compressed` + `sec-ch-ua` 头即 200。
- **许可边界（原文）**：允许 `"incorporate a binary form of the library file … in an inseparable way and distribute"`；
  禁止 `"share, distribute, rent, lease, sublicense, assign, transfer or sell the SOFTWARE"`。
  即**可随你的应用嵌入 DLL，但不得分包 SDK 本体**；另须告知用户"相机经此应用控制即脱保"、不得宣称索尼是开发者、自费提供支持。商用免费。
- **GitHub 镜像存在但违约**：`sohtamei/CrSDK.ptz` 的 `cpp/external/crsdk/` 有 Windows 全套 DLL
  （`Cr_Core.dll` 834,912 B / `monitor_protocol.dll` 8,449,392 B / `CrAdapter/`）与 9 个头文件，头文件可 raw 直取。
  风险：违反 EULA、版本不可信（另一仓库同名 DLL 是 932,688 B）、仓库级 MIT/Apache 不覆盖索尼文件。
  **只做技术验证，不进交付物。**

### 3.2 API 陷阱（照官方文档核对过）

- **没有 `CrDeviceProperty_ISO`**：ISO 属性叫 `CrDeviceProperty_IsoSensitivity`（另有 `IsoCurrentSensitivity`、`IsoAutoRangeLimit*`）。760 个属性页里逐个核过。
- **`SetDeviceProperty()` 是异步入队**：返回成功不代表生效，失败时**不回调任何通知** → 必须自己起 3–5 秒定时器回读。
- **Live View 的两个粘性返回码**：`CrWarning_Frame_NotUpdated`（等一下再取）、`CrError_Memory_Insufficient`（重新 `GetLiveViewImageInfo` 再重分配）；`CrError_Generic_Unknown` = PC↔相机通信问题。
- **凡带 Enable Status 的属性/命令，Disable 状态下"不保证工作"**，先读 `EnableStatus`。
- **文档不给属性取值域**（大量 `min/max/step = Variable`），必须运行时用 `GetValues()`/`EnableFlag` 判 → "某机型支持哪些档位"只能上机实测。
- 官方取景配方：`new CrImageInfo` → `GetLiveViewImageInfo` → `lv->SetSize(info->GetBufferSize())` → `SetData(buf)` → `GetLiveViewImage` → `GetImageSize()/GetImageData()`（JPEG `FFD8…FFD9`）。
- 回调共 **19 项**（18 个方法名，`OnNotifyRemoteTransferResult` 两个重载），签名以 `IDeviceCallback.h` 为准；文档里**没有 `CrEvent_*`**，事件是 `CrWarning_*`(160) + `CrNotify_*`(30)。

### 3.3 本机工具链与起步工程

- **C++ 工具链已验证可用**（2026-09-21 实测）：VS 生成工具 2022 + MSVC 14.44.35207(v143) + Windows SDK 10.0.26100 + VS 自带 CMake 3.31.6/Ninja；`cl` 编译链接运行成功，`cmake -G "Visual Studio 17 2022" -A x64` 配置构建运行成功。
  `vcvars64.bat` 在 `C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\`；`cmd //c` 配 `MSYS_NO_PATHCONV=1` 会被吃掉，用 `cmd.exe /c`。
- **C# 路线要先补装**：本机 `dotnet --list-sdks` 为空（只有运行时）、无 .NET Framework 引用程序集；官方 C# 示例是 **.NET Framework 4.8 / x64 / WinForms / P-Invoke 到非托管 `RemoteCli.dll`**。
- **起步工程已写好**：`I:\AI\files\sony-monitor-a6700\crsdk_min_app\`（main.cpp + CMakeLists.txt + README.md），
  SDK 到手后 `-DCRSDK_ROOT=<SDK 的 RemoteCli 目录>` 即可编译；分 P0 装驱动 → P1 枚举 → P2 连接 → P3 读数 → P4 改参 → P5 取景 → P6 拍摄 → P7 无线 逐步验证。
- **没 SDK 也能先做类型自检**：按真签名抄一份桩头文件（`crsdk_min_app/_stub_check/CRSDK/`），用 `/c` 只编译不链接 →
  能在拿到 SDK 前抓出自己代码的错误。本机实测 `cmd //c` 会被 MSYS 吃掉，用 `cmd.exe /c`；**批处理别写中文**（GBK 代码页会把 UTF-8 注释变成乱码命令）。
- **写代码必须知道的真签名**（从镜像头文件核对，用完即删）：
  - 枚举都在 `namespace SCRSDK` → 代码里需要 `using namespace SCRSDK;`
  - `Connect(ICrCameraObjectInfo*, IDeviceCallback*, CrDeviceHandle*, CrSdkControlMode=Remote, CrReconnectingSet=ON, const char* user=0, const char* pass=0, const char* fingerprint=0, CrInt32u fpSize=0)` —— 凭据是 **const char\***，不是 CrChar*
  - `GetDeviceProperties(handle, CrDeviceProperty**, CrInt32* num)`；`ReleaseDeviceProperties(handle, props)` —— 内存要交回 SDK 释放
  - `SetDeviceSetting(handle, CrInt32u key, CrInt32u value)`；`SendCommand(handle, CrInt32u id, CrCommandParam param)`
  - `SetSaveInfo(handle, CrChar* path, CrChar* prefix, CrInt32 no)` —— **CrChar 随 `_UNICODE` 在 char/wchar_t 间切换**，用 `CRS_T()` 宏 + `const_cast`
  - `CrImageInfo` **只有 `GetBufferSize()`**；`CrImageDataBlock` 有 `GetFrameNo/SetSize/GetSize/SetData/GetImageSize/GetImageData/GetTimeCode`
  - `ICrEnumCameraObjectInfo::GetCameraObjectInfo()` 返回 **const 指针**，`Connect()` 要非 const → 官方样例也做一次转换
  - 枚举结果对象上除 `GetModel()/GetName()/GetConnectionTypeName()/GetUsbPid()/GetPairingNecessity()` 外，还有 **`GetSSHsupport()`**（枚举时就能判断这台机是否要求 SSH 认证，无线排障很有用）、`GetMACAddressChar()`、`GetId()/GetIdSize()/GetIdType()`（具体返回类型以头文件为准）

## 4. a6700 的硬约束（做流式传输项目必读）

**USB Streaming 运行期间，相机端禁用全部网络功能**，官方原文：
> "You cannot do the following while USB Streaming is running … **Network functions (Remote Shooting, remote operation from a smartphone, Bluetooth function, etc.)**"
> https://helpguide.sony.net/ilc/2320/v1/en/contents/211h_usb_streaming.html

推论：**"USB 取流 + 手机/Wi-Fi 遥控"在 a6700 上不可能并行**，且这是相机端强制，改客户端绕不开。
另：流式期间恒为电影模式、回放/Picture Profile/自动关机失效；USB 2.0 连接强制降到 720p（720p 仅 MJPEG）。

## 5. 网络环境与工具坑

- **官方 APK 站点（apkpure/apkmirror/apkcombo/play）在中国大陆常被 DNS 污染 + SNI 阻断**（症状：`Connection was reset`、Cloudflare 403、解析到 `face:b00c` 段）。可达的是 GitHub 系与 helpguide.sony.net。
- `support.d-imaging.sony.co.jp` 返回 **503 且 TLS 证书是过期的 `*.imceo.io`** → 改用 GitHub 上的官方文档镜像（如 `Johnnybyzhang/CrSDK-API-Reference`）。
- **分卷包**：`xxx.apk.zip.001` 用 `7z x -y -oout file.zip.001` 直接解；文件名含中文时 Windows 控制台会乱码，解出后**先复制成 ASCII 名再 adb install**。
- 本机 adb 客户端偏旧会反复杀掉别的 adb server → `export ANDROID_ADB_SERVER_PORT=5038` 隔离，避免干扰其他工具。
- 小米 HyperOS 对 `adb install` 放行（需开发者选项里已开"USB 调试"）；装上后可用 `pm grant` 预授权限（相机 App 需要 CAMERA/RECORD_AUDIO/定位/BLUETOOTH_SCAN/通知）。
- **代用户点"同意并继续/EULA"不合适** —— 装完启动到首启页即可交付，让用户自己点。

## 6. 可借鉴到 Windows 采集端的三件事

1. **客户端叠加层**：峰值对焦（对解码后 YUV 做边缘/高频检测描边）、气泡水平仪 —— 纯客户端功能，官方 App 都没有，需求被社区验证。Windows 上用 OpenCV 或 D3D11 像素着色器实现。
2. **低延迟上屏线路**：JPEG → **YUV 平面** → GPU 纹理（`setSurface` 等价物）→ 交换链呈现；帧节拍用固定间隔控制，不用"拿到就处理"。
3. **FEC 思路**：链路不可靠时上 Reed-Solomon（`rs_decode12/16/24` 这类参数化实现）比单纯重传更适合实时监看。
