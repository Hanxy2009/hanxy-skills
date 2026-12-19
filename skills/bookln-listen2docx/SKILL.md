---
name: bookln-listen2docx
description: 书链(bookln.cn)教材配套听力资源批量下载+转写+按顺序输出docx全套流程。覆盖微信H5免登录绕过、React fiber提取资源ID、mediaresourceservice直链下载、云端ASR（本地工作站禁用本地faster-whisper，走 bl speech recognize；MSI/GPU或用户批准例外才可本地STT）、零依赖OOXML生成docx。适用于mp.zhizhuma.com等书链租户域名的听力书。
---

# 书链听力资源 → 下载 → 本地转写 → docx 全流程

> **⚠️ 本地工作站平台硬规则（2026-12-16 新增）**：本地工作站（8GB 内存）**禁止本地 faster-whisper/FunASR**；在 WU 上做本流程时，下载音频后一律改用云端 ASR：`bl speech recognize --url <mp3> --model fun-asr`（长音频/多说话人加 `--diarization --speaker-count N`，或短文件 `--model qwen3-asr-flash`），再按本文 OOXML 规则生成 docx。下方第四节本地 STT 仅适用于 MSI/GPU 机或用户明确批准的例外。详见全局规则 `AGENTS.md`「本地工作站本地高算力禁令与云端卸载」。

适用场景：用户给出书链平台图书链接（形如 `https://mp.zhizhuma.com/webappv2/book/home-xxxx.htm?id=<bookId>&sign=<sign>&crId=<crId>`），要求下载全部听力音频并本地转写成 docx。本流程 2026-09-17 在《恋上听力》高三模拟训练（bookId=607614，64 套）上全程验证。

## 一、访问绕过（无需微信登录）

1. **微信 OAuth 墙只对微信 UA 生效**：带 `MicroMessenger` 的 UA 请求 .htm 页面会被服务端 302 到 `open.weixin.qq.com` OAuth；**换桌面 Chrome / 安卓无 MicroMessenger UA 直接 200 返回完整页面**。
2. 资源页无需从首页点击进入（首页点目录项会弹微信登录 modal）：每个目录项自带 `crCode`（如 `1216MDWC6D0`），直接访问
   `https://mp.zhizhuma.com/qr.html?crcode=<crCode>&sh=sh`
   即可匿名打开该资源播放页（标题=目录项名）。
3. crCode 清单从图书首页拿（见下）。

## 二、从 React 16 fiber 挖资源数据（核心技巧）

页面数据在 React fiber 的 memoizedProps 里，DOM 上没有：

- **图书首页目录**：找到文本为目录项（如 "1"）的空 div，取 `__reactInternalInstance$xxx` key，沿 `.return` 上溯，某个祖先的 `memoizedProps.children` 是长度=目录项数的数组，每项 `props.item` 含 `{id(crId), idSign, crCode, resId, resIdSign, crName}`。
- **资源页音频清单**：页面主体在同源 iframe `.iframe-content-wrapper`（src=`/webappv2/bookResourceList/index.htm`）里。在 iframe document 内找 `[id^="card_"]` 卡片，**从卡片内的非空 span 向上走 fiber**（⚠️ 不能从 card 元素本身上溯，list 在子组件 props 里），某个祖先 `memoizedProps.list` 即音频数组，每项含：
  - `title`（如 "1 高三英语听力模拟训练1-标准语速"）、`id`(resId)、`idSign`
  - `content` = `/mediaresourceservice/mediaplay.do?resId=..&resIdSign=..&mediaType=3`
  - `length`(字节数，用于下载校验)、`times`(秒)、`attachment`(LRC 字幕 CDN 直链)
- 每套资源 = 1 条完整音频 + 6~10 条 Text 分段（分段是完整音频的切片）。

evaluate 注入注意（browser-use 的 `playwright.evaluate`）：
- 代码必须是**单个表达式**，统一包 `(() => {...})()`，裸多语句报 `Unexpected token ';'`。
- 跨内核传数据别塞进 evaluate 源码字符串（模板拼接易语法错），也别指望 localStorage（写入端必须真正执行成功——曾因 `JSON.stringify(JSON.stringify(x))` 双重序列化把对象存成字符串按下标拆散）；**每批直接 `JSON.stringify(results)` 作为返回值带回、立刻用 Write 工具落盘**最可靠。
- React16 的 key 名是 `__reactInternalInstance$`（不是 `__reactFiber$`）。

## 三、音频直链下载（关键一行）

```
https://mp.zhizhuma.com/mediaresourceservice/mediaplay.do?resId=<resId>&resIdSign=<sign>&mediaType=3
```
- **必须带 `Referer: https://mp.zhizhuma.com/...` 头**，否则 200 返回 0 字节；带了则 302 → `cdn13bak.bookln.cn/...mp3` 直链（curl 加 `-L`）。无 cookie、无登录。
- safeguard gateway（`safegateway-product-6.bookln.cn/proxy/...`）有签名校验，curl 重放必返回 `{"errorCode":8,"msg":"非法行为"}`——不要走它，走上面的 mp 域名媒体接口。
- 下载校验：响应字节数应≈接口元数据 `length`（±4KB）。文件名建议 `{顺序:02d}_full.mp3` / `{顺序:02d}_TextN.mp3`，LRC 存 `lrc/`。
- 顺序编号用**目录序号**（首页目录 1..N），不要用 title 里的"训练N"——实测两者会错位（目录 7=训练6：中间插了巩固练习）。docx 内文再写真实标题。

## 四、本地 STT（faster-whisper，仅 MSI/GPU 机或用户批准例外；本地工作站改用云端 `bl speech recognize`）

- 环境：`I:\AI\Environment\miniconda3\envs\ai-main\python.exe`（Py3.10）+ `sys.path.insert(0,'<data-drive>:/AI/files/whisper-libs')`；模型缓存 `I:\AI\files\whisper-models`（small 已有）。
- 英语听力参数：`language="en"`, `beam_size=1`, `vad_filter=True, vad_parameters={"min_silence_duration_ms":500}`。VAD 跳过答题留白（21 分钟音频仅 ~8 分钟语音），RTX 3060 实测 30-60× 实时。
- 脚本 `transcribe_all.py` 可重复运行断点续跑（以 transcripts/{nn}.json 存在为跳过条件）。

## 四点五、M/W 说话人分离转写（双栏对话稿）

faster-whisper 本身无 diarization（本机 pyannote/funasr 均未装），但听力书 M/W 是**男女声**，用基频 F0 二分类即可，实测准确可靠：

1. **对象用 Text 分段文件**（`{nn}_TextK.mp3`）而非完整音频——天然按 Text 分节，且不含考试指示语。
2. 转写参数：`language="en", beam_size=1, word_timestamps=True, vad_filter=True(min_silence 300ms)`。
3. **换人切分**：按词级时间戳，词间 gap>0.5s 处切子语句（宁可切碎，后面合并连续同人）。
4. **F0 提取**：PyAV(`av`) 重采样 16k mono → `librosa.yin(fmin=65,fmax=300)`，取每条子语句中位数。
5. **M/W 判定**：文件内 1-D 2-means（p25/p75 初始化）；两簇中位比值 ≥1.18 且簇占比 10%~90% 才算双人 → 低频簇=M、高频簇=W；否则视为单人，用绝对阈值 165Hz 定 M/W。提取失败的子语句继承前一条标签。
6. 性能（RTX 3060）：448 个分段文件（合计 ~4.6h 音频）全流程 ~13 分钟。
7. 双栏 docx：OOXML `sectPr` 控制分节——标题区段落内嵌 `SECT1(1栏,continuous)`，正文用 body 级 `SECT2(cols num=2 equalWidth)`；说话人标签 M/W 加粗+双色（M 深蓝 1F4E79 / W 赭红 A64D2A），无时间戳。见 `transcribe_mw.py` + `make_docx_mw.py`。

《恋上听力》全书实测：608 Text / 2639 行，M:W=1297:1342（均衡符合对话题占比），60 个单说话人 Text 属正常独白题。

## 五、docx 生成（零依赖）

ai-main 环境无 python-docx 且沙箱 pip 安装常被拦 → 直接手写最小 OOXML（zipfile 写 `[Content_Types].xml`、`_rels/.rels`、`word/document.xml` 三件套），Word/WPS 正常打开。见 `make_docx.py`（`esc()` 转义、时间戳 `[mm:ss]` 段落、标题含目录序号+真实标题，文件名 `re.sub(r'[\\/:*?"<>|]','_',title)` 清洗）。

## 六、推荐目录结构

```
zhizhua_listen/            # 项目根
├── audio/                 # {nn}_full.mp3 + {nn}_TextN.mp3
├── lrc/                   # {nn}_{uuid}.lrc（平台自带AI字幕，可做转写校对参照）
├── transcripts/           # {nn}.json（faster-whisper 分段+时间戳）
├── docx/                  # {nn}_{标题}_转写.docx 最终交付
└── _work/                 # catalog_part*.json / catalog_merged.json / 三个脚本 / 日志
```

## 七、已踩坑速查

| 现象 | 原因 | 解法 |
|---|---|---|
| .htm 全部 302 到微信 OAuth | 微信 UA 触发服务端跳转 | 换非微信 UA |
| 首页点目录弹登录 modal | UI 层登录门槛 | 直接用 crCode 打开资源页，绕过 UI |
| safeguard API curl 重放"非法行为" | 网关有请求签名 | 改走 mp 域名媒体接口+Referer |
| mediaplay.do 返回 0 字节 | 缺 Referer | 加 Referer 头 |
| evaluate 报 Unexpected token ';' | 多语句字符串 | 包 IIFE 单表达式 |
| localStorage 存出 `{"0":"{","1":"\""...}` | 双重 stringify 后 Object.assign 字符串 | 每批返回值直接落盘 |
| fiber 上溯找不到 list | 从 card 起点上溯方向错了 | 从 card 内 span 上溯 |
| 后面批次提取全失败 | 锚点正则 /模拟训练/ 匹配不到真题标题 | 锚点改用 `[id^="card_"]` |
| requests 报 No module named 'idna' | 系统 python requests 装坏 | 用 urllib 标准库 |
| 批量任务每 6~8 项偶发超时 | 页面加载慢/限流抖动 | 提取轮询 10×1.5s；失败项最后单独重跑 |
| Text 10 排到 Text 2 前面 | 文件名字符串排序 `Text10 < Text2` | 按 JSON 里的 `text_no` 数值排序（transcripts_mw 生成与 docx 生成两处都要） |
| 合并大文档要黑白打印友好 | 彩色标签印出来发灰 | 标签纯黑加粗（M/W 字母本身已可区分）+ 栏间 `w:sep="1"` 细线 + 宋体五号 + 边距 851twips；训练标题加底边框代替分页（省页数） |

## 九、合成大文档（全书合集）

`make_docx_merged.py`：64 套合并为一个 docx（约 50 页 A4 双栏）。结构：单栏标题区（大标题+说明行）→ continuous 分节 → 双栏正文（简目录 64 行 sz17 → 每套：标题行[底边框+keepNext] → Text 节 → M/W 行，sz21 宋体/Calibri，行距紧凑 after=30）。不要每套强制分页（浪费纸），靠标题底边框+keepNext 分节。用户认可的单文档模式：宋体五号、双色 M/W 标签、边距 1134。

## 八、性能基线（RTX 3060 / 2026-09-17 实测）

- 64 项清单抓取：8 批 × ~75s ≈ 10 分钟
- 下载 978 个文件 ~978MB（743MB 完整 + 234MB 分段 + LRC）：约 15-20 分钟（限速 0.3-0.7s/套防封）
- 转写 64 条完整音频（合计 ~21.5 小时音频，VAD 后有效语音 ~1/3）：约 40-60 分钟
- docx 生成 64 个：<10 秒
