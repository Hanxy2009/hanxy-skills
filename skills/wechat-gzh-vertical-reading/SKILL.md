---
name: wechat-gzh-vertical-reading
description: 微信公众号文章获取与纵向阅读管线（2026-10-17 反爬实战版）——三层反爬模型（UA白名单→频率→长链/短链差异化封锁）、wx_fetch.py v2 免登录抓正文与合集枚举、wx_rescue.py 搜狗签名链救援、断点续跑与冷却持久化；含 2026 生态死亡清单。适用于单篇精读、同号系列盘点、专题纵览、批量归档。
metadata:
  type: project
---

# 微信公众号文章获取管线（2026-10-17 反爬实战版）

场景：拿到公众号文章 URL 或账号名，需要单篇精读 / 同号系列盘点 / 主题筛选 + 批量全文归档。

## 〇、2026-11-21 实测更新（通道矩阵重排，先读这段）

- **有官网镜像的头部号（量子位/机器之心等）：官网优先**。qbitai.com 是 WordPress：`/wp-json/wp/v2/posts?per_page=30` 枚举（标题/日期/链接全给）、`/feed` RSS 10 条、文章页直接抓——**零反爬**。纵向调研首选，微信端只做验证性补充。
- 搜狗→签名链：本次标题匹配 3/4（注意搜狗把全角 `！` 归一成 `!`），但**签名直链抓取全 ENV_VERIFY**（微信验证页）→ 按红线停手冷却 30min，不要连试。
- **内置 WebSearch（智谱）返回的 mp.weixin URL 可能是陈年旧文**：实测搜 11-21 新文返回的是 2019 年链接——近期文章不能依赖搜索引擎直链。
- webReader 直读微信 URL 仍可用，且本次**保留了 mmbiz 图片 URL**——10-17 旧结论"剥图"已不成立（reader 输出格式随版本变化，用前打样一篇）。
- **决策模型预过滤**：大号日更 7-10 篇，先用百炼决策模型对标题批量打分（15 题/批，~120ms/批，questions 硬上限 16）再定精读清单——2026-11-21 量子位 30→8 篇全链路已验证，见 skill `bailian-decision-model`。
- Bocha 通道**不引入**（2026-11-21 Key 到位后实测否决）：`site:mp.weixin.qq.com` 运算符无效（带/不带对照结果相同，公众号域 0 条），且 doc88/豆丁系文库站权重污染重。脚本保留 `C:\Users\WU\bin\bocha_search.py` 作通用结构化 JSON 备用搜索（坑表见脚本头注释）；公众号文章发现改走内置 WebSearch + Tavily（`tvly` CLI，中文覆盖实测优）。

## 一、反爬三层模型（先读，决定一切策略）

```
① UA 白名单（第一道，决定性）
   默认工具 UA（curl/x、python-requests/x、Go-http-client）→ 302
   /mp/wappoc_appmsgcaptcha?poc_token=…（"环境异常，完成验证后即可继续访问"）
   浏览器 UA 放行；MicroMessenger（微信内置浏览器）UA 最稳。该判定不污染 IP
   （同一 URL 换 UA 立刻 200）。
② 频率/行为（第二道）
   同 IP 短时高频 → 滑块验证页（poc_token + poc_sid cookie）→ 更高频 IP 级限制数小时。
   实测：15-25s 间隔可稳定抓 8-10 篇；超速会再拦，拦后长冷却约 900s。
③ 差异化封锁（最阴的一条，2026-10-17 批量事故实证）
   触发滑块后，`/s?__biz=…` 长链会对"全新文章"持久封锁（冷却 2h 不解），
   但 `/s/xxx` 短链与搜狗签名链（`?src=11&timestamp=..&signature=..`）**始终放行**。
   加无害参数（scene=126 等）伪装新 URL 无效——按文章/模式封，不按完整串封。
兜底：偶发约 2KB 的"未知错误"空页 = 网关瞬时软封，等待自愈。
```

**纠错（2026-10-17 对照实验）**：曾记录"curl 因 TLS 指纹被拦、requests 能过"——**不成立**。同一 URL 冷启动 curl/requests 均 200；首次失败是瞬时软封。传输栈、头部完整度、长短链形态都**不是**决定性因素，UA 才是。

**硬红线**：不自动过滑块、不接打码平台、不做 App 端 MITM/注入（封号+法律风险）；不抓付费/关注可见/已删内容；不复刻已死的后台接口与微信读书路线。

## 二、决策矩阵

### 正文层（拿到 URL → 全文）
1. **首选 `wx_fetch.py`（本目录）**：requests + MicroMessenger UA，零登录零浏览器。短链 `/s/xxx` 最稳。
2. **长链被封锁时**：用 `wx_rescue.py` 按标题回搜狗取签名链，解析后立刻抓（几分钟内有效）。**搜狗 0 收录的号（如张宏强 2020 下水文/志愿类）走浏览器通道**：见第八节，IAB goto 长链首次弹滑块、二次同链路放行，实测 41/41 全文，是 LONG_BLOCKED 号批量抓正文的首选（脚本模板 `scripts/bfetch_tpl.mjs`）。
3. 备用：内置 webReader——**2026-10-17 实证：微信文章可读全文文本，但内嵌 href 与图片 URL 全被剥掉**，只能当"标题/正文清单"，不能当枚举器。
4. 兜底：Playwright/agent-browser 渲染（浏览器同样中 wappoc 滑块，留给用户人工点一次）；或 PyPI `weixin-articles-mcp`（多模态：图片/视频关键帧作为 image block）。

### 枚举层（拿篇目列表）
1. **有合集的号：`wx_fetch.py album`** —— `appmsgalbum?f=json` 免登录，`begin_msgid+begin_itemidx` 游标翻页，实测 31/31。合集入口在文章底部"合集标签"。
2. **无合集：搜狗** `wx_sogou_fetch.py` / `wx_rescue.py`（跨号关键词）。限制极严，见踩坑表。
3. 兜底：exa 镜像检索（objective 写"全文页面/镜像"）→ WebSearch。
4. 长期订阅：取阅 SaaS（feed.zoro.build，付费，RSS/钉钉/企微/飞书/Notion）。
5. **量子位纵向阅读实操（2026-11-22，openJiuwen 18 篇全集一次枚举）**：`/wp-json/wp/v2/posts?per_page=30&search=<英文项目名>` 精确词命中全（中文昵称"九问"混入旷视十问等噪声）；正文 curl 抽取选择器：起 `<div class="tm-pc-content"`、止于版权/二维码块，7/7 成功。**批量抓文落盘用工作区绝对路径，勿在 Git Bash heredoc 里用 `$TMP` 传给 python**（两侧展开不一致 → FileNotFoundError，枚举输出正常易漏报）。
6. **话题页免登录全量枚举（2026-11-26 张宏强工作室实测，无合集号的新首选通道）**：很多号文章底部无合集标签（appmsgalbum 拿不到 album_id），但编过**话题页(mp/homepage)**——这是被忽略的免登录金矿。
   - 探测：`GET mp/homepage?__biz=<biz>&hid=<1..N>&f=json`，逐个 hid 递增，连续 3 个空即停。
   - 全量 aid：`data.homepage.plugin_data[].edit_json` 是 JSON 串，`aid_list` 给该话题页**完整** msgid_idx 清单（不受渲染截断）。
   - 直链：`data.data`（JSON 串）`.appmsg_list[]` 每条含 `link`（带 sn 永久直链）+title+digest+sendtime；但**首页只渲染 6 条**。
   - 翻页破解：`POST mp/homepage?__biz=&hid=&tid=&action=appmsg_list&f=json&begin=6&count=50&appmsg_token=`（**空 token 放行**，GET 无效必须 POST）→ 一次拿全该话题页剩余条目。见 `scripts/enum_homepage.py`。
   - 该号 6 话题页 44 篇全部拿到 sn。话题页是人工子集，覆盖不到全部原创，需与搜狗/存档交叉。

### 判定：URL 从哪来
- 已有短链 `/s/xxx` → 直接正文层（最稳）。
- 已有长链 `/s?__biz=…` → 先试；若返回 `ENV_VERIFY`/`LONG_BLOCKED` → 走 `wx_rescue.py`。
- 只有账号名/系列名 → 有合集走 album；无合集走搜狗（同会话解析 /link，单遍完成）。
- 搜狗 /link → 签名直链几分钟过期且绑会话，**不能先枚举后解析**。

## 三、工具（均在本 skill 目录）

### wx_fetch.py v2
```bash
python wx_fetch.py probe --json                 # 抓前体检（1 请求，判断 UA/IP 是否可用）
python wx_fetch.py info <url> --json            # 只看元数据
python wx_fetch.py article <url> [url...] --out DIR [--images]
python wx_fetch.py article --urls-file list.txt --out DIR
python wx_fetch.py album "biz:album_id" --out DIR
python wx_fetch.py album "<合集URL>" --all --filter 关键词 --out DIR
```
- 默认：`--ua wx`、`--min-interval 12 --jitter 6`、`--max-daily 200`、冷却 env 30min / soft 10min / long 2h。
- 批量建议 `--min-interval 15-25`；单批 8-10 篇后停一停。
- `--json` Agent 友好；`--overwrite` 忽略续传；`--reset-blocks` 清冷却与长链封锁；`--ignore-cooldown` 单次绕过。
- 状态：`~/.cache/wechat_gzh/{state.json,cookies.json,fetch.log}`；`_index.jsonl` 在输出目录（URL 已归一化，二次运行零请求跳过）。
- 关键行为：长链验证页 → 只写 `long_block_until`（2h），**短链继续可用**；短链验证页 → 全局冷却并停手；软封 → 45/90s 退避 + 传输层轮换；网络重置 → 1.5-3.5s 换传输层。

### wx_rescue.py（长链封锁救援）
```bash
python wx_rescue.py --blocked DIR/blocked_xxx.json --out DIR --limit 3
python wx_rescue.py --title "标题" --account "公众号" --out DIR [--dry-run]
```
- 流程：搜狗按标题检索 → 标题/账号匹配 → 同会话解析 `/link` → 立刻抓签名直链 → 落盘并写续传索引。
- 保护：默认一次最多 3 篇、篇间 25-40s；遇 `antispider` 立即停手。
- **2026-10-17 本机实测：搜狗对本机 IP 直接返回验证码（`antispider/?antip=wx_sh2`）**，救援通道代码与解析已离线验证（8/8），但需等 IP 冷却/换网络/换代理才能 live 跑。

### wx_sogou_fetch.py（旧版，仍可用）
固定 QUERIES/OUT 的脚本，批量前先改顶部配置；会话轮转 + 文件续传。

## 四、错误分类与处置

| verdict | 含义 | 工具动作 | 人工动作 |
|---|---|---|---|
| `OK` | 正文/JSON 正常 | 落盘 + 写索引 | — |
| `ENV_VERIFY` | 短链/全局验证页 | 停手 + 30min 冷却 | 浏览器人工过验证后再跑 |
| `LONG_BLOCKED` | 仅长链模式被封 | 记入 `blocked_*.json`，继续跑短链 | 用 `wx_rescue.py` 救援 |
| `SOFT_BLOCK` | "未知错误"软封 | 45/90s 退避 + 换传输层；仍失败冷却 10min | 等冷却 |
| `DELETED` / `WX_ONLY` | 已删/仅微信开 | 跳过 | — |
| 网络异常 | 连接重置 | 1.5-3.5s 换传输层 | — |

## 五、踩坑表

### 传输/UA
- **UA 是生死线**：库默认 UA 必被 302 到验证页；显式设浏览器/微信 UA。
- **微信 UA 多一次 302 → `?nwr_flag=1#wechat_redirect`**：正常归一化，不是风控；但续传索引必须去掉 `nwr_flag` 与锚点（v2 已内置 `_norm_url`）。
- **curl_cffi + 微信 UA 偶发 `curl:(56) Connection reset`**：实测一次；故 requests 主传输，cffi 仅降级。
- **不要相信 HTTP 200**：软封页也是 200（约 2KB）；以"有无 `#js_content`/JSON 结构"判定。

### 合集
- `continue_flag` 是字符串 `'1'`，不是整数；类型比较会提前停页。
- `__biz` 含 `==`：拼接前 `quote`，解析时 `unquote`。
- 合集 HTML 只给 10 条，JSON 给 20 条：枚举一律 `f=json`。

### 图片
- 正文图用 `data-src`（懒加载）；`mmbiz.qpic.cn` CDN **不受文章风控影响**，可并发直下（实测 4 线程+0.05s 歇、1075 张 0 失败）；下载需 `Referer: https://mp.weixin.qq.com/` + 浏览器 UA。

### 搜狗（限制极严）
- `/link` 带 token，几分钟过期且绑会话：同会话单遍完成；跨会话复用必 RESOLVE-FAIL。
- 每会话约 10-14 次 /link：轮转 fresh jar + 一页搜索 + ≤8-10 次解析 + 轮间歇 60-100s。
- 高频触发 **IP 级验证码**（`antispider/?antip=wx_sh2`），双通道可同封数小时，sleep 90s 无效，只能长冷却/换网络。
- 结果噪声高（同名号/相关词其他号）：先按标题关键词过滤再消耗 /link 额度；抓后校验 `var nickname` == 目标账号。
- 游标必须显式回写状态文件（曾因只更新局部变量导致重启全量重扫）。
- 抓搜索页 URL 空格要编码 `%20`；标题可能截断系列前缀，以 txt 内 og:title 为准。
- 被全封时的镜像路线：exa 全文镜像 > 360 搜索（只能确认存在+读摘要）> 站点直搜 > 画像级证据（明示分级）。

## 六、2026 生态死亡清单（勿再尝试）

- 公众号后台"搜索其他公众号文章"接口：**2026 年被微信官方关闭** → wechat-article-exporter（2026-07-30 归档）、公号三刀（停售）全灭。
- 微信读书路线 wewe-rss：**2026-05-11 归档**（风控导致账号频繁失效、软失效）。
- 取阅与 wewe-rss 同原理（服务商维护通道），只买不自建。
- RSSHub 仅 `/wechat/mp/msgalbum/:biz/:aid` 基于免登录接口仍可用。

## 七、产出约定

- 存档：`I:\AI\files\<账号名>_<主题>纵向阅读\articles\*.txt` + `报告.md`（上级目录）。
- 报告结构：账号档案 → 篇目总览表（日期/题型/一句话内核）→ 主题纵向综合 → 时间线观察 → 可复用建议 → 检索说明与覆盖局限。
- 证据分级：全文 > 摘要 > 画像；拿不到全文不要硬凑。
- 机制与实验详情：`I:\AI\files\wechat_gzh_research\微信反爬机制调研报告.md`。


## 八、2026-11-22 重大更新：浏览器通道可过微信滑块（本地工作站实测，高考英语 94 篇合集全枚举）

- **ENV_VERIFY 按"传输栈"判定，不只按 UA/IP**：同机同 IP，curl/requests（含 MicroMessenger UA、含 WebFetch）抓搜狗签名链 100% 验证页；**ZCode 内置浏览器(IAB) 第二次起直接放行**（首次弹 wappoc 滑块页，未人工点击，后续同链路全通）。真浏览器指纹+JS 执行环境是决定性因素。→ 批量抓正文的新首选通道：浏览器 tab.goto(签名链/长链) + evaluate 提取 js_content/data-src 图链/var biz。
- **合集枚举实战配方（94/94）**：appmsgalbum 页在浏览器打开 → 页内 fetch `&f=json` 首页 10 条；**游标翻页不可靠**（begin_itemidx 语义乱、偶发 n=0 静默）→ 改用 `window.dispatchEvent(new Event('scroll'))` 触发页面自身翻页（普通 scrollTo 无效），从 `li.album__list-item` 的 **data-link 属性直接拿含 sn 的永久直链**，全量导出。
- **签名链时效几分钟**：解析(sogou /link 的 url+= 片段拼接)与浏览器 goto 必须同批完成。
- **同名双号陷阱**：文章页 var biz 与文章底部合集标签 __biz 可能不同（矩阵号）。凡账号级结论先比对 biz；合集标签是发现老号宝藏系列的入口。
- **OCR 减量化**：文章图先 MD5 聚类，出现于 ≥5 篇=模板图（头图/二维码）剔除；只对"len(text)<2000 且 imgs≥8"的图为主文章做 OCR（百炼 qwen3-vl `bl vision describe --image <path> --prompt 逐字提取`）。中文路径必须 Python subprocess 传参（Git Bash→bl 会 GBK 乱码），bl 是 .cmd shim 要 `['cmd','/c','bl',...]`。
- **evaluate 循环超 32s 预算被杀 ≠ 失败**：页面内脚本继续跑完，重开一个只读计数的 evaluate 确认即可，勿盲目重发。
