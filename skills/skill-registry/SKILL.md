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
| **L1 路由** | 本 skill（选域）+ memory `hardware-status.md`（设备现状）+ **云端库索引 `wky-INDEX.md`**（库里有什么/别机在跑什么/接管评估——位置 workspace 与云盘 `.index\wky-knowledge-index\`（现挂 F=KESU2，盘符随漂移，认卷标）；周巡检再生）；项目任务加项目总控 | 每个非一句话任务开工 |
| **L2 领域** | 下表入口 skill，按触发词加载 1–3 个 | L1 选定域后 |
| **L3 云端** | `wkycloud recall` → show top1-2 → 必要时 --archive | L2 无命中 / 需要最新会话实录 |

禁止：单任务加载 >3 个 SKILL.md；同域两 skill 都命中时按其互引「分工一句话」只取其一。

## 域 → 入口 skill（L2 速查）

| 域 | 入口（★=总控） | 同域备选（先看互引分工） |
|---|---|---|
| warfront 项目 | ★warfront-master | warfront-dev-pipeline/debug-playbook/testlab、rts-dev-kit、exp-plan-dev-pipeline（5.3-Flash 编排） |
| 模型路由（内部池） | ★glm-personal-priority（2026-12-20：GLM-5.4/GLM-5.3-Flash 个人套餐优先阶梯、5.4 门控、回退、周审计） | glm53-trial-quota-routing（体验池溢出，可选）、**agent-model-swap（子代理换芯四件套/档位兼容/账号套餐≠key）**、qwen4-local-dispatcher、night-quota-dev-flow、bailian-model-recommend、minimax-m31flash-cn、zcode-custom-model-provider、zcode-model-prompt-adaptation |
| 闲时任务/offpeak | ★offpeak-relay（§八=任务分诊/产能/建票参数） | night-quota-dev-flow（夜间 cron+子代理）、glm53-trial-quota-routing（池路由铁律）、onecloud-task-sync（归档） |
| 模型路由（外部中转） | opus-model-routing | deepseek-harness-cli、glm54-heavy-reasoning-subagent（清言 GLM-5.4 重推理）、glm54-game-design-subagent（游戏策划模式）、zhipu-qingyan-glm54-api（清言逆向网关）、workbuddy-hunyuan-subagent（免费混元）、free-model-channels（免费通道总注册表：现有+扩充候选）；咨询/验收子代理：consult-opus55、**consult-opus56（创意方案/高难裁决，12-22 用户点名）**、consult-glm54、verifier-deepseek、verifier-multimodal（agents 定义） |
| **本地 LLM（MSI Strata/qwen4）** | ★qwen4api-gateway（本地工作站 网关 :18805，含成本口径/坑表） | strata-local-llm（MSI 引擎配方）、qwen4-local-dispatcher（个人 GLM 调度/双轨/降级）、qwen4-monitor-ui（悬浮窗）、msi-task-scheduling（无人值守跑批纪律） |
| **双模型验收** | ★dual-model-acceptance（AGENTS.md 12-08/10 硬性：开工咨询/完工验收/状态机；2026-12-20 默认验收=verifier-deepseek/个人 GLM-5.3-Flash，高 stakes→verifier-glm54/个人 GLM-5.4） | 开工咨询分流：视觉/审美→consult-opus55，架构/成本→consult-glm54（个人 GLM-5.4），音频/感知→gemini-4-hydrogen（氢）→qwen3.8-omni 降级；艺术设计必须氢全链路；完工 verifier-deepseek（+verifier-multimodal） |
| **Agent Team 编排** | ★agent-team-flow（Super Agent 单入口 + 角色 Skill 隔离 + Agent Flow 状态机/白板/卡片 + profiles；flows: research-report、dev-round、content-delivery、release、game-dev-round、qwen4-dispatch、maintenance；profiles: warfront/xjfy/qwen4/maintenance） | dual-model-acceptance（flow 内 verify 步骤）、offpeak-relay（dev-round 账本衔接）、writing-plans、qwen4-local-dispatcher/msi-task-scheduling（Qwen4 profile）、wky-agent-cloud（maintenance 上云） |
| 决策/搜索 | decision-search-routing | bailian-harness-mcp（百炼 Token Plan Harness 权益 MCP 接入/免费额度通道）、bailian-decision-model、bailian-gen（图/视频/语音生成入口）、bailian-web-search、bailian-protocol（bl 家族共享协议）、tavily-*（research/search）、coding-plan-mcp、**bailian-* 系（12-24 重挂 symlink，百炼 CLI hub：bailian-cli、bailian-gen、bailian-managed-agent、bailian-finetune、bailian-protocol 等）** |
| 硬件电源 | ★remote-wake-control（含 MSI 电源策略） | night-cpu-quiet-mode、resource-watchdog、msi-resource-index、safe-cleanup、hackintosh-opencore-plan |
| 跨设备/<phone>G | cross-device-task-relay | k40-bhouse-node（<phone> 异地 B宅常驻节点：远程 root/filehub/网关/心跳）、k40-acc-charging、tiny-container-android、android-dev-env、winlator-android-pc、silent-install、**xaga-compute-node（11T 锁机算力节点：高峰 heavy 直派/转码/编译，job 脚本铁律）** |
| 成本/上下文治理 | ★token-budget-hygiene（Token 纪律细则：预算/compact/账本交接/请求保险丝/水位计/周 KPI） | cross-session-coordination（跨会话独占资源协商+恢复验收）、session-title-hygiene（会话标题体检/改名）、zcode-model-prompt-adaptation（预注入/分模型提示词）、session-context-mining、glm-personal-priority（个人套餐优先路由） |
| 巡检/治理 | ★skill-registry | session-context-mining（会话上下文增量挖掘→规则/skill 固化；每两天巡检融合）、cloud-asset-curation（云资产盘点，勿与 skill 整理重复）、wu-hardware-stability-audit（硬件稳定性巡检，已移交硬件会话）、**memory-recall-hint（跨会话事实自动召回：hook 注入+fact_index+fact_add.py 写侧）**、local-cron-system（本地工作站 定时任务四层体系/防循环七军规/registry 看门狗） |
| 网络/家庭基建 | ★win-home-server | **★storage-routing（落盘分流总闸：卷标定位/类别解析/掉盘纪律）**、**storage-refactor（全家庭存储重构固定 7 阶段：盘点→分类商讨→方案→白天实施→两轮验收→收尾）**、lan-file-share/screen-control/video-streaming/security-audit、public-file-transfer、wu-private-cloud、docker-selective-start、local-deploy-troubleshooting、**<pi-node>-host-ops（<pi-node> 主机运维/连不上排查/防火墙 pi_filter/端口地图）**、**★zongkongtai-console（家庭多设备总控台：设备监控/控制/曲线 + 算力统一派发 dispatch.py：ZCode 会话可外派任务优先派 pi/k40/any）** |
| 玩客云 | ★wky-agent-cloud（共享库客户端） | wky-onecloud-portal（登录地图）、wky-file-hub、wu-private-cloud（本地工作站 两盘私有云 E=云盘/D=本机扩展）、onecloud-flash、onecloud-task-sync、onecloud-data-safety、quarkclouddrive |
| Windows shell | ★win-shell-interop（8 坑） | bat-script-guide、env-manager、sandbox-permission-fix、dsh-desktop-management、zcode-mcp-process-hygiene、zcode-plugins-workflows、zcode-local-relay、github-downloader |
| TTS/语音 | ★tts-assistant（路由入口） | tts-infer（引擎手册）、gpt-sovits、qwen-omni-tts-loop、stt-dual-engine-dev、capswriter-voice-input、asr-homophone-lexicon（用户语音输入同音纠偏：hook+词表+扫描器）、wechat-audio-dialogue、bookln-listen2docx |
| 音乐 | ★music-agent-workstation | bitwize-music、sound |
| OCR/文档转换 | turboocr-local-api / wps-ocr | scanned-worksheet-retype、foldread-pdf-reader、oxr-document-parsing、markitdown-skill、minimax-docx/pdf/xlsx、wps-cloud-organize（WPS 云文档批量入库） |
| 排版/打印总入口 | ★print-layout-router（按输入形态/目标版式分流：试卷/学案/小册子/挖空/词汇手册） | exam-typeset-auto（MSI 本地全链路零云端）、exam-layout-compact（金考卷/必刷题/双栏A4深度排版）、edu-layout-agent-team（A5骑马钉教育手册全队流程）、scanned-worksheet-retype（扫描挖空学案重排）、school-daoxuean-qbank（导学案专属题库+混元补题）、exam-chunk-marking、exam-highlight-chunk-digitization、zujuan-xkw-automation、question-bank-studio、jiexi-norm |
| 词汇/背诵资料包 | vocab-recite-pack | en/gaokao 系（gaokao-solving-playbook、gaokao-*-essay 等）、yuwen-essay-grading、homework-grading-pipeline |
| 教学 PPT/课件 | exercise-ppt-generator | pptx、ppt-content-preserving-redesign、frontend-slides、mindmap、edu-resource-research、notebooklm |
| 视频/动效 | ★anim-video-router | warfront-promo-video（战争风云实机 PV 全管线）、video-editing、video-shotcraft、video-use（对话式剪辑）、onetake、code-animation-prompts、av-capability-map、ffmpeg-skill（本地 FFmpeg 剪辑）、video2code:*、video-agent-kit:*、social-video-folder-autocutter、video-link-downloader、bili-link |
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
