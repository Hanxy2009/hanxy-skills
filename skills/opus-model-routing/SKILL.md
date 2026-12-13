---
name: opus-model-routing
description: 模型调用路由硬性规则(2026-11-15 用户定版):一切模型优先 <upstream>,禁止使用喵牛(miaoniuai)一切模型。含 <upstream> 调用 helper、坑表与蒸馏小 turn 纪律。凡涉及调用外部模型(opus/gemini/gpt 等)的任务先读本规则。
---

# 模型调用路由硬性规则(2026-11-15 用户定版)

## 路由优先级(硬性,勿再犯)
1. **一切模型需求优先 <upstream>**(B7FM 线路):真 opus-5.5 实锤(TLOGIC/T7/审美横评全绿),0.6x 计价,缓存 0.05 倍,85+ 模型库
2. **禁止使用喵牛(miaoniuai)一切模型**——2026-11-15 双重实证:文本 9 探针 8 空、多模态音频透传全挂(gemini/gpt-5.6/gpt-6.1 横评 0/6 成功)。喵牛已从"应急"升级为"全禁"
3. ZCode Agent 通道(music-editor-55 等)后端若为喵牛,一律改走 <upstream> helper

## <upstream> 调用方式
- 端点:`https://<upstream>.com/v1/chat/completions`(OpenAI 兼容)
- key:`<home>\.zcode\workspace\1794409783392-9999bcbb-3834-428d-a24b-e0520a9ce4c4\bench\<upstream>_key_B7FM.txt`
- 现成 helper:`C:\AI\music\shu_project\opus55_call.py`(用法 `python opus55_call.py <prompt文件|-> [max_tokens]`,UTF-8 stdout 已配置)
- 其他项目复用:拷贝 helper 改 WS 路径即可

## 坑表(必读)
1. **content 必须纯字符串**:dict/list 格式报 `all messages have empty content`
2. **prompt 走文件不走 stdin**:Git Bash 管道中文产生 surrogates(Utf-8 encode 崩)
3. **stdout 编码**:helper 必须 `sys.stdout.reconfigure(encoding='utf-8', errors='replace')`,否则输出含 −/≈ 等 Unicode 字符时 GBK 控制台崩
4. 流式:<upstream> 真流式(SSE 正常);喵牛 0 chunks 伪流

## 蒸馏小 turn 纪律(通用,两家中转均受益)
- 主对话把任务数据提炼成摘要(≤2KB)→ opus 纯文本裁决输出(≤12 行)→ 主对话落盘
- 禁止让中转 opus 读大文件+长思考+大输出(喵牛实证尾部截断;8s 稳定但小 turn 省 token)
- 单次文件写入 ≤2KB,超出分多次;回复 ≤50 字

## 验真探针(换新线路/key 时先跑)
TLOGIC 三盒题(答案=蓝盒)/T7 写通道(100 字散文要求具体细节)/T8 自报 JSON/审美判别对——全绿才算真 opus 源。
音频任务注意:claude 系无音频输入 → 音频会诊用"mel 频谱图+色度图+pyin 数据"喂 opus 视觉(实测有效),或查 <upstream> 模型库(/v1/models)是否有 gemini 等音频多模态模型。

## Gemini 4 系列实测(2026-11-28,<upstream> 性价比组)
- **性价比分组 key 独有 gemini 系 15 个**,含 **gemini-4-argon / carbon / hydrogen / neon** 四个;其余组(满血/Server/B7FM/codexpro)模型库无 gemini。
- 通达性:文本/音频/图像 **4 模型全 4/4 PASS**(120BPM 点击轨 BPM 真值全命中;图像 OCR+色彩+计数全对)。hydrogen 最快(4-9s),argon/carbon 图像慢(80s+,疑排队)。
- **中转有 Gemini 原生协议网关**:`https://<upstream>.com/v1beta/models/{model}:generateContent?key=...` 直通(返回真 thoughtSignature)→ **agy CLI 免登录接入**:`modelProvider=gemini + GEMINI_API_KEY=<<upstream> key> + GOOGLE_GEMINI_BASE_URL=https://<upstream>.com`,print 模式字符串探针全中。无需任何代理。
- 坑:①短答案+小 max_tokens→reasoning 吃光 token 假 FAIL(neon 音频 reasoning=2048 顶格),音频任务 max_tokens≥2048;②argon/carbon/neon 每次调用固定注入 ~7.6-8.2K prompt tokens(碎片调用用 hydrogen,音频实测仅 413);③usage.audio_tokens 恒报 0(不透传),验"真听了"用真值探针。

## 音频理解任务路由(2026-11-15 增补,曙2 实测)
1. **gemini 系 @<upstream> = 真 omni(音频输入实测通过)**:gemini-3-flash-preview(深听,BPM 128 精确/5 声部对齐)/gemini-2.5-flash(快简档)。用"性价比"分组 key(B7FM 分组看不到 gemini);input_audio 格式与百炼同款
2. qwen3.8-omni-flash(旋律细节)/qwen3.5-omni-plus(声部清点/识削波)@百炼 保留
3. claude 系(含 opus-5.5)无音频输入;音频任务走 gemini/qwen,视觉分析(图)走 opus
4. gemini 调性读数偏关系调(omni 家族通病),调性/BPM 以 librosa 为准
5. **gemini-3-flash-preview 长音频坑(曙2 实测)**:BPM 快准(128 精确唯一)+速度 5 倍(36.7s 三段),但 **208s 全曲时间轴崩成 85s 幻觉**+高置信编造(错调性 conf0.85/编侧链评价)——gemini 输出必须过真值校验;问题清单时间点以 qwen3.8 为准

## 相关与注意

- [[glm53-trial-quota-routing]]（分工：它管 ZCode 内部模型池路由——5.3-Flash 体验套餐/闲时池/定时任务；本 skill 管**外部中转模型**——<upstream> 优先/喵牛全禁。两套路由互补）
- ⚠️ key 卫生（2026-11-21 巡检）：<upstream> key 现存 workspace bench 目录，与「口令只存 %USERPROFILE%\.config\」集中约定冲突；建议迁 <home>\.config\<upstream>.key 并同步本条路径；发布云镜像前确认不含 key 值。
