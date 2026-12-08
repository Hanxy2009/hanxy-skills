---
name: skill-registry
description: 本地工作站 skill 分级调用总闸（L0 规则/L1 路由/L2 领域/L3 云端）——任何任务开工选层、判断"该用哪个 skill"、新建 skill 登记归域、或遇到两 skill 职责重叠时加载本表；含 20+ 域入口映射、候选待固化清单、维护规则。
---

# skill-registry — 本地工作站 skill 分级调用注册表

> 建立动机（2026-11-26）：224+ skill 无统一调度，同主题 skill 爆炸（路由×3、夜间×2、玩客云×6）导致误触发/漏触发。本表是唯一选层入口；由周巡检全量复核、每任务增量维护。

## 分级定义（自上而下，命中即停）

| 层 | 内容 | 何时用 |
|---|---|---|
| **L0 规则** | `AGENTS.md` 硬性小节（电源/夜间限频/上云/<phone> 红线/每任务扫描/复盘/经验铁律） | 永远自动生效，零检索 |
| **L1 路由** | 本 skill（选域）+ memory `hardware-status.md`（设备现状）+ **云端库索引 `wky-INDEX.md`**（库里有什么/别机在跑什么/接管评估——位置 workspace 与 `E:\clouddisk\.index\wky-knowledge-index\`，周巡检再生）；项目任务加项目总控 | 每个非一句话任务开工 |
| **L2 领域** | 下表入口 skill，按触发词加载 1–3 个 | L1 选定域后 |
| **L3 云端** | `wkycloud recall` → show top1-2 → 必要时 --archive | L2 无命中 / 需要最新会话实录 |

禁止：单任务加载 >3 个 SKILL.md；同域两 skill 都命中时按其互引「分工一句话」只取其一。

## 域 → 入口 skill（L2 速查）

| 域 | 入口（★=总控） | 同域备选（先看互引分工） |
|---|---|---|
| warfront 项目 | ★warfront-master | warfront-dev-pipeline/debug-playbook/testlab、rts-dev-kit、exp-plan-dev-pipeline（5.3-Flash 编排） |
| 模型路由（内部池） | glm53-trial-quota-routing | night-quota-dev-flow、bailian-model-recommend、minimax-m31flash-cn、zcode-custom-model-provider、zcode-model-prompt-adaptation |
| 闲时任务/offpeak | ★offpeak-relay（§八=任务分诊/产能/建票参数） | night-quota-dev-flow（夜间 cron+子代理）、glm53-trial-quota-routing（池路由铁律）、onecloud-task-sync（归档） |
| 模型路由（外部中转） | opus-model-routing | deepseek-harness-cli |
| 决策/搜索 | decision-search-routing | bailian-harness-mcp（百炼 Token Plan Harness 权益 MCP 接入/免费额度通道）、bailian-decision-model、bailian-gen（图/视频/语音生成入口）、bailian-web-search、bailian-protocol（bl 家族共享协议）、tavily-*（research/search）、coding-plan-mcp |
| 硬件电源 | ★remote-wake-control（含 MSI 电源策略） | night-cpu-quiet-mode、resource-watchdog、msi-resource-index、safe-cleanup、hackintosh-opencore-plan |
| 跨设备/<phone> | cross-device-task-relay | k40-acc-charging、tiny-container-android、android-dev-env、winlator-android-pc、silent-install |
| 网络/家庭基建 | ★win-home-server | lan-file-share/screen-control/video-streaming/security-audit、public-file-transfer、wu-private-cloud、docker-selective-start、local-deploy-troubleshooting |
| 玩客云 | ★wky-agent-cloud（共享库客户端） | wky-onecloud-portal（登录地图）、wky-file-hub、wu-private-cloud（WU 两盘私有云 E=云盘/D=本机扩展）、onecloud-flash、onecloud-task-sync、onecloud-data-safety、quarkclouddrive |
| Windows shell | ★win-shell-interop（8 坑） | bat-script-guide、env-manager、sandbox-permission-fix、dsh-desktop-management、zcode-mcp-process-hygiene、zcode-plugins-workflows、zcode-local-relay、github-downloader |
| TTS/语音 | ★tts-assistant（路由入口） | tts-infer（引擎手册）、gpt-sovits、qwen-omni-tts-loop、stt-dual-engine-dev、capswriter-voice-input、wechat-audio-dialogue、bookln-listen2docx |
| 音乐 | ★music-agent-workstation | bitwize-music、sound |
| OCR/文档转换 | turboocr-local-api / wps-ocr | scanned-worksheet-retype、foldread-pdf-reader、oxr-document-parsing、markitdown-skill、minimax-docx/pdf/xlsx |
| 试卷/题库排版 | exam-typeset-auto | exam-layout-compact、exam-chunk-marking、exam-highlight-chunk-digitization、zujuan-xkw-automation、question-bank-studio、jiexi-norm |
| 词汇/背诵资料包 | vocab-recite-pack | en/gaokao 系（gaokao-solving-playbook、gaokao-*-essay 等）、yuwen-essay-grading、homework-grading-pipeline |
| 教学 PPT/课件 | exercise-ppt-generator | pptx、ppt-content-preserving-redesign、frontend-slides、mindmap、edu-resource-research、notebooklm |
| 视频/动效 | ★anim-video-router | video-editing、video-shotcraft、onetake、code-animation-prompts、av-capability-map、video2code:*、video-agent-kit:*、social-video-folder-autocutter、video-link-downloader |
| 相机/摄影 | a6700-photo-post-pipeline | a6700-slog3-toolkit、sony-camera-remote-control-and-crskd、handbrake-cli、davinci-resolve-* 系 |
| 电子硬件 | ★cad-pcb-agent-pipeline | kicad、jlcpcb、spice、freecad-scripts、bom-sourcing-cn、emc、nfc-card-reading |
| 游戏开发（非 warfront） | rts-dev-kit | godot-* 系、blender-* 系、bevy-genre-rts、game-ai、ai-behavior-trees-utility-ai |

## 候选待固化（重复 ≥2 次才晋升；周巡检处理）

1. **OCR 校订对照管线**（裁高清图定点核对→「教材校订对照表」；duanyu_ocr/handwriting-ocr/english_handouts/bio_recite ≥4 例）——校订环节已并入 vocab-recite-pack，独立 skill 待与其他 OCR 场景合并评估
2. **多模型协作宣传片流水线**（协商→Remotion 写码→审美批判→实机复检；11-24/25 密集出现，项目进行中，先观察）
3. **A4 试卷重排 reflow**（exam_a4_reflow×2、hb9_bio_midterm_reflow、打印版×2）——先对照 exam-typeset-auto 是否已覆盖再决定
4. **数学解析规范**——jiexi-norm 已有，对照 math-parse-system/解析规范_20261119 补齐
5. **行健风云 / zw_framework / 体系框架**——新项目，等第二轮重复

## 维护规则（自更新，硬性）

1. 新建 skill → 当次登记进上表对应域（一行，★ 仲裁给总控）+ description 必须含触发词
2. 两 skill 职责重叠 → 互加「分工一句话」引用，不合并不删除
3. 候选晋升：同一操作流程重复 ≥2 次 → 周巡检固化为 skill 并移入表中
4. 本表由 automation-d8c6c709（周三/周六 03:00）全量复核；每任务增量维护（新建/改名/废弃都要动本表）
5. 经验/规则类沉淀去向：跨域铁律 → AGENTS.md「经验铁律」；全集 → memory `distilled-experience.md`；领域细节 → 对应 skill 坑表
