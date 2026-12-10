---
name: warfront-testlab
description: 战争风云（Warfront）的无头浏览器测试基建：Testlab daemon、冒烟/回归脚本矩阵（s1 21 项、verify-r* 系列）、截图审计、移动端预览与错误计数口径。改渲染/动画/UI 前后跑回归、部署前验收时使用。
---

# Testlab 速查（移动端 / 无头 / 错误统计 / MCP）

> 完整说明：`~/.zcode/workspace/default/warfront/testlab/README.md`。
> 操作 skill：[[warfront-testlab]]。

## 1. 启动与自检

```bash
cd ~/.zcode/workspace/default/warfront/testlab
node lab.mjs doctor
node lab.mjs launch                # 默认 v5.0 + Pixel 7 + Firefox + 渲染
node lab.mjs start --mode single
```

- daemon 常驻；首次命令自动启动。改 `lib/*.mjs` 后必须 `stop` 再 `launch`（Node 模块缓存）。
- 状态文件 `.lab/daemon.json`；日志 `.lab/daemon.log`。
- 本机 PRoot 上 Chromium 会在 `newPage` 崩溃；自动选 Firefox。普通 Linux 会优先 Chromium（若可用）。

## 2. 设备与手势

```bash
node lab.mjs launch --profile pixel7|xiaomi13|iphone13|landscape|tablet|desktop
node lab.mjs tap 206 450
node lab.mjs tap-selector '#pauseBtn'
node lab.mjs swipe 320 520 120 520 --steps 16 --duration-ms 400
node lab.mjs pinch 206 450 --from 100 --to 240
node lab.mjs longpress 206 450 --duration-ms 800
```

- 点按：Playwright/Juggler 真实触摸；失败回退 DOM click。
- 滑动/捏合：Firefox 用 `PointerEvent` 合成（`isTrusted=false`，已装 pointer capture 垫片）；Chromium 用 CDP 真触摸。
- 合成单指滑动必须给“单指两帧”（`[[p0],[p1]]`）；如果把起点终点放进同一帧，游戏会当成双指捏合——测试台已修复，自己写脚本时注意。
- 相机结果：`camBefore/camAfter/cameraDelta/cameraChanged`；捏合 `zoomDelta/zoomChanged`。

## 3. 画面

```bash
node lab.mjs shot 名称 [--full-page]
node lab.mjs record 名称 --fps 3 --duration-ms 3000
node lab.mjs shots
```

- `shot` 返回 `canvas: {mean, sd, unique, darkRatio, nonBlank}`；`nonBlank` 是回归断言用。
- 无头模式 `canvasStats` 标 `skipped`，截图必空；要画面用渲染模式。
- 录帧实际帧率受截图耗时限制（ARM 上约 300–500ms/张）；3–5fps 足够看趋势。高度奇数会自动 `scale=trunc(iw/2)*2:trunc(ih/2)*2` 再编码。

## 4. 无头 RW

```bash
node lab.mjs launch --game-headless
node lab.mjs start --mode spectate --map m1 --size m --rule normal --ai 4
node lab.mjs sim 120 --speed 16
node lab.mjs rw 'RW.snapshot(0)'
node lab.mjs rw 'RW.auditGround()'
node lab.mjs rw 'RW.combatStats()'
node lab.mjs rw 'RW.builders(0)'
node lab.mjs rw 'RW.army(0)'
node lab.mjs rw 'RW.unitStates().slice(0,20)'
```

- `sim` 结束后默认暂停；`--no-pause` 保持运行。
- 16× 下 45 游戏秒约 2–3 秒墙钟，75 秒约 6 秒；性能用 `advancedSec/wallMs`。
- 无头模式没有渲染，`fps` 为空；`browserRafFps` 只是浏览器 rAF，不代表游戏速度。
- `start` 无头时用 `RW.setMap/setMapSize/setGameModeRule/setAIConfig` 配置；v4.8.17 没有这些接口会跳过。

## 5. 场景

```bash
node lab.mjs run scenarios/smoke.json
node lab.mjs run scenarios/touch-gestures.json
node lab.mjs run scenarios/headless-ai.json
node lab.mjs run 自定义.json [--close] [--keep]
```

- 场景默认新开干净会话（顶层 `game/profile/gameHeadless` 决定）。
- `--keep` 复用当前会话（模式需一致）。
- 步骤/断言语法见 README §5；失败自动截图，报告在 `artifacts/<session>/scenario-*.json/md`。
- 末尾默认断言：无新增 pageerror / console.error；`allowPageErrors/allowConsoleErrors` 可放宽。

## 6. 错误统计口径

- 来源：pageerror / console.error / console.warn / requestfailed / crash / 页面内 error & unhandledrejection。
- 双通道重复（Playwright + 页面钩子）按 **1.2s + 指纹** 去重；指纹=`source|level|归一化消息`。
- `total` 与 `bySource/byLevel` 口径一致（= 计入事件的 count 之和）。
- 原始事件 `errors.ndjson`；聚合 `report.json.errors`。
- 默认忽略 favicon、eruda 资源、Firefox “Layout was forced…” 噪声。

## 7. 看板 / MCP

- `launch` 返回 `dashboard` URL；SSE 实时推送 `stats/action/shot/assertion/session/closed/report`。
- 看板显示：最新画面、FPS、游戏时间、错误数/速率、错误分类条、错误表、操作时间线、Agent 速查。
- MCP：`node mcp.mjs`（stdio JSON-RPC，19 个工具）。工具顺序：`rwlab_launch` → `rwlab_start` → 手势/截图 → `rwlab_errors`/`rwlab_state` → `rwlab_report`。

## 8. 故障

| 现象 | 处理 |
|---|---|
| Chromium Target crashed | `--browser firefox` / `auto` |
| 无头截图全黑 | 正常；用渲染模式 |
| 开局很慢 | 默认 DOM click；仍慢看 `start` 步骤耗时/设备负载 |
| 手势无效 | 先 `state` 看 `cam`；确认是单指两帧；暂停遮罩会挡手势，用 `freeze` |
| 报错重复 | 已去重；自定义注入时注意 message 一致 |
| daemon 跑旧代码 | `stop` → `launch` |
| 录帧失败 | 查 ffmpeg；奇数高度已处理；看 `encodeError` |
| 场景路径找不到 | `game` 相对 testlab 或项目根都支持；绝对路径最稳 |

## 9. 玩家反馈驱动复检（2026-12-07 固化，R37-A/B 实证）

**铁律：玩家报的问题 = agent 多轮测试的盲区。** 收到任何玩家反馈，四步走完才算处理完：
1. **根因链定位到行号**（不许停在"复现了"）；
2. **反思为何复检没检出**，并把答案写进账本——头号成因是**脚本走的代码路径与玩家不同**；
3. **同类问题主动清扫**（下面三类扫描），一次把同族隐患全找出来；
4. **玩家路径复查**（真实 UI 点击链，不是内部函数直调）。

### 9.1 两个实证案例（盲区成因模板）
- **R37-A 高级研究站死锁**：科技树主 UI `v510RenderTechTree` 只渲染**硬编码** `V510_TECH_LINES` 的 6 条线，
  而 `advLabTech` 不在任何一条线里 → 玩家在研究站永远看不到该研究项，升级按钮却要求先研究它 = 永久死锁。
  **回归为什么全绿**：批量多选面板走 `for(var k in TECH)`，那里看得见 → 脚本恰好走了能看见的那条路径。
  ⇒ **通用检查法**：任何"列表/菜单/面板"类 UI，只要存在 ≥2 条渲染路径，必须逐条比对**可见项集合**
  （写死清单 vs 遍历全集），差集非空即为潜在死锁。
- **R37-B 音乐切换点击无反馈**：`RWMUSIC.pick()` 内部 `play()` 在音乐总开关关闭/曲目未加载时**静默 `return false`**，
  chip 处理器不看返回值也不提示；且 `pick` 先置 `R28_MUSLOCK.lock=true`，播放失败时高亮仍落在未播放的曲目上
  → 玩家看到"点了没反应/还选错了"。⇒ **通用检查法**：见 9.2 的 C 类清扫。

### 9.2 三类静态清扫（脚本 `v5/cloud/v520/patches/sweep_r37_deadgate.py`，可复用）
| 类 | 定义 | 判据 | R37 结果 |
|---|---|---|---|
| A 死锁门控 | `tech:'X'` / `built:'Y'` / `hasTech(..,'X')` / `hasBuilding(..,'Y')` 的目标在**可达 UI** 里拿不到 | 门控目标集合 − 科技树/建造表可见集合 = ∅ | 仅 `advLabTech` 一例（已修） |
| B 死控件 | DOM 有按钮但无任何 JS 引用 | **必须用全文 token 计数 ≤1**（只数 `id="x"` 会把委托监听全误报：R37 首扫 42 个疑似，精化后 **0 个真死**） | 0 |
| C 静默失败 | 点击/change 处理器的调用链里有 `return false` / 提前 `return`，而调用方**不检查返回值也不给反馈** | 逐处理器枚举 | 音乐已修；**其余面板未清扫**（音频外的工坊/设置/指挥官工具条/地图编辑器待做） |

### 9.3 玩家路径复查的硬要求
- 只准**真实 UI 点击链**：`tapSelector` + CDP trusted events（`twoTouch/swipe/longpress`），禁 `dispatchEvent`；
- 断言必须含**可见反馈**三选二：toast 文本、元素高亮/选中态变化、DOM 结构变化（新增节点/文案改变）；
- 内部桥（`RW.*`/`__V501.*`）只用于**造前置条件**（造兵/给钱/建建筑），不得替代玩家操作路径；
- 用内部桥造的条件必须在报告里标注「仪器证据」。

### 9.4 复检盲区登记（每次复检后追加，持续更新本节）
- 2026-12-07 R37：多渲染路径口径不一致（A 类）；静默 false + 调用方不检查（C 类）；
  委托监听导致死控件误报（B 类判据必须用全文 token 计数）。
