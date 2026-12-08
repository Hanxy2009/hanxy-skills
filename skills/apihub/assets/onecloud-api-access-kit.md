---
# ===== 机器可读区（Agent 直接解析此 front-matter 即可完成配置）=====
schema: onecloud.api.kit/1
generated: "2026-11-20T23:00+08:00"
service: 玩客云 OneCloud apihub 文件库 API
auth:
  key: ocapi_9x4ixje-Ok8ltz4JPAnI9mTkMU8AOEqEZtD1f8RhzrM
  key_id: k_984aa6b8d6
  key_name: agent-kit-20261120
  header: "Authorization: Bearer <key>"    # 或 X-API-Key: <key>
  perm: rw
  scope: ["/"]                              # 全库；.trash/.snapshots 系统排除
  expires_at: "2027-02-18 22:58:58"
  rate_limit_rpm: 120
  max_upload_mb: 256
tls_pin: "sha256//xrihny+Yph+ZqPQUnNNisTX7nPE3nnHiQzUmTelf9NE="   # SPKI pin（curl --pinnedpubkey 用；非机密）
tls_cert_fingerprint: "9707AFD99BD118317C553C863C5A166C05CD6303F951D80948C72B9B9250D576"  # 证书 DER sha256（Python 标准库 pin 用）
discovery: "GET /api/v1/endpoint.json"      # 免 key，返回全部通道实时 URL（含 v6 漂移后的新地址）
channels:
  - id: lan-plain
    url: "http://<lan-ip>:8096"
    transport: HTTP 明文
    when: 局域网内最快最简单
  - id: lan-tls
    url: "https://<lan-ip>:8443"
    transport: TLS1.2+ 自签
    when: 局域网内想要加密
  - id: tailnet
    url: "http://<ts-ip>:8096"
    transport: WireGuard（Tailscale）
    when: 设备装了 Tailscale（推荐，零配置加密）
  - id: funnel-tls
    url: "https://onecloud.taildd411c.ts.net:10000"
    transport: TLS 标准（Tailscale 边缘）
    when: 任意公网环境；域名永久固定；带宽 ~12KB/s，只跑管理/小文件
  - id: v6-tls
    url: "https://[2408:832e:6494:e221::1000]:8443"
    transport: TLS1.2+ 自签 + pinned pubkey
    when: 公网要快（大文件）；需设备有 IPv6 出网；地址漂移时以 endpoint.json 为准
  - id: cf-tunnel
    url: "https://liabilities-reservations-eclipse-dev.trycloudflare.com"
    transport: TLS 标准（Cloudflare）
    when: 公网备用；**URL 随隧道重启变化**，最新值读 http://<lan-ip>:80/public.json 或问机主
  - id: v6-plain
    url: "http://[2408:832e:6494:e221::1000]:8096"
    transport: HTTP 明文
    when: 应急（不推荐，key 与内容将暴露于公网链路）
admin:
  panel: "http://<lan-ip>:8096/admin/"   # 仅 LAN/Tailnet 可达
  pw_source: "本地工作站 <cred-dir>/apihub-admin"
  doc: "云库 output:portal-sso/玩客云文件管理界面与API调用指南-v2.md"
---

# 玩客云 API 接入包（Agent 友好版 · 2026-11-20）

## 30 秒接入（复制即用）

```bash
KEY="ocapi_9x4ixje-Ok8ltz4JPAnI9mTkMU8AOEqEZtD1f8RhzrM"
# 内网：
curl -s -H "Authorization: Bearer $KEY" http://<lan-ip>:8096/api/v1/whoami
# 公网零配置（固定域名，慢但到哪都能用）：
curl -s -H "Authorization: Bearer $KEY" https://onecloud.taildd411c.ts.net:10000/api/v1/whoami
# 公网高速（IPv6 + TLS，指纹 pin 自签证书；-k 跳 CA、--pinnedpubkey 认公钥，二者必须搭配）：
curl -s -k --pinnedpubkey sha256//xrihny+Yph+ZqPQUnNNisTX7nPE3nnHiQzUmTelf9NE= \
  -H "Authorization: Bearer $KEY" "https://[2408:832e:6494:e221::1000]:8443/api/v1/whoami"
```

```python
# Python 标准库版（无第三方依赖；LAN/v6-TLS/funnel/CF 通吃，已全通道实测 2026-11-20）
import json, ssl, hashlib, urllib.request, http.client

KEY = "ocapi_9x4ixje-Ok8ltz4JPAnI9mTkMU8AOEqEZtD1f8RhzrM"
CERT_FP = "9707AFD99BD118317C553C863C5A166C05CD6303F951D80948C72B9B9250D576"  # 自签证书 DER sha256

class PinnedConn(http.client.HTTPSConnection):
    """仅用于 8443 自签通道：跳过 CA/主机名校验（GUA 漂移免疫），握手后核对证书指纹。"""
    def __init__(self, host, **kw):
        kw.setdefault("context", ssl._create_unverified_context())
        super().__init__(host, **kw)
    def connect(self):
        super().connect()
        der = self.sock.getpeercert(True)
        if hashlib.sha256(der).hexdigest().upper() != CERT_FP:
            raise ssl.SSLCertVerificationError("cert fingerprint mismatch")

class PinnedHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(PinnedConn, req)

_PIN = urllib.request.build_opener(PinnedHandler())
_STD = urllib.request.build_opener()

def req(base, path, data=None, method=None, timeout=60):
    r = urllib.request.Request(base + path, data=data, method=method)
    r.add_header("Authorization", "Bearer " + KEY)
    # 关键：8443 自签通道用指纹 pin；funnel/CF 是标准 CA，用默认证书校验
    op = _PIN if ":8443" in base else _STD
    with op.open(r, timeout=timeout) as x:
        return json.loads(x.read())

# 用法示例
print(req("https://onecloud.taildd411c.ts.net:10000", "/api/v1/whoami"))
ep = req("https://onecloud.taildd411c.ts.net:10000", "/api/v1/endpoint.json")
v6 = next((c for c in ep["channels"] if c["id"] == "ipv6-tls"), None)
if v6:
    print("v6 高速通道:", v6["url"])          # 大文件改走 v6["url"]（自动含最新 GUA）
# 上传：req(base, "/api/v1/put?path=/devices/x.bin", open("f.bin","rb").read(), "PUT")
```

> `requests` 库等价写法：8443 通道 `verify=False` + 自行核对指纹（或把 `/opt/apihub/tls/api.pem` 作 ca.pem 传 `verify=`）；funnel/CF 通道正常 `verify=True` 即可。

## 通道选择决策（Agent 自动逻辑）

```
1. 能到 <lan-ip>:8096？ → lan（最快零配置）
2. 装了 Tailscale 且在 tailnet？ → tailnet <ts-ip>:8096（WireGuard 加密）
3. 有 IPv6 出网？ → GET funnel 域名的 /api/v1/endpoint.json 取 ipv6-tls 通道最新 url+pin → v6-tls（快+加密）
4. 都不行 → funnel-tls（固定域名，慢，永远可用）
5. cf-tunnel 仅作备用（URL 会变，先读门户 public.json 刷新）
```

## 端点速查

| 端点 | 方法 | 说明 |
|---|---|---|
| `/api/v1/whoami` | GET | key 身份/权限/剩余天数 |
| `/api/v1/endpoint.json` | GET | 免 key 通道自发现（含 pin） |
| `/api/v1/list?path=&depth=1..5` | GET | 目录树 |
| `/api/v1/stat?path=` | GET | 元数据 |
| `/api/v1/get?path=[&dl=1]` | GET | 下载，支持 `Range: bytes=` 断点续传 |
| `/api/v1/put?path=[&overwrite=0]` | PUT/POST | raw body 上传（≤256MB；自动建父目录） |
| `/api/v1/mkdir?path=` | POST | 建目录 |
| `/api/v1/delete?path=[&perm=1]` | POST | 软删进 /.trash（perm=1 硬删） |
| `/api/v1/move?from=&to=` | POST | 移动/改名 |
| `/api/v1/help.txt` | GET | 内置速查文本 |

## 常见问题（FAQ）

| 症状 | 原因 | 处置 |
|---|---|---|
| `401 invalid api key` | key 错/已被撤销换发 | 到 admin 面板重新取 key（一次性明文） |
| `403 key expired` | 超过 2027-02-18 | 面板换发（范围/有效期可保留） |
| `403 out-of-scope` | 路径不在 roots | 面板编辑该 key 的目录范围 |
| `403 read-only key` | 只读 key 写操作 | 面板改 rw 或换发 |
| `429 rate limit` | 超 120 次/分 | 退避重试；面板可调 |
| `413` | 上传超 256MB | 分片或调面板限额 |
| v6 连不上 | GUA 前缀 3 天漂移 / 设备无 v6 出网 | 重新 GET endpoint.json 拿新地址；无 v6 用 funnel |
| TLS 证书告警 | 自签证书 | 用 pin 方案（见上），别关校验裸连 |
| CF 隧道 404/连不上 | quick tunnel 重启换 URL | 读门户 public.json 的 `api` 字段取新值 |
| 上传慢 | 走了 funnel（~12KB/s） | 切 v6-tls/lan/tailnet |
| 文件"消失" | 软删进 /.trash | 网页端回收站或 filehub 还原 |

## 安全须知

- 本包 key 为 **rw 全库 90 天**：文件丢失/泄露时立即到 admin 面板「撤销」并换发；泄露只影响本 key。
- 明文口令表（后台口令等）不在本包，见 本地工作站 `<cred-dir>/` 与手机 `wky_login` 目录。
- 公网匿名访问 `/api/v1/*` 一律 401，无 key 无法枚举；连续错 key 30 次/分钟源 IP 封 60s。
- 8097 免授权网页端与 8096 明文 API 均**仅 LAN**（防火墙公网不放行）；公网务必用 TLS 通道。
