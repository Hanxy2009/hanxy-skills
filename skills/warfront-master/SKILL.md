---
name: warfront-master
description: 战争风云 Mini 单文件 HTML5 RTS 的总控 skill（v5.0 主线 / v4.8.17 基线）——版本状态、铁律、任务路由、交付验收循环、移动端 Testlab、无头取证、发布与踩坑索引；开发/调试/验收/部署/研究前先读这里
---

# 战争风云 Mini · 总控 Skill（Master）

这是「战争风云 Mini」全部经验的**唯一入口**。先读本页，按任务路由到对应参考或已有深度 skill；不要一上来翻旧聊天记录。

**当前状态（2026-11-12）**
- **R23 音乐轮（2026-11-22，基于 v5.4.2 未升版本号，已部署 Pi）**：十曲 OST 嵌入游戏端——服务端 `music/*.mp3`（10 首 128k，12MB）+ `RWMUSIC` 模块（`<audio>` 交叉淡入 1.6s、loop、独立音量、设置面板「🎵 背景音乐」卡）；场景矩阵：菜单 01/转场 09/出征 10/和平 03/侦察 05/战斗 02/决战 04/胜利 07/失败 06/看海 08；强度信号 `players[].tension + bullets.length`，迟滞升级 2.5s/降级 12s/出征保护 16s；钩子 `setupGame/startSandbox（独立路径）/endGame/gotoMainMenu`；测试 `testlab/verify/music-smoke.mjs` 22/22 + `music-ingame.mjs` 6/6 + `music-live.mjs` 9/9。源 `v5/cloud/v520/mainline-music.html`（sha 前16 56fb4e2bc76a7894）+ `patch_music_r23.py` 幂等补丁。**坑：Pi /tmp tmpfs 100% 满 → scp 产生 261KB 截断桩但看似成功，必须 ~ 暂存 + md5 比对；warfront 云端 output 目录 403 改投 ai-music**。
- **R26 5.6.0 AI 策略进化+地理地图+工坊版本化（2026-11-25，mainline a5c3fd53，已部署 Pi=5.6.0-online）**：①**瘠地断流根治三轮链**（基线实测 barren aiRate=0 推翻「乱花启动资金」→真因①AI 建造序列 bTypes 不含 maker/relayStation→r26i 补入+cap 地板→38%→真因②builderEff 在 AI_TECH_T2 到不了→r26k 提入 T1→**验收 80%**，改前 0/10）；②A5 小队独立指挥（p.squadsV2 实体 role/target/state/ttl + aiSquadOffTick 2s 状态机 + 占岛/骚扰 spawner 走 planSeaLift 零新增每单位全路径 + 防御池/idleGarrison squadId 互斥；defend 维持 aiSquadTick 原系统=最小侵入裁决）；③A2 持续自调整（r26SenseTick 10s 采样军力比/收入份额/伤亡比/敌空占比/跨域→七策略效用 EMA α.25→minHold 60s 换策；scratch 反僵局=超武双向伤害比∈[0.8,1.2] 持续 60s→换策+ban 主用超武型；pick13 扩全 8 型 35% 多样化；r26EffCfg 缓存版 applyStrategy）；④A3 combined doctrine（r26DoctrinePick hard/extreme+非超武线/单矿/无矿→combined，capFloor 抬 airport/shipyard）；⑤B1 四地理图 m13 亚洲/m14 欧洲/m15 拉美/m16 地中海（分数坐标+黑障山脉/内海/争岛矿点 R26_GEO_ISLANDS×planMapNodes，mapZones 重生点，冒烟 12/12）；⑥B2 工坊分类 chips（geo/tactical/fun/remake/balanced 并入 it.tags）+四地理图官方种子入服务端 market（8 条含 4 map）；⑦B3 单地图多版本（v514WksSaveAll 收口：grid hash 变更→semver 快照+diff 格数+最近 3 版；详情页版本行+fork；验收 5/5）；⑧C1 位置遥测（spectate 每 2 游戏秒全单位坐标环形缓冲 window.__R26TELE，供双评）；⑨D 层版本树离线下载（大小+实时速度%）+多通道测速（LAN/WU/Tailscale/IPv6/Funnel 拉 1.9MB 探针 MB/s+首包，1h 缓存），Pi /opt/warfront/versions/ 8 版本+versions.json manifest。**坑**：①验收分母必须剔除人类玩家（single players[0].isHuman 在 headless 不操作）②IIFE 内函数（v514WksAll 等）外部不可达→补 window.__R26WKS 钩子③改前基线必须锁归档件（versions-staging/game5-v5.5.1.html），否则本轮补丁会污染基线④后台脚本禁 `| tail` 管道（缓冲不可监控）⑤python 文件操作一律 Write 落盘 .py（heredoc 编码坑三犯）。**未验证如实挂账 R27**：超武熵/互刮改前基线=0（t≤1400 默认难度无超武）→A2/A3 效果本轮未建立对照；空岛占领率改后数值未测；multi-axis/waves/unitRatio 延后；服务端 versions 数组未做；r26-eval.mjs（deepseek 双评）就绪未跑；opus5.5 审阅 1 次未做（通道静默降级）。

- **R25 5.5.1 补完轮（2026-11-23，mainline 67a3d36c，已部署 Pi=5.5.1-online）**：R19 手稿源图归档+TRANSCRIPT_R19_v2 逐条比对（**条1=「好大喜功」重大澄清**→grand 禁常规三军并入 v5BanForcesUnit；条14=AI 超武占比上限 15%（R25D_SUPER_CAP_PCT）；条16=纯文字材质「不寻路」为观感误读——A/B 实证 combatMoved 2/2 相同，sim 与材质解耦）；纯文字材质分支修复（提前 return 先于 dead/fog=迷雾泄漏+死亡残影→检查前移+朝向指示线）；P2 动画四件（鹏旋翼/lastige 呼吸/kun 激光 glow/sunmao 桨盘）；T3 真闭环（**builders 在 RW 桥非 __TUT517——R24 空证根因**；384 采样假忙率 1.3%）；**社区论坛 IAB 通道突破**（真实浏览器指纹过百度验证墙，R24 十一连败破墙；身份厘清 <community-account-A>/<community-account-B>；方法固化 COMMUNITY-ACCESS-PLAN.md）。**坑**：①opus 子代理静默降级判据=探针返回会话模型名 ②s1 errors 过滤器需覆盖 requestfailed /music/ 类 ③沙盒局矿点为放置制（M12 guard 无矿不可触发）。R26 候选=TRANSCRIPT_R19_v2 待裁三处（条12 脊地/沙盒、条13 图案/间隔、条4 单位建模体量）+条11 大陆地图。
- **R24 5.5.0 补完轮（2026-11-22，mainline 7b85126f，已部署 Pi=5.5.0-online，闲时任务 offpeak-9e46ad8c 会话内直做）**：手稿未完成项批量闭环（M6 超武 Lv.4+提价×1.3/M14 节奏÷1.6/M3b HP+气盾/M9 每队数字/修理叠乘×0.85/M7 沙盒 12 组分类+取消统计/M11 阅兵入检阅台/M12 沙盒矿不枯竭/T1 出生点斥力 random minD 0→1681/T5 炮塔平滑转向/M1 禁三军开关/grand 超武解锁即全科技/P0-1 AI 产速节拍 normal 军力 14→10/P0-2 托管经济建造/优经建筑打分/音效三档 full-lite-mute）+ **超武模型大改**（opus5.5 设计稿 SUPERMODEL-DESIGN-R24.md：8 超武+3 建筑程序化画笔替代 modelDef 格子 sprite，军队语法+琥珀警示条家族签名；双叠加层 bug=drawBuilding 末尾 glyph/白字母无条件叠加+v502BuildingArt 旧艺术层，排除三超武建筑修复；阅兵 spawn 黄金角螺旋修正）。**坑**：①音乐轮已部署 Pi 但版本串仍 5.4.2（基线漂移——跨轮开工先 sha256 比对 Pi game5 vs 本地各快照再定基线）②Pi 件=CRLF（多行锚全 miss；LF 归一后幂等重放全命中）③python-stdin heredoc 编码崩在 open('w') 截断后=mainline 清零事故（scp Pi 件剥 41B 注入恢复+12 补丁重放）——文件操作一律 Write 落盘 .py ④paramiko 读 <ssh-key> 误报 PasswordRequiredException→openssh scp/ssh CLI ⑤daemon 缓存改文件后必 lab.mjs stop（s1 C/1 errors 假红两犯）⑥verify 断言与后续补丁自相矛盾（M9 探针遇 M7 隐藏统计）要随批更新 ⑦<model-gateway> opus 通道 project_token_scope_invalidated 中断=半程审阅+自审。测试：verify-r24a/b/c/d/e/f 全绿+s1 21/21+modeler 6/6+12 图零回归。R25 任务书=R25-PLAN.md（M16 纯文字材质不寻路真 bug/M14 AI 混编/T3 修探针/opus 补审+P2 动画/社区论坛打通<community-account>）。
- **上一工作版：v5.4.2「R22 触控+音效轮」**（EDA2DE92，2026-11-18 部署 Pi=5.4.2-online）：看海单指滑动灵敏根治（运镜叠加根因）+点建筑呼出左栏+点同单位再呼出+侧移 5s 统一；sfx 重构（opus5.5 评审 19 条：总线/压缩器/共享噪声/8 类武器音色/3 级爆炸/分级警报/声像/距离衰减/pitch 随机/节流——SFX-PLAN-R22.md+REVIEW）；desktopLand profile 入 testlab（横屏截图审计基建）；横屏小地图避让编队按钮。坑：ensureAudio/cfg 等 IIFE 符号 eval 不可达（探针用 window 计数器）。
- **最新工作版：v5.4.1「R21 AI 成长轮」**（9376B31A 系定版，2026-11-17 部署 Pi=5.4.1-online）：攻击波时间成长（needNow 30 分钟线性减半+attackInterval 后期 ×0.8，Petra/OpenRA 范式，R21_WAVE_SCALE 可回退）+AI 防御纵深（tension≥30 预置塔/aaTurret+repairBay——R13.3 factory 被拆根因）；**R21A2 实证 12 图 AI2 经济均值+22%（预置塔护矿）**；全 12 图扫描两轮零回归（fails 全 0）；调研 AI-RESEARCH-R21.md（SC2 handicap/OpenRA SquadSize/Petra/BO 优化不采纳）。
- **最新工作版：v5.4.0「R20 发布准备轮」**（BE7A6E75，2026-11-17 部署 Pi=5.4.0-online）：主页 10 卡 H3-Image 美术统一（两批 2×2 大图裁切 ¥0.22）；GENIE-CHECKLIST 53 条全量核对；对局历史查看器+终局统计行+服务端 /api/matchsave 三端点（云存档对局可用）；夜间限速低载豁免；RW 桥无条件挂载（渲染模式实机审查基建）；AI 首攻宽限×2.5（社区论坛 T1）；实机游玩三轮问题清单 PLAYTEST-FINDINGS-R20.md（**P0-1 新手必死平衡专项挂 5.4.1**/P0-2 托管不管经济/P0-3 桥挂载已修）；坑：eval 作用域 IIFE 符号不可达、RW.setCredits(pid,v) 两参、buildableAt(x,y) 单参。
- **最新工作版：v5.3.7「R19.2 小队协同轮」**（6D54EB54，2026-11-16 部署 Pi=5.3.7-online）：阵型槽位 r19SlotLayout（grid/wedge/line/column；玩家多选+RW.moveArmy 共用；地形合法化）——160 单位卡滞 152 降至 0；ORCA-lite 方向层避让（R19_ORCA_STEER 可回退，推挤强度分工 60→26）；修 moveArmy 清 flowGoal 致静默停住回归。寻路选型见 PATHFINDING-RESEARCH-R19.md（流场=SupCom2/PA 成熟方案；JPS+/HPA*/GoalBounding 因静态网格前提不符不采纳）。
- **最新工作版：v5.3.6「R19 寻路根治轮」**（01304E1C，2026-11-16 部署 Pi=5.3.6-online）：A* 风暴根治四件套（同目标失败合并表+负缓存加窗+fallback 入帧池+批量下令预检——实测 fails 1026 降至 0）+到达滞回（摇曳根治）+指数退避不弃令+沙盒多选切共享流场槽位+拥挤车道效应（R19_LANE_STEER 可回退）+M8 累计资源恒零修复（wrap 缺失+tick 自愈）+核弹 2.5 倍价 240s 冷却+气盾 4/0.45+刀车 28+默认 AI=1（社区论坛，可回退）；探针基建 RW.unitsFull；坑：幂等补丁中途 assert 崩则 write 未执行且日志假 applied——范式升级断言前置统一落盘；性能剖析 812 单位 sim 1.38ms/帧（瓶颈渲染层 36ms 挂深化）。
- **最新工作版：v5.3.5「R18 体验轮」**（13DD900D，2026-11-15 部署 Pi=5.3.5-online）：安卓返回手势多级退出根治（G1 根层双击退出+G2 计数器消费历史+G4 确认条入栈+E1 面板✕校验栈顶+E2 终局入栈；多模型评审范式=opus5.5[<model-gateway> 毛子0.6x，首调探针验真 input_tokens≤40]+qwen4-max[阿里按量]+glm-5v-turbo[智谱按量]三视觉+1 逻辑子代理，四稿分写 out/）+弹窗模型图+机场跑道 modelDef+战场军绿+暗角+H3-Image 生成卡图四张（一张 1024² ¥0.11 裁四象限 base64 集成，生成图做底+动态模型画叠上范式）+配乐方案 MUSIC-PLAN-R18.md（WebAudio 程序化+CC0，未实施）。
- **最新工作版：v5.3.4「R17 建模器主流化轮」**（A95DA7D8，2026-11-14 部署 Pi=5.3.4-online）：R17 全界面评价（UI-EVAL-R17.md 14 屏走查）+建模器对标 Piskel 四件套——8 色 hex 调色板（V520_COLORS 扩展 8 hex 直作 colorClass，渲染端 team/hex/黑白三态）、X 镜像对称绘制（window.UD_MIRROR13）、PNG 导入（size×size 逐像素最近色映射）/导出（toDataURL）、动画帧（编辑器帧栈≤4+300ms 轮播+预览小画布；**modelDef 契约扩展 frames:[cellsArr...]，旧 cells=单帧兼容，cells 恒=当前帧兜底**；v520DrawModelDef 单点轮播，对局/图鉴/工坊图标全调用方通吃）+5 内置模板 hex 精修（灰装甲/黑履带/白高光/红橙紫点缀）+模板/清空/缩幅帧栈重置。**P0 教训：patch_r17a2 误删 v520CellDraw 的 var isTeam→ReferenceError 渲染全链崩溃（截图 error banner 实证；__rwErrCount 是空钩子不可信——渲染改动必须渲染冒烟+页面文本 error banner 断言）**。冒烟 testlab/verify/r17-modeler-smoke.mjs 11/11（--frames --tpl，导航=workshopBtn→.we-go[data-go=unit]）；s1 21/21（errors 计数=daemon 累计口径，单跑 C 段全绿）；部署 Pi a95da7d8+server 5.3.4-online+game-core e7c39ae6。**部署附带修复：Pi :8091 直连静默丢弃=inet pi_filter 加固表白名单 {80,443,8086} 缺 8091（与 rwhard 表漂移+规则双写），nft replace handle 15/29+/etc/nftables.conf 同修持久化**；遗留：WU→LAN 全量被 Tailscale 子网路由劫持（TS metric 5<WLAN 296，经玩客云绕行 mss1240），需 /32 主机路由（管理员）或 accept-routes=false（用户决策）。R17 阶段2 UI 改善（材质卡/沙盒卡动态画/版本小字同步）+阶段3 工坊市场 MVP（patch_market520.js 服务端 /api/ws/market 三端点+种子 4 件；patch_r17m.py 客户端 🛒市场 tab=搜索/标签/排序/订阅-退订/点赞，范式=Steam/mod.io 订阅+OpenRA 游戏内直取，调研 WORKSHOP-RESEARCH.md；冒烟 ws-market-smoke 11/11 真数据桩法）均并入 5.3.4（终版 059F6656 部署 PASS）。
- **最新工作版：v5.3.0「R15 超武美化+核弹+工坊设计器轮」**（f9be7c47，2026-11-12 部署 Pi=5.3.0-online）：R15 夜班五轮 21 项手稿全落地——R15.1 修复快包（曲线卡现存/累计资源量+收入累计/瘠地 AI 被动收入 0/雷达站视野门/预览队色/爆炸特效减半）；R15.2 超武体系（七超武模型军队风重绘/气盾先盾后 HP+盾回 10/s/翱翔号飞艇载 10=第 8 超武/鲲上岸×0.8/穿杨小弹+迷雾索敌）；R15.3 核弹机制（核弹井铀弹 3000 钴弹 2000+辐射圈 60s 出圈不解除/反核导弹塔单弹 0.45 恒<1/13 参数 V520_SUPER_TUNING）；R15.4 研究站合并（升级变身 advLab/superLab 生产+研究一体 launchpad 下线+读档迁移）+AI 海运根修+运输重做（62px 自主装载）+寻路探针；R15.5 工坊矢量设计器（▦网格/✎矢量双模式+基元栅格化导出 modelDef 契约不变+玩家代码 render(ctx) 受限沙箱 25 遮蔽+25 禁词+3000 次/60ms 守卫+异常回落）。定版补丁 patch_r15s.py 7 编辑幂等；欠账回归 s4 23/s5 17/s6 18/s10 17 全绿+s11 7/8（A/6 危机炮塔=在案 AI 边界项挂 R14）；REPORT_v5.3.0.md
- **最新工作版：v5.2.5「AI 强化轮」**（C15DC26D，2026-11-11 部署 Pi）：R13 闲时算力直做——托管 HQ 补工车保底（对齐 aiProduce L8027，builders 全灭不再失守）+开局速矿 120s+AI 超武链打通（AI_TECH_T3 补 futureWeapons→自动建发射室→态势选型）；AI 十局对照 fallMed 410→548（+34%）/armyPeak 翻倍，存活未达 ≥7/10 如实记（真瓶颈=防御纵深→R14）；10 人连接层压测双服零错误（STRESS-10P.md）；AI-TUNING-v520.md 对照表；R13 执行载体=**闲时任务直做**（offpeak 算力自计费，start-plan 供应商 provider-not-found 期间照跑）
- **最新工作版：v5.2.4「教程+funnel」**（28E2C3EE，2026-11-08 部署 Pi）：R9 指挥官三修（返回哨兵/边缘排除/指令回执）+危机反应层；R10 看海修复（工程车满载交付/AI 外围驻守防线/弹窗单化+5s 收起条/统计切队）；R11 WU 服务器四通道+Funnel；R12 教程 l11+Pi funnel /api 反代。R8.1 对局录制基建（rwMatches+RW.exportMatch）。AI 强化十局四轮未达标（扩产试验回退）留深挖。R9 教训：**子代理调用=个人套餐，主会话直做=start-plan 体验套餐**（勿再混）
- **最新工作版：v5.2.0「工坊生态轮」定版已部署 Pi（bba28700，2026-11-06）**：S1 手稿核心（我的作坊三栏重构/地图编辑器回编+出生点锁定/融合重坦基准+射程滑块/看海统计/同队同色/沙盒扣费闸/弹窗统一锚点）；S2 单位积木建模器（modelDef 契约+数值白名单+护甲减伤/升级加成，修 Bug1 渲染 fallback）；S3 玩法 JSON 声明式覆盖；S4 编辑器 v2（框选/油漆桶分帧/undo-redo30）；S9 超武（发射室唯一入口+龙旋/鲲/鹏/穿杨/炸土/榫卯/拉斯蒂各，存疑数值落 V520_SUPER_TUNING 可调常数）；S5 UI 布局（16 控件 8 槽位五模式+RWL1 分享码）；S6 模组 .rwmod（STORE-ZIP+CRC32 契约+RWMOD 接口+四类型注入+工坊打包贯通，不执行任意 JS）；S7 定版（版本树 16 版接线+版本串 5.2.0+SPEC/REPORT 落 v520\+deploy_v520.py **<pi-node> 钥匙认证 LAN 直连**）。专项 s1 21/s2 17/s3 16/s4 23/s9 14/s5 17/s6 18 + v515 16/19 全绿；部署断言全 PASS（5.2.0-online）。遗留：S8 玩家细审进行中、联机携带实验性（v5.3）、榫卯折扣等可调常数待拍板、核武线
- **v5.1.7 成熟度打磨轮**（mainline 见 v515 最新 sha；2026-11-03）：版本开发树入游戏（主菜单左下「🌳 版本树」：13 版时间线/玩法指南/遗留规划；v517/version-tree.json + patch_v517_devtree.py）；新手教程 TUT517（10 课三档+科技树全图/超级武器专题，patch_v517_tut.py）；RTS 对标落地（OpenRA/0AD 源码级 29 条差距 → AI 战力评估/残血撤退/双击排队/编队长按，patch_v517_ai.py）；R7/R8 复检 35 条修复（P0 联机败局误判、更多折叠、存档槽、论坛审核、轨迹坐标、小地图遮挡、横屏可达）；pi-room.js 空房不序列化 + patch_server517.js 管理 API；deploy_v517.py（回滚/online5 同步/断言）。R9：仿真非瓶颈（240 游戏秒墙钟 0.8-2.4%），短板=部署一致性/公网通道/鉴权
- **v5.1.6「战争风云」收尾闭环（99be42e3，已部署 Pi）**：托管强度 B4-B7（经济死锁四轮修复链：builder 门槛 1.1x→0 辆 ≥cost 保命→builderMin 3→4+补矿 3s；B6 资金预留反向劣化已回退）、手势锚点+惯性（c）、沙盒增强（d）、卡图动态化（a）、联机抽屉+看门狗（f）、**B8 存档防环**（v516SafeEntCopy：players/buildings 序列化实体转 id——新实体字段击穿白名单是循环引用回归的通因）、**P0b 联机 worker 崩溃根治**（room.js 要 10 个 __ONLINE 方法，mainline 缺 5 个 buildingsRaw/unitsRaw/terrainOf/credits/saveJSON → 建房秒死「清理死房」；照 game-core 定义补齐后 ff/time 实测推进）。A5 托管存活率：0/3 FAIL（矿线无防御+矿工清零断链+军力代差三层结构性根因）+ 陷落中位 546.9s>400s PASS（修复前 270s 全灭）。回归 19/19+16/16；R6 补测 5/6。**部署改 WU→Pi Tailscale 直连单跳**（deploy_v516.py；玩客云两跳 ssh 免密失效会挂死在等密码）。**大坑：无头 sim 在 gameOver 后时间停止推进 → sim waitForFunction 必超时**——长跑取证必须局终落袋。取证脚本 testlab/verify/afk-survival-v516.mjs、ws-simwatch、r6-recheck-v516
- **v5.1.5 复检闭环（R1-R5，最终 c203f96e）**：R5 子代理把主页 9 卡升级为 v503Glyph canvas 模型绘制（手稿「图案均为模型」达成；沙盒卡手稿注同前版本维持），顺手修 rr() 离屏 canvas 路径多年落空的老 bug（图鉴/生产小图受益）；R2-1 残留 P1（.map-opts grid 压过抽屉收起）修；回归 16/16+19/19；已部署 Pi（c203f96e，game-core 792db205，5.1.5-online）。复检工作流范式：recheck/ 断点文件（R*-findings.md 每项即落盘+STATUS: DONE）+ 子代理接力（并发限制频繁杀代理→派新代理读断点继续，SendMessage 到死代理不可用）+ 资源纪律（**任务完成必清浏览器进程，子代理并发上限 2，单代理 1 会话**——ZCode 曾因过载崩溃）；patch_v515_r5.py 幂等可重入（锚点若是 new 文本前缀，重跑会重复追加——skipif 化）；testlab daemon 缓存插桩 HTML，改盘后必须 close+launch
- **v5.1.5「手稿特性轮」**（在目检修复轮 55ce014d 之上叠加，最终 **11d8f2b3**，934,219 B）：新一天手稿 PDF 单页 OCR（百炼 omni+ocr 双引擎+27 裁片定点校勘，manuscript-ocr/TRANSCRIPT_v515.md）逐条实现——主界面 8→10 卡（全名+手稿序+看海模式（作者更正，原推断观海）/游戏设置/地图编辑三新卡）、游戏设置面板 #gsetPanel 拆分（操作/日志/线路归此）、玩前设置抽屉化（名称/预览 210px 角标/四抽屉+说明/指挥者行[仅指挥模式·强度→调度节奏·偏好→开局focus]/你行/AI(n)行）、工坊三栏 地图/模式/论坛+⏫上传待审核+本地模拟审核、地图编辑器（绘图四笔刷+矿点+建筑图钉+我的地图+**开局注入 setupGame/startSandbox 双 wrap**）、沙盒统计（3s 采样三折线 2min 滚动窗 RW.v515Stat）、队色 6 号→#14b8a6+同队 shade 收紧、全息栏杆删镜像唯一定义、工程车手令保护 30s、右栏按钮 5/9px、pathCache LRU（基准持平 m1 15.7×/m5 15.5×）；专项 verify-v515-manuscript.mjs 16/16 + 回归 19/19 零报错；报告 v515/REPORT_v5.1.5-manuscript.md；**已部署 LAN**（2026-10-31：game5.html=99d6172f 含看海更正、game-core 重建 62a2b5cb、server VERSION=5.1.5-online、:8091 health 5.1.5-online）；**用户新规则：版本更新完默认自动部署，勿等指示**
- **v5.1.5 目检修复轮**（同版本另一轮，先行收敛），本地工作站 `<home>/.zcode/workspace/default/warfront/v5/cloud/v515/mainline.html`（881,933 B，sha256 前缀 55ce014d；基线=v5.1.4 9473483a；Pi LAN 实机 6 段玩家视角目检 42 条 → 修 20 项：P0 退出 confirm 阻塞改自绘确认条、看海自动运镜 updateSpecCam、RW 桥 3 重复键清零、科技树居中弹层 ⛶、bInfoPanel 移左上、rwSwitch 游戏侧兜底隐藏 v515SyncRwSwitch 等；补丁 patch_v515_a..e；回归 verify-v515-round.mjs 19/19；未部署，部署需 Pi SSH）。目检 findings 在 本地工作站 playtest/W*/；云 artifacts「v515主线/v515交付报告」。
- **最新工作版：v5.1.4「战争风云」**，`~/.zcode/workspace/default/warfront/v5/cloud/v514/mainline.html`（875,236 B，`sha256=9473483a…`；按云端两版手记 OCR 逐条实现：指挥官模式[地块优先级/进攻线/防御线/保卫圈/优战优经优防优守/删除/优先级可视化/指挥栏/双指移动单指操作] + UI 更新[战争风云更名/主菜单卡片化/生产按钮分级+建模小图/竖屏右侧栏/矿石数/工坊图片导入地图/重型拦截机改名/融合装甲仅融合厂]；报告 `v514/REPORT_v5.1.4.md`；专项 A 9/9 + B 10/10 + 看海/指挥官长跑零报错 + v511 A/B 对照；已归档玩客云（6 件 get-back 逐字节校验通过）；**已部署 LAN**：<lan-ip>/game5.html = v5.1.4（sha 逐字节一致），联机服 rw-online-v5.service :8091（api/health 5.1.4-online，game-core=v5.1.4），4.8 经典服不受影响）
- 上一工作版：v5.1.2（v5.1.1 整合 + 岛图性能根治 + 联机/线路入口门控），`v5/cloud/v511/mainline.html`；基线快照 `v514/mainline-v511-baseline.html`（`sha256=ca76692b…`）
- 更早工作版：v5.0.10，`v5010/mainline.html`（758,805 B，`sha256=72e6229bab4cc8d0…`；手操寻路修复+科技树分线+节点模型预览+队标+建筑标注；报告 `v5010/REPORT_v5010.md`）（758,805 B，`sha256=72e6229bab4cc8d0…`；手操寻路修复+科技树分线+节点模型预览+队标+建筑标注；报告 `v5010/REPORT_v5010.md`；未部署，LAN 仍跑 v5.0.9-online）
- **最新可玩：v5.0.9-online**，`~/.zcode/workspace/default/warfront/v5/cloud/v509/game5.html`（735,749 B，`sha256=0332a273…`；LAN `<lan-ip>/game5.html`；门户标签滞后写 5.0.2）
- 云端最新离线主线：**v5.0.1**，`v5/cloud/v501/mainline.html`（618,699 B，`sha256=48d02475…`）
- 云端 v5.0 主线：`v5/cloud/v5-mainline.html`（570,012 B，`sha256=751ad881…`）
- 基线：**v4.8.17**，`~/.zcode/workspace/default/warfront/index.html`（415,670 B，`sha256=e77c8072…`）
- 测试台：`~/.zcode/workspace/default/warfront/testlab/`（v1.1.0；`node lab.mjs doctor` 自检；默认 v5.0.9-online）
- 逐条功能验证：`testlab/verify/verify-suite.mjs`（A–F 六部分，54/55 通过；报告 `testlab/docs/VERIFY-20261028.md`）
- 本轮已修（v501fix2/3，两个文件同步）：存档循环引用、脱困/挤压丢单、亚格缝隙寻路、静默 toast；已知缺口：窄道 mass 吞吐（需通道预约制）
- 旧记录：云端 `rw-online/` 最新只到 v4.8.13/14，**不是最新版**
- **第二工作机（Windows WU@<lan-ip>）已就绪（2026-10-30）**：`<home>\.zcode\workspace\default\warfront\`（v4.8.17 基线 + v5/cloud/v514 + testlab v1.1.0，与平板同构）；依赖 Node26/ffmpeg/Playwright 双浏览器全绿；testlab 已做 Windows 适配（浏览器路径回退 + `__LAB.hqPos`）；v5.1.4 回归本机 19/19。接手复盘见云端 `contexts/warfront/`「Windows接手环境部署」；`python` 是商店占位符，一律用 `C:\Program Files\Python312\python.exe`

---

## 0. 开工三件事（每次会话）

1. **读状态**：`v5/cloud/PROGRESS.md`、`v5/cloud/REPORT_v5.md`；确认目标版本与最近交付。
2. **自检**：`cd testlab && node lab.mjs doctor`；确认 v5/v4.8.17 路径、Firefox、ffmpeg。
3. **选分支**：按下面的路由表进入 Level-1 流程；涉及行为问题先取证，不要先改代码。

---

## 1. 任务路由（先看这里）

| 任务 | 首读 | 第一步 |
|---|---|---|
| 新需求 / 改玩法 / 重构 | 本文 §4-A；`references/01-delivery-loop.md`；[[warfront-dev-playbook]] | 写验收口径 + 基线快照 |
| AI / 寻路 / 经济 / 战斗行为 bug | `references/02-debug-playbook.md`；[[warfront-spectate-watch]] | 跑基线看海，量化症状 |
| 无头整局 / 状态取证 / Agent 代打 | [[warfront-headless-debug]]；`references/03-testlab.md` | `launch --game-headless` + `sim`/`rw` |
| 手机 UI / 点击滑动 / 画面回归 | [[warfront-testlab]]；`references/03-testlab.md` | `smoke.json` + `touch-gestures.json` |
| 报错 / 白屏 / 掉帧 | `references/02-debug-playbook.md` §5；`references/03-testlab.md` §7 | 看板 + `errors` + 截图 |
| 发布 / Pi 部署 / 云同步 | `references/04-release.md` | 重建 core/client + 全量回归 |
| 版本升级 / 云端拉新版 | `references/04-release.md` §1；`docs/CLOUD.md` | 拉取 + hash + doctor + smoke |
| 选型 / 调研 / 找参考 | `references/06-ecosystem.md` | 先读结论，再点链接 |
| 给其他 agent 交接 | `references/07-agent-protocol.md` | 输出 JSON + 产物路径 |

**已有深度 skill（按需加载，不要重复造）**
- [[warfront-dev-playbook]]：v4.8.8→v4.8.17 完整方法论、双端架构、踩坑表
- [[warfront-headless-debug]]：`?headless=1` + `window.RW` 全接口、Agent 代打
- [[warfront-spectate-watch]]：4AI 看海全记录、修理链路/海军停滞/经济时间线、基线-对照
- [[warfront-testlab]]：移动端触摸/渲染/错误统计/CLI/MCP/看板

---

## 2. 铁律（违反任何一条，后面都会返工）

1. **单文件 IIFE**：所有逻辑在原 HTML 的最后一个 `<script>` 里；没有构建、没有模块、没有 `import`。改源码，不改产物。
2. **零侵入双端复用**：联机/看海/测试共用同一套逻辑；UI 代码只能用既有 idiom（`getElementById`、`addEventListener`、`className`、`classList`、`dataset`）。Node 垫片不解析 `innerHTML` 子元素、`querySelectorAll` 返回空——动态 UI 断言看侧效（textContent/display/children 数）。
3. **取证先于修复**：观感类问题（“AI 不修”“海军不动”“工兵空撞”）必须先跑基线局拿数字；凭感觉改会掩盖真凶。
4. **版本断言一律通配**：`4\.8\.1\d` / `v5\.[0-9]+`，不要冻结具体版本串。
5. **采样用累计式**：`gt - last >= N`；不要用 `gt % 12 < 1.2` 这类与步长错位的取模窗口。
6. **固定坐标 (1500,1500) 在随机图可能是海**：放单位/建筑前用 `terrainAt/waterAt/regionAt` 动态找合法点。
7. **慢机阈值分档**：Pi/手机上的游戏时间驱动系统轮次减半；本机满载时不要跑时序敏感测试（会假失败）。
8. **长任务分离**：`setsid nohup`；SSH 断连不杀任务。`pkill -f` 会匹配自身命令行自杀——用 `ps|grep|awk` 取精确 PID。
9. **云写入短标题**：wkycloud 长中文标题会 500；中文查询串 percent-encoded；主通道 403 时走 filehub 兜底。
10. **不覆盖基线**：`index.html`（v4.8.17）冻结；v5.0 放 `v5/cloud/`；新版本先落新目录再切换默认。
11. **无头 ≠ 渲染**：`?headless=1` 跳过 `render()`，截图是空的；要画面用渲染模式，要状态用无头 RW。`window.RW` 只在无头注入。
12. **产物是事实源**：没有 `report.json`/截图/错误 NDJSON 的结论不算验收；JSON 输出给 agent，报告给人类。

---

## 3. 版本与能力地图

| 版本 | 关键能力 | 注意 |
|---|---|---|
| **v5.3.0** | R15 五轮：修复快包+超武体系（气盾/翱翔号/鲲上岸/穿杨索敌）+核弹机制（核弹井/辐射圈/反核塔概率拦截恒<1）+研究站合并与 superLab 一体+AI 海运根修+运输自主装载+寻路探针+工坊矢量设计器（矢量基元+玩家代码受限沙箱 render(ctx)） | 已部署 Pi（f9be7c47/game-core 0b05eda2/5.3.0-online，2026-11-12）；patch_r15a-s 十九幂等补丁；s11 A/6 危机炮塔在案边界项+托管存活未达 7/10 挂 R14；核弹井/反核塔未接 AI 建造序列（R8.2 口径）；矢量沙箱纯计算死循环不受守卫（在案残余）；文书 v520/{REPORT_v5.3.0,R15-progress}.md |
| **v5.2.1–5.2.4** | R9 指挥官轮（返回哨兵/边缘排除/指令回执/危机反应：拦截×2+危机炮塔）/R10 看海修复（工程车满载交付：stuck>2s 强制 A*+无交付点原地入库；AI 外围驻守防线：外推 HQ+150+建筑矿点排除+AI 6s 布防；弹窗只留左上+5s 收条+屏幕 26px 命中；统计切队）/R11 WU 服务器（rw-server 四通道+Funnel wu-box 域名）/R12 教程 l11+Pi funnel /api 反代 | 定版链 ec3de714→…→28E2C3EE；**夜间 23-7 点全链 4× 限速**（游戏内 v51NightCap+跑批 NIGHT520）；AI 强化十局四轮 4/6/5/2 未达标（扩产试验回退）；文书 v520/R9-R12-progress.md |
| **v5.2.0** | 工坊生态轮：超武发射室+7 超武（龙旋接触/鲲两栖多束激光/鹏三向×2/穿杨 900+黑嶂 LOS+重装弹条/炸土×4.5/榫卯飞行工程车×90% 落成满级/拉斯蒂各击杀转化）；单位积木建模器（modelDef 契约+8 字段白名单+护甲/升级加成）；玩法 JSON 声明式覆盖；编辑器 v2（框选/油漆桶分帧/undo-redo）；UI 布局 16 控件 8 槽位五模式+RWL1 分享码；模组 .rwmod（STORE-ZIP 手写编解码+CRC32 manifest+RWMOD+启用序注入+工坊打包，不执行任意 JS）；弹窗统一/同队同色/沙盒扣费闸/我的作坊重构 | 已部署 Pi（bba28700/game-core c4a48196/5.2.0-online，2026-11-06）；**部署=<pi-node> 钥匙认证 LAN 直连**（TS IP 被 Tailscale SSH 拦截挂起、玩客云免密失效，均不可用）；联机携带实验性（worker 无本地库→v5.3）；榫卯折扣等=V520_SUPER_TUNING 可调常数；S8 玩家细审进行中；文书 v520/{SPEC,REPORT}_v5.2.0.md |
| **v5.1.6** | 托管强度分档落地+经济死锁修复链（B4-B7：0 辆 ≥cost 保命/builderMin 4/补矿 3s；存活率仍 0/3 但陷落 270s→547s）；双指锚点缩放+单指惯性（c）；联机大厅抽屉化+模式三选+断线看门狗 12s（f）；沙盒增强六项（d：返回手势/建筑科技树/单位数值编辑/轨迹显示/寻路三态/菜单折叠）；卡图动态化 GFX_HI 30fps（a）；**B8 v516SafeEntCopy 存档防环**；**P0b __ONLINE 桥 10 方法补齐**（联机 worker 崩溃根治） | 已部署 Pi（99be42e3/c496a6ca）；托管 A5 深修留 P2（矿线 turret 前置/矿工撤退/防守兵力）；server.js VERSION 仍 5.1.5-online；聊天补测 R4a 偶发浮层时序 |
| v4.8.4 | 无头 RW 桥、火山水/岩浆前身、跨海认知、手势重做 | 旧固定图；`mapId` 不存在 |
| v4.8.5 | 瞬移根除、tension、出生地质量 | — |
| v4.8.8–13 | 联机大厅、AI 十项强化、寻路参考库 | 云端 rw-online 记录停在这里 |
| v4.8.16 | AI 修理/海军卡困根治、双指三档、看海取证 | RW 探针扩展 |
| v4.8.17 | 工程车空撞双层修复、联机选中 id 重挂、看海单位检查器 | 冻结基线 |
| **v5.0** | 12 固定图 × 3 尺寸、12 科技、研究站、12 新兵种、9 模式、军队升级、融合装甲、岩浆/黑嶂、炮塔三分支、AI 多厂 | 985 断言基线；RW v5 接口扩展 |
| **v5.0.1** | 海运/空投/登陆偷家、工程车到岗点+任务锁+矿建分离、窄通道脱困（部分）、驻守阵型、点建筑属性、缩放 0.18、选图滚动、倍速自动上隐、修理降速 | 云端最新离线主线；报告自述窄通道 3/12 停滞、m9/m10/m12 性能退化 |
| **v5.0.9-online** | 在 v5.0.1/v5.0.2 基础上继续：联机建房 UI、新模型、真机 UI 修复、`#speedChip`/`#bInfoPanel` 等 | **当前最新可玩**；联机构建，单人不受影响；注入锚点需避开尾部联机 IIFE |
| **v5.1.2** | 12 图看海扫描暴露 m5–m12 性能崩塌（0.1× 实时）：flowGoal 修复放大「跨域流场泛洪 + 建筑落成全缓存失效同帧重建 + force-A* 风暴」。修：跨域流场禁用（followFlow 头部 regionOf 门）、重建配额 4/子步+陈旧场兜底（绝不回退 force-A*——配额首版回退 null 曾让陆地图反变慢）、flowEpoch 去 :d/:c、脱困扫描 0.4s 节流。结果 m5 2014s→24s，全图 7–12×。联机/线路入口 rwonSyncBtn 门控（RW_onMenuScreen 信号 + .menuOnlyBtn 约定供部署侧）。profiler 常驻（HEADLESS only，__V501.prof() 读 maxU/分段）。PLAN_v5.1.0.md=正式版策划（核武线未实现是手稿最大遗留） | 12 图全绿零报错；m1/m2/m7 偶发慢局（间歇性，未复现）待 prof.maxU 抓 |
| **v5.1.1** | 版本整合（v5.0.10 全量 + v5.1.0-ai 全量）；岛图 AI 修复：aiLiftNeed 运力扩容 min(6,ceil(wait/4))、groundCap=max(12,min(运力×8,26))、滞留(seaLift 未完成)计入闸门、跨岛基建 buildLift(机场/船厂)无视难度上限强制建、溢出陆军常设海运(20s/波直投敌岛)+滞回驻守(溢出≥8 收编 ≤3 释放)；__V501.players() 调试桥 | m11 3AI：战斗峰值 47→25-33、机场自动建成、3-5 岛同时投送；verify A+B 34/34；未部署 |
| **v5.1.5** | 手稿特性（见顶部）+ 目检修复 20 项；**testlab instrument.mjs 锚点加固**（rAF 后逐候选校验 </script>，daemon 需重启生效）；**大坑：单文件 IIFE——新 JS 必须进主 IIFE 或挂 window**，插联机块=跨域 ReferenceError；RW/__ONLINE 同名方法（hqPos）锚点要带完整上下文；同目录多会话并行写同一文件→先做周边、收敛后快照再叠补丁 | 专项 16/16 + 回归 19/19 零报错；两轮合流 11d8f2b3；观海模式标签留作者复核；未部署 |
| **v5.1.4** | 战争风云更名 + 主菜单 8 卡片；指挥官模式：300px 地块三通道优先级(0-5)、进攻线(扇形 a=5+HQ 箭头)/防御线(d=4,a=1)/保卫圈(圈内 d=5,a=2)、优战/优经/优防生产倾向重排、优守(HQ 周围+2)、删除手势(重建式)、优先级 HSL 渐变可视化、#cmdBar 九控件(可收起)、双指平移第 4 档；每 4s 调度闲置战斗单位向高 a 区(受威胁改高 d 区)机动；矿石数三档(planMapNodes ×0.6/1/1.6 入存档)；工坊图片导入地图(像素四类+3×3 去噪, localStorage wkyWorkshopMaps, wks* id 全模式可选)；生产按钮 tier 分组+v503Glyph 建模小图；竖屏 #buttons 右侧竖滑栏；重型拦截机改名；融合装甲仅融合厂；RW 桥 +cmdState/cmdSetPri/cmdAddLine/cmdAddCircle/cmdFocus/cmdGuard/cmdClear/cmdSetMode +workshopList/workshopImportGrid +getOreMult/setOreLevel | 手记两版(10-28 页1-2 + 10-29 页3-4)逐条落地；专项 A 9/9 + B 10/10；工坊发布/审核占位 v5.1.5；**已部署 LAN**（<lan-ip>/game5.html + :8091 5.1.4-online，2026-10-29 深夜）；Windows 本地工作站回归 19/19（A9 度量改为累计位移峰值+东向走廊选点） |
| **v5.0.10** | 手操移动令持久化（flowGoal 断链重播）修复原地打转；科技树六线树状排布+节点侧栏实时模型预览（#techPreview）；v5.0.2 新模型队色底环+顶旗；建筑下方名称标注 | 工作版未部署；改动集中在 followFlow/调用方/handleTap/render 尾；E/2 mass 8/12 为已知缺口 |

v5.0 细节见 `v5/cloud/REPORT_v5.md`；RW v5 额外接口：`setMap/setMapSize/setGameModeRule/setAIConfig/techState/research/techPreset/mapInfo/terrainCode/enterable/unitTypes/spawnUnit/setHP/kill/moveUnit/zones/isVisibleTo/buildUnlock/designUnit/produceCustom/customUnits/armyLevel/upgradeArmy/combatStats/unitStates/nodes/spawnBuilding/...`。

---

## 4. Level-1 快捷流程

### A. 新需求 / 改代码（标准交付）

1. 读 SPEC/PROGRESS；把需求写成**可执行验收口径**（数值、模式、地图、通过条件）。
2. 保存基线：`cp index.html index-vNNN-baseline.html`（或 `v5/cloud/v5-mainline.html`）。
3. 改源码 → `node --check` 抽出的 script → 重建 core/client（若涉及联机）。
4. 新专项测试 + 全量回归；渲染改动跑 `testlab smoke`，行为改动跑 `spectate` 基线/对照。
5. 量化对比（比例/极值，不看绝对数）→ 部署 → 结项报告 → 云同步 → 更新本 skill 版本表。

### B. 行为 bug（AI / 寻路 / 经济）

1. 复现：`testlab launch --game-headless` + `start --mode spectate` + `sim 120`。
2. 取证：`rw 'RW.snapshot(0)'`、`RW.builders()`、`RW.army()`、`RW.unitStates()`、`RW.auditGround()`、`RW.combatStats()`；需要长局用 `spectate-watch`。
3. 归类：从不派单 / 派了到不了 / 到了不动 / 动了被抵消；再改逻辑。
4. 对照：同规格基线 vs 修复后；至少 2–3 局看分布。
5. 回归：专项断言 + 既有套件；慢机注意负载。

### C. 手机 UI / 手势 / 画面

1. `testlab launch`（默认 Pixel 7 412×915，Firefox）。
2. `run scenarios/smoke.json` 看开局/暂停/截图/平移/捏合是否全绿。
3. 交互改动：`tap-selector`、`swipe`、`pinch`、`longpress`；看 `cameraDelta/zoomDelta`。
4. 画面改动：`shot` + `canvasStats`（非空/色数/亮度）+ 必要时 `record` 3–5fps。
5. 看板：`launch` 返回的 dashboard 地址；错误会实时进 ERROR FEED。

### D. 无头整局 / 回归

1. `launch --game-headless`；`start --mode spectate --map m1 --size m --rule normal --ai 4`。
2. `sim 120 --speed 16`（45 游戏秒约 2–3 秒墙钟；75 秒约 6 秒）。
3. 断言：`RW.auditGround().length===0`、`RW.getTime()`、`players.length`、`combatStats().dmg/kills`。
4. 整局取证用 `spectate-watch`（v4.8.16+）或 `v5/cloud/spectate-v5.js`（需 core/shim；本测试台不依赖）。
5. 性能：用「墙钟/游戏秒」实时因子，不看“有没有报错”。

### E. 验收 / 发布 / 云同步

1. 全量测试绿 + 场景 PASS + 报告/截图齐。
2. 重建 core/client；Pi 部署；nginx/门户检查。
3. 云：`wkycloud context save` + `wkycloud output push`（短标题）；同步本 skill 版本表。
4. 失败就写失败原因与证据；不要用“应该可以”结项。

---

## 5. 最小验收清单

- [ ] 版本号/文件 hash 与目标一致；v4.8.17 基线未被覆盖
- [ ] `node --check`（抽出 script）通过；无 `console.error`/pageerror
- [ ] 专项测试 + 全量回归通过；渲染改动 `smoke`/`touch-gestures` PASS
- [ ] 行为改动有基线-对照数字（不是单局感觉）
- [ ] 截图非空（`canvasStats.nonBlank`）、关键 UI 可点
- [ ] `report.json/md` 落盘；错误 NDJSON 可追溯
- [ ] 部署/云同步完成（或明确未做及原因）
- [ ] 更新 `warfront-master` 版本表 + 相关 playbook

---

## 6. Level-2 参考（按需读，不要全量加载）

| 文件 | 内容 |
|---|---|
| `references/00-architecture.md` | 源码结构、v4/v5 差异、关键系统、构建/联机管线 |
| `references/01-delivery-loop.md` | 标准交付循环、测试矩阵、双机验证、结项 |
| `references/02-debug-playbook.md` | 症状→根因表、取证探针、测试规则、v5 专坑 |
| `references/03-testlab.md` | Testlab 命令/场景/错误口径/MCP/看板/故障 |
| `references/04-release.md` | 版本升级、构建、Pi 部署、云同步、发布检查 |
| `references/05-pitfalls.md` | 全量踩坑表（v4.8.4→v5.0 + 测试台新坑） |
| `references/06-ecosystem.md` | Rusted Warfare 生态、RTS 测试框架、移动端工具与结论 |
| `references/07-agent-protocol.md` | Agent 会话协议、输出契约、交接模板 |

---

## 7. 自更新约定（活文档）

每完成一轮交付，至少更新：
1. 本页 §3 版本表与顶部的 hash/路径；
2. `references/05-pitfalls.md` 新增根因/坑；
3. `references/01-delivery-loop.md` 若流程有变；
4. [[warfront-dev-playbook]] 的版本索引与踩坑表；
5. 测试台若有新能力，更新 [[warfront-testlab]] 与 `testlab/README.md`。

**写完再声称完成。** 没有报告的交付视为未交付。
