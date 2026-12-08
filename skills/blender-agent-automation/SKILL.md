---
name: blender-agent-automation
description: Agent 操控 Blender 的落地管线（Blender 5.2.2 LTS headless + Cycles OptiX）。涉及 3D 建模/渲染/教学 3D 素材生成、blender --background 脚本驱动、mcp-for-blender 时先读本 skill。
---

# Blender Agent 自动化管线（2026-09-28 实测落地）

## 环境（实测确认）

| 项 | 值 |
|---|---|
| Blender | **5.2.2 LTS** @ `I:\AI\Blender 5.2\blender.exe` |
| 自带 Python | **3.13.13**（`I:\AI\Blender 5.2\5.2\python\bin\python.exe`） |
| GPU 渲染 | Cycles + OptiX，RTX 3060 12GB，驱动 591.86 |
| 性能基线 | 512px / 32spp / denoise ≈ **1.6–3.6s**（首跑含 kernel 编译 3.65s，之后 ~1.6s） |
| 工作目录 | `I:\AI\files\blender_work`（runner + 模板脚本在此） |

## 标准调用方式（主线：脚本驱动，零 MCP）

```bash
cd <work-drive>:/AI/files/blender_work
python blender_run.py <script.py> --timeout 240
```

- `blender_run.py` 已封装：`--background --factory-startup`、`PYTHONIOENCODING=utf-8`、超时、错误提取、产物存在性检查。
- 业务脚本约定：`print("[RUNNER] key=value")` 输出关键信息，`[RUNNER] output=<png路径>` 行会被 runner 做产物校验。
- Agent 闭环模式：写脚本 → runner 跑 → **Read 渲染 PNG 直接看图** → 按图改脚本 → 复跑。三轮实测（v1 黑背景/AgX 洗色 → v2 过曝 → v3 成图）验证此闭环有效。

## 脚本模板（Blender 5.x 实测 API）

见 `I:\AI\files\blender_work\smoke_test_v2.py`（v3 版已含全部修正），关键点：

```python
bpy.ops.wm.read_factory_settings(use_empty=True)   # 干净场景
scene.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'; prefs.get_devices()
for d in prefs.devices: d.use = (d.type == 'OPTIX')
scene.cycles.device = 'GPU'; scene.cycles.samples = 32; scene.cycles.use_denoising = True
bpy.ops.render.render(write_still=True)
```

## 踩坑实录（全部实测）

1. **默认 world 渲染近全黑**：工厂空场景无背景，须自建 world + Background 节点给底色（或挂 HDRI）。
2. **AgX 洗色**：4.x+ 默认 view_transform='AgX'，饱和色会变粉彩；`scene.view_settings.view_transform = 'Standard'` 保饱和，但强光下易过曝——两者权衡，教学图常用 Standard + 适中灯光。
3. **AREA 灯能量尺度**：6m 距离下 2000W 过曝（Standard 变换），600W 恰好；宁小勿大再按图调。
4. **HIP 警告无害**：N 卡机器 stdout 出现 `HIPEW initialization failed` 是 AMD 库探测失败，忽略。
5. **headless 用 Cycles 别用 EEVEE**：Cycles 不需要 GL 上下文；EEVEE 在纯 background 下有 GL 风险。引擎名 5.0 起是 `'BLENDER_EEVEE'`（4.2-4.4 才是 `_NEXT` 后缀）。
6. **`--factory-startup` 必加**：跳过用户偏好，结果可复现。
7. **bpy wheel 与本机 Python 不匹配**：bpy 5.x wheel 要求 Py3.13，本机系统 Python 3.11.5 不匹配——pip bpy 路线放弃，官方 Blender `--background` 是唯一主线（自带 3.13 够用）。

## 备用路线：mcp-for-blender（未启用，需交互式创作时再配）

- 原理：Blender 插件内 socket server ↔ `uvx mcp-for-blender`（PyPI 包已由 blender-mcp 改名）。
- 配置：`~/.zcode/cli/config.json` → `mcp.servers` 加 `{"blender": {"type": "stdio", "command": "C:\\Users\\MSI\\.local\\bin\\uvx.exe", "args": ["mcp-for-blender"]}}`（uvx 绝对路径，npx.cmd 同款教训；uv 本机未装，先装 uv）。
- 启用：`uvx mcp-for-blender install-addon` → Blender 插件启用 → 视口 N 面板 Start MCP Server；只允许一个 MCP 客户端连接。
- 适合"所见即所得"交互迭代与资产库（PolyHaven/Sketchfab/Hyper3D）；批量生产走主线脚本驱动即可。

## 教学场景实证配方（2026-10-14 三场景三轮迭代验证）

示例脚本在 `I:\AI\files\blender_work\demos\`（demo_a_geometry / demo_b_optics / demo_c_molecule），产物：geometry_cube.png / optics_prism.png / molecule_ch4.png / molecule_turntable.mp4。

**示意图类输出（数学/物理图解）**：`Standard` 变换 + 低光（AREA 150W@4m + world strength 0.55）+ 半透明几何体（Principled Alpha 0.2-0.45）+ 黑线框描边（复制体挂 WIREFRAME 修改器，thickness 0.018）。**写实物体类**：`AgX` + 三点光（key:fill:rim=4:1:2，能量按 (dist/1.5)² 缩放，来自 blender-lighting 技能）。

**本轮新增坑（全部实测）**：
1. **`obj.copy()` 共享网格数据块**——给副本清材质会把原件材质一起清掉（立方体变黑），必须 `wf.data = cube.data.copy()` 后再动材质。
2. **Emission 节点 Color 输入要 4 分量 RGBA**，给 3 分量直接 ValueError。
3. **headless freestyle 不可靠**：`use_freestyle=True` 报 "strokes set empty" 且无线稿，线框描边用 Wireframe 修改器复制体替代。
4. **对称体相机陷阱**：甲烷四面体沿键方向看永远藏一个原子；规范摆位 = `base_q = Vector((1,1,1)).normalized().to_track_quat('Z','Y').inverted()` 立起一个键，相机再任意偏方位。turntable 绕世界 Z：`Quaternion((0,0,1), θ) @ base_q`。
5. **三棱镜 = 3 顶点圆柱**（`primitive_cylinder_add(vertices=3)` 转 X+90°）；光束管要与几何体相交（断开就穿帮）；RGB 扇形光束起点错开竖排，避免叠加区混成白光（strength ≤6）。
6. **动画定型管线**：PNG 序列（`filepath` 每帧改名 + `write_still`，24 帧 512px/24spp 约 40s）→ `ffmpeg -framerate 8 -i meth_%03d.png -c:v libx264 -pix_fmt yuv420p` 3s 循环 mp4。
7. **双光束发光管用圆柱 + Emission**（strength 6-15），注意 additive 叠加过曝。

**应用场景结论**：理科示意图（几何/光学/分子/机械）单图 2-6s、参数可复用；旋转展示动画 24 帧约 1 分钟含编码；配合 runner 看图迭代 2-3 轮可达教学插图质量。

## cc-blender-skill 套件桥接（2026-09-30 已装 14 个技能）

已从 `RobLe3/cc-blender-skill`（仓库克隆在 `I:\AI\cc-blender-skill`，验证于 Blender 5.1.1）安装核心 14 技能：text-to-blender（编排器）、blender-skill-harmonizer、quality-refinement-autoloop、modeling/materials/lighting/cameras/rendering/animation/export/uv-texturing/pro-workflow、atlas-uv-fitting、closed-surface-uv-coverage。

**执行通道适配（关键）**：这些技能假设 blender-mcp 在 9876 端口（工具名 `mcp__blender__execute_blender_code` 等）。本机未启用该 MCP，按以下映射替代：
- `execute_blender_code(code)` → 把 code 写入临时 .py（头部加 OptiX/渲染配置模板），`python blender_run.py tmp.py` 执行。**注意技能说"每次调用是全新命名空间，只有 bpy 预导入"——runner 模式同理，脚本须自行 import math/bmesh/numpy。**
- `get_scene_info` / `get_object_info` → 临时脚本里 `print` 场景/对象信息，从 runner 输出读。
- `get_viewport_screenshot` → 低采样（16spp/512px）渲染 PNG + Read 看图。
- 技能内"Reset world / 真实尺寸查询 / 引擎决策树"等配方知识直接照用，与执行通道无关。

**何时真上 MCP**：需要数十轮连续小修改的实时迭代时再配（uv + mcp-for-blender，见上文备用路线），批量生产一律走 runner。

**补装特化技能**（参考图重建类 16 个，需 opencv/numpy/scipy，装前先给 Blender 自带 Python 装依赖）：
```bash
cd /i/AI/cc-blender-skill/plugin/skills && for k in reference-to-3d wireframe-to-3d contour-to-mesh multiview-fit-loop mascot-logo-reconstruction; do cp -r "$k" "C:/Users/MSI/.zcode/skills/$k"; done
```

## 相关

- 可行性调研报告：`I:\AI\files\blender_agent_方案调研.md`
- 记忆：blender-agent-plan
