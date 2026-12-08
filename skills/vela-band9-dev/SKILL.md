---
name: vela-band9-dev
description: 小米手环9/红米手表等 Vela JS 快应用开发平台搭建与打包全流程（官方 AIoT-toolkit 2.0 CLI，免 IDE；含模拟器、rpk 签名、真机侧载与已踩坑清单）
metadata:
  type: project
---

# Vela JS 快应用开发（小米手环9 及全系 Vela 穿戴设备）

适用：给小米手环 9（n66cn）、红米手表 5/6、小米手表 S 系等 Vela 设备开发第三方快应用（rpk）。
已验证环境：Windows + Git Bash + Node v22（`I:\AI\files\node-v22.19.0-win-x64`）。参考工程：`I:\AI\files\vela-band9-demo`（com.band9.demo，模拟器已跑通进前台）。

## 核心事实（先读）

- 官方开发体系 = **Xiaomi Vela JS 快应用**（iot.mi.com/vela/quickapp），类 Web 范式：`.ux` 文件（template+script+style）+ `manifest.json` → 打包成 `.rpk`（zip 格式）。
- **无需 AIoT IDE**：官方 CLI `AIoT-toolkit 2.0` 全流程覆盖（文档：iot.mi.com/vela/quickapp/zh/tools/toolkit/start.html）。IDE 下载只有 kpan.mioffice.cn 网盘（提取码 99E6），无 CDN 直链。
- 手环 9 屏幕 **192×490 胶囊形**、PPI 325、宽度 96dp；manifest `designWidth: 192`（1 样式px=1物理px），`deviceTypeList: ["watch"]`（手环也填 watch）。
- 手环 9 **无应用商店**，真机装 rpk 走侧载（见下）。API 支持逐机型差异大，写代码前查官方每个接口的"支持明细"表——手环 9 的 request/fetch/蓝牙等多为不支持。

## 全流程命令（在工程目录）

```bash
npm create aiot           # 交互建工程，选 vela-demo 模板（或: npx create-aiot ux --name <名>）
npm install               # 依赖（717 包，约 1 分钟）
npm run build             # debug rpk → dist/（用 toolkit 内置证书，开箱即用）
npm run release           # release rpk → dist/（需 sign/private.pem + sign/certificate.pem）
npx aiot initEmulatorEnv  # 首次：下载模拟器 SDK ~2.1GB 到 ~/.vela（含 vela-miwear-watch-5.0 镜像 383MB）
npx aiot createVVD        # 创建虚拟设备（⚠️有 bug，见坑3）
npx aiot start            # 编译+启动模拟器+自动部署应用（长驻进程，watch 模式）
npx aiot getConnectedDevices  # 真机调试：adb 设备列表
```

release 自签证书（一次性）：
```bash
mkdir -p sign && MSYS_NO_PATHCONV=1 openssl req -newkey rsa:2048 -nodes \
  -keyout sign/private.pem -x509 -days 3650 -out sign/certificate.pem -subj "/CN=vela-app"
```

## 踩坑清单（全部实测撞过）

1. **openssl -subj 被 Git Bash 路径转换毁掉**：`-subj "/CN=x"` 会被 MSYS 改写成 Windows 路径导致 exit 1 无输出。必须加 `MSYS_NO_PATHCONV=1`。且不要用 `| head` 截断 openssl 输出——管道提前关闭会让 certificate.pem 写一半就死。
2. **release 模式证书路径**：toolkit（aiotpack SignUtil.js）查找顺序 `sign/release/` → `sign/`，都没有就报 "problem with the certification path"。debug 模式用内置证书不受影响。
3. **`aiot createVVD` 有 bug（toolkit 2.0.5）**：新建名校验调 `getVvdDir()`，名字不存在时该函数直接 throw（应该返回路径），导致 CLI 新建永远失败。绕过：①补丁 `node_modules/aiot-toolkit/lib/utils/VelaAvdUtils.js` 的 `validateVvdName`，把 getVvdDir 包 try/catch 返回 true；或②直接调 API：
   ```js
   const emulator = require('@aiot-toolkit/emulator'); const path = require('path');
   const mgr = new emulator.VvdManager({ sdkHome: emulator.defaultSDKHome });
   await mgr.createVvd({ name:'Vela_Band9', width:'192', height:'490',
     arch: emulator.IVvdArchType.arm,
     imageDir: path.resolve(emulator.defaultSDKHome, emulator.SDKParts.SYSTEM_IMAGES, 'vela-miwear-watch-5.0'),
     imageType: 'vela-miwear-watch-5.0', customLcdRadius: '' })
   ```
   已建好 `Vela_Band9`（192×490）在 `~/.vela/vvd/`。镜像选择：`vela-miwear-watch-5.0`（带表盘）或 `vela-watch-5.0`（裸屏）；miwear 型才走"皮肤或自定义宽高"分支。
4. **`aiot start` 首次问 "only one emulator, need to Run? (Y/n)"**：后台跑要 `printf 'y\n' | npx aiot start`，否则 EOF 报 ExitPromptError。
5. **build 产物路径**：toolkit 先编到 `<工程名前缀>.temp_<工程>/dist/` 再迁移回工程 `dist/`；别只盯 .temp 目录。
6. `.ux` 语法限制：template 只能一个根 div；样式用 `background-color`（不要 `background`）；CSS 渐变可能不支持；接口须在 manifest `features` 声明后再 import；胶囊屏上下各约 96px 是圆角死区。

## 真机侧载（手环 9 无应用商店）

- **路线 A（推荐，免 root）：AstroBox**（astrobox.online，安卓 App）。手环"连接新手机"→ 登录米坛+小米账号 → 选 rpk 安装。红米手表 5/6 有官方应用市场不需要这个。
- **路线 B（需 root/LSPatch）：Xposed 模块 Wearable Debug**（github A5245/Wearable-Debug）+ 国际版小米运动健康 3.30.xi；入口在 App"关于→用户协议"弹出的隐藏菜单，输包名安装/卸载。
- **路线 C（表盘为主）：米坛"表盘自定义工具"读 AuthKey（可配 Shizuku）+ Notify for Xiaomi**。资源站 bandbbs.cn。

## 验证成功的标志

`aiot start` 日志出现：
```
quickapp_state_trans: com.band9.demo: [launching]-->[toFG]-->[forground]
PageNavigator push page:pages/index
```
即应用已安装并进入前台（debug 模式 `index.jsc open failed` 告警无害，回退 js 执行）。

## UI 视觉验收（截图通道，2026-10-03 实战结论）

按优先级：
1. **皮肤 VVD 是正解**：SDK 自带 `~/.vela/sdk/skins/builtin/xiaomi_band`（layout: display 192×490、shape pill-shaped、density 320 = 手环9 官方规格）。用 `VvdManager.createVvd` 时传 `skin:'xiaomi_band'` + `'skin.path': <皮肤目录绝对路径>` 建 VVD（如 Vela_Band9S），SDL 窗口即手环外形（281×820，屏幕区偏移 44,154），应用渲染完全正常。**无皮肤 VVD 会圆表 launcher 超界渲染。**
2. 抓窗口：PowerShell `PrintWindow(hwnd, hdc, PW_RENDERFULLCONTENT=2)`（不需窗口在前台）。⚠️ MoveWindow/最小化后 SDL 缓冲会黑/错位，最小化窗口 GetWindowRect 返回 -25600——先 ShowWindow(h,9) 恢复。
3. **帧缓冲兜底**（模拟器 alive 但窗口不可用时）：`adb shell "dd if=/dev/fb0 of=/data/fb.bin bs=1024 count=600"` → `adb pull` → PIL `Image.frombytes('RGB',(192,490),data,'raw','BGRX')`。裸 miwear 镜像时抓到的是 launcher 画面。
4. 不可用通道（实测）：QEMU HMP `screendump` 全黑（VGA 层≠goldfish fb）；`aiot start --openVNC` 是半成品选项无实现；goldfish 无 `screencap`；`adb shell vapp <manifest>` 可运行 AIOTJS 但不拉起已装应用。
5. 鼠标注入点击（SetCursorPos+mouse_event）理论可行但 SDL 窗口易最小化，交互验证建议改走**逻辑层断言**（工程 `tools/logic_test.mjs` 模式：抽 calc/quick/fmt 纯函数在 node 里断言，14 组覆盖定义域/科学计数法/输入解析）。

## 已交付应用

- `I:\AI\files\vela-band9-demo`：hello world 脚手架
- `I:\AI\files\vela-band9-calc`：**指数对数计算器**（exp/log 双模式、x²/√x/10^x/e^x/ln/lg 快捷键、定义域校验、科学计数法格式化、逻辑断言 14 组通过、release rpk 13.5KB）。⚠️ `aiot start` watch 进程存活时 `npm run build` 会报 EBUSY（.temp 目录被占），先停 watch 再 build。
