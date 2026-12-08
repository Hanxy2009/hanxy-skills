---
name: shopping-link
description: 多平台购物链路（商品查找/比价/商品比对/评论口碑）——苏宁requests快通道+IAB浏览器拿价+WebSearch口碑三通道架构，2026-10-01全链实测，含反爬坑表
metadata:
  type: reference
---

# shopping-link：多平台购物链路

用途：给一个商品类型/关键词（如"机械键盘"），产出候选商品列表、跨平台价格比对、口碑评论摘要。脚本在 `I:\AI\files\shopping_link\`（shopping_link.py + 探针 + 端到端报告样例）。

## 三通道架构（缺一不可）

1. **requests 快通道**（秒级，先跑）：`python I:\AI\files\shopping_link\shopping_link.py "关键词" --detail 3`
   - 苏宁搜索：解析 `<li docType="1" id="{shopId}-{partNumber}">` 块 → 标题(title-selling-point a 文本或 img alt)、评价数(`<i>N+</i>评价`)、自营(`store-class zy`)、卖点、链接
   - 京东移动详情：`item.m.jd.com/product/{SKU}.html`（移动UA）→ 标题(title 去掉【图片…后缀)、榜单、问答
2. **IAB 浏览器通道**（价格必备，JS 动态）：browser-use 打开 `https://search.suning.com/{关键词URL编码}/` 等 6 秒 → evaluate 提取 `#product-list li` 的 `.def-price` innerText，一次拿全页明文价。单品用 `https://m.suning.com/product/{shopId}/{partNumber}.html`（¥399.00 明文 + 促销 + 榜单 + 配送时效）
3. **WebSearch 通道**：`"{型号} 京东 价格"` 拿 item.jd.com 链接与价带；`"{型号} 评价 怎么样 优缺点"` 拿第三方口碑（知乎/众测/什么值得买汇总质量很高）

## 坑表（2026-10-01 实测，复用前先复核）

| 坑 | 事实 |
|---|---|
| p.3.cn 京东价格接口 | **已死**，DNS 劫持到内网 172.x/10.x，HTTPS/HTTP 都超时 |
| club.jd.com 京东评论接口 | **Forbidden**（老 JSONP 接口已风控），api.m.jd.com 无签名返回 API 不存在 |
| 京东价格 | 移动版详情页服务端遮蔽 `¥1??9`+「登录查看到手价」，浏览器也绕不过；只有价带可从 WebSearch 拿 |
| 京东搜索页 | PC/移动都有风控墙，浏览器也不行；候选靠 WebSearch 给 item 链接 |
| 苏宁桌面详情 | product.suning.com 浏览器打开**强制跳 passport 登录**；必须用 m.suning.com 移动版 |
| 苏宁价格 | requests 拿到 `av.itemPrice="0.0"` 占位（Vue SPA），必须浏览器渲染 |
| 当当 | 首访即 302→noresult，二次带 cookie 仍 noresult，纯 requests 全灭 |
| smzdm | 202 + 瑞数 probe.js 挑战，纯 requests 全灭 |
| 请求频率 | 苏宁两次请求间隔 ≥2s（脚本内置 REQUEST_GAP=2.0） |
| 苏宁 niche 词快通道 | 超小众词（Proxmark3/T5577 等）快通道返回"搜索失败 HTTP 200"（无结果页形态），浏览器通道搜大类词兜底；2026-10-03 实测 |
| 硬件利基品类 | PM3/ChameleonUltra/CUID/T5577 等创客硬件**只在淘宝有销量口碑数据**；京东第三方价遮蔽、苏宁无货（自营白卡是普通复旦卡非CUID，勿误购）；2026-10-03 NFC 专题实测 |
| WebSearch 限流 | 2026-10-03 起 429 频发，同一 query 连挂 2-3 次后应换措辞或跳过，勿硬刷 |

## 六维信息保障（2026-10-01 v2 实测新增）

- **销量**：无头拿不到绝对值（京东/苏宁均不展示）。代理=苏宁销量排序 `?sf=totalCount-desc&sort=8` 位次 + 搜索页评价数 `<i>N+</i>评价`
- **自营/旗舰店**：苏宁搜索页 li 内 `store-class zy`=自营、`store-name`=第三方店铺名；苏宁移动详情 JSON `brandShopDto:{shopName:"罗技苏宁自营旗舰店"}`；京东移动详情内嵌 `"shopId":N,"shopName":"罗技京东自营旗舰店"`（约 247KB HTML 里）
- **物流**：京东移动详情 JSON `"showName":"211限时达"/"明日达"`（正则 `showName` 过滤 限时达|次日达|明日达|当日达|配送）+ `"dcashDesc"` 运费规则；苏宁详情页"明日达/预计x日送达"。精确快递公司（顺丰/中通…）未登录不可见，只有自营=平台物流可确定
- **渠道可信度**：脚本内置 `channel_trust()` —— 自营A+ > 官方旗舰店A > 专营店B > 普通第三方B-，物流标加注

## cn-scraper-mcp（2026-10-03 已部署，agent 专用电商/内容 MCP，登录后首选通道）

[goesByhc/cn-scraper-mcp](https://github.com/goesByhc/cn-scraper-mcp)（49⭐，2026-07）—— 专为 agent 打包的中文平台 MCP Server。

- **本机部署**：`pip install cn-scraper-mcp`（TUNA 镜像）；HTTP 模式：`CN_SCRAPER_TRANSPORT=http CN_SCRAPER_HOST=127.0.0.1 CN_SCRAPER_PORT=8390 python -m cn_scraper_mcp.server`，endpoint `http://127.0.0.1:8390/mcp`
- **40 工具**：电商（taobao_search/product、jd_search/product、pdd）+ 内容（小红书/知乎/微博/抖音/B站/豆瓣/大众点评/知识星球）+ 账号（guided_login/harvest_cookies/check_cookies/verify_login/diagnose）
- **实测**（2026-10-03）：豆瓣免登录直接通；B 站它家实现 412（没带 buvid3 指纹——B 站用自有 bili_link.py）；淘宝无 cookie 返回结构化 COOKIE_MISSING（文件放 `~/.cn-scraper-cookies/taobao.json`）；京东无 Chrome Profile 直接 PLATFORM_ERROR
- **登录正路径**：agent 调 `guided_login(platform)` → 弹本地 Chrome 官方登录页 → 用户扫码 → CDP 自动收全 cookie（含 HttpOnly）存 `~/.cn-scraper-cookies/`；京东存持久化 Chrome Profile，此后 jd_search 由真实 Chrome 生成动态签名**绕京东搜索墙**（本项目核心价值）
- **平台登录要求**：淘宝/京东/知乎/小红书/抖音=需登录；微博=热搜免登录、搜索需 SUB；豆瓣/大众点评=游客可用；拼多多=不推荐（每会话仅首次放行）；慢慢买历史价=需慢慢买 Cookie（公开接口已下线，PriceLens 项目证实）
- ⚠️ Git Bash 调 MCP 传中文参数被转 GBK 致服务端 utf-8 解码 500——JSON 请求写 UTF-8 文件用 `curl --data-binary @file`
- ⚠️ pip 装完报 `dotenv_values` ImportError：`pip uninstall -y dotenv` + force-reinstall python-dotenv

## ShilongLee/Crawler（备选，Docker 已部署）

- 容器 `crawler-shopping`，`http://127.0.0.1:8380`，镜像 `registry.cn-hangzhou.aliyuncs.com/shilongli0101/crawler:latest`
- 实测京东+淘宝搜索**都强制登录 cookie**（`POST /{jd|taobao}/add_account`）；无账号淘宝 code:3 优雅报错、京东 500 崩
- 与 cn-scraper-mcp 二选一：**优先 cn-scraper-mcp**（guided_login 自动收 cookie + 京东 Chrome 签名绕墙）
- PriceDive（82⭐/2025-10）价格监控可视化；CPCS/Price-monitor 停更已死

## SOP

1. 用户给商品类型 → 跑快通道（建议 `--sort sales` 拿销量位次+渠道评级）→ 苏宁候选（无价）
2. browser-use 开苏宁搜索页 → 批量拿明文价（60 商品/页）
3. 需要单品促销/榜单/配送/店铺 → browser-开苏宁移动详情；京东侧 `--jd <SKU>` 拿自营/物流标/运费
4. WebSearch 拿京东同款 SKU（item 链接）+ 价带 + 口碑优缺点
5. 汇总六维表（样例：`I:\AI\files\shopping_link\比价报告_机械键盘.md`）

相关：[[jd-headless-access-recipe]]（京东移动版详情页配方来源）
