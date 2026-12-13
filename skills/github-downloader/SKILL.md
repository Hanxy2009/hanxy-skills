---
name: github-downloader
description: |
  高效地从 GitHub 下载仓库、资源、skills、代码包的工具。适用于任何需要克隆/下载 GitHub 仓库的场景，
  尤其在网络环境访问 github.com 缓慢或超时（如中国大陆网络）时，自动选择最优加速方案：
  直接 clone → jsdelivr CDN → 镜像站。包含仓库存在性验证、默认分支探测、点目录文件补齐、
  失败重试等完整流程。
  当用户说"通过 GitHub 下载XX"、"克隆XX仓库"、"下载XX资源/模型/代码"、"安装XX skill（从github）"、
  "下载慢怎么办"、"帮我搞到 github 上的XX" 时使用本 skill。
metadata:
  source: 从 2026-08-04 批量安装 11 个 Claude skills 的真实经验提炼
  agent_created: true
  version: 1.0.0
---

# GitHub 资源下载器（加速方案 + 完整踩坑指南）

在受限网络（如中国大陆）中从 GitHub 下载资源的标准流程。核心原则：**先验证、再选择最快的通道、失败就换方案重试**。

## 一、执行流程（按顺序）

### Step 1: 解析目标并验证仓库存在性（必做）

先用 GitHub API 验证仓库真实存在，并获取默认分支。**这一步能避免 90% 的无效下载**（图片/文档里的仓库名经常有误）。

```bash
curl -s -m 15 "https://api.github.com/repos/<owner>/<repo>" | python -c "
import sys, json
d = json.load(sys.stdin)
print('OK:', d.get('full_name'), '| default_branch:', d.get('default_branch'), '| stars:', d.get('stargazers_count'))
"
```

- 返回 `OK: ... | default_branch: ...` → 仓库存在，记下默认分支（**可能是 main 也可能是 master**）
- 返回 `"message": "Not Found"` / 404 → 仓库名或 owner 拼写错误，**立刻 WebSearch 搜索真实仓库名**，不要盲目重试
- API 有时会被限流（返回 rate limit 信息），等一会再试或直接进入 Step 2 用其他方式验证

### Step 2: 选择下载通道（按优先级）

#### 通道 A: 直接 git clone（小仓库/网络通畅时首选）

```bash
git clone --depth 1 --single-branch -b <默认分支> https://github.com/<owner>/<repo>.git <目标目录>
```

**判定标准**：如果 60 秒内没有进展（终端无输出、文件数不增长），立即杀掉任务切换通道 B。
（实测：中国大陆直连 github.com clone 经常卡死 4 分钟以上无任何输出。）

#### 通道 B: jsdelivr CDN 并行下载（★ 推荐主力方案 ★）

国内可达、速度稳定，是经实战验证的最可靠方案。使用本 skill 自带的脚本：

```bash
python "<home>/.workbuddy/skills/github-downloader/scripts/download_via_jsdelivr.py" <owner/repo> <目标目录> [分支，默认main]
```

原理：
- `https://data.jsdelivr.com/v1/packages/gh/<owner>/<repo>@<branch>` 获取完整文件树（JSON）
- `https://cdn.jsdelivr.net/gh/<owner>/<repo>@<branch>/<path>` 下载每个文件
- 脚本 16 线程并行下载；**已存在的文件自动跳过**，可反复重跑补齐缺失文件（解决超时问题）

⚠️ **重要限制**：jsdelivr 的文件树 API **会忽略 `.github/`、`.claude/` 等点开头的目录**！
如果下载后发现缺文件（尤其是 `.claude/skills/`、`.github/workflows/` 下的内容），执行 Step 3 补齐。

#### 通道 C: 镜像站（备选，2026 年大多已失效，谨慎依赖）

实测结果（2026-08）：
- ❌ ghfast.top / gh-proxy.com / ghproxy.net / ghproxy.cc / mirror.ghproxy.com → 403/404/000，已失效
- ❌ kkgithub.com → 502；gitclone.com → 404/500；github.moeyy.xyz → 000
- ⚠️ ghproxy.link / gitproxy.click → 返回 200 但内容为 HTML 跳转页或空，需带 UA 且检查内容真实性
- 结论：**不要优先依赖这些镜像**，先用通道 B（jsdelivr）。

### Step 3: 补齐点目录缺失文件（jsdelivr 的坑）

当需要下载 `.claude/`、`.github/` 等点目录下的文件时，jsdelivr 文件树 API 列不出来，但**直接 URL 下载其实可以**。用 GitHub API 拿真实路径，再逐个 curl：

```bash
# 1. 用 GitHub API 列出全部文件（含点目录）
curl -s -m 20 "https://api.github.com/repos/<owner>/<repo>/git/trees/<分支>?recursive=1" | python -c "
import sys, json
d = json.load(sys.stdin)
for t in d.get('tree', []):
    print(t['type'], t['path'])
" | grep -E "^blob" 

# 2. 对缺失文件直接 curl 下载（jsdelivr 支持点目录路径）
curl -sL -m 120 -A "Mozilla/5.0" -o <目标路径> "https://cdn.jsdelivr.net/gh/<owner>/<repo>@<分支>/<点目录路径>"
```

**注意**：404 的文件可能是仓库最新版已删除（jsdelivr 缓存了旧版文件树）。用 GitHub API 确认该路径是否真实存在于最新版；不存在就忽略，不要死磕。

### Step 4: 完整性检查

```bash
# 对比文件数：本地 vs GitHub API 树
find <目标目录> -type f | wc -l
curl -s "https://api.github.com/repos/<owner>/<repo>/git/trees/<分支>?recursive=1" | python -c "import sys,json; d=json.load(sys.stdin); print(sum(1 for t in d.get('tree',[]) if t['type']=='blob'))"
```

文件数不一致 → 重跑通道 B 脚本（自动跳过已下载，只补缺失）→ 仍缺则用 Step 3 逐文件补。

## 二、安装/使用 skill 类资源时的附加检查（若目标是 skill）

1. **SKILL.md 位置**：Claude Code / WorkBuddy 只识别**目录根目录**的 `SKILL.md`。如果仓库把 SKILL.md 放在子目录（如 `agent_reach/skill/SKILL.md`），安装后必须复制一份到根目录：
   ```bash
   cp <repo>/<子路径>/SKILL.md <安装目录>/SKILL.md
   ```
2. **frontmatter 验证**：检查 name/description 字段有效、UTF-8 编码正常：
   ```bash
   python -c "open('<路径>/SKILL.md','rb').read().decode('utf-8'); print('UTF-8 OK')"
   ```
3. **依赖安装**：
   - Python skill → 读 requirements.txt / pyproject.toml，装到独立 venv：`python -m venv <venv路径>` 后用 venv 的 pip 安装
   - npm 项目（如 MCP server）→ 在项目目录 `npm install`，验证 CLI：`node cli.js --version`
4. **验证加载**：安装完成后用 Skill 工具实际加载该 skill，确认能被识别。

## 三、常见问题速查表

| 现象 | 原因 | 解法 |
|---|---|---|
| clone 卡死无输出 >1min | 直连 github 被限速/墙 | 杀任务，换通道 B jsdelivr |
| API 返回 Not Found | 仓库名/owner 拼写错 | WebSearch 找真实仓库名 |
| jsdelivr 缺 `.claude/` 等文件 | 文件树 API 忽略点目录 | Step 3 用 GitHub API + curl 补齐 |
| jsdelivr 下载超时/SSL 断连 | 网络波动 | 重跑脚本（自动跳过已下载） |
| 某些文件一直 404 | 仓库最新版已删该文件 | API 确认后忽略 |
| 404 vs master | 默认分支不是 main | API 查 default_branch，脚本传分支参数 |
| 下载的 skill 不生效 | SKILL.md 在子目录 | 复制 SKILL.md 到根目录 |
| 图片里的仓库名不对 | 截图文字 OCR 错误 | 搜索关键词 + 核对 stars 数 |

## 四、参考脚本

- `scripts/download_via_jsdelivr.py` — jsdelivr CDN 批量下载器（16 线程、断点续传、可重跑）。用法见其 docstring。
- 使用环境：任意 Python 3.8+（仅标准库 urllib，无需 pip 安装任何包）。

## 五、执行原则

- **先验证后下载**：任何仓库下载前先 API 验证存在性 + 默认分支。
- **失败快速换道**：单次尝试不要超过 60-120 秒，失败立即切换方案，不要反复重试同一路径。
- **保留原始下载文件**：下载到独立目录（如 `xxx_download/`），安装用复制而非移动，方便追溯。
- **中文环境**：所有与用户交互用中文。
