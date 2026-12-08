---
name: "vuln-scan-fix"
description: "Web应用漏洞系统化扫描与修复指南。开发前后、或用户要求扫描漏洞/安全审查/代码审计/修复隐患时必须调用。覆盖前端XSS/innerHTML/属性/内联事件转义、CSP内联脚本/样式阻断、正则与CSS选择器注入、localStorage与导入校验、业务逻辑漏洞；后端覆盖SQL标识符注入、PRAGMA/ATTACH拼接注入、服务端HTML导出XSS、路径穿越、SECRET_KEY硬编码、DNS rebinding、持久化JSON结构校验、内存耗尽、共享状态文件冲突、跨模块接口不一致、PyPI同名包冲突(dotenv/python-dotenv陷阱)；启动脚本(bat)专项覆盖GBK编码闪退、端口检测goto循环与errorlevel陷阱、浏览器就绪探测自调用、WindowsApps Python占位符、timeout重定向失效、Ctrl+C收尾丢失、跨文件引用一致性，每类附检测方法+修复模板+22项回归验证清单。"
---

# Web 应用漏洞扫描与修复指南

本 skill 沉淀了纯前端静态应用（HTML/JS/CSS/localStorage）、轻量后端（Node/Python HTTP 服务）漏洞扫描的完整方法论。**在任何 Web 项目开发完成前后、或用户要求"扫描漏洞/检查安全/修复隐患"时，按本流程执行**。

核心心法：**所有来自外部的数据（JSON文件、localStorage、用户输入、导入文件、URL参数、数据库元数据、HTTP 头）都是不可信的**。渲染、拼接、存储前必须校验+转义。

---

## 一、扫描工作流（四步法）

1. **资产盘点**：列出全部文件（HTML/JS/CSS/数据JSON/启动脚本/Python后端），用 `Get-ChildItem -Recurse` 建立清单。
2. **逐文件静态审计**：按下方"漏洞清单"逐类检查。重点搜索危险模式：
   - `innerHTML`、`insertAdjacentHTML`、`document.write` → 检查每个插值点
   - `new RegExp(`、`querySelector(\`...${` → 检查动态拼接
   - `localStorage.setItem/getItem` → 检查异常处理与校验
   - `value="${`、`onclick="...('${` → 属性与事件注入
   - `JSON.parse` / `json.load(` → 检查 try-catch 与结构校验
   - `eval`、`Function(`、`setTimeout('字符串'` → 直接禁用
   - **Python 后端**：`f"SELECT` / `f'SELECT`、`PRAGMA key`、`ATTACH DATABASE` → SQL 标识符/字面量注入
   - **Python 后端**：`Path(...) / f"`、`open(f"` → 路径穿越
   - **Python 后端**：`secret_key =`、`SECRET_KEY =` → 硬编码密钥
   - **Python 后端**：生成 HTML 的 `f.write(`（html_head/bubble 拼接）→ 服务端 XSS
   - **Python 后端**：`readlines()` / 无 size 的 `read()` → 内存耗尽
   - **Python 后端**：跨模块调用点 → 核对被调方真实签名（防接口不一致）
3. **修复**：按每类的修复模板改写，禁止只修一处（同模式必须全局修复）。
4. **回归验证**：启动服务，用下方"回归测试清单"逐项注入恶意 payload 验证；Python 项目另做语法编译+冒烟+端到端验证。

---

## 二、漏洞清单（检测方法 + 修复模板）

### 1. 存储型 XSS（最高危）

**现象**：模板字符串直接插值进 innerHTML，数据含 `<img src=x onerror=alert(1)>` 即执行。
```javascript
// 漏洞代码
element.innerHTML = `<h3>${chunk.name}</h3>`;  // name 来自导入JSON/localStorage
```

**检测**：全局搜 `innerHTML`，逐个 `${` 检查数据来源是否可信（代码内常量OK，外部数据必须转义）。

**修复**：统一转义函数，所有文本插值点必过：
```javascript
function escapeHtml(text) {
    if (text === null || text === undefined) return '';
    return String(text)
        .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}
// 修复后
element.innerHTML = `<h3>${escapeHtml(chunk.name)}</h3>`;
```
注意：`textContent` 赋值天然安全，纯文本场景优先用。

### 2. HTML 属性注入

**现象**：`value="${data}"` 中数据含 `"` 即可闭合属性注入事件，如 `" onmouseover="alert(1)`。
**修复**：属性值同样过 `escapeHtml`（它已转义引号）。
```javascript
// 漏洞：<input value="${userInput}">
<input value="${escapeHtml(userInput)}">
```

### 3. 内联事件参数注入（常被遗漏）

**现象**：`onclick="App.fn('${id}')"` —— id 含 `'` 时破坏语法；含 `');恶意代码//'` 时注入执行。**词块ID、单词（如 it's）、主题名都可能含撇号**。
**修复**：JS转义+HTML转义双重处理：
```javascript
function escapeJsAttr(text) {
    return escapeHtml(String(text ?? '')
        .replace(/\\/g, '\\\\').replace(/'/g, "\\'")
        .replace(/"/g, '\\"').replace(/\n/g, '\\n').replace(/\r/g, ''));
}
onclick="App.fn('${escapeJsAttr(id)}')"
```
更彻底的方案：改用 `data-*` 属性 + 事件委托（`addEventListener` 中读 `dataset`），彻底消除内联事件。

### 4. 正则注入

**现象**：`new RegExp(keyword)` 中 keyword 含 `(` `)` `[` 等直接报错或被利用（ReDoS）。
**修复**：转义正则元字符 + try-catch 兜底：
```javascript
const safe = kw.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
try { return text.replace(new RegExp('(' + safe + ')', 'gi'), '<b>$1</b>'); }
catch (e) { return text; }
```

### 5. CSS 选择器注入

**现象**：`document.querySelector(`[data-id="${id}"]`)` 中 id 含 `"` 或 `]` 破坏选择器。
**修复**：`document.querySelector('[data-id="' + CSS.escape(id) + '"]')`。ID 类数据入库前还应白名单校验：`/^[A-Za-z0-9_-]{1,64}$/`。

### 6. localStorage 数据校验缺失

**现象**：直接 `JSON.parse(localStorage.getItem(k))` 后使用，损坏数据导致白屏；数据无结构校验导致渲染崩溃；写满配额抛异常未捕获。
**修复三件套**：
```javascript
// 1) 安全读
function safeGetJSON(key) {
    try { const s = localStorage.getItem(key); return s ? JSON.parse(s) : null; }
    catch (e) { console.error(e); return null; }
}
// 2) 安全写（捕获 QuotaExceededError）
function safeSet(key, value) {
    try { localStorage.setItem(key, value); return true; }
    catch (e) { /* toast提示用户导出备份 */ return false; }
}
// 3) 使用前结构校验：sanitize 函数逐字段检查类型/枚举/长度/数量上限
```

### 7. 数据版本同步漏洞（缓存陷阱）

**现象**：应用启动时 localStorage 旧数据无条件覆盖新数据文件 → 数据文件更新后用户永远看不到新内容。
**修复**：存储时记录数据文件版本号 `file_version`，启动时对比：版本变化 → 以文件为准；版本相同 → 用本地修改；无版本号（旧用户）→ 迁移保留本地数据。

### 8. 导入文件无校验

**现象**：用户导入任意 JSON 直接覆盖应用数据，畸形结构让应用永久崩溃（已持久化）。
**修复**：① 文件大小限制（如20MB）；② 结构预检（必需字段、类型检查）不合格即拒绝；③ 导入前确认对话框；④ 入库前 sanitize 白名单清洗；⑤ 导入失败不能污染现有数据（先校验后写入）。

### 9. 动态表单行索引错位（数据静默丢失）

**现象**：动态行字段命名 `name="field_${i}"`，提交时按索引收集；用户删除中间行后索引错位 → **后面所有行的数据被静默丢弃**。
**修复**：行内字段不编号（同名 `name="def_meaning"`），提交时按行容器遍历收集：
```javascript
form.querySelectorAll('.definition-row').forEach(row => {
    const meaning = row.querySelector('[name="def_meaning"]')?.value.trim();
    if (meaning) definitions.push({ meaning, /* 从本行读取其他字段 */ });
});
```

### 10. 离线依赖（宣称离线却依赖CDN）

**现象**：`<script src="https://cdn.tailwindcss.com">` —— 断网后界面全部崩坏。
**修复**：下载到本地 `vendor/` 目录引用。宣称"离线/纯前端"的应用必须断网验证。

### 11. 加载失败无错误态

**现象**：fetch 失败后显示无限转圈，用户无从知晓原因。
**修复**：加载失败渲染明确错误状态（原因 + 解决办法 + 重试按钮）。file:// 协议下 fetch 受限是最常见原因，错误提示要引导用户走启动脚本。

### 12. 渲染容错缺失

**现象**：`chunk.definitions.find(...)` 假设字段必然存在，数据缺字段直接 TypeError 白屏。
**修复**：渲染层所有数组访问加 `|| []`，所有对象方法前判空；数据层 sanitize 保证字段齐全。

### 13. 启动脚本问题（Windows bat）

- **编码**：bat 含中文必须存 **GBK(936)**，UTF-8 会导致闪退/乱码；行尾必须 CRLF。
- **端口占用**：启动前用 `netstat -ano | findstr /c:":端口 "` 检测，占用则自动递增换端口（循环写法见第 26 条）。
- **浏览器时序**：不能先 `start http://...` 再启动阻塞式服务器（用户看到白屏）。固定 sleep 延迟也不可靠（冷启动竞态，见第 27 条），应轮询端口 LISTENING 后再打开。
- **安全绑定**：本地工具服务器加 `--bind 127.0.0.1`，不暴露局域网。
- **防闪退**：成功/失败分支末尾都要 `pause`；块内变量用 `!var!`（EnableDelayedExpansion）。
- 更多 bat 专项（引用一致性/Python 探测/timeout 陷阱/Ctrl+C）：见第 25–30 条。

### 14. 轻量后端附加项（Node/Python HTTP 服务）

- **路径穿越**：文件接口必须校验路径不含 `..` 且根目录在指定目录内。
- **请求体无限制**：上传/JSON接口必须限制大小，否则内存耗尽。
- **端口占用即崩溃**：启动前检测+自动换端口，或给出明确错误。
- **命令注入**：拼 shell 命令必须用数组参数形式（`execFile`），禁止字符串拼接用户输入。

---

## 三、Python/Flask 后端与启动脚本专项漏洞（15–30，实战沉淀）

> 适用：Flask/纯标准库 HTTP 本地服务、SQLite/SQLCipher 数据处理、文件导出类工具。以下每条都来自真实项目修复案例。

### 15. SQL 标识符注入（动态表名/列名拼接）

**现象**：`cursor.execute(f'SELECT {cols} FROM "{table}"')` —— 表名/列名来自 `PRAGMA table_info` 返回值或用户输入。**数据库元数据同样是不可信数据**（被篡改的库文件可注入恶意标识符）；值能参数化，标识符不能。
**检测**：`rg -n "f\"SELECT|f'SELECT|PRAGMA table_info"`，逐个确认表名/列名来源。
**修复**：标识符白名单 + 双引号包裹：
```python
_IDENTIFIER_RE = re.compile(r"^[A-Za-z0-9_]{1,128}$")

def _is_safe_identifier(name: str) -> bool:
    return isinstance(name, str) and bool(_IDENTIFIER_RE.fullmatch(name))

if not _is_safe_identifier(table_name):
    logger.warning("表名包含非法字符，拒绝查询: %r", table_name[:64])
    return []
columns = ", ".join(f'"{col}"' for col in mapping.values())
cursor.execute(f'SELECT {columns} FROM "{table_name}"', params)  # 值仍走 ?
```

### 16. SQL 字面量拼接注入（PRAGMA key / ATTACH 路径）

**现象**：`cursor.execute(f"PRAGMA key = x'{key_hex}'")`、`f"ATTACH DATABASE '{output_path}' AS plaintext KEY ''"` —— PRAGMA 无法参数化，是参数化的盲区；路径含单引号即可逃逸字符串注入 SQL。
**检测**：`rg -n "PRAGMA key|ATTACH DATABASE"`，检查输入是否有格式校验与引号转义。
**修复**：格式白名单 + 单引号翻倍转义：
```python
_HEX_RE = re.compile(r"^[0-9a-fA-F]+$")

def _validate_key_material(key_hex: str, salt_hex: str) -> None:
    for name, value, length in (("密钥", key_hex, 64), ("盐值", salt_hex, 32)):
        if not isinstance(value, str) or len(value) != length or not _HEX_RE.fullmatch(value):
            raise ValueError(f"{name}格式无效：应为 {length} 位 hex")

def _sql_quote(value: str) -> str:
    return str(value).replace("'", "''")

cursor.execute(f"PRAGMA key = x'{key_hex}'")  # 已通过 hex 校验
cursor.execute(f"ATTACH DATABASE '{_sql_quote(output_path)}' AS plaintext KEY ''")
```
同理：`sqlcipher` CLI 方案中拼进 stdin 的 SQL 字符串同样要过这两道处理。

### 17. 服务端生成 HTML 的存储型 XSS（导出文件即攻击载体）

**现象**：导出聊天记录/报表为 HTML 时用 f-string 直接拼内容 → 消息含 `<img src=x onerror=alert(1)>` 时，**导出的文件本身变成 XSS 载体**，受害者本地双击打开即中招（绕过了 Web 页面的一切防护）。
**检测**：`rg -n "f.write\(" 定位 HTML 生成点，确认每个外部数据插值（标题、群名、昵称、内容、日期、头像首字）都过 `html.escape`；拼接进 `class="..."` 的枚举值检查是否白名单。
**修复**：
```python
import html
f.write(f'<div class="bubble">{html.escape(msg.content)}</div>')
f.write(f'<div class="sender-name">{html.escape(sender)}</div>')
f.write(f'<title>{html.escape(group_name)} - 聊天记录</title>')

# 拼 class 属性的枚举值用白名单（防属性注入）
_SAFE_MSG_TYPES = {"text", "image", "voice", "video", "file", "system", "unknown"}
msg_type = msg.msg_type if msg.msg_type in _SAFE_MSG_TYPES else "unknown"
msg_class = f"message msg-{msg_type}"
```

### 18. 文件名拼接路径穿越（Python 服务端）

**现象**：`export_dir / f"{group_id}_{group_name}.json"` —— group_id/group_name 来自外部数据，含 `..\` 或 `/` 时文件写出根目录。**每个拼接进路径的组件都要净化，不只用户直接输入的那个**。
**检测**：`rg -n "Path\(.*\) / f\"|open\(f\""|os.path.join"`。
**修复**：
```python
@staticmethod
def _sanitize_filename(name: str) -> str:
    name = re.sub(r'[\\/:*?"<>|]', "_", str(name))   # Windows非法字符
    if len(name) > 50:
        name = name[:50]
    return name.strip()

safe_id = self._sanitize_filename(group_id)
safe_name = self._sanitize_filename(group_name)
filename = f"{safe_id}_{safe_name}_{date_str}.{ext}"
```
下载接口额外双保险：最终路径用 `resolved.relative_to(export_root)` 校验未越界（抛 ValueError 即拒绝），且请求的文件名必须存在于服务端任务记录的白名单中（不能信任 URL 参数直接拼路径）。

### 19. Flask SECRET_KEY 硬编码/弱固定

**现象**：`app.secret_key = "固定字符串"` → 会话 cookie 可被任何人伪造（本地工具同样中招：恶意网页配合 rebinding 可构造伪造会话）。
**检测**：`rg -n "secret_key|SECRET_KEY"` 检查赋值来源。
**修复**：环境变量优先 → 持久化随机密钥（0o600）→ 兜底临时密钥：
```python
import secrets

def _get_secret_key() -> str:
    env_key = os.environ.get("SECRET_KEY")
    if env_key:
        return env_key
    secret_file = _get_data_dir() / ".secret_key"
    try:
        if secret_file.is_file():
            key = secret_file.read_text(encoding="utf-8").strip()
            if key:
                return key
        key = secrets.token_hex(32)
        secret_file.write_text(key, encoding="utf-8")
        os.chmod(secret_file, 0o600)
        return key
    except OSError:
        return secrets.token_hex(32)  # 临时密钥，重启后会话失效但可用
```

### 20. 本地 Web 服务 DNS rebinding 与跨源写请求

**现象**：只绑 127.0.0.1 ≠ 安全 —— 恶意网页用 DNS rebinding（域名解析到 127.0.0.1）绕过同源策略读写本地接口；或直接发跨源写请求。
**检测**：检查是否有 Host 头白名单校验；写方法（POST/PUT/DELETE/PATCH）是否有 Origin/Referer 同源校验。
**修复**：`before_request` 双重防护：
```python
from urllib.parse import urlparse
_ALLOWED_HOSTS = {"127.0.0.1", "localhost", "::1"}

@app.before_request
def _check_request_origin():
    host = (request.host or "").split(":")[0].strip().lower()
    if host not in _ALLOWED_HOSTS:
        return jsonify({"code": 403, "message": "禁止访问"}), 403
    if request.method in ("POST", "PUT", "DELETE", "PATCH"):
        origin = request.headers.get("Origin")
        if origin:
            origin_host = origin.split("//", 1)[-1].split(":")[0].strip().lower()
        else:
            referer = request.headers.get("Referer", "")
            origin_host = (urlparse(referer).hostname or "").lower() if referer else ""
        if origin_host and origin_host not in _ALLOWED_HOSTS:
            return jsonify({"code": 403, "message": "跨源请求被拒绝"}), 403
    return None
```

### 21. 持久化 JSON 状态文件无结构校验（服务端崩溃）

**现象**：`json.load(tasks.json)` 结果直接当对象用 —— 文件损坏/手改/被注入畸形结构后，启动或运行时 AttributeError/TypeError。
**检测**：`rg -n "json\.load\(|json\.loads\("`，确认每个加载点都有 isinstance 校验和逐条容错。
**修复**：加载即清洗，损坏记录丢弃并告警：
```python
def _load_schedules(self) -> None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, IOError, UnicodeDecodeError) as e:
        self._logger.warning("加载调度配置失败: %s", e)
        return
    if not isinstance(data, list):          # 顶层类型校验
        self._logger.warning("调度配置格式错误（非数组），已忽略")
        return
    for item in data:
        if not isinstance(item, dict):      # 逐条类型校验
            continue
        try:
            schedule = Schedule.from_dict(item)
            self._schedules[schedule.id] = schedule
        except (TypeError, ValueError, KeyError) as e:
            self._logger.warning("丢弃损坏的调度记录: %s", e)
```

### 22. 大文件读取无上限（内存耗尽 DoS）

**现象**：日志查看/文件预览接口 `f.readlines()` 全量读入 —— 日志涨到 GB 级后一次请求耗尽内存。
**检测**：`rg -n "readlines\(\)|\.read\(\)"` 检查是否有界。
**修复**：
```python
from collections import deque
with open(log_file, "r", encoding="utf-8", errors="replace") as f:
    lines = deque(f, maxlen=2000)   # 只保留末尾2000行
```

### 23. 共享状态文件格式冲突（双写者陷阱）

**现象**：两个模块写同一个状态文件（如同目录的 `.export_state.json`）：A 写 ISO 时间字符串、B 读时 `int(state["last_export_time"])` → 运行时崩溃。**静态看各自都"正确"，只有数据流过才炸**。
**检测**：`rg` 搜同名状态文件路径出现在多个模块；核对每处读写的字段类型是否一致。
**修复**：确定单一 owner 模块负责读写；或统一 schema（如统一 int 时间戳），读取侧 `int()` 包 try 兜底。

### 24. 跨模块接口不一致（调用不存在的方法/构造参数/字段）

**现象**：调用 `obj.extract_key(...)` 但实际方法叫 `extract_from_qq`；构造函数关键字参数对不上；访问 dataclass 不存在的字段名；实例方法被当静态方法调用（`Class.method()`）—— **语法检查/编译全过，一运行就 TypeError/AttributeError**。多见于 AI 生成代码或多模块分别开发后集成。
**检测**：
```
rg -n "调用点关键词" 模块A  →  找到所有跨模块调用
rg -n "def 方法名" 模块B    →  对照被调方真实签名
```
重点核对：方法名、构造参数名、返回对象字段名、`Class.method()` vs `Class().method()`、参数单位语义（如 `refill_rate` 每秒 vs `refill_interval_seconds` 间隔）。
**修复**：以被调用方真实签名为准改调用方；数据类型不匹配写显式适配器（如 ParsedMessage→Message 字段映射，content 统一转 str 后再进导出器）。
**回归**：修复后必须冒烟测试——import + 实例化 + 关键方法空跑 + 端到端小样本跑通。仅 `py_compile` 语法检查**不能**发现此类问题。

### 25. 启动脚本引用不存在的文件名（跨文件一致性）

**现象**：bat 报错时提示"Please run install_deps.bat"，但目录里实际文件叫 `安装依赖.bat` —— 用户按提示找不到文件，报错指引变成死路。多见于脚本改名/中英文混用后只改了一处。
**检测**：提取 bat 中所有 `*.bat` / `*.py` / `*.exe` 文件名引用，与同目录实际文件清单对照（静态检查必备项）：
```python
refs = set(re.findall(r"[\u4e00-\u9fffA-Za-z0-9_\-]+\.bat", text))
missing = [r for r in refs if not os.path.exists(os.path.join(script_dir, r))]
```
**修复**：提示文案引用实际存在的文件名；同时给 run.py 等被启动的目标文件加存在性前置检查（`if not exist "run.py"`），目录错误时报"文件不在本目录"而非让 python 抛 ModuleNotFoundError。

### 26. 端口检测多层嵌套 if + call 子程序 errorlevel 语义陷阱

**现象**：为找空闲端口写三层嵌套 `if not errorlevel 1 ( ... call :check_port ... )`，子程序用 `exit /b %errorlevel%` 返回——`%errorlevel%` 一旦被挪进括号块就会整块预展开失效；嵌套本身难读、改端口范围要重排所有括号。
**修复**：goto 循环 + 子程序用**无参 `exit /b`**（不改变当前 errorlevel，天然免疫展开时机问题）：
```bat
:find_port
call :check_port %PORT%
if not errorlevel 1 (
    if %PORT% GEQ %PORT_MAX% (
        echo [ERROR] Ports 5004 - %PORT_MAX% are all in use.
        pause
        exit /b 1
    )
    set /a PORT+=1
    echo [INFO] Port in use, trying !PORT! ...
    goto :find_port
)

:check_port
netstat -ano | findstr /c:":%1 " | findstr "LISTENING" >nul
exit /b
```
语义：`errorlevel 0`=端口被占，`1`=空闲；`!PORT!` 显示块内新值。改端口范围只动 `PORT`/`PORT_MAX` 两个变量。

### 27. 固定 sleep 后开浏览器的时序竞态（冷启动白屏/错误页）

**现象**：`timeout 3 && start http://127.0.0.1:5004` —— 服务冷启动时间不定（杀毒扫描、慢磁盘、pandas 等重依赖导入可达 5–10 秒），固定 3 秒后浏览器打开的是"无法访问"错误页，用户以为工具坏了。
**修复**：自调用（self-invoke）后台探测模式——主脚本顶部判断特殊参数重入自身，最小化窗口里每秒轮询端口，**LISTENING 出现的那一刻**才打开浏览器；N 次未就绪静默放弃（服务没起来本来也没页面可开）：
```bat
:: ---- 主流程顶部：自调用入口 ----
if "%~1"=="_waitopen" goto :waitopen
...
:: 启动服务前，派生后台探测窗口（%~f0 是自身完整路径）
start "" /min cmd /c ""%~f0" _waitopen %HOST% %PORT% %WAIT_TRIES%"
%PYCMD% run.py run --host %HOST% --port %PORT%
...

:: ---- 子例程：轮询端口，就绪后开浏览器 ----
:waitopen
for /l %%i in (1,1,%~4) do (
    ping -n 2 127.0.0.1 >nul
    netstat -ano | findstr /c:":%~3 " | findstr "LISTENING" >nul
    if not errorlevel 1 (
        start "" "http://%~2:%~3"
        goto :eof
    )
)
exit /b 0
```
细节：`cmd /c ""路径" 参数"` 的双引号包裹写法兼容含空格路径；`start "" "http://..."` 第一个 `""` 是窗口标题占位，防 URL 被当标题。
**回归**：两条路径都要测——端口已监听 → 数秒内触发打开；端口从未监听 → N 次后静默退出（exit 0，无报错刷屏）。测试时把 `start "" "http://..."` 换成 `echo BROWSER_WOULD_OPEN ...` 避免真弹浏览器。

### 28. WindowsApps Python 占位符（where 通过但无法运行）

**现象**：Win10/11 `where python` 命中 `C:\Users\xxx\AppData\Local\Microsoft\WindowsApps\python.exe`（Microsoft Store 的安装别名 stub）——文件存在、where 能找到，但执行时弹商店或静默失败。后续 `python -c "import flask"` 失败被误报为"依赖未安装"，把用户引向错误的排查方向（重装依赖没用）。
**修复**：三级探测——真执行验证 → py launcher 回退 → 针对性指引：
```bat
set PYCMD=
python -c "import sys; sys.exit(0)" >nul 2>nul && set PYCMD=python
if not defined PYCMD (
    py -3 -c "import sys; sys.exit(0)" >nul 2>nul && set PYCMD=py -3
)
if not defined PYCMD (
    :: where 找得到但跑不起来 → 十有八九是 Store 占位符
    for /f "delims=" %%p in ('where python 2^>nul') do (
        echo %%p | findstr /i /c:"WindowsApps" >nul
        if not errorlevel 1 (
            echo   Detected Microsoft Store Python stub: %%p
            echo   Fix: install real Python from python.org,
            echo   or disable the alias in "Manage App Execution Aliases".
        )
    )
    pause & exit /b 1
)
```
陷阱：`PYCMD` 可能是 `py -3`（含空格），后续调用必须 `%PYCMD% run.py`，**不能**写成 `"%PYCMD%"`——那会去找名为 `py -3.exe` 的文件。

### 29. timeout 命令的 stdin 依赖（重定向/后台环境失效）

**现象**：`timeout /t 1 /nobreak` 要求 stdin 是控制台——输入被重定向（管道捕获、CI、服务化启动）时报 `ERROR: Input redirection is not supported` 并**立即返回**，延迟完全失效，1 秒粒度的探测循环退化成空转；双击运行没事，恰恰在自动化/调试环境里炸。
**检测**：`rg -n "timeout /t" *.bat`，凡出现在子例程/后台派生窗口里的延迟都要审。
**修复**：延迟一律改 `ping -n 2 127.0.0.1 >nul`（约 1 秒，不依赖 stdin，全环境一致）。同理类推：写 bat 时优先选无控制台依赖的原语。

### 30. Ctrl+C 终止批处理的 Y/N 提问吞掉收尾信息

**现象**：bat 前台跑阻塞式服务，用户按 Ctrl+C → cmd 弹 `Terminate batch job (Y/N)?` —— 按 **Y** 整个脚本立即终止，后面的错误摘要、URL 回显、pause 全部跳过（表现等同闪退）；用户不知道服务为何没了。
**修复**：该提问无法抑制，只能引导——启动 banner 里预告行为并把关键信息前置：
```bat
echo   URL   : http://%HOST%:%PORT%
echo   To stop: press Ctrl+C here, then press N at the
echo   "Terminate batch job?" question to see the summary.
```
服务退出后用 `if errorlevel 1` 区分异常退出与正常停止，给出不同提示；两条路径都保证有 pause。

### 31. PyPI 同名包冲突（import 名相同但 API 完全不同）

**现象**：Flask 启动报 `AttributeError: module 'dotenv' has no attribute 'find_dotenv'`——但 `import dotenv` 明明成功了。根因是 PyPI 上有**两个 import 名都叫 `dotenv`** 的包：
- `python-dotenv` — Flask / Django 生态的标准选择，提供 `find_dotenv` / `load_dotenv` / `set_key`
- `dotenv` — 另一个完全无关的小包，只有 `dotenv_values` 等不同 API

`pip install dotenv` 装的是错的那个，但 `import dotenv` 不报错，只有调用具体函数时才崩——**语法检查和简单 import 测试全都通过，一到集成运行就 AttributeError**。其他著名同名对：`dateutil` vs `python-dateutil`（import 名都是 `dateutil`）、`yaml`（PyYAML）vs 其他 yaml 包等。
**检测**：
- 依赖清单里写的包名 → 实际 import 名是否一致（dotenv ≠ python-dotenv）
- 安装后校验不能只 `import xxx`，要**API 级校验**关键函数是否存在：
  ```python
  # 错误：只验证能 import
  python -c "import dotenv"
  # 正确：验证关键 API 存在
  python -c "from dotenv import find_dotenv, load_dotenv; assert callable(find_dotenv)"
  ```
- 运行时防御：在 Flask 等第三方框架触发前，先自检并打桩
**修复**：三层防线
1. **requirements.txt 明确正确包名**（`python-dotenv`，不是 `dotenv`）
2. **安装脚本 API 级校验** + 错误提示中明确"先卸载错的再装对的"：
   ```bat
   python -c "from dotenv import find_dotenv, load_dotenv; assert callable(find_dotenv)" 2>nul
   if errorlevel 1 (
       echo   [缺失] python-dotenv ^(注意：不是 dotenv 包^)
       echo          若此前已安装 dotenv，请先卸载：pip uninstall -y dotenv
       set FAIL=1
   )
   ```
3. **运行时兼容桩**（入口脚本最顶部，在 import Flask 之前执行）—— 检测到错包则向 `sys.modules['dotenv']` 注入最小兼容桩，让框架调用安全失败（返回空串/False），功能不受影响：
   ```python
   def _ensure_compatible_dotenv():
       try:
           import dotenv
       except ImportError:
           return
       if hasattr(dotenv, "find_dotenv") and hasattr(dotenv, "load_dotenv"):
           return
       class _DotenvStub:
           @staticmethod
           def find_dotenv(**_): return ""
           @staticmethod
           def load_dotenv(**_): return False
       sys.modules["dotenv"] = _DotenvStub()
       logging.warning("检测到错误的 dotenv 包（应为 python-dotenv），已注入兼容桩")
   ```
原则：**凡是第三方框架隐式依赖的包，都要在自己的入口处做 API 级自检和兜底**——不能假设 `pip install -r requirements.txt` 的结果一定是正确的包。

### 32. 前端模态框事件绑定缺陷（弹窗关不掉）

**现象**：确认弹窗（confirm modal）点击"取消"或"确认"按钮后不关闭，或按 ESC 无反应，或点击遮罩层不关闭。用户感知就是"弹窗卡死了"。常见触发场景：
- 弹窗没有 X 关闭按钮，只能点按钮
- 没有 ESC 键关闭支持（用户习惯按 ESC）
- `onclick` 内联事件 + 全局函数，被其他脚本同名函数覆盖
- 确认按钮的回调抛异常，导致 `closeConfirm()` 没执行到（如果 closeConfirm 写在回调之后）
- 点击弹窗内容区意外冒泡到遮罩层的点击监听，或反之遮罩层判断失效

**检测**：
- 检查所有弹窗组件是否具备**至少 4 种关闭方式**：取消按钮、X 关闭按钮、ESC 键、点击遮罩层
- 检查弹窗 JS 是否用 IIFE 封装，避免全局函数名冲突：
  ```javascript
  // 危险：全局函数容易被覆盖
  function showConfirm() { ... }
  function closeConfirm() { ... }

  // 安全：IIFE 封装，仅暴露必要接口到 window
  (function() {
      var modal = document.getElementById('confirmModal');
      window.showConfirm = function(title, msg, onConfirm) { ... };
      window.closeConfirm = function() { ... };
  })();
  ```
- 检查确认按钮的关闭逻辑是否**先关弹窗再执行回调**（防止回调异常导致弹窗残留）
- 检查回调函数是否有 try-catch 包裹（即使回调抛错，弹窗已关闭）
- 检查点击遮罩层关闭是否正确判断 `e.target === modal`（不要用 `e.currentTarget`）
- 检查内容区是否阻止冒泡，防止误触发遮罩层关闭

**修复**：完整的健壮版模态框实现
1. **HTML 结构** — 加 X 关闭按钮 + ARIA 属性：
   ```html
   <div id="confirmModal" class="modal" style="display:none;" role="dialog" aria-modal="true">
     <div class="modal-content">
       <div class="modal-header">
         <h3 id="confirmTitle">确认操作</h3>
         <button class="modal-close" onclick="closeConfirm()" aria-label="关闭">&times;</button>
       </div>
       <div class="modal-body"><p id="confirmMessage">...</p></div>
       <div class="modal-footer">
         <button class="btn btn-secondary" id="confirmCancelBtn" onclick="closeConfirm()">取消</button>
         <button class="btn btn-danger" id="confirmBtn">确认</button>
       </div>
     </div>
   </div>
   ```
2. **JS 逻辑** — IIFE 封装 + 多方式关闭 + 回调安全：
   ```javascript
   (function() {
       var modal = document.getElementById('confirmModal');
       var confirmBtn = document.getElementById('confirmBtn');
       var currentCallback = null;

       window.showConfirm = function(title, message, onConfirm) {
           document.getElementById('confirmTitle').textContent = title || '确认操作';
           document.getElementById('confirmMessage').textContent = message || '确定要执行此操作吗？';
           modal.style.display = 'flex';
           currentCallback = (typeof onConfirm === 'function') ? onConfirm : null;
           document.getElementById('confirmCancelBtn').focus(); // 防误触
       };

       window.closeConfirm = function() {
           modal.style.display = 'none';
           currentCallback = null;
       };

       // 确认按钮：先关弹窗再执行回调，回调报错不影响关闭
       confirmBtn.addEventListener('click', function() {
           var cb = currentCallback;
           closeConfirm();
           if (cb) { try { cb(); } catch (e) { console.error('确认回调出错:', e); } }
       });

       // 点击遮罩层关闭
       modal.addEventListener('click', function(e) {
           if (e.target === modal) closeConfirm();
       });

       // ESC 键关闭
       document.addEventListener('keydown', function(e) {
           if (e.key === 'Escape' && modal.style.display !== 'none') closeConfirm();
       });

       // 阻止内容区冒泡（防止内容区点击意外触发遮罩关闭）
       modal.querySelector('.modal-content').addEventListener('click', function(e) {
           e.stopPropagation();
       });
   })();
   ```
3. **CSS** — 给 `.modal-header` 加 flex 布局，给 `.modal-close` 加样式
4. **可访问性** — 添加 `role="dialog"`、`aria-modal="true"`、`aria-label`

原则：**弹窗的关闭路径越多，用户卡住的概率越低**——至少提供取消按钮、X按钮、ESC键、点击遮罩层四种关闭方式；关闭逻辑必须独立于业务回调，防止回调异常把弹窗"焊死"在屏幕上。

---

### 33. CSP 内联脚本/样式阻断（前端功能静默失效）

**现象**：后端设置了 Content-Security-Policy（如 `default-src 'self'`、`script-src 'self'`、`style-src 'self'`）后，前端页面出现各种"灵异"故障：
- 弹窗默认显示且关不掉（内联 `style="display:none"` 被 CSP 拦截，导致弹窗默认可见；内联 `onclick` 被拦截，按钮点了没反应）
- 页面布局错乱（内联 `style="..."` 全部失效）
- 按钮点击无响应（内联 `onclick="..."` 被拦截）
- `onchange`、`onsubmit` 等内联事件全部静默失效
- 控制台报 `Refused to execute inline script` / `Refused to apply inline style` 错误（但用户可能不看控制台）

用户感知就是"页面坏了"、"弹窗自己弹出来关不掉"、"按钮点不动"，而且很难从表面现象联想到是 CSP 导致的。

**检测**：
1. **后端检查**：搜索 CSP 响应头设置（Flask: `@app.after_request` / `Content-Security-Policy`；Nginx: `add_header Content-Security-Policy`）
2. **前端检查**（HTML模板）：全局搜索以下模式，统计数量：
   - 内联脚本：`<script> ... </script>`（非 `src=` 引用的）
   - 内联事件：`onclick=`、`onchange=`、`onsubmit=`、`onload=`、`onerror=`、`onmouseover=` 等 `on*=`
   - 内联样式：`style="..."`（HTML 标签内的 style 属性）
   - JavaScript 伪协议：`href="javascript:..."`
3. **速判**：如果后端启用了 CSP 且前端存在上述任何一种模式 → 必然有功能静默失效

**修复方案**（彻底根除，按优先级）：

#### 方案 A：外部化（推荐，最安全）

**1. 内联脚本 → 外部 JS 文件**
```html
<!-- 漏洞：内联脚本被CSP拦截 -->
<script>
function doSomething() { ... }
document.addEventListener('DOMContentLoaded', function() { ... });
</script>

<!-- 修复：提取到独立 JS 文件 -->
<script src="{{ url_for('static', filename='js/page.js') }}"></script>
```

**2. 内联事件 → addEventListener / 事件委托**
```html
<!-- 漏洞：内联onclick被CSP拦截 -->
<button onclick="deleteItem('{{ item.id }}')">删除</button>

<!-- 修复：用 data-* 属性存参数 + 事件委托 -->
<button class="delete-btn" data-item-id="{{ item.id }}">删除</button>
```
```javascript
// 外部JS中绑定
document.addEventListener('click', function(e) {
    var btn = e.target.closest('.delete-btn');
    if (btn) {
        deleteItem(btn.dataset.itemId);
    }
});
```

**3. 内联样式 → CSS 类**
```html
<!-- 漏洞：内联style被CSP拦截 -->
<div style="display:none;" id="modal">...</div>
<div style="color: red; font-weight: bold;">重要提示</div>

<!-- 修复：用CSS类控制 -->
<div class="modal-hidden" id="modal">...</div>
<div class="text-danger text-bold">重要提示</div>
```
```css
/* 在外部CSS文件中定义 */
.modal-hidden { display: none !important; }
.text-danger { color: #dc3545; }
.text-bold { font-weight: bold; }
```

**4. 批量修复检查清单**：
- [ ] 所有 `<script>` 标签都有 `src=` 属性（无裸内联脚本）
- [ ] HTML 中无任何 `onclick=` / `onchange=` / `onsubmit=` 等内联事件
- [ ] HTML 中无任何 `style="..."` 属性（用 CSS 类替代）
- [ ] 无 `href="javascript:..."`
- [ ] 无 `setTimeout('字符串', 1000)` / `setInterval('字符串', 1000)`
- [ ] 无 `eval()` / `new Function()`
- [ ] CSP 头不含 `'unsafe-inline'`（彻底禁止）

#### 方案 B：Nonce / Hash（仅当外部化成本过高时）

如果某些场景必须用内联脚本（如第三方组件），用 nonce 或 hash 放行：
```python
# Flask 示例：每个请求生成随机 nonce
import secrets
@app.before_request
def set_nonce():
    g.csp_nonce = secrets.token_hex(16)

@app.after_request
def add_csp(response):
    nonce = getattr(g, 'csp_nonce', '')
    response.headers['Content-Security-Policy'] = (
        f"default-src 'self'; "
        f"script-src 'self' 'nonce-{nonce}'; "
        f"style-src 'self' 'nonce-{nonce}'"
    )
    return response
```
```html
<script nonce="{{ g.csp_nonce }}">
    // 此内联脚本被放行
</script>
```
**注意**：nonce 必须每个请求随机生成，不能硬编码；优先选择方案 A。

**CSP 推荐配置（严格模式）**：
```
default-src 'self';
script-src 'self';
style-src 'self';
img-src 'self' data:;
font-src 'self';
connect-src 'self';
frame-ancestors 'none';
base-uri 'self';
form-action 'self';
```

**排查工具**：
- 浏览器 DevTools → Console 面板，过滤 "Content Security Policy" / "Refused to"
- 浏览器 DevTools → Network → 响应头查看 CSP 实际值
- 用 `Content-Security-Policy-Report-Only` 头先观察不拦截

---

## 四、修复代码模板（通用 sanitize 骨架）

```javascript
const SAFE_ID_RE = /^[A-Za-z0-9_-]{1,64}$/;
const VALID_ENUM = ['a', 'b', 'c'];  // 按业务定义

const str = (v, maxLen = 2000) => (typeof v === 'string' ? v.slice(0, maxLen) : '');
const strArray = (v, max = 30) => Array.isArray(v) ? v.filter(s => typeof s === 'string').slice(0, max) : [];

function sanitizeItem(raw) {
    if (!raw || typeof raw !== 'object') return null;
    return {
        id: (typeof raw.id === 'string' && SAFE_ID_RE.test(raw.id)) ? raw.id : generateId(),
        name: str(raw.name, 300),
        type: VALID_ENUM.includes(raw.type) ? raw.type : VALID_ENUM[0],
        tags: strArray(raw.tags),
        // ...每个字段显式声明类型/默认值/上限
    };
}
// 批量清洗 + id 去重
```
原则：**入口处一次 sanitize，出口处（渲染）仍然 escape** —— 纵深防御，两层缺一不可。

---

## 五、回归验证清单（修复后必测）

1. **XSS 注入**：构造恶意数据（含 `<img src=x onerror=alert(1)>`、`" onmouseover="alert(1)`、`');alert(1);//`、`<script>` 的 JSON）导入应用 → 渲染后应显示为纯文本，无弹窗。
2. **撇号破坏**：数据含 `it's` / `O'Brien` → 内联事件不报错、功能正常。
3. **正则破坏**：搜索框输入 `(` `)` `[` `*` → 不抛异常。
4. **畸形数据**：导入 `{}`、`[]`、`null`、非 JSON 文本、超大字段 → 提示错误且现有数据不被破坏。
5. **删行不丢数据**：表单添加3行 → 删除中间行 → 提交 → 剩余2行数据完整保存。
6. **断网可用**：断网重启应用 → 样式与功能正常（无 CDN 依赖）。
7. **localStorage 损坏**：控制台写入损坏 JSON → 应用不白屏，回退默认数据。
8. **数据文件更新**：修改数据 JSON 版本号+内容 → 重启后新数据生效（本地收藏不丢）。
9. **语法检查**：`node --check` 全部 JS 通过。
10. **启动脚本**：bat 双击运行不闪退、中文正常、浏览器延迟打开非白屏、端口占用时自动换端口。
11. **Python 语法+接口回归**：`py_compile` 全部 .py 通过；冒烟测试（import 各模块、实例化核心类、关键方法空跑）；端到端小样本数据跑通主流程。
12. **SQL 注入（后端）**：表名/路径/密钥注入 `"` `'` `;` `--` `..\` → 被白名单拒绝或安全转义，接口不崩。
13. **导出 HTML XSS**：消息内容注入 `<img onerror>` → 打开导出文件查看源码，应为 `&lt;img` 转义后文本。
14. **路径穿越（后端）**：group_id 填 `../../evil` → 生成的文件名不含路径分隔符；下载接口请求 `..%2F` 返回 404/400。
15. **Host/Origin 防护**：`curl -H "Host: evil.com"` / `-H "Origin: http://evil.com"` 发写请求 → 403。
16. **状态文件损坏**：写入畸形 JSON 到 tasks/schedules 状态文件 → 应用正常启动，损坏记录被丢弃并记日志。
17. **端口冲突自动切换**：占住首选端口（如 `python -m http.server 5004 --bind 127.0.0.1`）后启动脚本 → 自动落到下一端口且服务可访问；把候选端口全部占满 → 明确报错并有 pause，不闪退。
18. **浏览器就绪探测**：服务已监听时跑 `_waitopen` 路径 → 数秒内触发打开；端口从未监听 → N 次后静默退出（exit 0 无报错刷屏）。测试副本把 `start "" "http://..."` 换成 `echo BROWSER_WOULD_OPEN` 避免真弹浏览器。
19. **脚本引用一致性**：bat 中提示用户运行/调用的 `.bat`/`.py` 文件全部真实存在于同目录；被启动的目标入口文件（run.py 等）有存在性前置检查。
20. **无控制台环境兼容**：通过管道/重定向运行 bat 的延迟与探测逻辑不报 `Input redirection is not supported`（用 ping 延迟而非 timeout）；含空格 PYCMD（如 `py -3`）调用不整体加引号。
21. **PyPI 同名包冲突**：卸载正确包后装错包（如 `pip install dotenv` 而非 `python-dotenv`）→ 入口脚本不崩，兼容桩生效且有告警；安装脚本报"缺失 python-dotenv"而非笼统的"导入失败"。
22. **前端弹窗关闭完整性**：打开含确认弹窗的页面，依次验证以下关闭方式全部有效：①点击"取消"按钮 ②点击右上角 × 按钮 ③按 ESC 键 ④点击弹窗外部遮罩层 ⑤点击"确认"按钮（弹窗关闭且回调正常执行）。缺任何一项即为不合格。
23. **CSP 合规性**：浏览器 DevTools → Console 面板无任何 `Refused to execute inline script` / `Refused to apply inline style` 报错；HTML 模板中无内联 `<script>`、无 `onclick=`/`onchange=` 等内联事件、无 `style="..."` 属性；所有交互功能（按钮、筛选、弹窗、表单）在 CSP 启用状态下正常工作。

---

## 六、常见低级错误速查表

| 错误 | 根因 | 一句话修复 |
|------|------|-----------|
| innerHTML 插值未转义 | 以为数据可信 | 所有外部数据过 escapeHtml |
| 属性 value="${x}" 注入 | 忽略引号闭合 | 同上，escapeHtml 覆盖引号 |
| onclick('${id}') 撇号炸 | 只转义了HTML没转义JS | escapeJsAttr 双重转义 |
| new RegExp(用户输入) 报错 | 正则元字符 | 转义 `[.*+?^${}()|[\]\\]` |
| querySelector 拼接崩坏 | 属性选择器注入 | CSS.escape |
| JSON.parse 裸奔 | 无 try-catch | safeGetJSON 封装 |
| 导入即覆盖 | 无预检 | validate → confirm → sanitize → 写入 |
| 删行丢数据 | 索引命名 | 行内同名+按行收集 |
| 离线应用依赖CDN | 图省事 | vendor 本地化 |
| 加载失败无限转圈 | 无错误分支 | 错误态+重试按钮 |
| bat 闪退/乱码 | UTF-8编码 | GBK(936)+CRLF+pause |
| 白屏 TypeError | 假设字段存在 | `|| []` + 判空渲染 |
| f-string 拼 SQL 表名/列名 | 元数据当可信数据 | 标识符白名单 `^[A-Za-z0-9_]{1,128}$` + 双引号 |
| PRAGMA/ATTACH 拼接 | 参数化盲区 | hex格式校验 + 单引号翻倍转义 |
| 导出 HTML 未转义 | 导出文件成 XSS 载体 | html.escape 覆盖全部插值点 |
| 文件名拼外部ID | 路径穿越 | 每个组件过 _sanitize_filename |
| secret_key 硬编码 | 会话伪造 | env→持久化随机密钥(0o600)→临时兜底 |
| 只信 127.0.0.1 绑定 | DNS rebinding | Host白名单 + 写请求 Origin/Referer 校验 |
| json.load 裸奔（服务端） | 损坏文件崩溃 | isinstance 逐条校验、损坏即丢弃 |
| readlines() 全量读 | 内存耗尽 | deque(f, maxlen=N) 有界读取 |
| 双模块写同一状态文件 | 格式冲突运行时炸 | 单一 owner 或统一 schema |
| 调用不存在的方法/字段 | 集成时才炸 | 对照真实签名改调用方 + 冒烟测试 |
| bat 提示运行不存在的脚本 | 跨文件引用未核对 | 提示用实际文件名 + 静态校验引用存在性 |
| 嵌套 if 找端口 + call errorlevel | 嵌套语义易错 | goto 循环 + 子程序无参 `exit /b` |
| 固定 sleep 后开浏览器 | 冷启动竞态 | _waitopen 自调用轮询 LISTENING 再打开 |
| where python 命中 Store 占位符 | stub 存在但跑不动 | 真执行验证 + `py -3` 回退 + 路径检测指引 |
| timeout 在重定向环境失效 | stdin 是控制台才可用 | `ping -n 2 127.0.0.1 >nul` 代替 |
| Ctrl+C 按 Y 吞掉收尾提示 | Terminate batch (Y/N) 机制 | banner 预告"按 N" + 关键信息前置 |
| PyPI 同名包（dotenv vs python-dotenv） | import 名相同 API 不同 | 三层防线：requirements 写对 + API级校验 + 运行时兼容桩 |
| CSP 拦截内联脚本/样式 | 后端开了CSP但前端还在用内联 | 全部外部化：JS文件+CSS类+事件委托，禁止 unsafe-inline |
| 弹窗默认显示且关不掉 | CSP拦截内联 style="display:none" 和 onclick | CSS类控制显隐 + addEventListener 绑定事件 |
