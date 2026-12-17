---
id: content-delivery
name: 教育内容交付（试卷/PPT/文档）
description: 适用于教材练习、试卷排版、PPT、词汇资料包等内容生产：定口径→制作→独立验收→上云交付
triggers: 做 PPT, 出卷, 试卷, 资料包, 文档交付, 教育内容, 习题
---

# 教育内容交付流（content-delivery）

## 流程表

| 步骤ID | 步骤 | 负责角色 | 子代理 | 交付物 | 依赖 | 人工门 |
|---|---|---|---|---|---|---|
| brief | 需求口径与预注册判据 | product | 主会话/consult-glm54 | brief.md | - | no |
| build | 内容/课件/文档制作 | dev | dev-flash/qwen4-local | 主产物文件 | brief | no |
| verify | 独立验收（+视觉/音频按需） | test | verifier-deepseek | verdict.md | build | no |
| publish | 上云与交付 | ops | 主会话 | publish.log | verify | no |

## 调度口径

- `brief`：先加载对应域 skill（`exercise-ppt-generator` / `exam-typeset-auto` / `vocab-recite-pack` 等，单任务 ≤3 个 SKILL.md），把用户偏好写成判据（如 PPT：16:9、文本可编辑、每页一题、答案顺序动画、大字号、学术设计）。
- `build`：在 `brief.md` 写死产物路径与格式；有视觉/艺术设计时按 `dual-model-acceptance` 走氢全链路；夜间遵守 `night-cpu-quiet-mode`（非开发类重负载避免主动发起）。
- `verify`：`verifier-deepseek` 终验；视觉产物加 `verifier-multimodal` / omni 看图 + 客观断言。
- `publish`：`wkycloud output push` + `context save`；交付卡给路径与验收结论。

## 判据建议

- 结构与题量/页数/格式按 `brief.md` 逐项核对；
- 内容正确性抽样或逐题答案核对；
- 无溢出/截断/错别字；产物可编辑源与预览均在。
