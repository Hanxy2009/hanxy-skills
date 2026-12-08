---
name: winlator-android-pc
description: 在 Android 上安装/配置/排障 Winlator（跑 Windows 游戏与软件），以及鉴定来源不明的 winlator.apk（版本、官方原版比对、整合包改动与签名风险）。含驱动选择矩阵（Turnip/Vortek/Gladio/Zink/VirGL）、DXVK 版本规则、Box64 预设精确值、环境变量表、骁龙 8 至尊/Adreno 830 的 GMEM 坑、HyperOS 专属坑。2026-09-20 在小米平板 8 项目上验证。
---

# Winlator（Android 跑 Windows 程序）配置与取证

## 何时用

- 用户要在安卓手机/平板上跑 Windows 游戏或 exe、问"怎么装/怎么设置/为什么黑屏"
- 用户丢来一个 `winlator.apk` 问"这是什么版本/能不能用/安全吗/是谁的整合包"
- 需要判断该用哪个驱动、哪个 DXVK、哪个 Box64 预设

详细版报告：`I:\AI\files\winlator_研究报告.md`（技术原理 + 完整使用方法 + 设备适配 + 资料索引）

## 0. 原理一句话（排障时的思维模型）

**ARM 原生外壳 + x86_64 全栈翻译**。不模拟硬件、不跑 Windows 内核：
`exe → Wine(PE) → Wine(x86_64 ELF，被 Box64 翻译) → Box64 DynaRec → glibc/Android 内核`，
图形走 `D3D → DXVK/VKD3D → winevulkan → Turnip(Adreno) / Vortek(其他) → GPU`。
**关键含义**：x86→ARM 翻译 + 内存屏障 + 着色器编译 + 转发层数，四层损耗叠加；Wine 本体也在被翻译（这是它比 Hangover 慢的结构性原因）。

## 1. 先鉴定手上的 APK（别急着装）

> **通用方法论见 skill `analyzing-app-principles`**（五层证据管线 + 改包红旗 + 证据分级）；本节是它在 Winlator 上的落点。
> 一条命令出结果：`python ~/.zcode/skills/analyzing-app-principles/scripts/apk_probe.py {info|sign|assets|urls|compare} <apk>`（零依赖）。

`com.winlator` 是唯一包名 → **所有版本/整合版互斥，装一个顶一个**；官方与整合版**签名不同**，互相覆盖安装必然 `INSTALL_UPDATE_INCOMPATIBLE`，**换包=卸载=容器数据全丢**。所以鉴定优先。

```bash
# 版本与清单（本仓库自带脚本；AXML 解析注意：字符串池偏移基准=chunk 起点，XML 节点内容起点=chunk+16）
python "I:\AI\files\_wl_probe\axml.py" <winlator.apk>
# 签名（v2/v3 证书 + subject/serial）
python "I:\AI\files\_wl_probe\sigcmp.py" <winlator.apk>
```

与官方包逐条比对（**最有力的判定**：整合包＝官方 APK 的原地改写，会出现"绝大多数条目字节一致 + 少数文件被换/新增"的特征）：

```python
import zipfile
a = zipfile.ZipFile(official); b = zipfile.ZipFile(suspect)
ka = {i.filename: i for i in a.infolist()}; kb = {i.filename: i for i in b.infolist()}
same = sum(1 for n in set(ka) & set(kb) if ka[n].file_size == kb[n].file_size and ka[n].CRC == kb[n].CRC)
print(same, len(set(ka) & set(kb)), "只增:", sorted(set(kb) - set(ka)))
print([(n, ka[n].file_size, kb[n].file_size) for n in sorted(set(ka) & set(kb)) if ka[n].CRC != kb[n].CRC])
```

.tzst（tar.zst）不解包就要看内容：`python "I:\AI\files\_wl_probe\tzst_scan.py" <x.tzst> [匹配关键词...]`（依赖 `_wl_probe\py_deps` 里的 zstandard）。

**套路化的红旗**（2026-09 实测一份中文整合包）：
- APK 体积远大于官方（807MB vs 官方 149MB），rootfs/patch 被替换成 5~67 倍大的黑盒
- **用 Android 公共 debug keystore 签名**（serial `93:6E:AC:BE:07:F2:01:DF`，私钥全网公开，口令 `android`）→ 任何人可伪造"合法升级"静默覆盖并保留数据
- manifest 多出 MT 管理器的 `MTDataFilesProvider` / `MTDataFilesWakeUp` 与 `classes2.dex`
- `/opt/apps` 里塞了 CheatEngine / 加速器 / AutoHotkey 输入法
- `resources.arsc` 字符串数量暴涨（汉化），`wine_startmenu.json` 被改中文
- 单个官方同名 exe 被替换：看导入表与编译器指纹判断性质（实测 `wfm.exe` 只是 **GCC 13.2→15.2 重编译**，导入表一致、无中文资源、无额外 URL → 不是恶意改造）

> 注意：`debuggable=true` 与 `targetSdk 28` **是官方本来就有的**（官方只用 debug buildType 出包），不要当成整合痕迹。

## 2. 安装

1. rootfs 打包在 APK 内 → **v7.0（2024-06）起不需要 OBB**。只有 2.0–6.1 才要 `main.2/main.3.com.winlator.obb` 放 `/storage/emulated/0/Android/obb/com.winlator/`。**网上凡教你放 OBB 的都是旧教程。**
2. 授权"所有文件访问"（Android 11+ 必需）。
3. 首启解压 rootfs：APK 807MB 时需要 **≥8GB 可用空间**、30 秒~2 分钟，别中途退出。
4. 自检：进容器跑 `写字板`、`cmd`、**System Tools → TestD3D（旋转魔方）**，看到模型=图形栈通了。

## 3. 核心三件事

### 3.1 驱动（性能第一杠杆）

容器里是**两个独立槽位**：Vulkan 槽（Turnip/Vortek）+ OpenGL 槽（Zink/VirGL/Gladio）。

| GPU | Vulkan 槽 | OpenGL 槽 | 备注 |
|---|---|---|---|
| **Adreno（骁龙 845+）** | **Turnip** | Gladio 或 Zink | 只有 Adreno 有开源 Vulkan 驱动，性能最优 |
| **Mali（天玑/Exynos）** | **Vortek** | **Gladio** | 天玑 9300/9400 仍属实验性 |
| 麒麟 9000+ | Vortek | Gladio | 820/980/990 的 Vortek 不稳 |
| 其他/兜底 | Vortek | VirGL | VirGL 最慢，只需 GLES 3.x，不需 Vulkan |

- **自定义驱动（A8xx/第三方 Turnip）从「Vortek 配置 → Adrenotools Driver」装载**，装完还要回容器把 Graphics Driver 指过去；**别解压 zip**（要读包内 `meta.json`）。
- 官方内置 Turnip 版本号很旧（24.1/25.0/26.0），新 GPU 必须装对应构建。
- 驱动与 DXVK 版本**按游戏试**，"没有万能驱动"是社区共识。

### 3.2 DXVK（硬规则）

- **2.0+ 需驱动支持 Vulkan 1.3；1.10.3 只需 Vulkan 1.1**。官方逻辑：Turnip→2.4.1；Vortek→查 `vkGetApiVersion()`，≥1.3 给 2.4.1 否则 1.10.3。
- 老 D3D9（2010 年前）→ `0.96` / `1.7.x` / `1.10.3`；现代 D3D9/10/11 → 2.4.1+；DX12 → VKD3D。
- **DXVK 版本对帧数的影响常大于 Turnip 版本**；换 wrapper 后建议重装游戏或重建容器（前缀残留 DLL 会打架）。

### 3.3 Box64 预设（官方源码精确值，v11 默认 = PERFORMANCE）

| 变量 | STABILITY | CONSERVATIVE | INTERMEDIATE | **PERFORMANCE** |
|---|---|---|---|---|
| SAFEFLAGS | 2 | 2 | 2 | **1** |
| FASTNAN | 0 | 0 | 1 | **1** |
| FASTROUND | 0 | 0 | 0 | **1** |
| X87DOUBLE | 1 | 1 | 1 | **0** |
| BIGBLOCK | 0 | 1 | 2 | **3** |
| STRONGMEM | 2 | 1 | 0 | **0** |
| FORWARD | 128 | 128 | 128 | **512** |
| CALLRET | 0 | 0 | 0 | **1** |
| WAIT | 0 | 1 | 1 | **1** |
| NATIVEFLAGS | 0 | 0 | 0 | **1** |
| WEAKBARRIER | 0 | 1 | 2 | **2** |

- 提帧主力 `BIGBLOCK`（0→3）；`STRONGMEM` 0 最快，**多线程游戏随机崩/物理错乱/卡死就升到 2~3**；`WEAKBARRIER` 1~2 可抵消 STRONGMEM 的代价。
- 装程序卡住 → INTERMEDIATE；Unity 崩 → STABILITY；游戏崩 → PERFORMANCE。
- UI 只暴露这 11 个变量；`BOX64_MMAP32`、`BOX64_AVX` 等是上游变量，可手加。**网上把 `BOX64_CPU_CORES`/`MEMORY_LIMIT` 当官方设置的 AIGC 文章是编的。**

## 4. 容器设置速查

`Screen Size` 是最有效的性能杠杆（中低端 960x544 / 中端 1280x720 / 旗舰 1600x900，**不要用手机原生分辨率**）｜`Video Memory` 按内存 1/4~1/2 给（8GB→2048，12GB→4096）｜`WoW64 Mode` 玩 2012 年前 32 位老游戏必开｜`GPU Name` 选高于 Adreno 750 的型号绕开最低 GPU 检查｜`HUD Mode` 调完关掉｜**Winlator 没有刷新率设置项**（等效：Turnip Present Mode / DXVK 限帧 / 系统显示设置）｜盘符 `D:`=`/storage/emulated/0/Download`，**游戏路径必须全英文**｜装完程序后为它建快捷方式才能单独设参数（快捷方式级环境变量与容器级叠加）。

## 5. 环境变量

默认自带：`ZINK_DESCRIPTORS=lazy ZINK_DEBUG=compact MESA_SHADER_CACHE_MAX_SIZE=512MB mesa_glthread=true WINEESYNC=1 TU_DEBUG=noconform`

常用追加：`MESA_EXTENSION_MAX_YEAR=2003`（老游戏黑屏/花屏首选）｜`DXVK_HUD=fps`（看完删）｜`DXVK_ASYNC=1`（仅 async 版 DXVK）｜`MESA_GL_VERSION_OVERRIDE`（仅 VirGL/Zink）｜`WINEDLLOVERRIDES=d3d11=n,b`｜`PULSE_LATENCY_MSEC=60~90`（爆音）｜`LC_ALL=zh_CN.utf8`（中文）｜`mesa_glthread=false`（治某些崩溃，有代价）。

**改完必须重启容器；排障一次只改一处。**

## 6. 故障排查速查

| 症状 | 先试 |
|---|---|
| 有声音但黑屏 | `LIBGL_ALWAYS_SOFTWARE=1` 或 `MESA_EXTENSION_MAX_YEAR=2003`；换驱动；容器分辨率不低于游戏分辨率 |
| 黑屏 + 卡进程 | 结束 `services.exe` / 降 Startup Selection |
| Unity 闪退 | `boot.config` 加 `force-gfx-direct=1` + 关多线程；预设切 STABILITY |
| 虚拟按键失灵 | 任务管理器把游戏 exe「置于前台」 |
| 点开始游戏闪退 | 路径改全英文；游戏移到 C:/Z:；换 Box64 版本 |
| 缺 DLL | 开 `vcrun2010`；.NET 装 Wine Mono；`WINEDLLOVERRIDES` |
| 显存不足 | 调低 Video Memory / DXVK Max Device Memory |
| 跑几分钟掉帧/冻屏 | 降 DXVK 到 1.10.3；清着色器缓存；关后台；限帧降温（8 至尊上是多因素，无单一修复） |
| Android 13+ 看不到 `Android/data` | 容器盘符重映射到 `/storage/emulated/0/android/data/com.winlator`；或 Shizuku+ZArchiver；或 `adb shell cmd appops set com.winlator android:legacy_storage allow` |
| U 盘读不到 | 驱动器路径 `/mnt/x` → `/storage/x` |

## 7. 骁龙 8 至尊 / Adreno 830 专项（含平板）

- **A830 必须 `TU_DEBUG=sysmem`**：GMEM 有 write page fault，会花屏/GPU hang。根因已定位——A830 是 gen8 里唯一没有 per-GPU CCU cache 调优的（继承了过大的 depth CCU window）。A825（8s Gen 4）没这个坑。
- **别用已归档的 `K11MCH1/turnip_a8xx.zip`**（被点名是坏驱动）；优先 whitebelyash A8XX 的 **noflushall** 构建（比 flushall 快 25~40%）、Banners-Turnip（需 `WRAPPER_BLIT=1`）。
- "8 至尊只能用 Vortek"是 **2025 年的正确状态，已过期**；现在是双轨：默认 Turnip(sysmem)，单个游戏跑不动再切 Vortek。
- DXVK 优先 `1.7.1/1.10.1/1.10.3`。
- **HyperOS 坑**：后台必杀（要全开自启动/锁屏显示/后台弹出/无限制电量）；**实体键盘快捷键被系统抢走**（Alt+Tab/Meta，需 LSPosed 模块）；"访问存储空间"被拆成三项要都开。
- **别指望**：内核级反作弊的在线游戏、Denuvo 3A、**原神 PC 端（反作弊内核驱动，Wine 下必失败且有封号风险，玩安卓原生版）**。
- 甜点区是 2013–2016 年的 3A（720p 稳 60fps）。

## 8. 本次踩坑记录（2026-09-20）

1. **AXML 解析**：`ResStringPool` 的 `stringsStart` 相对 **chunk 起点**（不是 header 末尾，差 8 字节）；`ResXMLTree_attrExt` 的属性从 `body+attrStart`（`body = chunk+16`）。错一处就整片乱码。
2. **zstd 帧头**：`Single_Segment_Flag=1` 时**没有** Window_Descriptor 字节；dict id 长度由 FHD 低 2 位决定（0/1/2/4）。不然声明的解压体积会读出天文数字（我一开始读出 4032MB，实际 1.1GB）。
3. **GitHub 直连不可用**（沙箱内 api.github.com 403 / raw 超时）：改用 **jsdelivr CDN**（`cdn.jsdelivr.net/gh/user/repo@ref/path`，读源码文件）与 **ghproxy** 代理（读 Release 页/资产），可正常拿到官方 APK 与源码。
4. **别把 `debuggable=true` / `targetSdk 28` 当整合痕迹**——官方就是 debug buildType。
5. 判定"整合包是否恶意"最有效的一步：把被替换的单个 exe 抽出来比 **导入表 + 编译器指纹 + 字符串集**（比字符串更有效：`GCC 13.2.0` vs `15.2.0` 直接说明是重编译）。

## 9. 容器文件搬运 / 解压 / ADB 控制边界（2026-09-20 实测）

### 9.1 容器配置与前缀位置（不用 root，run-as 可读）

官方包 `debuggable=true` → **`adb exec-out run-as com.winlator cat <内部路径>` 可直接读容器内部**。

- 容器配置：`/data/data/com.winlator/files/rootfs/home/xuser-<N>/.container`（无扩展名 JSON；`find -name '*.json'` 找不到它）。实测内容含 `"id":1, "name":"骁龙8g4", "screenSize":"1280x720", "drives":..., "envVars":..., "box64Preset":"INTERMEDIATE", "graphicsDriver":"turnip,gladio"` 等。
- **盘符实测值**：`"drives":"<data-drive>:/storage/emulated/0/DownloadE:/storage/emulated/0/"` → **D: = `/storage/emulated/0/Download`（即 /sdcard/Download），E: = /sdcard 根**。所以**往容器 D 盘放文件根本不用碰 Winlator，`adb push` 到 /sdcard/Download 即可**。
- Wine 前缀：`files/rootfs/home/xuser-N/.wine`（`home/xuser` 是软链）；`drive_c`、`user.reg`/`system.reg` 都在这。
- 运行中的命令行可看出容器的启动方式：`explorer /desktop=shell,1280x720 C:\windows\winhandler.exe /dir C:\windows "wfm.exe"`（整合包把启动项改成了文件管理器）。

### 9.2 在容器 D 盘解压大压缩包（9.5GB / 81050 条目 / 解压后 15.08GB 实测）

- **首选：设备自带 `/system/bin/unzip`（软链到 `ziptool`，libziparchive 实现）**
  `adb shell "unzip -o -q '<zip>' -d /storage/emulated/0/Download/"` —— 实测约 **60 MB/s**（几分钟完事）、zip64 偏移量正常、中文文件名正常、`-o` 静默覆盖、退出码 0、无输出即无错。
  **校验法（缺一不可）**：`unzip -l` 看条目数与总字节 → 解压后 `find <dir> -type f -printf '%s\t%p\n'` 逐条比对（本机 Python 读 zip 中央目录对差，可精确到 0 缺失/0 尺寸不符）。
  ⚠️ 计数坑：`find -type f | wc -l` 在刚写完时可能瞬时少 1；`find -exec stat -c ... {} +` 在 toybox 下**只批一次**（77k 文件只处理 26k），必须用 `-printf` 或 `\;`。
  ⚠️ `du -sb` 的目录尺寸在 FUSE 层是合成值，**不能**直接跟压缩包字节数比。
- 容器内 wfm.exe（Winlator File Manager）自带解压，但实测一次解压在 4%（559MB）处停住，不可靠。
- 容器内 7-Zip 在 `Z:\opt\apps\7-Zip\`，**只有 `7z.dll`/`7zFM.exe`/`7zG.exe`，没有命令行 `7z.exe`**。

### 9.3 wfm.exe 右键菜单机制（整合包集成 7-Zip 的方式）

`wfm.exe` 的右键菜单由注册表驱动：`HKCU\Software\Winlator\WFM\ContextMenu\<子菜单名>`，**值名=菜单项文字，值=命令行**，支持 `%FILE%` `%DIR%` `%BASENAME%` 占位。整合包已配好：

```
[Software\Winlator\WFM\ContextMenu\7-Zip]
"Extract Here"      = Z:\opt\apps\7-Zip\7zG.exe x "%FILE%" -r -o"%DIR%" -y
"Extract to Folder" = ... -o"%DIR%\%BASENAME%" -y
"Open Archive"      = Z:\opt\apps\7-Zip\7zFM.exe "%FILE%"
```
注册表文件是 `home/xuser-N/.wine/user.reg`；**Wine 运行时改文件不生效**（内存里缓存），要重启会话。

### 9.4 ADB 控制 Winlator 的边界（踩过才知道，别浪费时间）

- **鼠标映射（源码 `TouchpadView.java` 权威）**：**单指点击 = 左键；双指点击 = 右键**；**长按没有任何映射**。adb 的 `input` 无法注入多点触控（无 root 不能 `sendevent`）→ **右键菜单无法用 adb 触发**，`input mouse tap` 也一样不生效。
- 🚨 **绝对不要用 `input swipe x y x y 1200` 模拟长按**：实测会把 Wine 指针状态搞坏——之后所有点击/DPAD/键事件全部无效、画面完全冻结，但进程全是 S 状态、`dumpsys` 显示无 ANR、屏幕是亮的、焦点还在应用上（极容易误判成"息屏"或"应用卡死"）。恢复办法：`am force-stop com.winlator` 后从容器列表点播放；或手动摸一下屏幕。
- **合成点击只对 Android 层 UI 可靠**（容器列表页的播放按钮 `input tap` 有效），**进容器后对 Wine 窗口不可靠**。想驱动容器内程序，别指望 adb `input`。
- **`am start` 起不了容器**：`XServerDisplayActivity` 未导出 → `SecurityException: not exported from uid`。dex 里的 `container_id` / `exec_path` / `EXTRA_EXEC_ARGS` / `shortcut_path` 是 App 内部 shortcut 用的，**外部无法借它带参启动容器内 exe**。
- 结论：**"在容器里跑命令"这件事目前没有 adb 通道**。要往容器 D 盘放东西 → `adb push`；要解压 → 9.2 的原生 unzip；要跑 Windows 程序 → 只能人手在 Winlator 界面里点。
- 排障顺序：先别怀疑息屏/ANR，按上面"指针状态被搞坏"处理。

### 9.5 屏幕几何（自动化点击必需）

容器 `screenSize` 1280x720 → Winlator 等比放大到屏幕宽（×2.5 = 3200x1800）并**垂直居中**，上下各留 168px 黑边（3200x2136 屏）。故 `device_y = 容器y × 2.5 + 168`、`device_x = 容器x × 2.5`。用像素法自动求黑边：找"整行近黑"的连续区间即可（`PIL` + `numpy`，几行代码）。别对黑边区域点击。

### 9.6 本机 adb 环境坑

`adb server version (35) doesn't match this client (41)` 反复出现 → 是 **`C:\Program Files (x86)\Intel\Platform Flash Tool Lite\adb.exe`（2016 年的 v35）** 常驻占用 5037 端口，且被某进程反复拉起。症状：命令随机 `protocol fault (couldn't read status): connection reset`、`device not found`，甚至两个客户端都列不出设备（PnP 里设备却还在）。修法：`taskkill /F /IM adb.exe` 清干净后只启一个服务端（工具箱的 v41），必要时重试；**同时接两台设备时要 `-s <序列号>`**。

## 10. 相关资源

- 详细报告：`I:\AI\files\winlator_研究报告.md`
- 取证脚本与留档：`I:\AI\files\_wl_probe\`（`axml.py`/`sigcmp.py`/`tzst_scan.py`/`extract_one.py`/`py_deps`、官方原包 `up\Winlator_11.1_official.apk`）
- 官方：`github.com/brunodev85/winlator`（Release）｜`winlator.org`｜源码 `brunodev85/winlator-app`
- 驱动：`whitebelyash/AdrenoToolsDrivers`｜`The412Banner/Banners-Turnip`｜`StevenMXZ/freedreno_turnip-CI`
- 中文社区总纲：B 站专栏 cv51449632《Winlator 11.1 Final 配置操作指南》
- 安卓容器其他玩法见 skill `tiny-container-android`
