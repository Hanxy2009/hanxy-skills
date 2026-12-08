---
name: "wps-ocr"
description: "WPS Office 内置 OCR 的定位与用法：云端接口（api.wps.cn/office/v5/ai/ocr/*，需登录+会员，脚本不可直调）与端侧 PP-OCR 模型（已下载在用户目录）的取证结论、适用/不适用场景、以及本机 OCR 引擎选型决策。当归档扫描件需要公式转 LaTeX、表格结构化、图片转 Word/Excel 版式还原，或需要判断某个 OCR 任务该交给哪个引擎时使用。"
---

# WPS 内置 OCR：能做什么、不能做什么

## 先记住三条硬事实

1. **WPS OCR 主体是云服务**，地址由配置键 `ocrserver_spec` 下发，默认 `https://api.wps.cn`；**必须登录态**，无 token 直接 `401000003 no token`。
2. **不能脚本化**：除登录外还叠了一层参数加密（先取 `encryption/info?app_key=ai` 的 `public_key`，再 RSA/AES 加密请求体）。带全套设备指纹头裸调照样 401。
3. **另有一条端侧支线**：PP-OCR 系 det/cls/rec 模型确实存在且本机已下载（约 20 MB，tflite + OpenVINO 双后端），但**档位低于本机已有的 TurboOCR**，不值得为它自建运行时。

结论：**WPS OCR 是人工兜底，不是自动化备选。**

---

## 第 1 步：选型决策——这个 OCR 任务该给谁

按顺序判断，命中即停：

| 你的任务 | 交给 | 为什么 |
|---|---|---|
| 印刷体正文、批量图片/PDF、要脚本对接 | **TurboOCR** `127.0.0.1:19527` | 常驻 HTTP、0.75 s/页（`--max-side 1216`）、显存约 4.5 GB、不出网 |
| 几百页扫描书要整体最快 | **PaddleOCR-GPU** | 0.83 s/页（397 页全书实测），比 TurboOCR 快 14% |
| 手写体、倾斜、低对比度、段落结构化 | **GLM-OCR** 0.9B | 本机唯一可靠的端到端结构化方案，显存 3.8 GB |
| **公式要转 LaTeX**、表格保结构、扫描件要还原成可编辑 Word/Excel/PPT | **WPS（人工点）** | 本机其它引擎都给不了 |
| 上面都不满足、或要交付双层可搜索 PDF | 需补装 Umi-OCR（见「已知空缺」） | — |

细节参数与调用方式见 skill `turboocr-local-api`；三引擎横评数据见 `I:\AI\files\` 下的 `TurboOCR_GPU性能优化报告.html`、`PaddleOCR-GPU部署与基准报告.html`、`GLM-OCR部署评测.html`。

---

## 第 2 步：用 WPS 时怎么用（GUI，非脚本）

| 需求 | 入口 |
|---|---|
| 图片 → 文字 | WPS 里插入/打开图片 →「图片转文字」，或主页「批量工具箱 → 图片转文字」 |
| 截图取字 | 截图 OCR 全局快捷键（`kscreengrab` 支持 `ocr_shortcut_global`），结果进剪贴板 |
| PDF 扫描件提取文字 | PDF 内右键「提取文字」，可指定提取到文本/图片区域 |
| 公式 | 提取文字时选「公式识别」，输出 LaTeX 形态 |
| 表格/票据 | 「表格识别」或图片转 Excel |
| 扫描件整体还原 | 「PDF 转 Word / 图片转 Word」 |

会员口径：这些入口挂在权益键 `ocr` / `img_2txt` / `img_2word` / `img_2excel` / `img_2ppt` / `pdf_ocr` / `pdf_edit` 上，图片转文字 App 自带文案写的是「开通超级会员」。免费额度按端分开计（PC / 手机 / 小程序各算），且**服务端随时可调**。

---

## 为什么不能脚本化（别白费力气）

真实调用链（取证自 `addons\kwebmultformulamatch\entry.js`）：

```
POST {base}/office/v5/ai/ocr/upload_image
     multipart: image_metadata={size,name,md5,ext} + file_name=<图片>
     → {"src_image_id": ...}

POST {base}/office/v5/ai/ocr/exporter/export_txt
     JSON: {image_ids, extract_methods:["latex"],
            extract_latex_info:{get_coord,get_paragraph,get_formula_image}}
     → {"res_txt_infos": ...}
```

请求头只有客户端指纹（`x-client-type: wps-pc`、`x-client-product`、`x-client-version`、`x-client-channel`、`x-client-language`、`x-client-component`、`x-client-device-id`、`x-client-hdid1`、`x-client-hdid3`、`x-client-request-id`）。

**实测**：带上以上全套头 POST `upload_image` → `HTTP 401 {"code":401000003,"msg":"no token"}`。

再往后还有一层：SDK 会先请求 `/office/v5/commons/security/encryption/info?app_key=ai` 拿 `public_key` + `ttl`，然后对请求体加密（SDK 内部有 `disableAiEncrypt` / `window.__CONFIG__.disableAiEncrypt` 开关，默认开着）。即便拿到 token，也要复现这套加解密才能直连。

**所以：不要尝试用 curl/Python 直调 WPS OCR，也不要据此做批量任务。** 有需要就走 GUI。

---

## 端侧模型：在哪、是什么、值不值得自跑

**不值。** 但资料记下来，免得重复挖。

模型不在 WPS 安装目录，在用户配置区的 addon pool 里：

**国区** `%APPDATA%\kingsoft\wps\addons\pool\win-i386\ksaitoolkitsocrmodel_3.1.0.311\models\`
- `pic_ocr_detect_pc\pplcv1_v1.tflite`（7.71 MB，检测）
- `pic_ocr_recognise_pc\lcnet2_2_tnn_sim.tflite`（3.03 MB，识别）
- `pic_ocr_recognise_char_pc\char_7999.txt`（字典，7999 字）

**国际区** `%APPDATA%\kingsoft\wps_international\addons\pool\win-i386\kwebaimodeltext*\`
- 检测 `textbox_detect_v1.tflite` / `textbox_detect_v2.bin+xml`
- 方向分类 `textbox_cls_v1.tflite` / `.bin+xml`
- 识别 `textbox_rec_v2.tflite` / `.bin+xml` + `ppocr_keys_v1.txt`（6625 字）

消费方：`pcvtoolkits.dll`、`kaideploy.dll`、`photo.dll`；开关由配置中心下发：`PageOCRUseLocalModel`、`IdentifyPictureTextLocal`、`OCRFeatureEnabled`。

**预处理参数**（取证自 `kwebaideployjson_*／runconfig／ocr*_win_x86_64_runtimeconfig.json`，若要复现直接用）：
- 检测：RGB → 限长 1920 等比缩放 → padding 到 96 倍数 → `mean=[0.485,0.456,0.406] std=[0.229,0.224,0.225]` → `boxThresh 0.3 / scoreThresh 0.45 / unclipRatio 1.5 / maxCandidates 1500`
- 识别：h=48、宽度动态 padding（base 320）、`(x/127.5)-1`、charNum 6625

**为什么不值得自跑**：字典 7999/6625 字、骨干是 PP-LCNet/LCNet2 级轻量网，属 PP-OCR v2/v3 时代端侧档；本机 TurboOCR 是 **PP-OCRv6 medium**，同族但高一到两代，且已是常驻服务。跑更弱的模型 = 负收益。

---

## 已知空缺（比 WPS 更值得补）

- **Umi-OCR 并未安装**（全盘未找到），此前选型报告把它列为兜底但没落地。
- 系统 Python 里 `rapidocr` / `onnxruntime` / `tflite_runtime` 均不存在。
- 所以本机在有 GPU 的路径上很稳（TurboOCR / Paddle / GLM 三选），**缺的是「GPU 被占满时的纯 CPU 兜底」和「双层可搜索 PDF 交付」**——这两件正是 Umi-OCR 的活。

---

## 排障速查

| 现象 | 原因 |
|---|---|
| 接口 401 `no token` | 正常，未登录不许调。不要试图绕过，走 GUI。 |
| 接口 400 `X-Client-Type is nil` | 说明网关在校验客户端指纹；补齐也过不了 token 校验。 |
| WPS 安装目录里找不到任何 OCR 模型 | 正常。模型在 `%APPDATA%\kingsoft\...\addons\pool\`，且国区/国际区两套。 |
| `kspdfocrworker` 只有 `run.ini` 没有 exe | 正常。`isLoadOnline=1`，是按需联网拉取的 worker。 |
| 用户目录里的 OCR addon 目录是空的 | addon 已注册但 payload 被清理或未下载完，功能可能弹下载。 |
| 想确认本机到底有没有 OCR 权限 | **本地查不出来**。权益状态不落盘（`%APPDATA%` 下无任何 privilege/vip 缓存），它是随登录 token 从服务端实时拉的；`AuthInfo` 里只有 `AuthType` 这类不可靠解释的标记。只能在客户端里点一次功能看是否弹会员提示。 |
| 会员/额度行为突然变化 | 权益与开关由配置中心（`kbaseconfigcenter`）远程下发，非本地配置。 |

## 边界

本 skill 只覆盖**定位、用法与取证结论**。不包含：绕过登录/会员的技术手段、OCR 结果的语义后处理（纠错、翻译、结构化抽取）、把 WPS OCR 封装成 CLI（不可行，已论证）。完整取证报告：`I:\AI\files\WPS内置OCR调查报告.html`。
