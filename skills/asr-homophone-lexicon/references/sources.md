# 方案依据（全网调研，2026-12-17）

本词表采用“**规则精确命中 + 上下文门控 + 低置信交给 Agent/用户**”的轻量方案，依据如下公开实践：

1. **分层 ASR 后处理**（腾讯云 MAIS / 火山引擎 / 业界实践）：解码前热词/上下文偏置 → 解码后规则纠错词（`错误说法→规范写法`）→ 低置信才调 LLM 复核；LLM 需低温度、失败降级返回原结果。
   - 火山引擎 ASR 纠错词示例：`"deep seek" → "DeepSeek"`；热词与纠错词需做 A/B/C 对照，防止热词挤占效应。
2. **词表/音素模糊纠错开源实现**：
   - `asr-polish`：长词优先、变体置信分级（ASCII high / 中文 medium）、文档级主题证据、邻接 guard、逐处订正可追溯。
   - `asr-hotword`：拼音声母/韵母/音调音素匹配，别名与黑名单窗口；短句约 20ms。
   - `phonofix`：Aho-Corasick 匹配 + 语音相似度打分 + 排除条件 + 冲突消解。
   - `asr-enhancer`：数字重建 → 领域词表（模糊/语音）→ 假设融合 → LLM 润色 → 校验。
3. **中文拼音混淆集 + 最长匹配**（CCL25-Eval 任务12）：平翘舌、鼻边音、前后鼻音；要求声母和韵母同时相似；句子级贪心最长匹配。
4. **LLM 结合拼音/热词**：PYG-ASR（Interspeech 2025）与 ROCLING 2025 工作表明，提供拼音/热词候选并约束“只改错字、不增删语义”能提升同音纠错；无证据时宁可不动。
5. **本机约束**：本地工作站不运行本地 ASR/大模型（高算力禁令）；ZCode 的输入源不可改解码热词，因此把确定性纠偏放在 **UserPromptSubmit hook** + **AGENTS 规则** + **skill 词表**，零额外模型调用，符合夜间轻量纪律。

## 参考链接

- https://pypi.org/project/asr-polish/
- https://pypi.org/project/asr-hotword/
- https://pypi.org/project/phonofix/
- https://pypi.org/project/asr-enhancer/
- https://github.com/myyang19770915/MOSS-ASR
- https://aclanthology.org/2025.ccl-2.55.pdf
- https://aclanthology.org/2025.rocling-main.29.pdf
