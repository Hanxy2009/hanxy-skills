---
name: "davinci-resolve-automation"
description: "Automates DaVinci Resolve (connect, import media, timeline rough cut, multi-track PiP, CDL color grading, Fusion Text+ keyframe animation, MP4 render) via its Python scripting API. Invoke when the user asks to operate/control/script DaVinci Resolve or automate video editing, color grading, animation and export."
---

# DaVinci Resolve 自动化剪辑

通过 DaVinci Resolve 官方 Python 脚本 API 远程驱动**正在运行的** Resolve，完成素材导入、时间线粗剪（按帧截取/拼接）、多轨画中画、CDL 分段调色、Fusion 关键帧动画标题、标记、MP4 渲染导出的全流程自动化，并做参数与画面双重验证。

## 触发条件

- 用户要求"操作/控制达芬奇"、"用达芬奇剪视频"、"自动化视频剪辑/调色/动画/渲染导出"
- 用户提到 DaVinci Resolve 且涉及脚本、API、批处理、自动剪辑

## 前置检查（按顺序执行）

1. **Resolve 是否正在运行**：`Get-Process Resolve -ErrorAction SilentlyContinue`。未运行则启动 `<安装目录>\Resolve.exe`，等待工程管理器窗口出现（远程 API 无法自行拉起进程内服务）。启动后约 30-60s 才能连接。
2. **安装目录探测**（`fusionscript.dll` 所在处），按序尝试：
   - 本机实测在 `I:\AI\DaVinci Resolve`（非默认路径，必须设 RESOLVE_SCRIPT_LIB）
   - `C:\Program Files\Blackmagic Design\DaVinci Resolve`
3. **Python 版本匹配（最关键的坑）**：`fusionscript.dll` 与 Python ABI 锁定，版本不匹配直接崩溃（退出码 3221225477 / 0xC0000005），且无报错信息。Resolve 20/21 对应 **Python 3.12**。用 `py -0p` 列出已装解释器并选对版本（本机 `py -3.12` 默认可用）。所有脚本必须用该解释器运行。
4. **连接失败排查**：`scriptapp("Resolve")` 返回 None 时，检查 Resolve 偏好设置 → 系统 → 常规 → "外部脚本使用（External scripting using）" 是否为 "本地（Local）"。

## 连接模板（每个脚本的开头固定写法）

```python
import sys, os, time
sys.dont_write_bytecode = True            # 避免 import 时写 ProgramData __pycache__ 被权限拦截
sys.stdout.reconfigure(encoding="utf-8")  # 中文 Windows 控制台防乱码

RESOLVE_DIR = r"I:\AI\DaVinci Resolve"     # fusionscript.dll 所在目录
API_ROOT = r"C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting"
os.environ["RESOLVE_SCRIPT_LIB"] = os.path.join(RESOLVE_DIR, "fusionscript.dll")
os.environ.setdefault("RESOLVE_SCRIPT_API", API_ROOT)
sys.path.append(os.path.join(API_ROOT, "Modules"))

import DaVinciResolveScript as dvr        # 官方包装模块，含上面两个环境变量时必能导入
resolve = dvr.scriptapp("Resolve")        # 必须用 ABI 匹配的 Python 解释器运行
pm = resolve.GetProjectManager()
project = pm.LoadProject("项目名") or pm.CreateProject("项目名")
```

注意：安装目录若不在 `C:\Program Files`，`DaVinciResolveScript.py` 的默认回退路径会失效，**必须**设置 `RESOLVE_SCRIPT_LIB` 环境变量。

## 标准剪辑工作流

```python
# 1. 项目设置（时间线参数）
project.SetSetting("timelineFrameRate", "30")
project.SetSetting("timelineResolutionWidth", "1920")
project.SetSetting("timelineResolutionHeight", "1080")

# 2. 导入素材（幂等写法：先查媒体池再导入，避免重复）
mp = project.GetMediaPool()
clips = {c.GetName(): c for c in (mp.GetRootFolder().GetClipList() or [])}
if "a.mp4" not in clips:
    mp.ImportMedia([r"C:\path\a.mp4", r"C:\path\b.mp4"])
    clips = {c.GetName(): c for c in (mp.GetRootFolder().GetClipList() or [])}
clips["a.mp4"].SetClipColor("Blue")       # 颜色标签便于区分素材

# 3. 时间线粗剪：AppendToTimeline 用 startFrame/endFrame 按帧精确截取拼接
tl = mp.CreateEmptyTimeline("粗剪 v1")     # 先查同名时间线避免重复创建
project.SetCurrentTimeline(tl)
plan = [(clips["a.mp4"], 0, 120), (clips["a.mp4"], 240, 360), (clips["b.mp4"], 60, 135)]
for item, sf, ef in plan:
    mp.AppendToTimeline([{"mediaPoolItem": item, "startFrame": sf, "endFrame": ef}])
# ⚠️ endFrame 超出素材长度时会【静默插入整段】，截取前先核对素材帧数（GetClipProperty）

# 4. 时间线标记（帧号相对时间线起点）
tl.AddMarker(0, "Blue", "起点", "备注文字", 1)

# 5. 渲染导出（格式/编码建议先探测再设置）
project.SetCurrentRenderFormatAndCodec("MP4", "H264")   # 用 GetRenderFormats/GetRenderCodecs 探测
project.SetRenderSettings({"SelectAllFrames": True,
                           "TargetDir": r"<输出目录>", "CustomName": "成片名",
                           "ExportVideo": True, "ExportAudio": True})
project.DeleteAllRenderJobs()
if project.AddRenderJob():
    project.StartRendering()
    while project.IsRenderingInProgress():
        time.sleep(2)
pm.SaveProject()
```

## 进阶能力（2026-09-14 实测通过，渲染抽帧验证）

### 调色（Color 页 API）
```python
# CDL 分段调色：每个时间线片段独立，值是字符串，节点从 1 计
item.SetCDL({"NodeIndex": "1",
             "Slope": "1.15 1.00 0.85",   # RGB 斜率（暖色示例：R升B降）
             "Offset": "0.03 0.00 -0.02", # 偏移
             "Power": "1.00 1.00 1.00",   # 幂
             "Saturation": "1.20"})       # 饱和度
# ❌ 不可用：SetLiftRGB/SetGammaRGB/SetGainRGB/SetSaturation/SetContrast/SetTemperature（色轮，远程未实现）
# ❌ SetLUT(1,"Rec709") 返回 False——需项目 RefreshLUTList 后已发现的真实 LUT 路径
```
验证调色生效：ffmpeg 抽各段帧 → PIL 计算平均 RGB 与饱和度（暖色段 R/B 比 >1，冷色 <1，降饱和段饱和度骤降）。

### 多轨画中画（V2 轨叠加）
```python
tl.AddTrack("video")          # ⚠️ 必须先建轨道，否则 AppendToTimeline 返回 [None] 静默失败
mp.AppendToTimeline([{"mediaPoolItem": B, "startFrame": 0, "endFrame": 90,
                      "trackIndex": 2,
                      "recordFrame": tl.GetStartFrame() + 90}])  # ⚠️ recordFrame 是【绝对时间线帧】
pip = tl.GetItemListInTrack("video", 2)[0]
for k, v in [("ZoomX", 0.35), ("ZoomY", 0.35), ("Pan", 560.0), ("Tilt", -250.0), ("RotationAngle", 3.0)]:
    pip.SetProperty(k, v)     # Tilt 正值=向上；全键见 GetProperty()（含 Crop*/CompositeMode/FlipX 等）
```

### Fusion 关键帧动画（Text+ 标题，四步缺一不可）
```python
comp = item.AddFusionComp()                    # comp 自带 MediaIn1->MediaOut1 直通管线
text = comp.AddTool("TextPlus", -32768, -32768)
text.StyledText = "标题文字"                    # 属性赋值可用（失败再 SetInput）
text.SetInput("Font", "Microsoft YaHei")       # ⚠️ 中文必须设字体，默认字体渲染为方框

# ① 接线（⚠️ AddTool 只添加不接线，孤儿工具不渲染！）：
mrg = comp.AddTool("Merge", -32768, -32768)
mrg.Background = comp.FindToolByID("MediaIn")
mrg.Foreground = text
comp.FindToolByID("MediaOut").Input = mrg      # 多层叠加：Merge2(bg=Merge1, fg=TextB), MediaOut.Input=Merge2

# ② 关键帧：AddModifier 挂样条 → GetConnectedOutput().GetTool() 拿样条 → SetKeyFrames 批量写键
sp = text.AddModifier("Opacity1", "BezierSpline") or text.Opacity1.GetConnectedOutput().GetTool()
sp.SetKeyFrames({0.0: [0.0], 15.0: [1.0], 70.0: [1.0], 88.0: [0.0]}, True)  # True=替换全部键
text.AddModifier("Size", "BezierSpline")
text.Size.GetConnectedOutput().GetTool().SetKeyFrames({0.0: [0.03], 25.0: [0.07]}, True)
# 常用动画输入：Opacity1（着色元素1不透明度，淡入淡出）、Size（缩放）；GetInputList() 可枚举全部输入名
```

### 文字切换动画（StyledText 字符串样条写键不可靠的替代方案）
两个 TextPlus 交叠（同位置），各自 Opacity1 关键帧交替显隐，用 Merge2 链叠加：
`TextA显隐 {0:0, 15:1, 40:1, 45:0}`，`TextB显隐 {0:0, 40:0, 45:1, 87:1, 105:0}`。

## DaVinci skill 生态与分工（2026-09-15 整合，本 skill 为总入口）

本机装有三套 DaVinci skill，按下面的路由取用；冲突时以本 skill 的本机实测结论为准：

| 任务 | 用哪个 |
|---|---|
| 本机自动化脚本（剪辑/调色/画中画/动画/渲染） | **本 skill**（配方已实测直接可用） |
| 查 API 方法签名/返回值/常量 | `davinci-resolve-fusion/references/resolve-api.txt`（官方 README 全文，113KB） |
| Fusion .setting 宏 / 标题模板 / easing 手柄细节 / Fusion 类参考 | `davinci-resolve-fusion`（macro-authoring.md / animation.md / fusion-templates.md / fusion-manual/） |
| 剪屏幕录像成短集锦 | `davinci-resolve-cut-screen-recording`（含 auto_silence_cut.py） |
| 网课/摄像头画质调色 | `davinci-resolve-color-grade-webcam` |
| 播客/访谈音频清理（降噪/去哼声/闪避） | `davinci-resolve-audio-cleanup-podcast` |
| 标题/字幕条 | `davinci-resolve-titles-and-lower-thirds` |
| 多平台批量导出（16:9/方形/竖屏） | `davinci-resolve-export-multi-platform`（含 multi_platform_render.py） |
| 讲者主导的社交剪辑（语义切/B-roll/字幕） | `davinci-resolve-social-editor` |
| 素材文件夹批量出剪辑方案 | `social-video-folder-autocutter` |
| Resolve 安装配置 / 疑难排查 | `davinci-resolve-setup` / `davinci-resolve-troubleshooting` |

**跨 skill 注意**：ChaiWithJai 系列（上表第 4-11 行）脚本为 macOS 写法（`/Applications/.../fusionscript.so`、`python3`），Windows 本机运行必须改写为上表「连接模板」（`RESOLVE_DIR = I:\AI\DaVinci Resolve` + `py -3.12` + 设置 `RESOLVE_SCRIPT_LIB`）；其 Python 脚本的 API 调用思路可参考，任何效果判定仍按本 skill「渲染后验证」流程执行。

## 远程 API 已知限制（实测踩坑记录）

| 坑 | 说明 / 对策 |
|---|---|
| Python ABI 必须匹配 | 3.10 连接 21 版 DLL 直接崩溃（无报错）；用 `py -0p` 选 3.12 |
| `hasattr()` 返回值不可信 | 远程代理对象为所有文档方法生成属性，未实现的值是 None；必须 try/except 实测调用 |
| **样条括号写法静默无效** | `sp[帧]=值` 不报错但不写键（GetKeyFrames 只见假键）；必须用 `SetKeyFrames({帧:[值],...}, True)` |
| **AddTool 产生孤儿工具** | 新 comp 自带 MediaIn→MediaOut 直通管线；AddTool 的 Text+ 不接线就不渲染，必须手动 Merge 链（见上）|
| **默认字体无中文** | Text+ 默认字体中文渲染为方框；`SetInput("Font", "Microsoft YaHei")` |
| comp/工具只增难删 | `DeleteFusionCompByName` 返回 False、`comp.DeleteTool` 不可调用；污染后只能**新建时间线重排**；`SetStart/SetEnd/Delete` 同样不可用 |
| `GetToolList()` 计入修饰器 | 返回的"工具数"包含 BezierSpline 等 modifier，不是纯工具数 |
| 变速/转场不可用 | `SetProperty("Speed")` 返回 False；`AddTransition` 不可调用（多种名称均试） |
| V2 轨叠加前置条件 | 必须先 `tl.AddTrack("video")`；`recordFrame` 为绝对时间线帧（时间线起始 TC 常为 108000，相对帧 90 要传 108090） |
| endFrame 超长静默变整段 | 素材 112 帧却请求 60-150 → 插入整段 112 帧；先 `GetClipProperty` 核对时长 |
| Fusion comp 中 Transform 类输入 | 位置 Center 是 Point 类型，`comp.Path()` 远程下异常；改用 Size/Opacity 数值动画替代 |
| `GrabStill` 落盘不可靠 | 静帧进 Resolve 画廊而非指定路径；验证画面改用 ffmpeg 从成片抽帧 |
| `item.GetStart()` 含时间线 TC 偏移 | 返回值从时间线起始码算（常见 108000 帧=01:00:00）；算"片段在成片中的位置"必须减 `tl.GetStartFrame()`，否则 ffmpeg `-ss 3600s` 找不到帧 |
| **`VideoQuality` 远程只认 0** | SetRenderSettings 的 VideoQuality 传 int 码率或 "High" 均返回 False（文档有、远程未实现，2026-09-16 实测）；自动质量 1080p30 约 22Mbps 偏大。**交付瘦身策略**：Resolve 出自动质量母版 → `达芬奇混合调色.py shrink`（NVENC 压制）；MultiPassEncode/NetworkOptimization 可用 |
| **交付码率铁律：输出 ≤ 原视频** | 成片总码率不得大于源素材（含音频；实测 NVENC VBR 会超目标约 +1.7%）。用 `达芬奇混合调色.py shrink --src 母版 --out 交付 --limit <原视频码率kbps>`：目标=上限×97%−音频码率，编码后实测超限自动降目标重压（≤3 次），时长/码率双校验 |
| `SaveProject` 在 ProjectManager 上 | `project.SaveProject` 是 None（远程代理未实现方法=None），调用即 TypeError；必须 `resolve.GetProjectManager().SaveProject()` |
| **渲染时长护栏（必加）** | 渲染产物用 ffprobe 核对时长 vs 时间线预期（容差 5%）；曾因上游时间线只有 24 帧而"渲染成功"，产物 0.75s 且护栏必须连同上游一起校验才暴露 |
| `GetClipProperty("Duration")` 是 HH:MM:SS:FF | 手动换算总帧数易取错字段（末字段是"帧"）；整段追加就别传 startFrame/endFrame |
| 节点图 API（Resolve 21 实测可用） | `item.GetNodeGraph()` → Graph：`GetNumNodes/GetNodeLabel/GetLUT/GetToolsInNode/SetNodeEnabled`；**无 SetNodeLabel**（标签只能 GUI 打）；`GetCDL()` 新片段返回 None |
| **远程装 LUT（2026-09-23 s709 全链路验证）** | Windows 只扫 `C:\ProgramData\...\Support\LUT\`（**AppData 同名目录不被索引**）；SetLUT 相对路径**任何一级含空格必败**（`Film Looks`→False）；链路=`RefreshLUTList()`→`SetLUT(idx,"子目录/文件.cube")`→`GetLUT` 回读→**渲染抽帧对比**才算生效。验证脚本 `I:\AI\files\达芬奇LUT链路验证.py`；官方 Sony S-Log3→s709 LUT 直链藏在 sony-cinematography.com/luts 源码（zestyio CDN，curl 需带浏览器 UA 否则挂起） |
| 媒体池根目录混有时间线条目 | `GetRootFolder().GetClipList()` 会把时间线（如"粗剪 v1"）一并返回，Append 会成嵌套时间线；用 `GetClipProperty("File Path")` 非空过滤 |
| 精简版 ffmpeg 功能受限 | 无 ffprobe/show_entries/image2 muxer；抽帧用 `imageio_ffmpeg.get_ffmpeg_exe()` 给出的 exe，时长用 `ffmpeg -i` 解析 |
| `__pycache__` 写 ProgramData 被权限拦截 | 脚本开头 `sys.dont_write_bytecode = True` |
| 渲染前必须保存判断依据 | 远程 API 返回 True ≠ 生效；**最终判定一律以渲染后 ffmpeg 抽帧为准** |

## 渲染后验证（必做）

```powershell
# 参数核对：时长应 ≈ 时间线总帧数 / fps（精简版 ffmpeg 用 -i 解析 Duration）
<imageio_ffmpeg的exe> -i 成片.mp4
# 抽帧（字卡帧 + 正片帧 + 动画前后帧各一张，肉眼复核；必要处 PIL 裁剪放大）
<exe> -y -ss 2 -i 成片.mp4 -frames:v 1 预览_字卡.jpg
# 调色量化：PIL 计算各段平均 RGB / R-B 比 / 饱和度，确认分段差异显著
```

## 交付规范

- 成片 MP4、预览截图、可复用脚本 → 保存到用户工作区文件夹
- **输出总码率 ≤ 原视频码率（硬性）**：先 ffprobe 原视频 bit_rate，交付版用 shrink 子命令压制并实测复核
- 探测/调试脚本 → 放临时目录，不污染工作区
- 复用参考：`I:\AI\files\达芬奇进阶脚本.py`（进阶全流程）、`I:\AI\files\达芬奇自动剪辑脚本.py`（基础流程）、`I:\AI\files\达芬奇混合调色.py`（混合调色工作流模板：inspect 读节点结构 / apply 按角色语义写 CDL / verify 渲染抽帧量化判定，2026-09-15 实测 PASS）
- 脚本内部所有用户相关路径（安装目录、素材路径、输出目录）用占位符或运行时探测，不硬编码敏感信息

## 剪辑专业知识参考（2026-09-15 新增）

**做剪辑决策、给用户参数建议、判断某效果能否自动化之前，先查《达芬奇剪辑知识库》：`I:\AI\files\davinci_knowledge\达芬奇剪辑知识库.md`**——从《一小时上手达芬奇》23 集系统教程提炼：剪辑工作流纪律、快捷键语义、变速方法全集、调色（LUT/节点顺序铁律/CDL 能力边界决策规则）、音频（响度标准、压缩/EQ/降噪参数速查）、导出规范（码率与色彩空间标签），每项能力标注 A（API 可做）/B（需试验）/C（仅 GUI），并给出"用户 GUI 搭结构 + agent 按节点写 CDL/排时间线"的混合工作流范式。原始视频档案（23 集带时间戳转写+联系表）在 `I:\AI\files\video_understanding\dossiers\davinci\`。
