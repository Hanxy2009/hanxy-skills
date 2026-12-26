# 候选通道网站与端点档案（2026-12-22 核）

> 注册顺序见 workspace「免费通道配置方案」§二。key 统一存 `<home>\.config\wky\<provider>_key.txt`，口令不入任何记录。标 ⚠ 的子路径以实际页面为准。

## 硅基流动（阶段1-1，✅ key 已接 ⏸ 待领券激活）
- 注册/控制台：cloud.siliconflow.cn（手机号/微信；实名后**活动中心→认证专享礼手动领 16 元券，不点不发**——2026-12-22 实测该账户未领券，余额 0 全模型 402）
- 价格/免费清单：siliconflow.cn/pricing（免费清单动态，以此为准；旧「9B 以下永久免费」情报已失效）
- 文档：docs.siliconflow.cn
- 端点：`https://api.siliconflow.cn/v1`（OpenAI 兼容）；`GET /models` 92 个模型；余额 API 端点已废弃（/v1/user/info deprecated、/v1/user/balance 404），只看控制台

## 魔搭 ModelScope（阶段1-2）
- 控制台：www.modelscope.cn；token 页 ⚠ my.modelscope.cn/accessToken
- 魔粒规则：每日登录 ~200 + 绑定阿里云/资料 +50~70，当天清零；文档 modelscope.cn/docs/model-service/API-Inference/introduce
- 端点：`https://api-inference.modelscope.cn/v1`

## 火山方舟（阶段1-3，数据授权代价）
- 控制台：console.volcengine.com/ark；规则官方页：www.volcengine.com/docs/82379/1391869（T+1 等量返还：个人 50万/模型/天，30 天滚动包；冷启动 50万）
- 端点：`https://ark.cn-beijing.volces.com/api/v3`
- ⚠ 授权=调用数据供训练；隐私敏感任务禁走

## 智谱开放平台（阶段2）
- bigmodel.cn / open.bigmodel.cn；GLM-Flash 系 0 元档 + 新户赠金（注册页显示为准）
- 端点：`https://open.bigmodel.cn/api/paas/v4`

## 海外层（阶段2，需代理）
- OpenRouter：openrouter.ai；keys openrouter.ai/keys；限额 openrouter.ai/docs/api_reference/limits；免费模型列表 openrouter.ai/models?max_price=0；端点 `https://openrouter.ai/api/v1`；一次充 $10 永久 1000 次/天；**已接入**（账户状态 `GET /api/v1/key`，免费清单以 `/models` pricing=0 为准）
- Groq：console.groq.com；keys console.groq.com/keys；限额 console.groq.com/docs/rate-limits；端点 `https://api.groq.com/openai/v1`
- Cloudflare Workers AI：dash.cloudflare.com；docs developers.cloudflare.com/workers-ai/；10k Neurons/天
- Google AI Studio：aistudio.google.com；端点 generativelanguage.googleapis.com

## 国内备查
- 阿里百炼：bailian.console.aliyun.com；端点 `https://dashscope.aliyuncs.com/compatible-mode/v1`（本机 `bl` 已接 ASR）
- 腾讯混元：console.cloud.tencent.com ⚠；文档 cloud.tencent.com/document/product/1729（新户 100万/年）
