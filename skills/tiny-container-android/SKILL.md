---
name: tiny-container-android
description: 在安卓设备（免root）上部署配置「小小容器 / Tiny Container」(github.com/Cateners/tiny_computer，已更名 tiny_container)，全过程走 ADB。覆盖国内高速下载 APK、ADB 授权与保活、图形后端与 GPU 加速选型（AVNC vs Termux:X11、Virgl/Turnip+Zink/DRI3 的坑）、容器内 DNS/中文输入/显示缩放调优、WPS 等 PC 软件安装，以及一整套 ADB 自动化通道（uiautomator 点 Flutter 界面 + /sdcard 脚本交换 + input text 避坑）。适用于把安卓平板/手机变成能跑桌面 Linux 与 PC 应用的设备。
---

# 小小容器（Tiny Container）安卓部署与调优

2026-09-20 在小米平板 8 Pro（piano / Android 16 + HyperOS 3 / 骁龙 8 Elite / Adreno 830）上全程验证。
免 root，纯 ADB + 应用内 UI 自动化。项目为 proot 容器（Debian 13 + XFCE），**不支持 chroot/Docker/systemd**。

## 0. 先记住三件事

1. **仓库已更名**：`Cateners/tiny_computer` → 301 → `Cateners/tiny_container`。v4 起 APK 名从 `tiny-computer-*.apk` 变为 `tiny-container-*.apk`，包名 `com.fct.tc4`（旧版包名不同，不能覆盖安装）。旧代码在 `v1_tiny_computer` 分支。
2. **国内下载必须走加速前缀**：GitHub 直连 ~110 KB/s，`https://gh-proxy.com/<原始github链接>` 实测 **20 MB/s**（它忽略 Range、直接全速流式）。
3. **图形加速选项选错会直接弄坏 OpenGL**，见第 4 节。

## 1. 选版本与下载

| 资产 | 说明 |
|---|---|
| `tiny-container-xfce-zh.apk`（~911 MB） | **首选**，自带 `assets/rootfs.tar.zst`，首启即解压进桌面 |
| `tiny-container.apk`（~28 MB） | 不含容器，首启需联网下载 rootfs，国内几乎不可行 |
| `tiny-container-gxde-zh.apk`（~2 GB） | GXDE 桌面（deepin 风格），预装星火应用商店 |
| `images` 仓库（tiny-computer/images） | 单独容器 tar.zst（xfce/lxqt/gxde/trixie），可手动导入 |

```bash
curl -L --retry 8 -C - -o tc.apk \
  "https://gh-proxy.com/https://github.com/Cateners/tiny_container/releases/download/v4.2.2/tiny-container-xfce-zh.apk"
# 校验：python -c "import zipfile;print(zipfile.ZipFile('tc.apk').testzip())"  # None = 完整
adb install -r -g tc.apk        # -g 一次授予全部运行时权限
```

镜像实测：`gh-proxy.com` 20 MB/s；`ghproxy.net` ~290 KB/s；`ghfast.top` ~0.1–0.66 MB/s；
`gh.llkk.cc`/`github.moeyy.xyz`/`ghproxy.cc`/`hub.gitmirror.com` 均不可用。
`scripts/dl.py` 是多镜像分片下载器（Range+断点续传），镜像慢时用。

## 2. ADB 侧配置（保活 + 授权）

```bash
P=com.fct.tc4
adb shell pm grant $P android.permission.POST_NOTIFICATIONS   # Termux:X11 必需，否则进界面可能卡死
adb shell pm grant $P android.permission.RECORD_AUDIO
adb shell appops set $P MANAGE_EXTERNAL_STORAGE allow         # 所有文件管理权限
adb shell cmd appops set $P RUN_IN_BACKGROUND allow
adb shell cmd appops set $P RUN_ANY_IN_BACKGROUND allow
adb shell am set-standby-bucket $P active
adb shell dumpsys deviceidle whitelist +$P
# Android 12+ phantom 进程杀手（治"用一会就退出/错误码9"）
adb shell 'device_config set_sync_disabled_for_tests persistent'
adb shell 'device_config put activity_manager max_phantom_processes 2147483647'
adb shell 'settings put global settings_enable_monitor_phantom_procs false'
adb shell 'device_config get_sync_disabled_for_tests'   # 返回 persistent = 重启不丢
```

- HyperOS/MIUI：省电策略「无限制」用应用首屏右上角 **关闭电池优化** 按钮（会跳到系统电量页，本机默认就是无限制）。
- **自启动无 appop**（`cmd appops set <pkg> AUTO_START allow` 报 Unknown operation），要自动启动得让用户在系统设置里手动开；重启后若没开，手动点开应用即可。
- 首次启动会自动解压 885 MB rootfs，1–2 分钟，无需干预。

## 3. 图形后端选型（AVNC vs Termux:X11）

应用内置两个前端，配置写在容器 `/.tiny.yaml` 的 `feature` 里，**只能启用一个**：

| | AVNC（Xtigervnc，默认） | Termux:X11（内嵌，无需另装 APK） |
|---|---|---|
| 路径 | 功能页底部 → `设置AVNC` / `关于AVNC` | 功能页底部 → `Termux:X11显示图形界面` → **设为默认图形界面** |
| 加速 | 不支持 DRI3 → 只能 llvmpipe 软渲染 | **支持 DRI3 → Turnip+Zink 硬件 GL** |
| 手写笔 | 不支持 | **支持压感** |
| 缩放 | AVNC 内调整（屏幕缩放比） | 功能页 → `设置Termux:X11` → 输出 → 显示比例/过滤模式 |
| 开销 | 轻（VNC 编码） | 较重（"目前上限最高"，官方口径） |

**推荐：平板/带笔/要 GPU → Termux:X11；纯文档轻用 → AVNC。**

## 4. GPU 加速决策树（最容易踩的地方）

图形加速页（快捷方式 → 选项配置 → 图形加速）有：Virgl / Adreno GPU 加速（Turnip+Zink、DRI3 版 Turnip+Zink、Freedreno、DRI3 版 Freedreno），**互斥只能选一个**。

- 骁龙 (Adreno) → 选 **Turnip + Zink** 系；联发科 → 只能 Virgl 或不开。
- ⚠️ **AVNC 后端 + 「Turnip + Zink 加速」= OpenGL 直接坏掉**：zink 需要 DRI3，Xtigervnc 没有 → `glxinfo` 报
  `DRI3 not available` / `couldn't find RGB GLX visual or fbconfig`。
  AVNC 下要么不开加速（llvmpipe 软渲染，能用），要么只开 Virgl。
- ✅ **Termux:X11 + 「启用 DRI3 的 Turnip + Zink 加速」= 硬件加速**（Adreno 830 实测 `zink Vulkan 1.4(Adreno (TM) 830 (MESA_TURNIP))`，glxgears 满 60 FPS）。
- 选项「下次启动容器时生效」：改完必须**彻底重启应用**（`adb shell am force-stop com.fct.tc4` 后重开）。

## 5. 容器内调优

容器 = `/.tiny.yaml` 定义的 proot 环境（配置文件本身可以从容器里 `cp /mnt/sdcard/` 拷出来看，里面写明了两个前端的启动命令、快捷指令、全部选项）。

- **DNS**（默认 114.114.114.114 + 8.8.8.8，国内线路 IPv6 常不通）：
  ```bash
  printf 'nameserver 223.5.5.5\nnameserver 119.29.29.29\nnameserver <lan-ip>\noptions timeout:1 attempts:3 rotate\n' | sudo tee /etc/resolv.conf
  ```
  `/etc/resolv.conf` 是容器内真实文件，改完持久。
- **中文输入**：镜像只带 rime（`fcitx5-rime` + `rime-data-luna-pinyin`），默认输入法即 rime，容器内 **Ctrl+空格** 切换。
  应用侧还有「启用 fcitx 输入法」选项（默认已开，注入 `GTK_IM_MODULE` 等）。
- **显示**：Termux:X11 输出里 显示比例 200% ≈ 半分辨率放大到全屏（1600×1068 → 3200×2136），
  过滤模式务必从「邻近」改**双线性**，否则 2 倍放大发毛。
  想更清晰可试「原生 + 选项配置里的高分辨率支持(GDK_SCALE=2)」，代价是 4 倍像素、且 Qt 应用缩放不统一。
- **安卓文件互通**：容器内 `/mnt/sdcard` = 平板内部存储；主文件夹的 图片/音乐/视频/下载/照片/文档 已绑定安卓同名目录。

## 6. 装 PC 软件（WPS 等）

应用内「快捷方式 → 软件管理」只有 OnlyOffice / Krita / Octave / Kdenlive / Chromium / Chrome / VS Code / 星火应用商店 / JetBrains 系，**没有 WPS**。WPS 手动装（367 MB，经 gh-proxy 约 90 秒）：

```bash
wget -O /tmp/wps.deb "https://gh-proxy.com/https://github.com/tiny-computer/third-party-archives/releases/download/archives/wps-office_11.1.0.11720_arm64.deb"
sudo apt update && sudo apt install -y /tmp/wps.deb
sudo apt install -y libxslt1.1     # ★ 必须：否则 libkprometheus.so dlopen 失败，WPS 静默退出（日志为空、无进程）
```

- WPS 首次启动弹许可协议，**不要替用户勾选同意**（需本人点）。
- 缺中文字体：`apt install fonts-wqy-zenhei fonts-wqy-microhei`；也可把字体丢到安卓 `内部存储/Fonts`（已默认挂载进容器）。
- Electron 类软件必须加 `--no-sandbox`（容器是 root），Chromium 系还需 `--enable-unsafe-swiftshader`。

## 7. ADB 自动化通道（本方案的核心武器）

### 7.1 点 Flutter 界面：uiautomator 能用！
小小容器的语义树是可读的，比目测坐标可靠得多：

```bash
MSYS_NO_PATHCONV=1 adb shell uiautomator dump /sdcard/ui.xml
MSYS_NO_PATHCONV=1 adb exec-out cat /sdcard/ui.xml > ui.xml   # 解析 text/content-desc/bounds
```
`scripts/ui.py` 封装好了：`dump` / `tap "文字"` / `tapxy x y` / `sweep N` / `shot 名字`。
**两点经验**：① 坐标是物理像素 1:1（screencap 3200×2136 ↔ input tap 同一坐标系），目测容易偏，用 dump 取中心点；
② 列表滚动用 `input motionevent DOWN/MOVE.../UP` 手动拖，比 `input swipe` 更容易被 Flutter 识别。

### 7.2 在容器里跑脚本（PC ↔ 容器文件交换）
容器内 `/mnt/sdcard` 就是平板内部存储，构成一条双向通道：

```bash
adb push my.sh /sdcard/my.sh            # ① PC → 容器
# ② 应用内切到终端（右上角"切换终端"），点一下终端区域获得焦点，然后：
adb shell input text 'bash%s/mnt/sdcard/my.sh'   # 空格写 %s
adb shell input keyevent 66                       # 回车
adb pull /sdcard/my_result.txt .        # ③ 容器 → PC（脚本把输出写 /mnt/sdcard/xxx.txt）
```
容器内 `tiny` 用户**免密 sudo**，可直接 apt / 改系统配置。

### 7.3 input text 的坑
- 空格 → `%s`；`>` `&` `|` `;` 会被 Android shell 解释（报 `illegal file descriptor name`）→ **重定向/后台一律写进 .sh 文件再 bash**。
- Git Bash 下操作 `/sdcard/...` 必须 `MSYS_NO_PATHCONV=1`，否则被改写成 `C:/Program Files/Git/sdcard/...`。
- 切换视图（终端↔主界面↔图形界面）后**先 tap 一次目标区域**再打字，否则按键丢失（无报错，最难查）。

## 8. 验收清单（做完逐项核对）

```bash
# PC 侧
adb shell ps -A | grep u0_a<uid>         # proot / xfce4-session / xfwm4 在跑
adb shell dumpsys deviceidle whitelist | grep <pkg>
# 容器内（见 7.2 通道）
DISPLAY=:6 glxinfo -B | head -12         # 期望 Device: zink Vulkan ... (Adreno ...), Accelerated: yes
DISPLAY=:6 glxgears -info                # 期望 ~60 FPS（vsync 封顶）
DISPLAY=:6 glxinfo -B | grep -i llvmpipe # 若出现 llvmpipe = 还在软渲染
fcitx5-remote -n                         # 期望 rime
curl -s -o /dev/null -w '%{http_code}' https://www.baidu.com
```
保活实测：按 HOME 切后台 90 秒后 `ps -A | grep u0_a<uid>` 仍能看到 proot 与桌面进程。

## 9. 已知边界

- 不支持 chroot（作者明确拒绝）、Docker/systemd/Wayland/GNOME、Mali GPU 加速、摄像头/串口。
- 容器内 GitHub 直连基本超时 —— 装东西优先用国内镜像或 `gh-proxy.com` 前缀。
- 内存吃紧的设备（本机 11 GB + swap）同时开桌面 + 浏览器 + WPS 会明显换页，注意别同时开太多。
- 把前端从前端 A 换到 B、或改图形加速选项，都要**重启容器**才生效，且加速选项与前端的配套关系不能错（见第 4 节）。

## 附：本次部署的现场资料

- **原理与横向对比**（proot/图形栈/GPU/音频桥的拆解，以及与 Winlator、AVF 虚拟机、postmarketOS 的关系谱系与选型表）：`I:\AI\files\tiny_container\技术原理与横向对比.md`
- 部署记录与配置表：`I:\AI\files\tiny_container\README.md`
- 容器真实配置：`I:\AI\files\tiny_container\tiny.yaml`
- 容器内脚本：`I:\AI\files\tiny_container\scripts\container\*.sh`
- 诊断原始输出（含 GPU 验证）：`I:\AI\files\tiny_container\logs\`
