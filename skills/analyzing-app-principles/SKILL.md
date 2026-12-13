---
name: analyzing-app-principles
description: 当需要弄清某个 App / 桌面软件的技术原理、使用方法、来源与可信度时使用——例如用户丢来一个 APK 或安装包问「这是什么、怎么用、安全吗、是谁做的、原理是什么」，或要求"全网查阅资料分析原理与用法"，或需要给陌生应用写技术分析报告。也用于鉴定来源不明的安装包（改包/汉化/整合/重签名）。涵盖二进制取证、上游源码溯源、社区实测调研、证据分级。
---

# 分析一个应用的技术原理与使用方法

## 核心原则

**每条承重结论都要能追到证据，并标注它的强度。** 顺序永远是：**先本地二进制，再上游源码，最后社区口碑**——倒过来做会被二手信息和 AIGC 内容农场带偏。

本 skill 配套零依赖工具：`scripts/apk_probe.py`（本机通常没有 java/aapt/apktool，而判断全靠二进制事实）。

```bash
P=~/.zcode/skills/analyzing-app-principles/scripts/apk_probe.py
python $P info    <app.apk>          # 包名/版本/SDK/ABI/dex/权限/导出组件
python $P sign    <app.apk>          # 签名方案 + 证书主体 + 公共 debug key 告警
python $P compare <official.apk> <suspect.apk>   # 逐条 CRC32 比对（判定改包的决定性手段）
python $P assets  <app.apk> --top 30 # assets/lib 体积清单（含 zstd 声明解压体积）
python $P urls    <app.apk>          # dex/so 里的 URL 与域名
python $P manifest<app.apk>          # 完整二进制清单
```

## 五层证据管线

| 层 | 目标 | 手段 | 产出 |
|---|---|---|---|
| 1 本地二进制 | 它是什么、怎么做的、有没有异常 | `apk_probe.py` 五个子命令 + 解 zip 看结构；**有源码就直接读源码**（最快最高质） | 技术栈、依赖、权限、网络行为、存储路径、签名、修改痕迹 |
| 2 上游溯源 | 官方版本长什么样、有没有被改 | 官方仓库/Release/源码；**能拿到官方包就做 compare** | 官方版本号、体积、资产清单、差异表 |
| 3 社区实测 | 实际怎么用、坑在哪 | B站（视频+图文+**评论区**）、社区论坛、酷安、Reddit、YouTube、4PDA | 参数配方、高频故障、机型差异 |
| 4 交叉验证 | 哪些结论站得住 | 矛盾点逐一对出处与时间；**承重结论自己复核** | 时间线、被推翻的旧结论 |
| 5 交付 | 让用户能动手 | 分层架构 + 调用链 + 参数表 + 排查表 + 风险 + 资料索引 | 报告文件（长文）+ 对话内 TL;DR |

## 本地取证要点

- **框架识别（看结构就够，不用反编译）**：无 `.so` 且 dex 多 → 原生 Kotlin/Java；`libflutter.so` → Flutter；`libhermes*.so` + `index.android.bundle` → RN；`libunity.so` + `assets/bin/Data` → Unity；`libmonodroid` → Xamarin；大 `assets/` + WebView → 套壳。**dex 里有 `com/taobao`、`com/umeng`、`com/bytedance`、`com/google/firebase` 字符串 = 统计/广告 SDK。**
- **网络行为**：`urls` 出域名 + 查 `uses-permission` 里有没有 INTERNET。**没有 INTERNET 权限 = 系统层面不可能联网**，这是最硬的结论。
- **组件权限的经典陷阱**：`<receiver permission="android.permission.DUMP">` 说的是"**调用方必须持有** DUMP"，不是"应用申请了 DUMP"。判断应用申请了什么，只看 `<uses-permission>`。见到反常权限先分清是哪一类，**不要用"这是标准写法"一句话盖过去**——基线测试里就有 agent 这么把疑点解释掉了。
- **签名**：有 java 没 java 都要做，`apk_probe.py sign` 是纯 Python。要点：公共 debug keystore（serial `0x936eacbe07f201df`）＝私钥公开＝**任何人可伪造合法升级静默覆盖**；v1/v2/v3 签名人不一致要追查；只带 v2 且 serial `0x1` 通常是开发者自建 debug key（**不等于**上面那个公共 key）。
- **私钥/口令出现在交付物里**是同级风险：工程里明文写着 keystore 密码、或直接把 `.keystore`/`.jks` 随包交付，等于签名人公开 → 同样"任何人可伪造同签名升级包"。自用无害，但要写进报告。

## 改包 / 整合包判定（用户交来的包十有八九是改过的）

**决定性手段 = `compare 官方包 待鉴定包`**：共同条目里绝大多数字节一致 + 少数被换/新增 = "**在官方包上原地改写**"，而不是从源码重建。

红旗清单：
- 体积远大于官方（例：官方 150MB → 用户包 807MB），多出来的都是替换过的 rootfs/assets 黑盒
- 公共 debug keystore 重签名；manifest 多出第三方 provider（如 MT 管理器的 `MTDataFilesProvider` + 独立 `classes2.dex`）
- 应用内被塞进与官方无关的工具（内存修改器、加速器、输入法）
- 资源表字符串数量暴涨（汉化）、开始菜单/脚本被改
- **单个官方同名可执行文件被替换** → 抽出来比 **导入表 + 编译器指纹 + 字符串集**：例 `wfm.exe` 官方 GCC 13.2 / 包内 GCC 15.2、导入表一致、无中文资源 = 同程序重编译（不是恶意改造）；若导入表多出网络/注入类 API 才是危险信号

**官方默认值 ≠ 篡改**：先把官方包拉下来验证，再下"被改了"的结论。例：`debuggable=true`、`targetSdk 28` 是那份官方包本来就有的（官方用 debug buildType 出包），误判会毁掉整份报告的可信度。

## 上游溯源（GitHub 直连常被挡）

本机沙箱内 `api.github.com` 常 403、`raw.githubusercontent.com` 常超时。可用替代：
- **jsdelivr CDN 读仓库原始文件**：`https://cdn.jsdelivr.net/gh/<user>/<repo>@<ref>/<path>`（读 build.gradle、AndroidManifest.xml、assets 里的 json 都行）
- **ghproxy 类代理读 Release 页/资产**：`https://ghproxy.net/https://github.com/.../releases/expanded_assets/<tag>`
- `gh` CLI 未装/未登录时不要卡住，立刻换上述路径

## 社区层（"全网资料"这一半不能省）

- B 站：视频信息 `api.bilibili.com/x/web-interface/view?bvid=`；评论 `x/v2/reply?type=1&oid=<aid>&sort=2`（**免登录可取**，评论里常有最高浓度的踩坑与答疑）；搜索接口需 wbi 签名，可自写或改走 WebSearch。
- **明确列出需要登录的**：CC/AI 字幕（`x/player/v2` 的 `need_login_subtitle`，含**口播里的确切参数**）、AI 视频总结（`conclusion/get`，返回 `-101`）、部分 opus 页（验证码）。**如实告知用户"这些要登录才能拿到，给我 cookie 我可以取"**，而不是写"查不到"。
- **AIGC 内容农场识别**：出现不存在的参数名（凭空造的 `XXX_CPU_CORES`）、整数化的漂亮帧数、无出处的"官方推荐"，一律不采信。可信度阶梯：官方源码/发布说明 > 当事人实测（有视频/日志）> 社区文档站（常滞后一两年）> 内容农场。
- **冷门/私人应用查不到是合法结论**，但必须交代你**搜过哪些关键词与渠道**（B站/社区论坛/酷安/知乎/Reddit/GitHub/包名反查），并区分"没搜到"与"不存在"。若确实存在需登录才能看的层（字幕/总结/评论区），列出来并说明"给我 cookie 可以取"。

## 并行分工模板

本地取证自己做（要判断），其余 3~4 个 agent 并行，每个都要**自包含**、指定**输出格式**、要求**标注来源与不确定处**：

| agent | 任务 | 关键约束 |
|---|---|---|
| 技术原理 | 架构分层 + 组件表 + 调用链 + 与同类方案对比 | 以官方源码为准；区分确证与推断 |
| 使用方法 | 安装 + 逐项设置 + 参数表 + 故障排查 | 区分官方文档与社区经验 |
| 社区口碑 | 中文社区实测（视频/图文/**评论区**）| 抽取可复现参数；列出需登录项 |
| 设备适配 | 用户具体机型/环境上的现状与坑 | 先核实设备型号，别假设 |

**agent 的结论必须自己复核承重项**：本次实测中 agent 说过"官方 rootfs 是 65MB / 会随包发布 50+ 触控配置"，前者的 zstd 体积算法有误、后者把"仓库里可下载的清单"当成了"APK 内置"。**用一行命令能验的，就不要转述。**

## 交付结构（报告）

1. 结论速览（一句话回答"这是什么/能不能用/要注意什么"）
2. **鉴定报告**（若用户给了包）：身份表 + 与官方逐项对比 + 改动清单 + 风险清单（分"已确证/社区传闻"）+ 建议
3. 技术原理：分层图 + 组件表（版本/上游/许可）+ 调用链 + 为什么快/慢的物理原因 + 同类方案对比
4. 使用方法：安装（含版本迷思澄清）+ 逐项设置表 + 参数/变量表 + 故障排查表
5. 用户设备/环境适配
6. 信息可信度分级 + 需登录受限资源清单
7. 资料索引 + 取证方法附录（命令可复现）

**证据标签全文统一**：`【本地实测】`/`【官方源码】`/`【社区实测】`/`【未核实】`。

## Common Mistakes

| 错误 | 后果 | 正解 |
|---|---|---|
| 把异常"解释掉"（"这是标准写法吧"） | 漏掉真问题或误报 | 追到定义处再下结论 |
| 没拉官方包就说"被篡改了" | 整份报告不可信 | 先 compare 再断言 |
| "本机没 java，所以签名没法验" | 白丢一条硬证据 | `apk_probe.py sign` 纯 Python |
| 只做二进制、不做社区 | 用户要的"使用方法"给不出 | 五层管线走完 |
| 把二手结论当事实转述 | 传谣 | 承重项自己跑一遍 |
| 报告只给结论不给标签 | 用户无法判断该信到什么程度 | 每条附来源与强度 |
| 中文写进 Windows 控制台乱码 | 白折腾 | 写文件再读，或 `--output` |
| 只看 JSON 声明的键就当资产存在 | 报告出错（本次踩过：`wincomponents.json` 声明了 `gta` 但没有 `gta.tzst`） | 对着实际文件清单核一遍 |

## 参考实例

Winlator 的完整落地（含本地取证、官方比对、整合包风险、设备适配、社区调研）见 skill `winlator-android-pc` 与 `I:\AI\files\winlator_研究报告.md`——那是一份按本管线产出的工作样例。
