---
name: cad-pcb-agent-pipeline
description: 本机 agent 端到端出三维模型与 PCB 的管线与坑表（FreeCAD 1.1.4 便携 + KiCad 9.0.9 + OpenSCAD + easyeda2kicad 立创件库，全部免管理员部署于 I:\AI）。凡涉及 3D 打印件/结构件/外壳建模、PCB 原理图/布板/嘉立创打样交付、无原理图全脚本自动布板(design.py→建板→布线→DRC→Gerber)的任务，动手前先调本 skill；2026-10-25 全链实测 91 元件板一次成功
---

# CAD/PCB Agent 管线（2026-10-18 全链路冒烟通过）

## 软件位置（全部免管理员）

| 软件 | 版本 | 无头入口 | 部署方式 |
|---|---|---|---|
| FreeCAD | 1.1.4 | `I:\AI\FreeCAD\FreeCAD_1.1.4-Windows-x86_64-py311\FreeCADCmd.exe`（GUI 同目录 FreeCAD.exe） | 官方便携 .7z + 7zr 解压 |
| KiCad | 9.0.9 | `I:\AI\KiCad\9.0\bin\kicad-cli.exe`（GUI kicad.exe） | NSIS `/S /D=I:\AI\KiCad` **实测非管理员可静默装**；标准库 155 个 .pretty 在 `9.0\share\kicad\footprints` |
| OpenSCAD | 2021.01 | `I:\AI\OpenSCAD\openscad-2021.01\openscad.exe` | 官方 zip |
| EDA venv | py3.11 | `I:\AI\eda-tools\venv\Scripts\`（easyeda2kicad / trimesh / numpy） | pip 走 TUNA |
| 7zr | — | `I:\AI\tools\7zr.exe` | 官方单文件解压器 |

下载通道：GitHub 资产一律 `https://gh-proxy.com/https://github.com/...`；KiCad 走 `mirrors.tuna.tsinghua.edu.cn/kicad`；pip 走 TUNA。FreeCAD release 有官方便携 `*-py311.7z`（附 SHA256.txt，下载后必验）。

参考文档：`I:\AI\eda-tools\kicad-happy\`（含 EMC 预合规、SPICE 集成等 md 文档）。

## 流程 A：三维建模（外壳/结构/治具）

1. **选型**：精确结构件、需 STEP 交付加工 → FreeCAD 脚本；快速概念件/简单 CSG → OpenSCAD（纯代码）。
2. **FreeCAD 无头模板**（实测出件）：
   ```python
   import FreeCAD as App, Part, Mesh
   doc = App.newDocument("p")
   box = doc.addObject("Part::Box", "Box")
   box.Length, box.Width, box.Height = 40.0, 20.0, 10.0
   doc.recompute()
   Part.export([box], r"I:\out\part.step")   # STEP 给加工/装配
   Mesh.export([box], r"I:\out\part.stl")    # STL 给 3D 打印
   print("FC_OK", box.Shape.Volume)
   ```
   运行：`FreeCADCmd.exe script.py`；stdout 混日志，用自定义标记（FC_OK）grep 判成败。量纲 mm。
3. **FreeCAD API 细节** → skill `freecad-scripts`（github/awesome-copilot，1.2K 装，已装本机）。
4. **验收闭环**：STL → Blender 无头渲染 PNG 看图（skill `blender-agent-automation`，Blender 5.2 在 `I:\AI\Blender 5.2`）；或 venv 里 trimesh 查 bbox/体积/水密性。LLM 无自评能力，**必须落盘出图复核**。

## 流程 B：PCB（KiCad → 嘉立创）

1. **元件库**：立创编号直拉 → `easyeda2kicad --lcsc_id C6186 --full --output mylib`（⚠️ 参数是 `--lcsc_id` 不是 `--part`；`--full` 才带 3D 模型；产出 mylib.kicad_sym / mylib.pretty / mylib.3dshapes 含 STEP+WRL）。实测拉过 C6186（AMS1117-3.3）。
2. **工程文件**：KiCad 文件是 s-expression 文本，agent 可直接读写；建项目抄模板或手写 .kicad_pro/.kicad_sch/.kicad_pcb。
3. **校验**：`kicad-cli sch erc xxx.kicad_sch`、`kicad-cli pcb drc xxx.kicad_pcb`。
4. **预览**：`kicad-cli fp export svg <lib.pretty> --fp <封装名> -o outdir`——⚠️ INPUT_DIR 是 **.pretty 库目录**，单 .kicad_mod 文件会报"封装库不存在"；`kicad-cli pcb export svg/pdf` 出整板图。
5. **打样交付**：`kicad-cli pcb export gerbers` + **`pcb export drill`（KiCad 9 已把钻孔拆成独立子命令，`--generate-drill-files` 参数已不存在）** + `pcb export pos`（CPL）+ `sch export bom` → 嘉立创下单（2 层板每月 2 次免费打样；SMT 物料/钢网/定价口径见 skill `jlcpcb`）。KiCad 9 的 `pcb export step` 无 `--no-dnp-footprints`；`pdf` 必须显式 `-l` 层列表。
6. **设计审查** → skill `kicad`（aklofas/kicad-happy，981 装：原理图/PCB/Gerber 审查、DFM、电源树）。
7. ⚠️ **历史教训**（[[ai-pcb-closedloop-research]]）：tscircuit 路线存在"假成功退出码"——产物必须落盘并复核后才算数。

## 流程 C：全脚本自动布板（2026-10-25 AquaCtrl-3in1 板全链实测通过）

无原理图、直接从「设计数据单一事实源」脚本生成整板：`design.py`(网表+坐标) → `build_board.py`(pcbnew 建板) → `check_design.py`(电气门禁) → `check_geometry.py`(碰撞门禁) → `append_zones.py`(文本注入铺铜) → FreeRouting(DSN/SES) → `import_ses.py`(回导) → 缝合/填充 → DRC → Gerber。全脚本在 `I:\AI\files\aquarium_pcb\scripts\` 可整体复用。

**推荐管线分工**（社区 2026 共识 + 本机实测）：
- 建板/改板：**文件级 s-expression 文本操作优先**（kicad-skip 库或直接正则），pcbnew SWIG 只用于读取与导出——SWIG 官方已废弃（KiCad 11 移除），ZONE 构造等冷路径有段错误；
- 布线：FreeRouting DSN/SES 往返；
- 导出/DRC/渲染：一律 kicad-cli（稳定无头）；
- 连通性终判：**ratsnest 飞线总数 = 0**（比 DRC unconnected 计数可靠，后者有填充分片记账假阳性）。

## 坑表（全部 2026-10-18 实测）

- **本机非管理员**：CAD/EDA 装机 portable .zip/.7z 优先；NSIS 安装器试 `/S /D=目标目录`（KiCad 9 OK；/D 必须是最后一个参数且不加引号）。
- **Git Bash 吃反斜杠**：7-Zip 的 `-o` 参数必须加引号用正斜杠（`-o"Z:/path"`）。本次 `-oI:\AI\FreeCAD` 被转义成 `-oI:AIFreeCAD`，2.3GB 解压进了 CWD（I:\AI\files），靠 `mv` 抢救。
- **kicad-cli 输出随系统 locale 汉化**（如"封装库不存在或无法访问"），脚本里 grep 错误关键词别写死英文。
- **npx skills add -g 对 ZCode 报错** "PromptScript does not support global skill installation"——skill 安装走 git clone（gh-proxy）+ 拷贝到 `C:\Users\MSI\.zcode\skills\<name>\`，frontmatter 保留 name/description 即可（本 skill 与 kicad/jlcpcb/freecad-scripts 均如此装入）。
- winget 存在但机器级包会触发 UAC，非交互 shell 下不可用。

## 坑表 B：pcbnew 脚本自动布板（2026-10-25 实测，AquaCtrl 板 6 轮迭代全踩）

**SWIG 绑定类**（官方已宣布废弃，KiCad 11 移除；能文本操作就别走 SWIG）：
- `pcbnew.ZONE(board)` **构造即段错误**（含 Add 后再操作也一样）——铺铜区走「板文件文本注入 zone s 表达式」路线（见下）；社区同类：KiKit 生成的板段错误有 GitLab #17230 官方 issue。
- `NETINFO_LIST.GetNetItem(name)` 返回 **SwigPyObject 裸指针**，`SetNet(它)` 静默失效（后续 DRC 显示 `<no net>`）——**正解 `board.FindNet(name)`**（返回已包装 NETINFO_ITEM）；社区同款报错见 KiCad 论坛 67507。
- `NETINFO_LIST` 不可直接迭代；遍历网络用 `board.GetNetInfo().NetsByName().items()`（键要 `str()`）。
- **迭代 `GetTracks()` 中 `Remove` 必崩**（SWIG 迭代器失效/句柄损坏，同一进程后续 LoadBoard 也坏）——删除/修改一律「每阶段独立 python 进程 + LoadBoard→改→SaveBoard」。
- `ZONE.GetFilledPolysList()` **必须带 layer 参数**；`FOOTPRINT` 无 `FindPadByName`（是 `FindPadByNumber`；遍历 `fp.Pads()` 对比 `pad.GetName()`）；PCB_TEXT 是 `SetTextThickness`；庭院层常量是 `F_CrtYd`。
- `GetBoundingBox` 含丝印文本与 3D 注记，**做碰撞检测失真**（ESP32 庭院被膨胀成 48×41mm）——用 pad 矩形 + 手工「塑料本体表」（XH 插壳过壳比针排长 ~3mm）双查。
- 官方封装庭院是 **T 形**（上端大矩形是天线净空保留区不是本体），courtyards_overlap DRC 假阳性高发——碰撞检查只用 pad+本体表，DRC 庭院违规逐条人工判。

**板文件文本类**（`.kicad_pcb` 文件文本=十进制 mm 小数，pcbnew API=nm 整数，双轨别混）：
- **文本注入 zone 坐标写 nm = 铺铜飞到 4.5 公里外**（fill 返回 True 但 filled_polygon=0 即此症状）。文件文本里 `(xy 4.5 4.5)` 就是 mm。
- 根级 zone 正确形状：`(zone (net N) (net_name "GND") (layer F.Cu) ... (connect_pads yes (clearance 0)) (fill yes ...) (polygon (pts ...)))`；**`connect_pads (clearance 0.4)` 会把同网络焊盘挖出 0.4mm 环→焊盘成孤岛被清→DRC unconnected**，实连必须 `clearance 0`。KiCad 9 板格式不认 `(island_removal_mode 2)`/`(min_island_area …)` 手写字段（加载即失败）。
- 注入位置=文件末尾最后一个 `)` 之前；**剥离旧 zone 时缩进要兼容空格和 TAB**（KiCad 保存的 zone 是 TAB 缩进，自己注入的可能是空格）。
- 手写 `.kicad_pcb` 建板：`(net N "name")` 声明 + 焊盘 `SetNet`；网络类 API（`GetNetClasses` map）在 KiCad 9 SWIG 上只读不可写——**电源线宽改走 DSN 文本注入 `(class PWR12 …(rule (width 800)))`**。

**FreeRouting 类**（下载走 gh-proxy）：
- **版本矩阵**：v2.5.0/v2.2.4 需 Java 25（class 69）；v2.1.0 可启动但**保存 SES 无限挂起**；v2.0.1 同样挂保存；**v1.9.0（5MB 经典 jar）在 Java 21 下全链稳定**——本机选型 `tools/fr-1.9.0.jar`。v2.5.0 另有 GraalVM 原生可执行文件（免 Java，可作替代）。
- CLI 参数：`-de in.dsn -do out.ses -mp 40 -mt 1`；**`-mp` 是最大轮数不是线程**（浅搜 1 轮会剩 30-80 未布通，深搜 40 轮基本 100% 布通）；**`-mt 1` 必加**（多线程优化官方警告会产生间距违规，issue #399/#445）。
- **DSN 补丁三件套**：① 删导出产生的坏 `(plane GND (polygon …2.14748e+06…))` 行（INT_MAX 坐标垃圾）；② 默认 `(width 200)`→250；③ 把 GND 网络整块删掉交给铺铜（GND 参与迷宫布线会拖慢且大平面无意义），电源网注入 `(class PWR12 … (rule (width 800)))`。
- **含既有布线的 DSN 再保存 SES 会 NPE**（v1.9.0 `packages is null`）——回导后补线不要走「二次 FreeRouting」，直接 pcbnew 加走线段。
- DSN 单位是 **µm**（resolution um 10），类线宽 800=0.8mm。
- 社区关键坑（tinycomputers 实战）：**DSN 的 design rules 必须写进 `(structure)` 节**，否则布线器静默用默认规则。

**缝合过孔/铺铜类**：
- 盲打缝合孔会**撞信号线且 SetNet 挂错网络名**（短路+hole_clearance 双违规）——必须「采样点在顶/底铺铜 Contains 双真 + 距走线 ≥半宽+0.55 + 距焊盘 ≥半径+0.55 + 距既有过孔 ≥0.95 + 避天线区」；KiCad 无内置缝合（官方 work item #2082 未实现），插件参考 weirdgyn/viastitching。
- 智能缝合后仍要删「违反孔距的孔」——DRC hole_clearance 报哪对删哪个。
- 判断假阳性：** ratsnest 飞线=0 + 剩余 unconnected 全是「填充区↔填充区」对** → 填充分片记账假阳性，可豁免；真焊盘 unconnected 一个都不能放。
- 天线禁铜区宁大勿小：模组上方 y<13.5 留白，铺铜多边形做缺口（带缺口全板形比半板形好——碎岛少）。
- GND 焊盘连不上铜时：via-in-pad（GND 散热脚标准做法）+ connect_pads clearance 0。

**门禁清单（社区共识+本机版）**：电气规则检查(自研 check_design.py 56 条) → 引脚映射对库核实（WROOM-32E≠WROOM-32 编号！提取脚本 `extract_pinmap.py`）→ 布局 pad+本体碰撞 → FreeRouting 深搜布线 → SES 回导 → 智能缝合 → 铺铜 → DRC 真违规清零 → **ratsnest=0** → SVG/PNG 渲染目检 → Gerber。渲染目检必做：vision MCP 有配额限制（429 每周清零），兜底用 Read 直接看 PNG。

## 本机 skill 分工

| skill | 管什么 |
|---|---|
| `cad-pcb-agent-pipeline`（本 skill） | 本机路径、部署、流程编排、下载通道、坑表 |
| `freecad-scripts` | FreeCAD Python API 手册级用法 |
| `kicad` | KiCad 项目分析/审查/DFM |
| `jlcpcb` | 嘉立创 SMT 物料、BOM/CPL 格式、官方 API |
| `blender-agent-automation` | STL/STEP 渲染验收出图 |
