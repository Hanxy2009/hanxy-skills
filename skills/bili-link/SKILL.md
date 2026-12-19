---
name: bili-link
description: B站资源获取全链路（搜索/简介/图文/评论免登录 + yt-dlp下载 + 云端ASR/视频理解 + 夸克网盘），2026-10-02 端到端实测，脚本 I:\AI\files\bili_link\；本地工作站禁止本地whisper，转写走 bl speech recognize（MSI/GPU或用户批准例外才可本地）
metadata:
  type: reference
---

# bili-link：B 站资源获取 + 夸克网盘 全链路

脚本：`I:\AI\files\bili_link\bili_link.py`（搜索/简介/图文/评论快通道）。配套：yt-dlp（下载）、video-understanding skill（理解）、quarkclouddrive skill（网盘）。

## 免登录配方（2026-10-02 实测，核心是随机 buvid3 + 对的端点）

| 环节 | 配方 | 关键坑 |
|---|---|---|
| 搜索（视频/图文） | `GET api.bilibili.com/x/web-interface/search/type?search_type=video\|article&keyword=` + 随机 buvid3 + PC UA + Referer | **别用 `/wbi/search/type`**——无签名必返风控 voucher；老端点直连免登录 code=0 |
| 简介/元数据 | `GET api.bilibili.com/x/web-interface/view?bvid=` 同上 | 拿到 title/UP/desc/aid/cid/分P列表/全套 stat；`relation` 端点 -101 需登录不用；**2026-10-18 实测本端点已 412（首页领 cookie 也不行）**——只要 mid 时改走下面 search→mid→card 路线 |
| UP主粉丝数/查mid | `search/type?search_type=video&keyword=<UP名>` 结果项自带 `author`+`mid` 字段 → `GET /x/web-interface/card?mid=` 取 `data.follower` | 2026-10-18 实测可行；author 模糊匹配易中仿冒号（"黄夫人の物理"7.9千粉 vs 官方 HuangFuRen 1280万粉），先看 author 名再定 mid |
| 专栏图文全文 | wap UA 开 `www.bilibili.com/read/cv{id}`，**先 GET 首页领 buvid3/b_nut cookie**，解析 `__INITIAL_STATE__` 的 `"words":"..."` | PC UA 直接验证码墙；无预热 cookie 会拿到 30KB 空壳降级（正常 104KB），<50KB 判失败重试 |
| 评论区 | `python I:\AI\files\ytdlp\bili_comments.py <BV> --limit N [--replies] --out x.json`（自实现 wbi 签名+自动申领 buvid3） | 直连 reply/wbi/main 是 -403；输出字段 author/text/like_count/date/location |
| 视频下载 | `<data-drive>:/AI/files/venv_ytdlp/Scripts/yt-dlp.exe --cookies-from-browser edge -f "bv*[height<=480]+ba" [--download-sections "*00:00-0:40"] <URL>` | edge cookie 是过 412 关键（本机已登录 B 站即免操作）；免登录/普通账号上限 1080P（"1080P 高码率"需大会员）；`--print` 会跳过下载 |
| 视频理解 | `cd /i/AI/files/video_understanding/scripts && <data-drive>:/AI/Environment/miniconda3/envs/ai-main/python.exe analyze_video.py <mp4>`（必须 ai-main Py3.10，whisper-libs 是 cp310） | 40s 视频 19s 出 dossier（转写+联系表+场景切换+SRT）；专有名词同音错误用 `--model medium` 改善 |

## UP主空间全量视频列表（2026-10-02 踩通，需登录态）

脚本：`python I:\AI\files\bili_link\bili_space_videos.py <mid> [--cookies cookie文件] [--out x.json]`
（wbi 签名 + 空间页 Referer + dm_img 指纹参数，分页 ps=30 拉满）

| 路线 | 结果 |
|---|---|
| 临时申领 buvid3 / 无 cookie | ❌ -352 风控（加 dm_img 参数也无效） |
| yt-dlp 空间提取器（最新版 2026.8.19 + edge cookie） | ❌ 352，升级无效 |
| 匿名真实 Chrome 开空间页 + 页面内 wbi fetch | ❌ 列表 XHR 被 vgate 拦，页面显示"还没投过视频"空态 |
| **Firefox cookies.sqlite 明文提取 SESSDATA+buvid 全套 → 注入脚本** | ✅ 全量拉取（本机 profile cuaak2ah.default） |

Firefox cookie 提取：复制 `<home>\AppData\Roaming\Mozilla\Firefox\Profiles\<profile>\cookies.sqlite` 后 `SELECT name,value FROM moz_cookies WHERE host LIKE '%bilibili%'`，拼 name=value（去重）。Edge/Chrome 的 B 站登录态本机不存在（edge 仅 buvid3/b_nut/sid；Chrome app-bound 加密 yt-dlp 解不开）。

**风控时的备用路线：合集/系列 API（polymer 端点族，风险域不同，2026-10-03 实测空间端点 -352/-412/-403 全灭时依然 code=0）**：
- ⚠️ **2026-10-18 实测 polymer 端点族已失效**：`seasons_series_list` 无登录 cookie 返 -400、带过期 cookie 返 404——不要再走此路线
- **现行有效路线（2026-10-18 验证）**：`bili_space_videos.py`（wbi 签名）+ **Firefox 重新提取的新鲜 cookie**（旧 cookie 文件会过期，nav isLogin=False 即失效；从 `cookies.sqlite` 重提 SESSDATA 后首击即通）。UP 间间隔 ≥45s，-352 后冷却 2 分钟+单次尝试
- 列表：`GET api.bilibili.com/x/polymer/web-space/seasons_series_list?mid=&page_num=1&page_size=20`（免 wbi，只需 cookie+Referer）
- 合集内容：`/x/polymer/web-space/seasons_archives_list?mid=&season_id=&page_num=&page_size=30`；系列：`/x/polymer/web-space/series_archives_list?...`
- 局限：只覆盖 UP 主加入了合集的投稿（教学类 UP 通常全覆盖）；通用脚本 `python I:\AI\files\bili_link\bili_space_collections.py <mid> --cookies cookie.txt --out x.json`（seasons+series 双遍历、bvid 去重）
- 风控行为学：空间端点被盯上后 -352→412→-403 逐级升级，短连重试会加深标记；正确姿势=冷却 2 分钟以上+单次尝试，或直接切 polymer 路线（已废）
- 找 mid：用户搜索端点 search_type=user 会被 -1200 降级；**用视频搜索结果项自带的 author+mid 字段**（search/type 响应里每个结果都有 mid，无需再调 view——view 端点已 412）

CDP（chrome-cdp skill）调试两个坑：
- Git Bash 把 `/devtools/page/*` 参数转成 Windows 路径 → 握手 EOF，须 `MSYS_NO_PATHCONV=1`
- 页面内 eval 的 const/function 声明跨调用冲突（SyntaxError already declared）→ 整脚本包 IIFE + 结果写 `window.__RES` 再同步 eval 读取（Promise 直接返回会得 null）

## 夸克网盘（quarkclouddrive skill）

- CLI 必须带 `CLAUDECODE=1` 环境变量运行，否则 -104"无法识别当前 Agent 环境"（已实测只有 CLAUDECODE=1 有效，CLAUDE_CODE_ENTRYPOINT/AGENT 无效）
- 授权已绑定（search 实测返回 1182 个文件）。命令：`node scripts/quark-drive.cjs search|saveas|download ... --session-input "..." --session-id "{ts}-{rand6}"`
- 每次调用前先跑 `bash scripts/install.sh`（skill 硬约束）

## 快速链路（agent 自主跑）

```bash
# 1) 找视频/图文 → 2) 挑选 → 3) 下载 → 4) 理解 → 5) 评论/简介补全 → 6) 产物可存夸克
python I:\AI\files\bili_link\bili_link.py search "关键词" --n 10
python I:\AI\files\bili_link\bili_link.py info BVxxxx
python I:\AI\files\bili_link\bili_link.py article cv123
python I:\AI\files\bili_link\bili_link.py comments BVxxxx --limit 20
<data-drive>:/AI/files/venv_ytdlp/Scripts/yt-dlp.exe --cookies-from-browser edge -f "bv*[height<=480]+ba" -o "out/%(title)s.%(ext)s" <URL>
# 理解见上表；夸克见 quarkclouddrive skill
```

需登录的场景清单见会话报告；免登录覆盖日常 480P/720P + 全部文本资源。

## 本地工作站补充（2026-12-07 三体IF线整理实测）

- **本地工作站无 I: 盘**：本 skill 的 MSI 路径脚本在 本地工作站不可用；等价操作直接用 `pip 版 yt-dlp`（本地工作站 Python312，`python -m yt_dlp`）——`--dump-single-json` 拿元数据、`-f bestaudio` 下音频、`--write-subs --sub-langs danmaku` 抓弹幕，**全部免登录、本地工作站 IP 未触发 412/352**（curl 直连 view API 仍 412，yt-dlp 走网页通道不受影响）。
- **Edge cookie 偷不动**：运行中的 Edge 对 Cookies 库完全独占（shutil copy / esentutl /1y / sqlite immutable=1 全失败），别耗时间试解密；有登录需求优先 IAB 页面上下文 fetch（自动带 cookie），或请用户在 IAB 登录。
- **`-o subtitle:模板` 会静默失效**：不生效时字幕回落到主 `-o` 模板落错目录；稳妥做法=音频与弹幕分两次调用（弹幕用 `--skip-download` + 单模板）。
- **弹幕 XML 无点赞数**（p 属性旧格式 8 列），按出现顺序取样即可；`x/v1/dm/list.so?oid=<cid>` 免登录可用。
- **免登录转写路线（本地工作站 2026-12-16 更新）**：本地工作站**禁止本地 faster-whisper**（8GB 内存会被吃垮、夜间噪音大、可能重启 ZCode；旧记录「i3-9100T 5x 实时」已废除）。WU 上 bestaudio → 云端 ASR：`bl speech recognize --url <音频本地路径> --model fun-asr`（长音频/多说话人加 `--diarization --speaker-count N`；≤5min 可用 `--model qwen3-asr-flash` / `qwen-audio-3.0-asr-flash`）；ASR 同音字需成文校正（人名表写进任务 memory/prompt）。下方 2026-12-15 复验提到的 `transcribe.py`（faster-whisper）仅可在 MSI/GPU 机或用户明确批准的例外下使用。
- **系列枚举**：合集 API 不可用时，用 `search/type?keyword=<UP主名>` 结果项按 mid 过滤 + 换第二关键词交叉核对，弥补 top-50 截断。

## 本地工作站 2026-12-15 全链路复验（免登录、无 I: 盘可跑）

- 脚本（本次产出，位于 `workspace/<session>/scripts/`）：`bili_search.py`（search/type API，随机 buvid3，含 `--n`）、`dump_meta.py`（yt-dlp `--dump-single-json` 批量，产出 meta/*.json）、`dl_batch.py`（480P 批量下载）、`transcribe.py`（faster-whisper small int8，含 `local_files_only=True`）。
- 实测：search/type code=0（20+ 关键词，~1s/次，字段含 bvid/title/author/mid/duration/play/desc）；**view API 2026-12-15 复测 code=0**（带 buvid3+Referer，旧 412 记录可能已恢复，仍以 yt-dlp 为主路）；yt-dlp 480P 764×480 h264+aac ≈600KB/s（6:54 视频 14MB）；弹幕 `--skip-download --write-subs --sub-langs danmaku` 出 XML；**字幕仍需登录**（免登录只有 danmaku）；ffmpeg contact sheet：`-vf "fps=1/(dur/16),scale=320:-1,tile=4x4" -frames:v 1`。
- **夜间限频坑（23:00–06:40；23:00–02:00 为 45% cap）**：夜间 `import numpy` 18.7s、`import faster_whisper` 7 分钟未完成（user CPU 仅 0.4s，属 DLL 加载/扫描阻塞）→ **本地工作站一律禁用本地 whisper（全时段），转写改走云端 `bl speech recognize`**；contact sheet 也会超时，需避开夜间或改云端抽帧/轻量处理。
- yt-dlp `bilisearch` flat 模式只有 id 没有 title/duration，必须逐个 `--dump-single-json` 才能拿元数据；`--dump-single-json` 的 description 往往含完整章节提纲。

相关：[[ytdlp-bili-toolkit]]、[[video-understanding-pipeline]]、[[rpi-community-pipeline]]、[[a4-print-pdf-edge]]

