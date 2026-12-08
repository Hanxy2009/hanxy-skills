---
name: exp-plan-dev-pipeline
description: >
  凡是用 zcode 体验套餐 5.3-Flash（account:bigmodel-start-plan）跑开发/审查/测试子代理任务时加载本 skill：渠道核实矩阵、并发实时探测、断点续作编排、常见坑规避。素材=rustwar v5.2.0 全夜班真实案例（2026-11-04~06）。
metadata:
  type: project
  version: "2026-11-06.2"
---

> **2026-11-06.2 增补**：v5.2.0 全轮（R1-R7）实战后新增坑 18-21；并发实测上限 3（§3）；复检/修复角色分离原则（坑 19）。素材已扩至 S5/S9/S6/S8-progress 与 AI-STATS-v520.md。

# 体验套餐 5.3-Flash 开发管线（渠道核实 / 并发探测 / 断点编排）

证据基准：`C:\Users\WU\.zcode\workspace\default\rustwar\v5\cloud\v520\`（下称 v520/）的 STATE.md 与 S1~S4-progress.md，及 `C:\Users\WU\.zcode\agents\dev-flash.md`。所有坑均为实测案例，无虚构。

## §0 一句话路由

主会话要用 zcode 体验套餐 5.3-Flash 派开发/审查/测试子代理，或从 429/代理被取消/换渠道后恢复时，先读本 skill：**先核渠道（§1）→ 探并发（§3）→ 按断点纪律编排（§2）→ 遇坑查表（§4）→ 按 checklist 恢复（§5）**。

## §1 渠道核实矩阵（多方式验证资费落点）

背景：v5.2.0 夜班渠道三次切换（会话内子代理→zcode CLI→再回会话内），一度误判"S1 走错渠道烧了桌面账号 23.8M token"，最终资费核实定论推翻该误判（v520/STATE.md L45/L46/L53）。**结论：开发计费一律走会话内 Agent(dev-flash/playtest-flash)，zcode CLI -p 禁用于开发。**

三路验证法（用户要求核资费时至少跑齐）：

1. **权威源**：`.zcode\agents\dev-flash.md` L5 `model: account:bigmodel-start-plan/GLM-5.3-Flash`（playtest-flash 同）= zcode 体验套餐 5.3-Flash。
2. **微代理探针**：派 dev-flash"只回 OK"——11-05 下午、11-06 凌晨均 OK（STATE.md L46/L53）。
3. **CLI 探针对照**：`zcode -p "只回OK"` Turn failed / 429——两池分离实锤（STATE.md L46）。

实证对照表：

| 通道 | 计费池 | 状态（2026-11-06 定论） |
|---|---|---|
| 会话内 Agent(dev-flash/playtest-flash) | bigmodel-start-plan = 体验套餐 5.3-Flash | ✅ 开发唯一正道 |
| zcode CLI `-p`（provider=bailian-token-plan） | 百炼池 | ❌ 月配额 429 至 11-18 16:00 UTC，禁用于开发 |
| 百炼 CLI `bl` | 与 zcode CLI 是两个东西 | 本地工作站未装，勿混淆（STATE.md L46） |

历史更正教训：S1（会话内 dev-flash）本就落在体验套餐上；真正走错池的是 S2/S3 的 CLI 段（bailian 池，恰逢其月配额耗尽，STATE.md L46）。**直觉归因（"子代理烧桌面端账号"）不可靠，必须探针实证。**

## §2 编排模式（主会话=编排者）

- 主会话只做编排（读断点→派 dev-flash→验收→勾选 STATE），执行全在子代理；PLAN_v5.2.0.md L74 的六班续传制、L78 的"死代理不 SendMessage，直接派新代理读 STATE.md 续作"（rustwar-master SKILL.md L13 同范式）。
- **断点纪律四件套**（dev-flash.md 纪律 1/3）：
  1. `STATE.md` = 唯一进度事实源：阶段表勾选 + Next Action + 决策日志（每条带时间戳与结论）。
  2. `S{n}-progress.md` = 阶段断点：STATUS 行、sha256 演进表（每补丁一行，前 8 位，S1-progress.md L8-17 范式）、坑表、遗留、Next Action。
  3. 幂等补丁：锚点 assert 计数 + skipif，重跑全 SKIP 才算合格（S2-progress.md L16；锚点是 new 文本前缀时重跑会重复追加，必须 skipif 化——rustwar-master L13）。
  4. 语法门：抽出全部 `<script>` 块逐块 node --check（patches/check_syntax.py，5 块全 PASS 才收口）。
- **先红后绿**：专项 verify 先对旧基线跑出红灯（S2 0/2、S4 0/2），再对改后文件跑绿——证明断言真的在测新功能（S2-progress.md L37、S4-progress.md L26）。
- **回归口径**：verify-v520-s{n-1} 对当前文件跑（真回归门）；冻结文件（v515 两套）永远对冻结 sha 跑并逐字节复核（S2-progress.md L41、S4-progress.md L42）。
- **被取消代理的残局闭账流程**（S4 案例 STATE.md L23-28；S3 案例 L49/L51）：
  1. diff 勘察：对比现工作文件 sha 与上一完整断点（S4 入基线 16690fa1；S3 快照 mainline-s3-partial-WIP.html）。
  2. 判定缺陷类型：实现缺陷 vs 断言缺陷（S4 A/7=实现缺陷→s4f 补丁修复；S3=实现绿、文书半缺，专项已 16/16）。
  3. 补文书：补 S{n}-progress.md + STATE 勾选（S3 由 09:00 看护班补录，S3-progress.md L5-6）。
  4. 补跑回归五件套全绿后才闭账写 STATUS: DONE。
- 阶段派发顺序与顺序号（R1/R2/...）写进 STATE.md Next Action，任何班次可零上下文接手。

## §3 并发实时探测

- **k=2/3/4 微探针并行法**：主会话同时派 k 个"只回 OK"微代理，观察报错。实测（2026-11-06 凌晨，本 skill 固化任务书记录的主会话编排实测）：k=4 时 3 个成功、1 个返回 "user concurrency limit exceeded" → **当前体验套餐并发上限 = 3**。历史数据点：v5.1.5 时代上限 2，超载曾致 ZCode 崩溃（rustwar-master SKILL.md L13）。
- **并发使用原则**：
  - mainline.html / 单工件**恒单写者**（S4-progress.md L5 工作文件唯一编辑目标）。
  - 读侧可并行占位：review、docs、verify 脚本编写不落同一文件。
  - 渠道切换时先删旧通道定时任务，防双通道写同一文件（23:15 CLI 闸门 schtasks 已删，STATE.md L38/L53）。
- **每轮开始前重探**：深夜/重置后上限可能升高或恢复（11-05 下午体验套餐 GUI 池即恢复，STATE.md L53）。
- 报错语义区分：`429 insufficient_quota`（长期，见 §4 坑 6）vs `user concurrency limit exceeded`（秒级，降 k 或串行重试即可）。

## §4 常见坑表（现象 / 根因 / 解法 / 出处）

| # | 现象 | 根因 | 解法 | 出处 |
|---|---|---|---|---|
| 1 | 驱动 grep 守卫莫名停机 | 守卫 grep 交接散文里的"完成信号英文词"（DONE 等裸词）误命中 | 改哨兵文件 `v520/DONE` 判完成 | STATE.md L48；run_cli_driver.sh L18 |
| 2 | Git Bash 直调 schtasks 报错/行为异常 | MSYS 把 `/create` 等开关转成 Git 路径 | 用 `.bat` 包裹或 PowerShell 包裹调用 | register_tasks.bat L3-4（bat 物证）；任务书案例 |
| 3 | PS1 脚本解析报错 | PS5.1 按 GBK 解析非 ASCII 注释 | ps1 注释一律 ASCII only | gate_2315.ps1 L1 明写 "ASCII only, PS5.1 safe" |
| 4 | 接手文件"乱码"直接重写 | 交接误判编码；UTF-8 中文被 GBK 读出的形态像乱码 | 先 `raw[:40].hex()` 验真实编码再动手，不信交接结论 | S4-progress.md 坑 2 |
| 5 | zcode CLI 跑了半天日志空，误判已死 | CLI stdout 只在结束时一次性吐出 | 判存活看工作文件 mtime/体积增长，不凭日志空判断 | run_cli_driver.sh 全程重定向 run_n.log；任务书案例 |
| 6 | 429 重试无效 | `insufficient_quota "reset at 11-18 16:00 UTC"`=月配额耗尽，retry-after≈14 天，重试无意义 | 驱动 fast-fail（<120s 且 rc!=0）连续 3 次判死停机；等重置或换渠道 | STATE.md L49；run_cli_driver.sh L30-35；driver.log 实录 run 28 rc=1 dur=14s→caretaker 03:06 quota-dead stop |
| 7 | 同目录多会话并行写同一文件互相覆盖 | 双通道（CLI+会话内）同时开工 | 单写者纪律（§3）+切渠道先删旧定时任务 | STATE.md L38/L53 |
| 8 | 浏览器会话互踩/吃旧缓存 | testlab 单会话槽；daemon 缓存插桩 HTML | 开新前 `node lab.mjs close`；改盘后必须 close+launch | dev-flash.md 纪律 4；rustwar-master L13 |
| 9 | `python` 命令落商店占位符 | Windows 商店 stub | 全路径 `"C:\Program Files\Python312\python.exe"` | dev-flash.md 纪律 5 |
| 10 | schtasks 定时任务没跑 | 未加 /ru 时仅交互式登录才触发，夜班无人值守不启动 | 依赖断点文件+人工/看护班续作，不赌计划任务 | register_tasks.bat L3-4（无 /ru）；任务书案例 |
| 11 | 油漆桶专项 A/7 红而 A/8 绿 | rAF 分帧在 `opts.sync=true` 无头测试模式只跑一帧即 commit；默认大 chunk 单帧路径掩盖缺陷（假绿） | sync 虚拟帧循环必须在实现里显式成环；专项必须含小 chunk 多帧用例 | S4-progress.md 坑 1 + L15 s4f |
| 12 | 解析 docx/verify 输出 JSON 报 KeyError | 外部产物无 `summary` 键，schema 不定 | 解析前判键存在，缺键按空处理，勿假设 schema | 本 skill 固化任务书案例（WDY 项目） |
| 13 | daemon 传 `ai` 无效 | 参数名是 `aiCount` 不是 `ai` | 按 session.mjs 实参名传 | S1-progress.md 坑 2 |
| 14 | spectate 后 cfg.ais 被重置 | spectateBtn/singleBtn 硬编码重置 cfg.ais | 自定义队伍配置在点击后再 setAIConfig | S1-progress.md 坑 3 |
| 15 | UI 断言偶发 "Execution context destroyed" | backFromWorkshop 与 pushState 同拍 popstate 竞争 | 测试流程 back/open 分拍 + 350ms sleep | S1-progress.md 坑 1 |
| 16 | 渲染模式断言取不到 RW/__V501 | RW 桥只在 headless 注入 | DOM/RW 断言放 Part A（无头），渲染 UI 放 Part B | S1-progress.md 坑 4；S2-progress.md 坑 1 |
| 17 | 沙盒渲染测试放置被拒 | S1c 起放置有扣费闸 | 放置前 `__M515.setCredits520(0,100000)` | S2-progress.md 坑 6 |
| 18 | 复检 LAN 部署件字节与本地对不上 | nginx 给 game5.html 注入 41B `<script src="/rw-switch.js?v=4">` | 对照用「本地 sha+41B 注入」规则；先拉 LAN 快照存证再逐字节比对 | S8-findings.md；s8fix 报告（1092d0be/5edd79af 两例） |
| 19 | 复检发现 P1 却由同一角色顺手改码 | 审/改同角色会混淆验收独立性 | 复检（playtest-flash）只审不修、findings 断点落盘；修复另派 dev-flash→再复验闭环 | 本轮 S8 两轮实例（P1 修复→复验 PASS） |
| 20 | 内容产物（demo 模组等）被导入端拒绝 | 生成物没先查校验契约（如地图 w/h∈[16,120]） | 产内容前先读校验函数，按契约取最小合法值并如实记偏差 | R7 报告：demo 8×8→16×16 |
| 21 | 凭小样本调 AI/平衡参数引入回归 | 3 局样本方差极大（v5.1.9 教训） | 调参前跑 10+ 局对照统计，只统计不改码的先行（R7：存活 4/10、陷落中位 556s→建议项挂账） | v520/AI-STATS-v520.md；v517 REPORT 同教训 |
| 22 | python 补丁字符串里 `\uXXXX`/`\r` 经 heredoc 传入后匹配失败 | 工具链吃反斜杠序列 | 用 `chr(92)` 构造反斜杠，或把补丁写成 .py 文件再执行（R9 emoji 修复两连败实录） | R9-progress.md |
| 23 | 对象字面量方法行尾加 `// 注释` 吞掉行尾 `}`/`},` | 行内注释生效到行末， 方法闭合被注释（S9 坑 5 再犯） | 注释放行上方或行尾逗号之后；改完必跑语法门 | patch_s11d D3 setSpeed 行实录 |
| 24 | 夜间跑批 16× 满载→风扇吵醒用户 | 23:00-7:00 无人值守跑批用高速 sim | 跑批脚本接夜间限速（23-7 点自动 4×，--speed 覆盖）；游戏内倍速同口径封顶（v51NightCap）；新约定见 §7 | v520/STATE.md 2026-11-07 01:0x；patch_s11d |
| 25 | 后台代理 stall 报警误判为卡死（或反之漏判） | 15min 无进展既可能是长测试也可能是真僵死 | 四判据全中才停：无新模型请求＋无工具完成＋无子进程＋断点/产物零增长；任一存活迹象=慢任务放行 | 数学解析接管 2026-11-20（批次一 00:57 僵死实例） |
| 26 | 代理僵死后查不到证据，rollout/output 文件消失 | 宿主会清理僵死代理的 rollout jsonl 与 output.txt（仅剩 metadata.json） | 存活期快照才是证据：调用中就核对 rollout 的 provider/model 元组；死后只有 metadata.profileSnapshot（派发配置≠运行事实） | 同上（agent 目录仅剩 metadata.json 实录） |
| 27 | rollout 日志出现小写 modelId（如 `glm-5.3-flash`）疑似降级 | 是同一请求 `request.body.model` 的 wire 格式，外层元组仍 `{GLM-5.3-Flash, account:bigmodel-start-plan}` | 逐条查完整行：与外层元组同请求共存=正常；跨请求出现别的池=真降级，立即叫停 | 数学解析接管 2026-11-20（批次二 8 条小写记录甄别实录） |
| 28 | 单代理长时间运行后静默僵死（无报错） | 偶发挂起，原因不明；池探针正常 | TaskStop → 重跑三步 SOP+探针（区分单代理挂起 vs 池死）→ 断点文件续作派发，续作任务书加「每写完一题立即落盘、长命令分段」防再发 | 数学解析接管 2026-11-20（探针2=8.7s 过→续作 11.5min 完成全程） |

## §5 恢复流程 checklist

**429 后**：
1. 停驱动、清进程（fast-fail 判死或看护终止，参照 driver.log 03:06 caretaker stop）。
2. 快照 WIP（如 mainline-s3-partial-WIP.html）并记录 sha。
3. 清点已落盘工件（补丁/专项/verify JSON），判定断点完整度（S3 案例=实现绿文书半缺，STATE.md L51）。
4. 换渠道或等重置后，首 run 只做：diff 勘察 WIP vs 上一完整断点 → 补成正式补丁或安全重做 → 补文书 → 回归全绿 → 续新阶段（STATE.md L49/L53）。

**代理被取消后**：§2 残局闭账四步（diff 勘察→判定缺陷类型→补丁/补文书→回归全绿后 STATUS: DONE）。注意：补丁幂等性未验证的（如 patch_s3a/b），重放先 dry-run（S3-progress.md L10）。

**换渠道后**：①跑 §1 三路验证定资费落点 ②重探并发上限（§3）③删旧通道定时任务防双写 ④确认续作基线 sha（下一渠道首 run 以最近全绿 sha 为基线）⑤一切结论写回 STATE.md 决策日志。

## §6 与本机其它 skill 的关系

- `rustwar-master`：项目总控（SPEC/PLAN/testlab 范式、子代理接力）。本 skill 只管"体验套餐渠道与编排"这一层，工程细节以它为准。
- `deepseek-harness-cli`：zcode CLI 安全姿势——从别的 agent 宿主调 zcode 必须 `env -u ZCODE_OFFICIAL_ENDPOINT ZCODE_HOME='C:\Users\WU\.zcode' zcode.cmd -p ...`（其 SKILL.md L70），否则 exit=1 甚至把 114MB home（含 credentials）迁移进 cwd；cwd 出现 `.zcode-home/` 即中招，整目录删除后按安全姿势重跑（L72）。已实装于 run_cli_driver.sh L22-23。
- `dispatching-parallel-agents`：并发派发通用法；本 skill §3 是体验套餐配额下的具体约束。
- `verification-before-completion` / `executing-plans`：断点与验证纪律的通用版；本 skill §2/§5 是其在多渠道子代理场景的特化。
- `glm53-trial-quota-routing`：派发前路由铁律（三机制谁能真调体验套餐 + 三步验证 SOP + 池死亡处置）。分工：它管「派发前能不能派」，本 skill 管「派发后怎么编排」。
- `night-quota-dev-flow`：夜航额度开发预约五要素（流程蓝图）；本 skill §8 是同一场景的主会话标准动作序列，配对使用。
- `night-cpu-quiet-mode`：系统层夜间限频（23:30-06:40 CPU 70% 固定封顶，开发类负载不受限）——本 skill §7 是游戏仿真层限速（4×），两层互补：系统 cap 兜底，§7 管对局倍速。

## §7 夜间 CPU 纪律（2026-11-07 用户指令；系统层限频见 [[night-cpu-quiet-mode]]，2026-11-19 起 CPU 70% 固定封顶）

- **23:00-7:00 一切对局/模拟速度上限 4×**（风扇噪音防扰眠）；白天恢复 16×。
- 跑批脚本统一接 `NIGHT520` 探测（`h>=23||h<7` → 4×，`--speed` 可覆盖）——本机 testlab/verify 全部脚本已接入；新脚本照抄三行模板。
- 游戏内对局倍速同口径：`v51NightCap()` 封顶 UI 倍速条与 RW.setSpeed（用户夜间挂机/遗留对局同样受保护）。
- 长跑批（10 局统计等）安排：4× 下 10×600 游戏秒 ≈ 30 分钟；先 `node lab.mjs stop` 清插桩缓存再跑。

## §8 预约长程开发夜班标准流程（用户常用模式，2026-11-10 固化）

触发语式：「X点会有体验套餐免费额度，规划长程重任务，跑到明早9点，错峰，尽早发起，固化流程」。标准动作序列：

1. **T-2h 统一进度**：读工程 STATE.md 尾+Pi/WU 双服 health+grep 遗留声明；「浏览其他开发对话」=读云库 context 与各 S*-progress（不读原始聊天）。
2. **简单遗留先清**：可本地完成且不烧套餐的（funnel 复验/自启注册/文档行）当场清；需额度或提权的（UAC 无人批）记「受阻移交夜班」。
3. **规划落盘**：`R{n}-PLAN.md` 写明——闸门时刻/通道纪律（子代理计费存疑即转主会话直做）/轮次（重要性排序，每轮带验收口径）/试点规则（3 局或 2 并发先行）/预注册判据（达标线与回退线**先写后测**防事后归因）/失败处理（自动读明细→修≤2 轮→回退该轮补丁，不阻塞后续）/错峰检查（schtasks+CronList+旧 OffPeak banner 报废）/硬截止（wrap schtasks 或 STATE ALL-DONE）。
4. **废旧任务报废**：旧 PLAN 文件头加 banner（旧触发任务只许探针+记 STATE 后结束，防双写）。
5. **等闸**：后台 bash 轮询至闸门时刻（通知唤醒主会话）；到点→微探针（失败=按用户指令暂停，记 STATE 即止）→并发重探（k=2/3/4）→按轮派发。
6. **窗口纪律**：夜间 4×（§7）；每轮 ~50min 子包边界收口；试点先行；token 记账进 STATE；预算未知→前紧后松。
7. **收官**：版本定版+deploy 全断言+REPORT/TUNING/STRESS 文书+云库+master skill 版本表+本 skill 坑表增补。

案例锚点：v520/R13-PLAN.md（2026-11-10 版，R9-R12 各 progress 为分轮实录）。
