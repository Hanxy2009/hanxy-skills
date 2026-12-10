---
name: warfront-promo-video
description: 战争风云（HTML5 RTS）实机宣传片全流程技术管线——运算/渲染分离、快照素材池、索引与 pick 评分、多模型双评（omni/氢/vl/opus/GLM）、EDL+倍速+真实性分级、验收判据、以及本项目所有踩坑。触发词：战争风云宣传片、实机 PV、快照渲染、edl、rwq、素材分级、倍速、审片。适用于 warfront 项目复用，也可作同类"游戏实机演示 Agent 管线"的模板。
---

# 战争风云实机宣传片管线（v5.8.x · 2026-12-04 定版）

> 一句话架构：**仿真端只管"发生了什么"，渲染端只管"看起来怎样"，索引端管"能不能用"，模型端管"好不好"**。
> 工作区：`C:\Users\WU\.zcode\workspace\1795445370684-35cc8c0b-b6c7-4c91-86a1-0c9a36a0fb14\promo\`
> 游戏：`C:\Users\WU\.zcode\workspace\default\warfront\v5\cloud\`（主线 `v520/mainline.html` 禁改；支线 `v56/`）

## 0. 资产地图

| 层 | 文件 | 作用 |
|---|---|---|
| 支线生成 | `rec3/patch_export.py` + `rec3/anchor_check.py` | 主线→`v56/export-mainline.html`（RWX + P0–P17），锚点断言=1 才生成 |
| 版本戳 | `v56/export-meta.json` + `base-<ver>-<sha>.html` + `node_sim/engine.json` | 素材可追回确切基线（存档不带版本号！） |
| 仿真 | `node_sim/{shim.js,runner_v5.js,probe_582.js,diag_rings.py}` | Node 无头开局/步进/落快照/索引卡 |
| 素材池 | `node_sim/out_*` + `k40/pulled/v5/out_*` | `match.json`(索引卡)/`record.json`(游戏自带分析)/`output.jsonl`/`*_d/_p/_n` 快照 |
| 索引 | `rec3/index/{build_index.py,rwq.py,matches.json,shots.json,INDEX.md}` | 68+ 局、2000+ 镜头、authenticity A/B/C、pick 排序 |
| 渲染 | `rec3/drive_export2.py` | 快照→take.mp4：`--chrome/--clean/--no-rings/--cam-follow nuke/--rwx-fire/--rwx-slow/--speed 2\|4/--zoom/--push/--drift` |
| 剪辑 | `rec3/edit6.py` + `edl_*.json` | 半拍卡点+字幕+角标+duck+淡出+片尾分层 |
| 质检 | `rec3/{shot_thumb.py,vl_score.py,verify_v5.py,music_measure.py,hydrogen_call.py}` | 单帧出图、VL 六维、验收、音乐特征、氢直连 |
| 文档 | `arena/{PLAN-VIDEO-2026-12,DUAL-REVIEW-LOG,TOKEN-COST-2026-12,MSI-RENDER-RESEARCH,MSI-RUNBOOK,IDLE-LEDGER-promo}.md`、`rec3/storyboard/*` | 方案/日志/成本/迁移/账本/规范 |

## 1. 标准工作流（顺序即纪律）

1. **上游体检**：`python rec3/anchor_check.py`（链式补丁按应用顺序累计计数，miss 必须=0）→ 看 `menuVer` 版本串与文件 mtime（主线常被并发开发轮改动）。
2. **生成支线**：`python rec3/patch_export.py [SRC] [DST]` → `python rec3/extract_js.py`（写 `game.js`+`engine.json`，**必须 LF**）。
3. **冒烟**：`node node_sim/probe_582.js --map m13`（23 项硬指标；"没报错"不算通过）。
4. **仿真批量**：WU `runner_v5.js` + <phone> 4 worker（`k40/batch_v5.sh jobs_v5[abcd].txt`，`su 10252 -c "setsid nohup … &"`）。参数：`--aisup --secs --maxsecs --minq --dense --need-nuke --stage-turret --test-nuke --tag`。
5. **回收+索引**：root cp→`/data/local/tmp`→`adb pull`（`MSYS_NO_PATHCONV=1`）→ `python rec3/index/build_index.py`。
6. **选镜头**：`rwq.py shots --kind battle --sort pick --min-act 60`（pick=0.45·q/10+0.55·VL/10；act=该秒命中增量，避开"对峙摆拍"窗）。
7. **设计**：opus 5.5 + Gemini 氢 出 `storyboard/VISUAL-SPEC-vN.md` 与 `edl_preview_vN.json`。
8. **试听**：`music_measure.py` 出特征表 → `bl omni --audio` 审听 → 氢 交叉（多模态 504 时改文本裁决并标注）。
9. **渲染**：`drive_export2.py`（倍速 `--speed 2|4`，圈噪 `--no-rings`，核弹 `--cam-follow nuke`）。
10. **剪辑**：`cd promo && python rec3/edit6.py --edl rec3/edl_*.json --out rec3/out/*.mp4`（**必须从 promo/ 目录跑**，src 路径相对 promo/）。
11. **验收**：`python rec3/verify_v5.py`（改 EDL 后记得同步改脚本里的路径）+ `python rec3/tempo_probe.py <mp3>`（像素级：动作占比、角标亮度、数字与索引一致）。
12. **双评+上云**：omni（过程+最终）+ 氢（最终）+ vl（帧）→ 结论写 `DUAL-REVIEW-LOG.md` → `wkycloud` 推产物/复盘/memory → **回写本 skill**。

## 2. 关键常数（改前先想为什么）

- 音乐网格：**旧 04_assault(118s)=123bpm**（半拍 0.24390）；**OST 5.7.1 新 04_assault(66s)=126bpm**（拍 0.47619、半拍 0.238095，`music_offset=19.0476`=第40拍使 climax 27s 落 PV 第 8s）。新曲普遍 60-75s，**120s 主 PV 必须循环或拼接**；03_base 无稳定节拍不可卡点。
- 三方 BPM 打架时用 `rec3/tempo_probe.py` 的 `half_ratio/double_ratio` 判半频歧义（0.999→×2）；**氢的 BPM 不作测量值**（memory `model-aliases`）。
- 旧条目 123bpm：一拍 0.48780s、半拍 0.24390s；`music_offset` **必须落在拍网格**（75.0 错、74.6341=第153拍对），否则全片切点系统性偏拍 ~0.2s。
- 母带目标 **-14 LUFS / TP ≤ -1.5 dBTP**；OST 5.7.1 母带规范 -15~-16.5 LUFS（新曲在 `music_deploy/`，非 `music/`）。
- 字幕：`fontsize=56`、`y=h-160`、`x=w*0.05`、琥珀 `0xfcd44c`+黑底 box；**禁入 x=40%-60% 中心横带**。
- 数字角标：右上 **x=w-520**（w-280 会压小地图），三层 56/18/12px，S2 全段常驻，数字必须等于 `matches.json` 字段值。
- 渲染速度基线：1080p60 约 5.4-9.8 fps 墙钟（`--speed 2/4` 不增加渲染成本但覆盖更多游戏秒）。
- 快照语义：`_d`=高分窗（可重仿真）、**`_p`=发射前一帧（唯一能拍到弹体的素材）**、`_n`=连拍静帧（瞬态实体不进存档，不可重仿真）。

## 3. 真实性分级（红线，随元数据全链路透传）

| 级 | 条件 | 可用宣称 |
|---|---|---|
| A | 看海真 AI 自主（`setup.test_nuke=false` 且无 stage_turret） | 「AI 自主核弹/超武破局」 |
| B | `--stage-turret` 预置反核塔（拦截判定仍是游戏真实逻辑） | 「反核拦截演示」，**不得**称 AI 自主反核 |
| C | `--test-nuke` 脚本造井灌弹 | 仅视觉样例/工装讲解 |
| 倍速 | `--speed 2\|4` 或 `--rwx-slow` | 角标必须写「×2/×4 倍速」「慢放」；1× 段可写「未加速」 |

数字口径：`combatStats.dmg` 是**敌对命中次数**不是伤害点数；对外说"交火次数"。

## 4. 支线补丁目录（全部 flag 门控，主线零改动）

P0 净屏小地图 · P1 超武线可达 · P2/P2b 核弹井门槛与上限 · P3/P3b AI 核弹决策（**必须挂在 aiTechTick 之前**） · P4/P5/P7/P8/P9 超武线建造与选址 · P10 取数（matchLive/matchEnd/nukes/rads/silos） · P11 补调 loop 采样器（否则 record 空壳） · P12 反核塔进防御序列（**必须挂在 bTypes 赋值链之后**） · P13 射程圈 · P14 迷雾/探明画布 · P15 矿点光环 · P16 支援车光环 · **P17/P17b `__RWX_EMPL_SHIELD`＝青绿软边大圆真源**（drawUnit 内 empl 护盾环，半径 180 世界像素）。

## 5. 硬坑表（每条都真实踩过）

| 坑 | 现象 | 对策 |
|---|---|---|
| job 文件 `--ais "a,b"` 带引号 | 引号成字面量→team=NaN→开局崩，**目录照样创建** | 参数不加引号 + runner 端净化告警 |
| `pkill -f runner_v5` | 先杀掉执行它的 shell，旧新 worker 并存写同目录 | `pkill -f "[n]ode runner_v5"`，杀后查并发写 |
| 证伪无命中计数 | "关掉没变化"其实是**空测** | 开关必带 HIT 计数；HIT=0 不算证据 |
| 单帧比对机位漂移 | 89% 像素差全是假信号 | freeze 后钉 cam/时间/随机源；同 tick 配对 |
| 有量化签名的视觉问题 | 逐个加开关试 4 次全错 | **API 级录制探针**（monkeypatch `ctx.arc` 按半径窗记录调用栈）一帧直出 |
| 瞬态实体 | 从飞行中快照 load 后 `nukes()` 为空 | 只用 `_p` 重仿真 |
| playwright 截图超时 | 活跃 rAF 占满渲染线程 | 先 `RWX.freeze(true)`；`animations='disabled'` |
| `python -I` | playwright 找不到（屏蔽 user site） | 需要用户级包时不要 -I |
| `bl --prompt` 多行 | 被 npm shim 截到第一行 | 提示压成单行 |
| 中文 print 经 ssh/管道 | 进程直接崩（PYTHONIOENCODING 运行时设置无效） | `sys.stdout.reconfigure(encoding='utf-8',errors='replace')` |
| 命令行 >8KB | 「命令行太长」静默失败 | gzip+b64 下发（≤4KB） |
| adb 取 Termux 文件 | pull 返回空 / exec-out 挂住 | root cp→/data/local/tmp→chmod 777→pull |
| Windows CRLF | 跨机 md5 对不上、目录脏名 | 脚本显式 `newline='\n'`；比对归一化 md5 |
| edit6 从错目录跑 | src 相对路径找不到 | 一律 `cd promo` 再跑 |
| EDL card 不在 segments | 总长少 2.4s、`-t` 把片尾截掉 | 转换器必须断言总长；card 时长先 probe |
| 变量遮蔽 | 角标循环复用 `parts` 名 → concat 拿到 tuple | 工具函数里禁用外层变量名 |
| 倍速改造后命中视觉仍弱 | 双评都指「有轨迹无结果」 | **不伪造焦点**：字幕退回「核弹飞行 · ×4 倍速 · 演示」，真命中镜头列为下轮素材任务（放宽 `_p` 判据后重跑核武专项） |
| playwright `Page.goto` 30s | 机器负载高时 1.9MB 页面加载超时，段渲染 rc=1 | 超时提到 120s（`drive_export2`/`diag_rings` 均已改） |
| duck 用 `volume=enable` | 音量阶跃会爆音 | 改 `volume='if(lt(t,…)…)':eval=frame` 线性斜坡，释放 60ms（氢建议 50-80ms） |
| 宿主子代理档位报错 | `reasoning-level-missing/not-supported` | 定义加 `$<level>` 需重启会话；改走 API 直连（`rec3/hydrogen_call.py`） |
| 氢多模态 | 音频/图像输入 HTTP 504 | 文本证据裁决 + 标注；下轮重试 |
| GitHub 不可达 | clone/zip 全挂 | jsDelivr 取 SKILL.md/README（`cdn.jsdelivr.net/gh/<owner>/<repo>@main/<file>`） |

## 6. 模型分工与成本（2026-12-04 定版，详见 memory `model-aliases`/`model-pricing-2026-12`）

- 艺术设计+视频制作 = **Gemini 氢 + opus 5.5**；推理 = **GLM-5.4 + 主会话**；
- **视频/音频审查 = qwen3.8-omni-flash（过程+最终）+ 氢（最终）**；帧级质检 = qwen3-vl-plus；
- 实操（渲染/脚本/设备/上云）= **主会话**。
- 成本量级：多模态审片 37 次 ≈ ¥0.2；长上下文代理 236 万 tokens ≈ ¥2.2（占现金 65%）；
  给设计模型**预烘事实文件**可砍 60-80% token。

## 7. 与已装 skill 的关系

- `ffmpeg-skill`（本地 FFmpeg 42 工具 + SPEC 契约）：借它的**链序纪律** colour→cut→join→silence→fit→caption/overlay→sync→audio→loudness→export 与"先 probe 再动手、verify 看 --json 数字"。本项目执行器仍是 `edit6.py`（游戏快照管线专用，参数不可由通用工具替代）。
- `video-use`（对话式剪辑 hard rules）：**字幕必须放在滤镜链最后**、**每个段边界 30ms 音频淡变防爆音**、EDL 为唯一剪辑决策、输出统一落 `edit/`。→ 待办：给 `edit6.py` 段间加 30ms afade（当前只有整片淡入淡出）。
- `davinci-resolve-*` + `MSI-RUNBOOK.md`：Resolve 档（人机共驾）；CI 档走 melt/ffmpeg；字幕与母带固定留 ffmpeg。

## 8. 持续更新机制（硬性）

每次跑完本管线相关任务，必须：① 新坑写进 §5；② 新常数写进 §2；③ 新补丁写进 §4；④ 分数轨迹与遗留项追加进 `arena/DUAL-REVIEW-LOG.md`；⑤ `wkycloud publish-skill warfront-promo-video --domain warfront --with-assets` 上云。
判据：下次会话能只读本 skill 就复现整条链路，不需要翻对话。
