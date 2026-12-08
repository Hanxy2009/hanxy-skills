---
name: oss-project-research
description: 开源项目全景调研的可复用管线（GitHub API 全景扫描 → zread/README 深挖 → F-Droid 查漏 → 结构化报告），适用于"调研某个领域的开源项目/工具"类任务
---

# 开源项目调研管线（2026-09-27 首次验证于安卓存储清理/可视化领域；2026-09-29 二次验证于本机 TTS 升级调研，产出 I:\AI\files\TTS升级调研与音色资源链接.md）

## 变体：调研对象是"模型/论文"而非应用（三次验证新增，2026-09-30 做饭指导模型调研）
GitHub API 之外要加学术线：**exa 语义搜 arXiv**（"egocentric cooking guidance model paper" 这类自然语言查询效果好，能直接挖出 Qualcomm Interactive Cooking/LIVEMAMBA、Ego-CoMist、FoodLMM 等 GitHub 搜不到的论文）+ WebSearch 中文产业线（垂直大模型如老板"食神"只在中文媒体报道）。模型类调研必须**单独核实权重可得性**：repo README 看 HuggingFace 链接、区分"评测代码开源"与"模型权重开源"（如 LIVEMAMBA 只有 eval 代码）。数据集与基准（CaptainCook4D/HD-EPIC/Recipe1M+）单独列表，是复现的原料。

## 变体：多模型深挖用并行子代理（二次验证新增）
当调研对象是"若干已知项目各自的最新状态"（而非领域全景扫描）时，四步管线的第 1-2 步可整体替换为：**每个项目/主题一个 Explore 子代理并行调研**（5-6 路同时），提示词里写明：本机已装版本（作为 diff 基准）、调研要点清单、工具约束（WebSearch 429 就转 GitHub API；`curl api.github.com/repos/x` 查活跃度）、要求逐结论带 URL、查不到明说"未找到"。代理返回后由主线程汇总成报告——比串行快 4-5 倍，且各路独立验证交叉印证。
**回退（2026-10-03 验证）**：并行 Agent 派发可能被环境整批取消（5 路全灭）。回退方案=主线程串行深挖：把待读 README 写成清单，用 `fetch_readmes.py`（api.github.com readme 端点 + base64 解码，每篇截 3000 字符）一两轮拉完，效率依然够用——GitHub 扫描信息已占报告七成，README 补细节即可。

## 何时用
用户要求「全面调研 XX 领域的开源项目/工具/应用」时。目标产出：领域全景 + 项目深评 + 横切技术对比 + 选型建议 + 坑清单的中文报告。

## 四步管线

### 第 1 步：GitHub Search API 全景扫描（不要先 WebSearch）
WebSearch（webSearchPrime 后端）会 429 限流且结果浅，**GitHub API 是更稳的首选**。搜索 API 无鉴权 10 次/分钟，组内 sleep 3。

脚本模式（存到工作区，可复用）：
```python
# gh_search.py — 关键词搜仓库，打印 星数/推送日期/协议/描述
# https://api.github.com/search/repositories?q=<quoted>&sort=stars&order=desc&per_page=15
```
- 关键词拆 3-4 组、宽窄结合（如 "android storage cleaner" / "disk usage android" / "storage analyzer"），窄组合（三词以上 AND）常返回 0；
- 每组看 total_count + 前 15 行；小星数新项目别漏（treemap 新秀 Quarry 仅 47★ 但完成度极高）。

### 第 2 步：repo API 批量核活
```bash
for repo in owner/name ...; do curl -sS https://api.github.com/repos/$repo -H "Accept: application/vnd.github+json" | python -c "...stargazers_count/pushed_at/license..."; done
```
- Core API 无鉴权 60 次/h，批查 15 个仓库没问题；
- 404/Moved 常见原因：仓库转入 org（d4rken → d4rken-org）、项目更名（Simple Mobile Tools → FossifyOrg）——**星数榜头部项目改名是常态，要追查**。

### 第 3 步：深挖（zread 优先，小仓库回退 raw README）
- **zread MCP `search_doc`**：热门仓库（≥1k★ 大多已索引）直接问架构/功能/权限方案，一次抵读十页 README；小仓库报 `repo not found` 是**未索引，不是不存在**；
- 回退：`GET /repos/{owner}/{repo}/readme`（base64 解码，脚本 fetch_readme.py），README 前 4500 字符常是徽章墙，features 可能在后半——按需 grep 关键词；
- 只看单文件：`curl raw.githubusercontent.com`。

### 第 4 步：生态查漏（F-Droid webReader）
`webReader` 抓 `https://search.f-droid.org/?q=<kw>&lang=en`，2-3 个关键词（如 storage analyzer / cleaner / disk usage）验证有无 GitHub 搜不到的漏网项目；F-Droid 命中少属正常（该渠道共只收录几千个包）。

## 报告固定结构（直接套）
1. TL;DR 按场景选型速查表（一表定调）
2. 生态全景图（mermaid 分类 + 核心项目总表：⭐/推送/语言/协议/渠道，注明数据实测日期）
3. 重点项目深评（定位/功能/技术亮点/短评/星级）
4. 技术方案横向对比（跨项目横切：权限路线、性能、可视化范式——开发者最看重这节）
5. 选型建议（按用户画像分层）
6. 坑速查表

## 坑与经验
- **WebSearch 429 不要死磕重试**，直接转 GitHub API 主线；
- GitHub Search 的 `total_count` 偏小是 AND 精确匹配所致，不是搜索失败；
- treemap/可视化类项目星数普遍低（小众刚需），**筛选标准用"完成度+近期推送"而非星数**；
- 已停更经典（如 DiskUsage，2015）保留作历史坐标与范式溯源，标注"不建议现役"；
- 报告附"调研方法与可复现性"一节，脚本留存工作区供复核。
- **GitCode/AtomGit 仓库（2026-11-22 实测）**：页面 JS 渲染、`raw.gitcode.com/.../blobs/...` 返回 Blob Not Found、`gitcode.com/.../raw/...` 返回 HTML 壳——**别折腾抓取，直接 `git clone --depth 1 -b <开发分支>`**（openJiuwen/agent-memory 25MB 秒级），还能顺带拿到 docs/design 设计文档，信息量远超二手报道；注意开发可能在非默认分支（如 mem2.0，README 会写明 PR base）。
- **国产开源项目星数以托管平台（GitCode/AtomGit）为准**：同一项目 GitHub 镜像可能只有主站 1% 的星数（agent-memory：GitCode 7405★ vs GitHub 84★），看 GitHub 会严重误判热度。
- **发布状态三源交叉**：Roadmap 文档、媒体报道、`git ls-remote --tags` 三者口径常滞后不一致（本例 Roadmap 写 0.2.0"待发布"、tag 已到 v0.2.1），版本号结论必须交叉验证并在报告标注。

## 本机工具链衔接
- 搜索兜底/补充：内置 WebSearch（中文优）；exa 不稳定失败即弃
- 网页：webReader（知乎正文可抓）；GitHub 文档站可试 URL 加 `.md`（docs.openclaw.ai 实测有效）
- **raw.githubusercontent.com 本机会超时（2026-10-03 实测），README 一律走 `api.github.com/repos/{owner}/{repo}/readme` + base64 解码**；api.github.com 直连稳定
- 深读源码（超出调研粒度时）：git clone 走 gh-proxy（见 [[skills-sh-registry-access]]、coding-plan-mcp skill）
