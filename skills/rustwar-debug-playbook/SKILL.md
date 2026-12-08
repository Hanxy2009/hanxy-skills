# 行为调试 Playbook（症状 → 根因 → 修复）

> 原则：先取证，后改代码；先区分根因类别，再动手。观感问题（“AI 不修”“海军不动”）至少要看 2–3 局/多个时间点。

## 1. 排查顺序

1. **复现**：固定地图/模式/难度/AI 数；记录游戏时间与墙钟。
2. **看经济/兵力/建筑**：`RW.snapshot(0)`、`RW.builders(0)`、`RW.army(0)`、`RW.unitStates()`。
   - 没钱 → 矿/工兵/交付问题。
   - 有钱不出兵 → 生产/工厂/上限/受袭抑制。
   - 有兵不动 → 寻路/任务/流场/目标。
3. **看任务轨迹**：谁有 `buildTarget/repairTarget/attackTarget/moveTo/path/flow`；卡死计时 `stuck`。
4. **加探针**：不确定就加 `window.__xxx`（测完删除）或走 `RW` 桥；探针引用的变量必须在执行点已赋值，否则被 try/catch 吞掉变成“数组恒空”。
5. **改逻辑**：职责类分支必须排最先；任何 `return` 都要想清楚会不会在持续状态下饿死后续系统。
6. **对照**：同规格基线局 vs 修复局；比例/极值/分布。

## 2. 根因档案（按症状）

| 症状 | 真凶 | 修复 |
|---|---|---|
| AI 不修建筑 / 工兵被占用 | 前线僵局撤-派死循环：超时撤单→顺路秒派→计时重置；无在途超时；工兵全在矿 | `avoidTgt` 双向闭环；净进展刷新超时；在途按距超时；关键建筑可抽矿工；上限 1→2 |
| 海军原地不动 | 陆上目标海路 A* 必败且无兜底 | 岸线接近点贴岸炮击；弃单冷却；贴岸 20s 无法交战弃单；无目标水域巡逻 |
| 工兵站建筑旁不动手 | 顺路修理只认 AI 派单与玩家手点 | `idleBuilderAutoRepair`（含玩家） |
| 工程车贴墙空撞 | `updateUnit` 的 moveTo/path 追随分支先于职责分支且 return——带残留移动指令的工兵永远进不了建造/修理 | 指派即清指令 + 到岗废弃陈旧指令（双层） |
| 手机菜单滚不动 | flex 居中 + overflow 顶部溢出不可达 | column + flex-start + `margin:auto 0` 安全居中 |
| 回放画面抖 | 暂停态每帧仍施加随机偏移 + 关键帧硬切 | 暂停不偏移 + 下一帧喂插值引擎 |
| 倍速后期卡死 | 每格逐建筑扫描 | `navClear` O(1) + `bldGrid` + 帧预算护栏 |
| 快照视角回中 | 服务器 cam 混入存档 | 快照剥离 cam |
| 跨海峡卡死 | A* 到岸即止无重规划 | `regionOf` 判跨域 → `planSeaLift` 自动海运 |
| 出生点落水 / HQ 建在水上 | 随机放点兜底不查地形 | 任何随机点吸附最近陆地；同域约束 |
| 工兵 240s 站桩 | `setUnitPath` 失败不设 moveTo；通用恢复条件没纳入 buildTarget | 恢复条件纳入任务字段；在岗距离判定排除；应急投送/紧急行军 |
| 水陆蹦床 | `separate()` 推挤不查地形，岸边被推进海 | 位移后校验落点；防线/撤退点用 `findNearestLandInRegion` |
| 采矿死亡螺旋 | 矿枯竭→工兵被工地吸走→矿再生无人回→经济只剩被动 | `aiRebalanceMiners` 从非关键工地抽车回矿 |
| 无头长测几乎停摆 | 后台嵌套 setTimeout 被钳制到 1–5s/次 | MessageChannel 宏任务驱动（v4.8.4） |
| 载入后选中丢失 | `loadGameData` 会 `selection=[]` | 联机快照按 id 重挂（v4.8.17） |
| v5 m6/m7/m12 极慢 | 黑嶂/岩浆让 A* 重算风暴（300s/180 游戏秒） | 缓存/连通域/寻路降级；性能专项看实时因子 |
| v5 AI 只用一个厂 | 生产只看单厂 | 多厂并行（v5 已修） |

## 3. v5 专项排查

- **科技/建筑锁**：`RW.buildUnlock(type)` 返回 `{ok,code}`；`code=locked/need-build`。先查科技树，不要误判为“AI 不造”。
- **模式规则**：`RW.modeRule()` / `RW.modeList()`；不同模式科技满/零、经济倍率、单位上限、初始资金不同。测试前显式 `RW.setGameModeRule(id)`。
- **黑嶂/岩浆**：`RW.terrainAt(x,y)` 返回 0/1/2/3；`RW.enterable(type,cx,cy)`；陆军/海军/建筑不可入岩浆；黑嶂一切不可入/不可建、炮弹消散；`RW.auditGround()` 会把岩浆/黑嶂也判违章。
- **隐身/黑嶂**：`RW.isVisibleTo(id,pid)`；自动索敌看不到隐身战机/黑嶂内目标；点选也受影响。
- **研究队列**：`RW.researchQueue(pid)`、`RW.techState(pid)`；独立队列/取消/前置链。
- **多厂/批量**：`RW.selectSameBuildings(type)`、`RW.queueBatch(type)`、`RW.researchBatch(key)`；资金不足会跳过。
- **性能**：用 `sim` 的 `wallMs / advancedSec` 算实时因子；m6/m7/m12 单独跑；不要用“没报错”当性能通过。

## 4. 探针与断言速查（无头）

```js
RW.getTime(); RW.setSpeed(16); RW.setPaused(true/false)
RW.snapshot(0)                    // 玩家/我方/敌方紧凑状态
RW.units(0) / RW.unitStates()     // 单位明细/任务标志
RW.builders(0)                    // 工兵任务/建造进度/stuck/mv/path/flow
RW.army(0)                        // 带攻击目标的部队/航点/stuck
RW.auditGround()                  // 陆上单位在水/岩浆/黑嶂
RW.combatStats()                  // 伤害/击杀/首次/末次时间
RW.mapInfo() / RW.terrainCode / RW.enterable / RW.regionAt
RW.nodes() / RW.mapNodes()
RW.zones()                        // 矿点 + 雷区/黑嶂区域
RW.techState() / RW.researchQueue() / RW.buildUnlock()
RW.spawnUnit / RW.setHP / RW.kill / RW.moveUnit / RW.spawnBuilding
```

**断言写法**
- 采样用累计：`gt - last >= N`。
- 比例/极值优先：卡死率、最长占用、修复率、实时因子。
- 固定图 (1500,1500) 是海：动态找地/水。
- 敌 AI 单位会被调走：`setUnitAttack` 钉住，或用 min/双指标。
- 站定开火（atk=1）不是停滞。
- 慢机/满载会假失败：单独跑、分档阈值。

## 5. 报错/白屏/掉帧（浏览器侧）

```bash
cd testlab
node lab.mjs launch
node lab.mjs start --mode single
node lab.mjs errors
node lab.mjs stats
node lab.mjs shot 现场
node lab.mjs state --full
```

- 看 `pageerror` / `console.error` / `requestfailed` / `crash` 分类；同一条异常已按 1.2s + 指纹去重。
- 画面空白看 `shot.canvas.nonBlank/unique/sd`；无头模式截图必空，改用渲染模式。
- FPS 低先看是否被后台节流/满载；无头模式 FPS 不代表游戏速度，用 `wallMs/advancedSec`。
- Chromium 在 PRoot newPage 崩溃 → 用 Firefox（测试台自动回退）。
- daemon 跑旧代码 → `node lab.mjs stop` 后重新 `launch`。

## 6. 修复后的最低验证

1. 原症状的可量化指标改善（基线 vs 修复）。
2. 无新增 pageerror/console.error。
3. 既有套件全绿；渲染改动 smoke/touch PASS。
4. 慢机/长局至少 1 次；性能图单独跑。
5. 报告落盘，写清“改善/未变/遗留”。
