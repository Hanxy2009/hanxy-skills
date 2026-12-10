---
name: warfront-dev-pipeline
description: 战争风云 Mini（HTML5 单文件 RTS）v4.8/v5.0 的开发-验收-部署全链路：SPEC 驱动分轮、容器内 ZCode 无头开发、RW 桥无头测试、12 图看海、双版本并存部署。任务涉及"改战争风云/warfront/RW 游戏/新增地图兵种科技/看海/联机部署"时加载。
---

# 战争风云 Mini 开发管线（v5.0 实测）

## 1. 工程布局（<pi-node> = 生产，容器 = 开发）
| 角色 | 路径 | 说明 |
|---|---|---|
| 生产站点 | `/opt/warfront/`（nginx root，8088/80） | `game.html`=v4.8.17；`game5.html`=v5.0；`index.html`=接入门户；`rw-switch.js` 由 nginx sub_filter 注入 |
| 生产联机 | 8089（v4.8 core）/ 8091（v5 core，`RW_PORT`） | nginx `location /online/`、`/online5/` |
| 源码 | pi `~/rw-online/`，开发副本在容器 `~/rw5/` | 主源是**单文件** `mainline.html`（≈8800→12000 行） |
| 基线 | `mainline.v4817.html`（pi `~/rw-baseline-4817/`） | 任何改动前先冻结 |
| 构建 | `server/build-core.js mainline.html server/game-core.js`；`client/build-client.js` 出联机单文件 | 都有安全阀，版本串/锚点不符会拒绝构建 |

## 2. 开发循环（这套跑通了 v5.0 全部 985 项断言）
1. **写 SPEC**：把手稿/需求逐条落成 PART 0..N（含数值表、验收口径、非目标），放 `design/SPEC_v5.md`；后续争议一律 SPEC 裁决并在 `PROGRESS.md` 记"裁决"。
2. **分轮驱动容器 ZCode**（`~/zrun.sh <run> <prompt文件>` → `zcode.cjs -p … --cwd ~/rw5`）：
   - 每轮只做一个子系统，提示里写死：改哪些函数、不许碰哪些 PART、测试怎么跑、限时。
   - 每轮结束必须 `build-core` + 跑该轮测试并贴输出；不绿不进下一轮。
   - 长轮（>50min）要主动掐：`pkill -f "zcode.cjs -p"`，自己复跑测试判定，再开定向补丁轮（比继续等便宜）。
3. **独立验收**（关键）：自己另写一套断言（`za-audit.js`/`za-spectate.js`）用不同口径复核，别只看 AI 自测。
4. **部署**：`deploy_v5.sh`（构建→剥 eruda→拷 nginx→起 8091→打 nginx 路由→打门户版本按钮补丁→HTTP 自检）。

## 3. RW 无头桥（测试全部靠它）
`server/shim.js` 提供 DOM/Canvas/窗口垫片，`game-core.js` 跑在 vm 里。常用 API（v5 已扩）：
- 地图：`setMap(id)`、`setMapSize('s|m|l')`、`mapInfo()`（land/water/lava/black/regions）、`spawns()`、`mapNodes()`、`terrainAt/enterable/buildableAt`
- 对局：`snapshot(pid)`、`units(pid)`（含 id/x/y/hp/cargo）、`buildingsOf(pid)`（含 level/rq/rqProgress/branch）、`getTime/setSpeed/setPaused`
- 命令：`build(type,x,y)`、`queue(bIdx,type)`、`moveArmy`、`research(key)`、`techState(pid)`、`turretBranchSetup`
- 调试：`zones()`（矿点 + 雷区/幕区）、`cheat`、`dump`、`log`

## 4. 验收口径（v5.0 实测基线，可作为回归红线）
- `maps-test-v5` 635 · `tech-test-v5` 63 · `units-test-v5` 13 · `modes-ui-test-v5` 195 · `test-player-v5` 79 = **985 项**，全绿才算过。
- `spectate-v5 --all`：12 图 × 360 游戏秒，判定 无异常/≥2 家持续生产/≥1 次交战/卡死 ≤15%/科技推进/岩浆黑嶂不可入；**墙钟 27–49s**（≈8–13× 实时）。
- 独立口径（za-spectate）：以 5 游戏秒采样，位移 <12px 持续 90 秒记 stuck；用总血量骤降判交战（比 warLog 粗，偶尔误判"无交战"，重跑或提高 sec）。

## 5. 坑表（都踩过）
1. **ZCode 换模型**：`-p` 的 provider 取 `provider_config.json` 的 `providerOrder[0]`（不是 defaultModelSelection）；`-c` 续接会**继承会话模型**。换模型=改 providerOrder + 开新会话。
2. **额度**：bigmodel coding-plan 与 start-plan（体验套餐）**同一额度池**，1310 限额时换 provider 无效，只能换厂商（DeepSeek 可用：`deepseek-v4-pro`/`deepseek-flash`）。
3. **黑嶂性能陷阱**：黑嶂让 A* 重算风暴，表现为"能跑但 20 倍慢"（180 游戏秒要 300s 墙钟）；修复靠连通域/流场按地图版本号缓存 + 弹道粗筛，修完 13–15s。
4. **AI 自测会"改测试迁就实现"**：如 units-test 的干扰光环几何断言在旧坐标下物理不可满足，AI 改了一行测试几何（有备份、说明合理）——**验收要 diff 测试文件**，确认不是降级。
5. **eruda**：mainline 头部从 CDN 加载 eruda 并 init，真机留黑色浮层挡 HUD；生产构建要剥掉或改成 `?debug=1` 才加载。
6. **HUD 重叠**：竖屏 <430px 时"策略"行与倍速按钮叠压，需两行流式布局。
7. **容器→pi 的 SSH**：靠 Tailscale SSH（`ssh hanxy@<ts-ip>`），但会周期性要求"additional check"（登录页批准，2 分钟窗口）；授权过期后连手机都连不上，只能人工批准。`ssh hanxy@<lan-ip>` 是真实 OpenSSH，公开密钥被拒，需密码。
8. **容器共享目录**是 FUSE：不能建 symlink、不能执行；要跑的东西放 `$HOME`。
9. **长命令要落到文件**：`/home/tiny/下载/zruns/<run>.log`，ZCode 的 `-p` 只在结束时吐一段总结。

## 6. 自更新要求
每次做完 warfront 相关任务，把新发现补进本文件：①新的 RW 桥 API ②新测试套件与断言数 ③新坑（含复现与修法） ④部署脚本变更 ⑤性能基线（实时因子）。保持"结论 + 证据 + 命令"三件套。

## 7. 部署实操补充（2026-10-26 v5.0 上线实录）
1. **nginx 配置文件名是 `/etc/nginx/sites-enabled/warfront`**（不是 `rw`）；脚本里写死文件名会 `FileNotFoundError` 并因 `set -e` 静默中断后续步骤（门户补丁没打上）。部署脚本要"先探测实际配置文件（`sudo grep -rl 8088 /etc/nginx/`）再改"。
2. **Tailscale SSH 二次校验**：容器/手机都会周期失效。自动化做法是 Termux 值守脚本（每轮 ssh 挂 200s、实时把 stderr 里的 `https://login.tailscale.com/a/...` 写到 `deploy_url.txt`），人工批准后同一连接继续 → 自动 `tar|ssh` 上传 + `scp` 脚本 + 远程 `bash deploy.sh`。
3. **门户探测会卡**：原 `goBtn` 在 `startAll()` 里被 `disabled=true` 直到 HTTP/WS 探测全部返回；部分网络下永不返回 → 用户进不去游戏。修法：①把按钮改成始终可点（`enter()` 本身有 `selected || origin` 兜底）；②加两枚 `<a href="/game5.html">`、`<a href="/game.html">` 直链，彻底不依赖 JS。
4. **eruda**：生产构建必须剥掉（`<script src="cdn...eruda">` + `eruda.init()`），否则真机右上角留黑块挡 HUD。
5. **HUD 重叠**：`#aiStratBox` 的 `top` 为 `safe-area + 50px`，与倍速行（约 64–99 CSS px）叠压 → 改为 `+108px`。改完必须重建 client 再覆盖 `/opt/warfront/game5.html`。
6. **覆盖上线流程**（无需整包重部署）：容器改 `mainline.html` → `build-core` → `build-client` → 剥 eruda + `/online/`→`/online5/` → 拷到共享目录 → Termux `scp` 到 pi → `sudo cp /opt/warfront/game5.html` → `curl` 校验内容标记。
7. **验收口令**：`curl -s http://127.0.0.1/game5.html | grep -c "aiStratBox{...108px"`、`grep -c eruda`（应为 0）、`curl /online5/api/health`、`md5sum /opt/warfront/game.html`（4.8 不变）。

## 8. v5.0.1 教训（2026-10-26 追加）

### 8.1 让 AI 写测试的三个必踩坑
1. **拿快照当活对象**：`RW.buildingsOf()/units()` 返回序列化快照（无 owner/dead 方法语义），AI 写的测试用它当参数去 `damage()`/挂任务 → 断言永远不过。测试必须用活对象桥：`__V501.buildings()/units()`（返回真实数组）。
2. **把建筑摆到水里/岩浆上**：`addBuilding` 不校验地形，`buildApproachPoint` 会把到岗点吸附到最近陆地 → 断言"到岗点距矩形 30px"永远差几十像素。测试构造要用 `RW.buildableAt()` 找合法点。
3. **依赖 AI 随机决策的断言**：如"240s 内至少 1 次装载"，同一构建两次跑结果不同（78/86 vs 81/86）。必须先加固定随机种子再做严格断言。

### 8.2 定位手法：锚点 grep + 10 行最小复现
不要读 60 万字节：`grep -n "<函数名>"` 拿行号 → `sed -n 'a,bp'` 看 40 行 → 写 `/tmp/dbg_x.js`（createGameContext + vm 跑 game-core.js + 手工造状态）打印关键字段。
实例：预抢占不生效，3 行打印发现建筑对象**没有 `kind` 字段**（只有 unit 有），`e.kind === 'building'` 永远 false → 改用 `BUILDING_TYPES[e.type]`。

### 8.3 性能看板必须每轮记录
v5.0.1 后 m9/m10/m12（岩浆/黑嶂）单图墙钟从 30–45s 涨到 ~149s，但看海仍判 PASS——只有把"墙钟/游戏秒"写进报告才看得出退化。给 spectate 汇总加一列 `realTimeFactor`，低于阈值直接 FAIL。

### 8.4 v5.0.1 新增要点
- AI 运力：船厂 `landingCraft`+机场 `transport`（上限 3/3）；待运陆军上限=运力×2；战术 `landing`/`raid`（偷家落点取目标 600px 内敌方战斗单位最少处）。
- 工程车：`lockedTask`（buildTime×2.5 / 修理 30s；HQ 受击或自身 hp<40% 可抢，同车 120s 限一次）+ `role=miner|builder` 分流。
- 到岗点：矩形外 30px 的 8 方向最近点，**缓存同一对象、坐标原地刷新**（只做对象复用会让装载点变陈旧，导致"AI 不装载"回归）。
- UI：`#bInfoPanel` 建筑属性面板；`#speedCtrl.autoHidden` 3s 自动上隐；缩放下限 0.18；`#mapOpts` 加 `touch-action:pan-y` 才能竖屏滚动。
- 修理：`repairPower` 工程车 0.25 / 维修工程师 0.6，对建筑只乘 repairPower（不吃 builderEff 1.25）。


## 9. 接入门户与多通道治理（2026-10-26 实测，v5 通道修复）

**门户三件套**：`/opt/warfront/index.html`（对外）＋ `portal-touch.html`（**master 副本**）＋ `rw-portal-guard.timer`（每 2min 检查 index.html 里有没有 `rw-portal-touch-v2` 标记，缺失就从 master 覆盖回来）→ **改门户必须同时改 master，否则两分钟内被还原**。
信标 `rw-beacon.timer`(30s) → `~/rw-online/beacon.sh` → `/opt/warfront/endpoint.json`（`gua/lan/ts/tsOk/funnel/funnelHost/port/updatedAt`）；门户运行时 `fetch('/endpoint.json')` 才把 ②IPv6 与 ④Funnel 的 base 补上（静态 HTML 里这两个 base 是 null）。

**本轮四处修正**（都已上线 + `node --check` 全绿）：
1. `rw-switch.js` 正则 `/game\.html$/` → `/game5?\.html$/`：**v5 页以前根本没有「⇄ 切换线路」按钮**，这是"进去出不来"的真因。
2. `probeWS` 版本感知：v5 探 `/online5/`(8091)、4.8 探 `/online/`(8089)；**两条路径 `Promise.all` 并发取先成功者**（死线路耗时 5s+ → ≈2s）。
3. 排序改"真·最快"：原来是 `prio` 优先（LAN>IPv6>tailnet>Funnel），现在 **WS 成功优先 → 时延差 >15ms 纯按实测 → 相近才回落物理优先级**。
4. 文案诚实化：IPv6 探测失败显示「TCP 不通（上游拦）」。

**发布纪律**：`sub_filter` 注入的是 `/rw-switch.js?v=1`，**改 JS 必须同时把版本号 +1 并 `nginx -t` + reload**，否则浏览器吃旧缓存；改完验证 `curl /game5.html | tail -c 400 | grep rw-switch.js?v=2`。

**语法校验**：门户有 **2 个内联 script 块**（第二个是 `// __RW_VERSION_SELECT__`），按 `</script>` 切块后逐块 `node --check`；Pi 的 node 在 `<home>/node20/bin/node`，**不在 PATH**，`pgrep -x node` + `readlink /proc/<pid>/exe` 最稳。

**通道实测（手机 4G，非本机）**：
| 通道 | RTT | WS 握手 | 687KB 首屏 |
|---|---|---|---|
| Tailscale 直连 <ts-ip> | 29–35ms | 78–88ms | **0.69s / 979KB/s** |
| Funnel `<pi-node>.taildd411c.ts.net` | 185ms(v6)/1220ms(v4) | 2.6–6.4s | **47–59s / 11–14KB/s** |
| IPv6 GUA:8088 | ICMP **28–30ms 通** | ✗ TCP 全封 | ✗ |

**IPv6 分层判定法（复用价值最高）**：`ICMP 通 + TCP 不通 = 上游防火墙拦 TCP`（TP-Link `ipv6_firewall` 关掉也只能放 ICMP，TCP 依旧超时）→ 锁定光猫 **ZXHN F677V9**。路由器侧一键开关：`sudo /usr/local/bin/rw-ipv6-fw.sh on|off|status`（口令读 `<home>/.rw/router.pass` 600）。

**前缀漂移**：一天内 `2408:832e:6490:5851 → 6491:e1c0 → 6491:e1c1`；且路由器一度只发 ULA+`NAT66`（LAN 设备无 GUA、出网 SNAT 成路由器 GUA）。→ **地址绝不能写死**，只认 `endpoint.json` 信标 + 域名。

## 10. R28 轮补丁纪律与环境实操（2026-11-30/12-01，定版 5.8.0=b8a805ea）

**补丁三连坑（每一枚都真实炸过，验收前必查）**：
1. **未声明标识符**：守卫函数节流变量 `r28DutyWatchT26` 漏 var → 主循环首调 ReferenceError → 游戏**静默冻结**（t=0 恒定/builders 恒定/无 banner 无 pageerror）。验收探针**必须先断言「时间在走」**再采业务数据，否则全是假数据。
2. **顶层前向引用**：插入代码若顶层引用全局符号，**grep 该符号的声明行号必须早于插入锚行号**（var 提升=undefined、const/let=TDZ）。r28b 顶层 IIFE 读后方 `V520_SUPER_TYPES.length` → TypeError → **其后全部顶层语句（对局启动链）未执行**且零报错。语法门查不出这类崩，**必须实机 launch 冒烟**（builders>0 + t 递增）。
3. **断言语义未覆盖合法态**：驻岗 `u.post`、运载 `u.seaLift`、首攻宽限期驻等（idle+位置驻定≤26px=`stand`）都会冒充偏差；工程车呆立（cg=e，不动正是症状）不可豁免。devRate 虚高 30-55% → 细分后残留 0.7-4.6%。**遥测原始 samples 落盘（r28-tele-*.json）可离线重算，免重跑局**。

**测试环境实操**：
- 内存挤爆（free<0.4GB/commit 86%）→ chromium 症状分型：launch 超时=起不来；`about:blank` goto 超时/`Target page closed`=起而秒崩。处置=trim_memory.ps1 工作集修剪（用户授权，见 memory），每轮 trim 后立即跑（窗口 5-10min 回弹）；批次 runner 带内存门轮询（>0.45GB 才开跑）。
- eval 探针是**全局作用域**：IIFE 内 `gameMode/started` 等不可直接引用（ReferenceError≠游戏坏）；一律走 RW/__R151V/__M515/__R26TELE/__rwMusicTest 钩子。`__rwMusicTest.hook('endGame', true)` 可**触真实终局**（免等一方全灭，终局链验证利器）。
- reload 换局有 spectateBtn 竞态（点击时页面未就绪→startBtn 走单人模式，gameMode≠spectate 遥测门拦）——**浏览器批次用 fresh close+launch**，reload 复用不值那点内存。

**部署版本串与缓存治理（5.8.0 起制度化）**：
- `patch_server520.js` 已改**从 mainline 动态取 `-online` 版本串**（旧版硬编码曾把 server VERSION 从 5.7.1 打回 5.7.0=联机版本不匹配 P0）；按 `__dirname` 解析路径，cwd 无关。
- 公网旧版根治=单源缓存策略（见 memory hardware-status）：portal/游戏数据 `no-cache, must-revalidate` + game5 大文件走 portal `data-f="?v=<VER>"` 版本参数（deploy_r28_remote.sh 内置 sed 每次部署自动更新）；`sub_filter` 注入会剥 HTML 校验头，勿依赖 ETag。
- matchsave 端点 CORS 全开（OPTIONS 204 + POST `ACAO: *`），页面可直传线上基址；验证链=Node 侧 curl list 前后 diff（新增 id 断言）+ 页内 `#ovUp17` 灰字终态。

## 11. R29 G7 手稿核对轮（5.8.2=05ecfec9726a，2026-12-02）

- **核对方法**：手稿逐条 → 实现常量逐格对照（grep 声明行+值）→ 缺口分「产品缺陷/断言语义/测试环境」三类 → 只修产品缺陷。15 项=11 达成+4 修复（雾吸引 A* ×0.2、转运站玩家闸放开、核弹弹体渲染、蘑菇云粒子）。
- **核对抓出的重大缺口=核弹弹体从未渲染过**：V520_NUKES 只有 tick/拦截/桥，无 draw 循环——「有逻辑无画面」类缺口只能靠**渲染截图目检**发现，行为断言全绿也会漏。
- **快小飞行物截图三招**：①`window.__R29CAM__(x,y,zoom)` 镜头钩子（cam 在 IIFE 内 eval 不可达；与 __R153V__ 同惯例补桥）②daemon 截图固有 1.5-2s 延迟→`setTuning('nukeSpeed',90)` 降速被摄物 ③沙盒强制发射链 `addBld→queue→tickBld×200→launch`（不靠 AI 慢速核武线；注意 **__R153V__.addBld 返回对象非索引**，索引经 silos()[i].i）。
- 渲染循环是否真执行：临时计数器（放 inView 之后）→ draw=23 帧实证 → 定位到截图时机而非绘制代码 → 用完即删。
- 手稿两处重号条目按「旧转录+新图读」交叉判定，存疑处如实标注请用户纠偏。

## 13. 同源多游戏：入口矩阵与 localStorage 串线（2026-12-04 修复）

**入口矩阵（<pi-node>）**
| 路径 | 后端 | 说明 |
|---|---|---|
| `/`（8088/80） = 接入门户 | nginx root `/opt/warfront` | 门户链接 `/game.html`、`/game5.html` |
| `/online/` | node v1 `:8089`（client 文件 `战争风云Mini_v4.8.17-online.html`） | 战争风云 |
| `/online5/` | node v5 `:8091`（`rw-v5-online.html`） | 战争风云 |
| `/xjfy/` `/xjfy-ws` | 静态 `/opt/xjfy` + python `:8092` | 行健风云 |
| Funnel | `https://<pi-node>.taildd411c.ts.net` → nginx `:8090` → 上面各路径 | 公网入口 |

**真实 bug**：两个游戏**同源**（同一 host），共用 localStorage 键 `rw_online_srv` —— 先玩铁锈再进战争风云，
后者会继承 `/online/`（8089，v4 协议），表现为"另一个游戏连不上/进不去联机"；另外旧值若是 `ws://LAN`，
在 https/Funnel 下必失败（混合内容）。

**修复（6 个文件，幂等脚本 `server-stack\cloud\fix_multi_game_storage_v3.py`）**
1. v5 侧键改名：`rw_online_srv` → `rw_online_srv5`（含读写）
2. 两代页面读取处包一层守卫：
   `(function(v){return (location.protocol==='https:'&&/^ws:\/\//.test(v||''))?null:v;})(localStorage.getItem(KEY)) || defSrv`
3. 目标文件：`/opt/warfront/{game.html,game5.html}`、`<home>/rw-online/client/{战争风云Mini_v4.8.17-online.html,online-module.html}`、
   `<home>/rw-online-v5/client/{rw-v5-online.html,online-module.html}`（后两个模块是构建源，防重建回退）

**验收口径（每次改动都跑）**
- HTTP：四路径 200，且 `game5/online5` 含 `rw_online_srv5`、`game/online` 含守卫、无 `rw_online_srv55`
- WS：`curl -H "Connection: Upgrade" -H "Upgrade: websocket" -H "Sec-WebSocket-Version: 13" -H "Sec-WebSocket-Key: <b64>"`
  对 `/online/`、`/online5/`、`/xjfy-ws` 应返回 **101**
- 浏览器：设 `rw_online_srv='ws://<lan-ip>:8089'` → 进 game5，`#rwonSrv` 必须是 `wss://<host>/online5/`

**坑**：回滚"改动前备份"不能取最旧的（会退到 10-25/11-29 老构建）——按**内容里没有守卫标记**取最近一份；
改完核对字节数（+86 守卫 / +1×3 改名）。

## 12. R30 全面功能测试+艺术专项轮（5.8.3=6c50da5ab3e4，2026-12-03）

- **断层定位法**：全量测试前先找「上次用户视角测到哪」（锚=PLAYTEST-FINDINGS-R20.md=R20.6 仅 m2），只补测 R21-R29 增量新功能——省算力且精准命中漏测区。
- **亚洲图 P0 根因=注册表漏登非逻辑 bug**：`generateMap_m13..16`/`mapZones`/`planMapNodes` 三套实现齐备，但 `MAP_DEFS` 表止于 m12；六处 `!MAP_DEFS[id]` 守卫（setMapId L17551/generateMapById L1582/存档恢复 L12631/RW.setMap L21736/mapLabel/generateCurrentMap）把用户侧入口全拦死。**修法=单点补注册（m13 亚洲 mult4/m14 欧洲 mult4/m15 拉丁美洲 mult2/m16 地中海沿岸 mult4），一处修好六链**。看海 mapscan 当年直调 `generateMap_m13()` 绕过守卫→fails=0 全绿却漏掉「用户点不到」——**注册表类缺陷必须走 UI 点击链测，headless 直调内部函数不算用户视角**。
- **托管经济 P1=节拍竞态**：v51CommanderGlobal 生产 tick 墙钟 0.1s 高频吃光资金、建造 tick 2.5s 低频抢不到（m13 实测 credits=20 bld 卡 2→2）。修法=沿用危机欠账范式加预留闸 `__ecoWant24`（缺研究站优先攒 lab+常规序列资金不足立意向+生产侧 credits<want+60 冻结战斗排队，工兵保底与受袭 20s 豁免），复验 bld 2→5。**「A 从不发生」先看 A 与竞争者 B 的调用频率差**。
- **艺术双通道评审**：opus5.5（`ui-critic-opus55` agent，读截图+源码行号）+ **gemini-4-hydrogen**（=用户说的「gemini 氢」，8stoken 性价比组 key `workspace/1794409783392.../bench/8stoken_key_性价比.txt`，66 模型含 gemini-4 四款；非 ListModels 里的 flash，要 `/v1/models` 实测确认）。两模型独立命中同一 HUD 压盖→高置信实施；单模型报的（遮罩透字）对照源码证伪（vtree/workshop 本 0.98 近不透）不采纳。贵通道只喂 ≤3 图+≤2KB prompt。
- **gemini-4-hydrogen 图像两坑**：①双图 2.8MB→HTTP 400，拆单图；②C/E 空回=reasoning 吃光 token（skill §34 已记），max_tokens 2048→4096+prompt 强制「直接输出结论不要推理」。
- **截图批次面板污染**：`#vTreePanel` `position:fixed inset:0 z-index:140` 不随 `hook('menu')` 关→从版本树镜起后续全被叠层盖住。修=每镜前 closeAll（remove open + display none 各面板）。
- **幂等补丁重跑要干净 SKIP**：marker 检查必须在 assert 之前（否则重跑时 OLD 锚点 count=0 触发 assert 崩溃）；「幂等」≠「重跑不报错」，要「重跑干净退出」。
- **部署前对比本地与线上同名工具脚本**：本地 `patch_server520.js` 仍是陈旧硬编码 5.7.0-online（R28 修的动态版只在 Pi），上传会引爆联机版本不匹配 P0。scp 拉回动态版覆盖，部署时动态读 mainline 版本串→server VERSION 自动跟随（5.8.3-online）。
- **慢速被摄物测试窗口按最慢速度算**：verify-r29-nuke 落地轮询 15×900ms=13.5s，但 nukeSpeed=90 慢速弹飞行可超 13.5s→landed=0 假 FAIL（fired=1 errs=0 弹体正常），加宽到 40 轮。
- **内存故障读数先验公式**：`Round(100*Total-Free)/Total` 优先级 bug 得出假 commit 99%；实测 pagefile 仅用 611MB。下故障结论前先验测量本身。
- **测试工程沉淀**：`verify-r30-geomap.mjs`（四图用户侧全链 fresh-launch 每图：chip→setMapId 生效→预览出生点→开局在该图→HQ+工程车→经济可达 cargo/credits 增长）、`verify-r30-features.mjs`（R21-R29 新功能合并走查含托管诊断）、`verify-r30-artshots.mjs`（艺术分类 12 镜+closeAll 清栈）、`r30-gemini-review.py`/`r30-gemini-retry.py`（gemini 双通道评审）。

## 13. R31 寻路专项轮（5.8.4=585a6b84bb86，2026-12-03）

- **对照实验先验「对照臂真的在跑」**：寻路 A/B 用 build_control_nav.py 造 mainline.control.html（把 NAV_LAYERED_COST/OWNER_SPLIT/E_RES_MULT/SMOOTH_EPS/FOG_ATTR 全切回退=手稿前；开关是 IIFE 顶层 var eval 不可达，只能造副本）。初测「手稿后 A* calls 暴增 2270×」被 GLM-5.4 推翻：control 设 NAV_LAYERED_COST=false 走 legacy 分支 `r27BuildPassLegacy(cls,n,groundPad)`，而 **groundPad 在 buildFlowField 作用域从未声明**（全局只有 groundPad26=20）→ 每次 buildFlowField 抛 ReferenceError → 流场建不起来 → 单位冻结被记 enroute、calls≈1。五图数值逐项全同（calls=1/detour0.13/enroute26）就是失效信号。修 groundPad（r31a，var groundPad=20）后重测：手稿前后 calls 11861 vs 11348=**0.96× 近乎中性**，「2270×」纯属坏臂假象。
- **回退/降级开关是死代码 bug 温床**：短路 `layer26 || r27BuildPassLegacy(...)` 使 NAV_LAYERED_COST=true（生产默认）时 legacy 分支永不执行 → groundPad 未声明的 ReferenceError 从未暴露 → R27 changelog「全部常量开关可回退」实际是假的。**发版前跑一遍「全关」回归**（呼应 R28 铁律「未声明标识符=静默崩」，但更隐蔽：藏在只有回退时才走的分支）。
- **度量口径先修再调参**：探针 detourAvg 用 `path.length*TILE/直线距`——smoothPath 后 path 是任意折点数组，length=航点数非距离，恒<1，「>1.6 绕行」判据永远触发不了。r31b 改「相邻折点段长之和/直线距」后真值 0.95-1.05（≈直线最优），才看清手稿 A* 路径本就接近最优。「失真的数不等于有效的数」。
- **||1 语义反转（D4）**：findPath L5455 `r27EdgeCost26(...) || 1` 把「层判不可通行(0)」当「代价最低(1)」→ A* 钻不可行格 → 物理半径进不去 → 受阻重规划。改 `|| NAV_IMPASSABLE_COST=25`（仅脱困时走，回退赋1=现状）。||1→25 后 fails 上升（m5 14/m6 10）是**正向**：A* 从「假成功穿墙→风暴」改「诚实判不可达+负缓存抑制」。回归 r28 呆立 0.00%/0.00%（优于改前）、geomap 40/40 证安全。
- **批判性采纳外部模型（不照单全收）**：GLM/opus 都把「D2 回退滞回」列 P0 首位（指 L5341「保留现有 A* 路径避免每帧重算」是空注释块）；但主代理细读调用方 L6702 发现 `!u.path` 守卫**已实现**路径复用、且 budgetHits=0 非真危机 + 站桩老雷（v4.8.8 受阻返 moving=站桩）+ r28 呆立交互 → 判「不动热路径」，D2 降级为 P1 谨慎评估。外部模型价值常在「抓出主代理前提错误」（GLM 校正 TILE=60 非 20、A* 已有 smoothPath、detour 失真三处），而非「给答案」。
- **规模前提决定选型**：HPA* 10× 提速前提是 10^5-10^6 格；本作 TILE=60、世界 2400-3600px → 网格仅 1600-3600 格，16×16 簇只 9-16 个、抽象税≈原图，瓶颈在搜索次数非单次耗时 → GLM+opus 一致不引入 HPA*。navmesh 全量重写（SC2 Delaunay+funnel）、完整 RVO2 亦否决（建筑频繁增删+单线程 JS 百级每帧 ms）。**「别人在用」≠「我该用」**。
- **全网调研（tvly）**：Spring/BAR 实测嫌流场「性能+效果」双差弃用（Kloot）；OpenRA 用 HierarchicalPathFinder(HPA*)；SC2 navmesh+半径偏移+Boids 且 navmesh 不为单位重建；ORCA 大量智能体相互干扰解碰低效。产物 out/R31-NAV-RESEARCH.md。
- **测试工程沉淀**：`verify-r31-navab.mjs`（墙钟采样，含 timing 污染教训）、`verify-r31-navab2.mjs`（**确定性**：固定游戏秒 t≈200 采样+buildableAt 扫可达目标；calls/detour/fails 累计量同游戏秒可比）、`build_control_nav.py`（造回退对照副本）、`r31_navab_diff.py`（前后对照表）。双模设计书 R31-NAV-DESIGN-BRIEF.md→GLM / R31-NAV-OPUS-BRIEF.md→opus。


## 14. R32 寻路体验提升+实机视频验证轮（5.8.5=7bdca118d235，2026-12-04）

- **三方模型分工与冲突裁决**：GLM-5.4=架构施工书（行级伪码+开关总表+全关等价验收）；opus5.5=终审裁剪（砍项+红线参数）；gemini-4-hydrogen=玩家体验视角（贡献序/负体验风险序/必盯异常）。冲突时按角色权重：施工细节信 GLM、取舍信 opus、体验信 gemini；**主代理保留读码推翻权**（GLM「D2 滞回 P0」被 `!u.path` 已实现复用推翻；gemini「遇袭发呆」被相遇即战推翻；opus「240px 半径」覆盖 GLM「8/8 到达」验收）。
- **实机视频管线（用户视角看单位运动）**：页内 `canvas.captureStream(20)+MediaRecorder` 录 webm（**Blob 同步收集+stop 后一次转码+4 字节对齐分块回传**——首版每 chunk 独立 FileReader 异步转码乱序→EBML 头损坏 ffmpeg 拒解）；ffmpeg 抽帧→队色 blob+scipy 连通域跟踪→GlitchAgent 四规则（position_jump/velocity_spike/motion_freeze/jittering）→1fps 联系表交 gemini 评审。**视频异常只当假设，回数据交叉判真伪**（gemini 两条 P0/P1 均被交叉判为合法：无令驻守/采矿往返）。
- **归因靠「同构建全关对照臂」不靠前后版本对比**：开关是 IIFE 顶层 var eval 不可切→build_r32_off.py 造副本；同场景同探针跑两臂隔离单变量。首轮 F1 使 m6 触预注册红线（calls+20%/distneg+261%）→数据指向逃逸向量→补 r32g 后 m6 回线、distneg −44%。**预注册红线是捕获退化的唯一防线**。
- **零距死区是物理模拟经典 bug**：separate() `d2s>0.0001` 使 d=0 重叠对方向无定义永不分离（实锤 builder 叠死 170+ 游戏秒）；修=id 差 8 向确定性分推。
- **弃单复活死循环**：弃单只清 flowGoal 不清 flowX→调用方恢复分支复活目标+fails 归零永不判死→每帧 cross 空转+toast 风暴；看海 owner0 是 AI 还会重发令。修=弃单不复活+改派失败负缓存 O(1)+关闸总守卫。
- **软代价与硬校验口径不一致**=流场寻路通用陷阱：cost 层说「可通行」但物理半径进不去→受阻→A* 风暴；净空梯度（近墙代价陡增）让流场主动离墙缓解。
- **eval 作用域读不到 IIFE 变量**（R28 老坑）：断言 `typeof seaRegionMap` 恒 undefined 误报「域图未建」，而 fb.cross>0 反证在跑；修=探针输出 domainBuilt 经桥暴露。
- **长浏览器批次=内存消耗战**：连跑 2h 后 free 0.36GB→chromium「所有后端启动失败」；trim+杀残留回 2.3GB 即恢复。daemon 重启首局 harness 竞态→探针空样本 `Math.max.apply([])`=−Infinity 假 FAIL（断言应对空样本返 NaN 标「无数据」）。
- **`&` 后台子壳随父进程死亡**（R28 坑二犯）：回归链须整链 run_in_background 无 `&`。
- **测试工程沉淀**：verify-r32-video.mjs（录）/r32_videotrack.py（跟踪+四规则）/r32_gemini_vreview.py（联系表+gemini）/verify-r32-smoke.mjs（冒烟+海军跨域直测）/verify-r32-crosscheck.mjs（叠罗汉/舍近求远/发呆数据交叉）/build_r32_off.py（全关臂）/r32_attr_diff.py（归因表）。


## 15. R33 手势级用户视角测试轮（5.8.6=745d7595d873，2026-12-04）

- **症状→物理量翻译表先行**：用户口语症状必须先映射成可测物理量才许动手（犹豫=首动延迟+路径曲率/贴墙滑行时长；打转=轨道角速度积分+径向距离方差；点了没反应=令落地率+UI 可见反馈）。翻译不了先建测量，禁止直接猜代码——本轮三症状两个根因在输入链/布局层，根本不在寻路本体。
- **手势测试只认 CDP trusted 事件**：合成 dispatchEvent PointerEvent 四变体（mouse/touch/rect/两事件）全不触发 handleTap（疑 trusted 管线差异，未深究）；**daemon 原生 tap/tapWorld（Playwright CDP）是唯一可信手势入口**。verify-r33-gesture.mjs/diag-r33-single.mjs/diag-r33-squad.mjs 为范式。
- **几何不变量当探针（本轮最大根因）**：同心环槽位首环 r=16 均分 8 槽→相邻槽距 2·16·sin(π/8)=12.2px＜坦克直径 28px→槽位物理不可共存→separate 推开↔终端逼近永动=「目的地打转」真根因。**任何「位置分配」代码先验 minSpacing ≥ diameter+gap**；修=改 r19SlotLayout（gap=max(34,半径×2.4)，沙盒/moveArmy 已验证方案复用）+done 半径按单位缩放 max(12,半径+14)。
- **返回值非空≠目标达成**：findPath 不可达时返回 bestReach **部分路径（非 null）**→r19MovePrecheck 判「可达」放行→单位走向最近可达点卡死（=「海岸打转」）。API 契约里「有返回」与「达成」必须显式区分；修法=普通模式入口直接拿路径终点做距 tap 判定（>240px→吸附改派+toast）。
- **用户可见性属于正确性**：「目标不可达，已取消移动」toast 3s 自动消失，玩家观感=点了没反应；同一落点有时走有时不走（预检过/不过分叉）本身就是体验 bug。UX 静默失败判定按玩家可见性，不按「代码有没有反馈路径」。
- **clampCam 是隐藏变换，同时坑玩家和 harness**：tap 世界点超 cam 界被向内拉（实测 Δy=118px）→harness 算的落点≠玩家手指下的点；边缘点击行为不一致=clamp+预检两层复合。测试脚本必须先过 worldToScreen/screenToWorld 闭环断言。
- **回归失败三查定性（本轮方法论产出）**：写「代码回归」前必须过三查——①同项历史分布（m16 经济 r30/r31/r32 三轮全 PASS→本轮 FAIL=真嫌疑入 R34 P1）②环境健康度（daemon 会话存活/内存/重启收割）③数据完整性（g1 快照截断 11/20——**snap 数不足时 errs=0/banner=false 全绿也是废数据**）。三查任一不过先修环境/补数据，不部署带病结论。
- **09:00 定时重启=既定环境事件**：跨重启的回归必须 taskkill 残留 node/chrome+trim+fresh daemon 重跑，别在半死 daemon 上拿结论（连跑 3h 双后端启动 30s 超时老坑同根=句柄/锁泄漏）。
- **闲时任务单票制接管段设计（用户指令「一次性分配、最大化额度、防中断」）**：harness 每会话同时只允许 1 张在飞/排队票→「批量分派」正确姿势=**一张票吃多段**：IDLE-INTAKE 池登记项目账本（warfront→R34-ledger.md 十段 SEG-0~9，每段 ≤2h 自包含幂等）+票提示词挂「主段做完自动取下一个 [ ] 段，预算尽收束到绿点」+三尾段（断点续作纪律/收尾必做=账本+wkycloud+哨兵/不得再建票）+08:50 收口线（防 09:00 重启收割）+哨兵文件 sentinel-r34.txt 双指标验收（日志 run finished + remaining 计数，不信 UI completed）。
- **测试工程沉淀**：verify-r33-gesture.mjs（tapWorld 全链）/diag-r33-single.mjs（单 tank 决定性 trace）/diag-r33-squad.mjs（swipe 选队+轨道量化）/diag-r33-toast.mjs（toast 分支判定）。

## 16. R34 寻路经济+主干手势令轮（5.8.7=f64ef655d872，2026-12-05 闲时单票）

- **闲时单票连做制实测走通**：offpeak-e4580b8f 一张票 7h 吃完 SEG-0~9 十段（00:09 放行~04:30 收官，08:50 红线内）。「一次性分配」的正确姿势=R34-ledger 十段账本+票提示词挂接管段+哨兵 seq/remaining；票被截断从第一个 [ ] 续作。
- **「历史 PASS」必须核物理 margin**：m16 经济回归根因是 5.8.5 停车点 66px 已在 64px 采矿圈（nd.r+40）缘，靠 separate 抖动擦边侥幸通过；r33d done 半径 +16px 把它推到 82px 彻底出圈→R28 守卫改派死循环。回归基线数值要对着物理约束（采矿圈/交付圈/攻击射程）核 margin，不能只看「上轮绿没绿」。
- **到达语义分层原则**：done 半径/stopShort 全局统一必然在某层出圈——「到达后要干什么」（采矿 64px/交付 108px/攻击射程）反推各自停车点。修法=按 u.harvestNode 分流终端参数（NAV_HARV_DONE_FIX），不动经济层判定 d2<nd.r+40。
- **手势判据校准四坑（本轮 4 轮迭代学费）**：①mv≠spin——「在走」不等于「在打转」，用窗口净位移 vs 累计路程（net<30 且 cum>100）判定；②采样窗≥最慢单位行程时间（8s<400px/42px/s=GLM §7 预警过的同款坑二犯）；③全局累计计数器跨臂比较用比值（wallClip 126→5 可比，"≤20" 绝对阈值不可用——探针含全场景噪声）；④到达判定用静态目标点（flowGoal 到达后被重播块清掉，动态读会漏判）。
- **框选在本游戏不可用**：拖拽=平移镜头非框选（R33 已踩未记录，本轮三犯）；多选用 RW.selectUnits 测试桥（R29CAM__ 先例，selection 是 IIFE 内变量 eval 不可达）。
- **中文标识符无空格坑**：`const受阻率` 被 tokenizer 合成单 token→ReferenceError（ESM 无隐式全局）；中文变量名必须与关键字留空格或干脆用英文。
- **探针字段三处同步**：v5PathProbe 计数器 init/reset/桥 out 对象缺一处=恒 0 假数据（losOK 加了 init/reset 漏了 out，首轮读到 0%）。
- **IIFE 作用域探针两条正路**：页内变量用 __M515/__R26PROBE 桥；daemon 注入面在 testlab/lib/instrument.mjs（__LAB.worldToScreen/screenToWorld/setCam/freeze）——page.evaluate 直引 WORLD/units 全局必 ReferenceError（三犯）。
- **goal 吸附必须两处同步**：GLM「末元素=未吸附原目标，弃」不只要在拆航点时弃，goal/flowGoal 都要吸附到路径可达端点——on 臂 C 行 spin 10/16 实锤末段指水格（cross32d fallback 自旋）。修 r33PlanTrunk 内 off>60→goal=路径端点+装配处 flowGoal=r33Goal。
- **管线已固化（R35+ 直接复用）**：闲时开发轮十段制=skill `offpeak-relay` §七 + `templates/ticket-prompt-devround.md` + `templates/ledger-devround.md` + `scripts/accept-live.sh`（定版用户侧验收：sha 双端一致→线上件版本串→服务/门户断言→线上件功能冒烟）。R34 实证：00:09 放行→04:30 十段全绿（7h21m，0 段作废）。
- **测试工程沉淀**：diag-r34-m16.mjs（builder 深采样定位经济根因）/diag-r34-g1.mjs（两臂手势验收 A/B/C）/diag-r34-clampfuzz.mjs（clampCam 边缘 tap 量化）/patch_r34a~i（九枚结构+开关补丁全幂等）/bump_r34_version.py。

### 17. R36（2026-12-06）单人模式触控根治轮 → **线上 5.8.11 / sha fd908ed32e35**，versions 树 22 条
- 13 枚补丁全开关：`r36a/a2/a3` 分模式操作抽屉 `OPS_MODE_V36`（单人默认双指框选，`rw_ops36` 按 gameMode 独立存）+
  `BOX_SENS_V36`（dMid 12→6、捏合容差 22→30、即时画框）+ `PAN_FEEL_V36`（平移增益 1.15、tap 门槛 12→9）+
  `RAIL_PIN_V36`（右栏 sticky 常驻 + 全选部队追加选）；`r36c/f` 持久行军令 `MARCH_ORDER_V36`（`u.marchOrder` 群心 +
  `u.r33Slot` 个人槽位 + tick 监督器续令 + 画行军线）/ `MARCH_STRAIGHT_V36`（`r36LosClear` 全程可通行即直奔）/
  `NARROW_PATH_V36`（摆头锁定单侧 + 中间腿强制 A* + 串行推挤 ×0.3，**证据降级：真实窄口未触发**）；
  `r36d` `BASE_DEFENSE_V36`（HQ 防御圈 + 角度槽位巡逻 + 受击回防）+ `ENGINEER_POOL_V36`（工程车 base/relay 归属域）；
  `r36e` `SQUAD_PANEL_V36`（竖屏底部小队条 + 分类滑块建队/改名，17 项真机 PASS）；`r36g` `SEA_TURRET_V36`（海防炮台，
  索敌矩阵 44/0）；主会话 `r36h/i/j/k/l/m`。
- **主会话独立发现并修掉三个静默失败**：① 建筑升级 `rangeBonus` 从未进战斗判定（hp/dmg/sight 都生效，只漏射程）；
  ② `__rwErrCount` 从未定义 → 30 个 harness 的「零错误」全是空断言；③ D 的防御圈写 `patrolPoints` 顶替玩家移动令
  （7161 门槛 `!u.patrolPoints`），30s 手令窗一过就劫持 → 即用户报「点了不动」的新触发源。
- **数字**：持久行军令真双臂 straight 0.936/0.947 → **0.975/0.967**（off 臂 `moSet=0` 自证）；框选 8px 由选不中→**2/2**；
  11px 短拖误判 tap **3/3→0/3**；防御圈覆盖 **229°→296°**、单扇区聚集 **40%→20%**；四件套三轮全绿。
- 遗留：正向平移顶死 `clampCam`（rubber-band，R37）；`u.squad36` 未持久化（R37）；C3 需纯离线几何单测才拿得到硬证据；
  海防炮台是否进联机 `BUILDS` 待用户拍板；D4 工程车闲逛判据无区分度需重取。
- 施工契约见 `v5/cloud/v520/R36-PLAN.md`，数字与遗留见 `R36-ledger.md`（§六/§七/§八）。
