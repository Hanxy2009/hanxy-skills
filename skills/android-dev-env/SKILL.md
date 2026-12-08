---
name: android-dev-env
description: 本机 Android 开发环境（I:\AI\android）部署与运维配方：Studio 直链新方案/工具链 java 直调/WHPX 加速/AVD 管理
metadata:
  type: project
---

# Android 开发环境（方案A Studio 全家桶，2026-09-25 部署完成）

## 环境布局（全部在 I 盘，C 盘只剩系统默认残留）
```
I:\AI\android\
  jdk\jdk-21.0.12.1+1\    Temurin 21（JAVA_HOME）
  sdk\                     ANDROID_HOME：platform-tools/platforms;android-36/build-tools 35+37/cmdline-tools latest/emulator/system-images
  studio\                  Android Studio Quail 4 | 2026.1.4 Patch 1（build 2026.1.4.8，3.3GB）
  studio-data\             config/system/log（经 idea.properties 重定向）
  avd\                     ANDROID_AVD_HOME，已有 Pixel7_API36（android-36 google_apis x86_64）
  gradle-home\             GRADLE_USER_HOME
  scrcpy\                  真机投屏
  downloads\               原始安装包存档
```

## Studio 下载直链秘籍（2026 新方案，踩坑 40 分钟换来的）
- **版本权威源**：`curl -s https://dl.google.com/android/studio/patches/updates.xml`（stable/beta/canary 全版本 + 完整 build 号；此文件可直连）
- **直链获取**：`curl -sL -A "Mozilla/5.0...Chrome/126" https://developer.android.google.cn/studio | grep -oE '[^" ]*ide-zips[^" ]*windows\.zip'`（CN 镜像可直连；**必须 -L 跟随 302 + 浏览器 UA**，否则只拿到 219 字节跳转壳）
- ⚠️ 2026 起下载 URL 全面改版：主机 `edgedl.me.gvt1.com`（dl.google.com/dl/... 对新版全 404），文件名改命名式（如 `ide-zips/2026.1.4.8/android-studio-quail4-patch1-windows.zip`）
- **不要猜构建号去探测**：canary 会消耗编号，Patch 1 可能是 .8；直接从镜像页抓
- 校验：`sha256sum -c` 对照镜像页里的 64 位 hex
- 解压：**Git Bash 的 GNU tar 不认 zip**，用 `/c/Windows/System32/tar.exe -xf`（bsdtar）

## Studio I 盘重定向（解压后立刻做，否则缓存写 C 盘）
追加到 `studio/bin/idea.properties` 末尾：
```
idea.config.path=<work-drive>:/AI/android/studio-data/config
idea.system.path=<work-drive>:/AI/android/studio-data/system
idea.log.path=<work-drive>:/AI/android/studio-data/log
```

## sdkmanager / avdmanager（bash 里 java 直调，绕过 .bat 的分号/编码坑）
```bash
# 查/装包（分号包名在双引号里直接传）
java -cp "<work-drive>:/AI/android/sdk/cmdline-tools/latest/lib/*" com.android.sdklib.tool.sdkmanager.SdkManagerCli --sdk_root=<work-drive>:/AI/android/sdk <pkg...>
# avdmanager 主类没有 .avdmanager. 子包！且要加 toolsdir 系统属性
printf 'no\n' | java -Dcom.android.sdkmanager.toolsdir="<work-drive>:/AI/android/sdk/cmdline-tools/latest" -cp "<work-drive>:/AI/android/sdk/cmdline-tools/latest/lib/avdmanager-classpath.jar" com.android.sdklib.tool.AvdManagerCli create avd -n <名> -k "system-images;android-36;google_apis;x86_64" -d pixel_7 --force
```

## 模拟器加速：WHPX（勿动 Hyper-V）
- 本机 WSL2/Docker 占用 Hyper-V → **AEHD 装不上也不该装**；实测 `emulator -accel-check` → `WHPX(10.0.22621) is installed and usable`
- AVD 落盘由 ANDROID_AVD_HOME 控制；首次启动才生成 userdata（.avd 目录初始几 KB 属正常）

## 验证清单
```bash
java -version                       # Temurin 21
<work-drive>:/AI/android/sdk/platform-tools/adb.exe version   # 新版，别用 Intel 老 1.0.35（仍占系统 PATH，本 shell 里新 adb 排前）
<work-drive>:/AI/android/sdk/emulator/emulator.exe -list-avds  # Pixel7_API36
<work-drive>:/AI/android/sdk/emulator/emulator.exe -accel-check
```

## 已知坑
- Intel Platform Flash Tool Lite 的 adb 1.0.35 占系统 PATH；用户 PATH 的 platform-tools 在实测 shell 里排它前面，但跨环境不保证——脚本里写死 sdk 路径最稳
- sdkmanager 装 google_apis 镜像约 4.3GB + emulator 1.1GB，走 dl.google.com 正常（SDK 通道没改版，只有 Studio 改了）
