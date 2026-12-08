---
name: apihub
description: 玩客云文件库 API Key 网关 apihub 的定案与运维——公网设备「网址+API Key」读写 /mnt/usb；后台仅内网/Tailnet 管 key（生效时间/范围/读写/限流/撤销）；三通道 v6+funnel10000+LAN。触发：用户提 apihub/API Key/公网文件API/发key/key管理后台/8096/10000端口/设备接入文件库。配套：[[public-file-transfer]]（IP 认证免登陆三层）、[[wky-file-hub]]（网页端）。
---

# apihub — 玩客云文件库 API Key 网关（2026-11-18 投产）

## 定案速览

| 项 | 值 |
|---|---|
| 服务 | systemd `apihub.service`，纯标准库 Python，双栈 `:8096`（仿 dropgate） |
| 代码 | 机上 `/opt/apihub/{apihub.py, admin.html, config.json(600), keys.json(600), access.log, verify_apihub.py}`；源在 WU 工作区 `tools/apihub/`（本 skill assets 同步） |
| 数据源 | `/mnt/usb` 直读（不代理 filehub：key 范围落盘前强制、容器挂了不影响） |
| Key | `ocapi_`+256bit 随机；**只存 SHA-256**；明文仅创建/换发时显示一次 |
| Key 策略 | 目录范围(roots 前缀)、perm ro/rw、valid_from/expires_at（永久=空）、ip_allow、rate_limit(次/分)、max_upload_mb、enabled |
| 通道 | v6 直达 `http://[GUA]:8096`（快，约 3 天漂）；**v6-TLS `https://[GUA]:8443`（2026-11-20，快+加密，客户端 pin 证书指纹）**；固定域名 `https://onecloud.taildd411c.ts.net:10000`（funnel，慢，管理/小文件）；LAN `http://<lan-ip>:8096`；CF api 隧道（标准 CA HTTPS，URL 随重启变，读 public.json `api` 字段）；`GET /api/v1/endpoint.json` 免 key 自动探测（每通道带 tls 字段+pin） |
| TLS | apihub 原生双监听（8096 明文 + 8443 TLS 同进程）；自签 EC P-256 3650 天 `/opt/apihub/tls/api.{pem,key}`；SPKI pin `sha256//xrihny+Yph+ZqPQUnNNisTX7nPE3nnHiQzUmTelf9NE=`；证书指纹 `9707AFD99BD118317C553C863C5A166C05CD6303F951D80948C72B9B9250D576`；OCGuard 已放行 8443（`.bak-20261120-tls`） |
| Agent 接入包 | 本地明文版 `tools/apihub/onecloud-api-access-kit.md`（front-matter 机器可读：key/全通道/pin/过期/FAQ）；云端脱敏版 `output:apihub/onecloud-api-access-kit.cloud.md`；现用 key=agent-kit-20261120（rw 全库 90 天，2027-02-18 到期，id k_984aa6b8d6） |
| 后台 | `http://<lan-ip>:8096/admin/` 或 Tailnet `<ts-ip>:8096/admin/`；**仅可信源**（RFC1918/100.64/10/loopback/fe80），公网经 funnel 一律 403（XFF 裁决，实测留痕） |
| 口令 | 管理口令明文只在 WU `<cred-dir>/apihub-admin`；机上 config 仅哈希。禁止写入任何记录/聊天 |
| 防火墙 | OCGuard v1.1 已把 8096 加入 v4/v6 multiport（`.bak-20261118` 备份）；回滚 `/opt/ocguard/off.sh` |

## API 面（Bearer 或 X-API-Key）

`ping` `endpoint.json` `help.txt`（免鉴权）/ `whoami` `list?path=&depth=1..5` `stat` `get?path=[&dl=1]`（Range 续传）`put?path=[&overwrite=0]`（raw body，需 Content-Length）`mkdir` `delete?path=[&perm=1]`（默认软删进 `/.trash/<日期>/`）`move?from=&to=`。
错误：401 缺/错 key（错 30 次/60s→429）；403 过期/未生效/停用/越界/只读/IP 不在白名单；413 超限；416 Range。

## 运维命令

```bash
systemctl restart apihub            # 改 apihub.py/config.json 后
tail -50 /opt/apihub/access.log     # src | key动作 | 状态 | 字节
python3 /opt/apihub/verify_apihub.py --base http://127.0.0.1:8096 \
  --pw "$(cat /tmp/临时口令)" --root /mnt/usb    # 60 项矩阵，跑完自动清场（口令文件用完即删）
# WU 侧：python -I admin_tool.py list|revoke-name <名>|channels|log
# 改公网 funnel：tailscale funnel --bg --https=10000 http://127.0.0.1:8096
#   （8443 不行：公网 ingress 只转 443/10000，serve status 显示正常会骗人）
```

## 发 Key 流程（用户侧）

内网/手机 Tailscale 开 `…:8096/admin/` → 登录（口令见 apihub-admin 文件）→ 新建 Key：名称、勾目录、ro/rw、有效期（默认 30 天）→ **立即复制**唯一明文 → 设备填「网址+key」（示例见 README-接入示例.md）。泄露/换机：编辑→换发或撤销。

## 坑表（本服务实测）

| 症状 | 原因/解法 |
|---|---|
| funnel 域名端口公网超时 | 8443 不被公网 ingress 转发；用 10000。验证必须走非 Tailnet 出口（WebFetch/蜂窝） |
| config 写坏服务却"正常"启动 | 解析失败静默回退 DEFAULT_CONFIG（has_pw 变空！）。部署后必查 `/api/admin/session` 的 `has_pw=true` |
| Windows 写的 config 中文上机变乱码 | `write_text` 默认 GBK；显式 `encoding="utf-8"` |
| 新建 key 即"未到生效期" | admin.html 曾把 getTimezoneOffset 分钟乘 6e5（应 6e4）→ 默认生效时间+3.33 天 |
| 弹层只剩一个输入框 | JS `innerHTML=a,b,c` 逗号表达式只取 a；用 `+` 拼接 |
| 大文件上传被拒后下条请求乱码 | 413/411 提前返回未排空 body；错误路径已统一 close_connection |
| GUA 探测为空 | if_inet6 scope 是第 4 列；现抄 entry-gateway（网卡名过滤+2xxx） |
| 改了代码不生效 | enable --now 不重启 active 单元，要 `systemctl restart` |
| 本机 curl funnel 一切正常但公网不通 | WU 开着 Tailscale，ts.net 解析走 tailnet——假阳性。公网验证用 WebFetch |
| 验证脚本清场被 429 | 坏 key 洪泛测试污染同源计数；清场放洪泛前或用有效 key 语义 |
| pin 封装误拒 funnel/CF 通道 | 混合信任要按端点分派：8443 自签才 pin，标准 CA 通道用默认校验（`":8443" in base`） |
| curl pin 了仍报 CA 错误 | `--pinnedpubkey` 是叠加校验非替代；自签要 `-k --pinnedpubkey` 组合 |
| Python 标准库拿不到 SPKI | `getpeercert(True)` 只有整证书 DER→pin 证书指纹替代；SPKI 需 cryptography/curl |
| 换证书=换指纹 | SPKI 不变但证书 DER 变；kit 与 skill 里两个 pin 值都要同步更新 |

## 相关

- 云库：`skill:tool/wky-file-hub`（网页端 filehub/entry-gateway/oc-auth）、`skill:general/public-file-transfer`（IP 认证三层/dropgate/OCGuard 配方）
- 本机：`C:\Users\WU\.zcode\skills\apihub\assets\`（源码+验证+部署+admin_tool+README+复盘）

- 全场景调用指南（2026-11-19）：云库 `output:portal-sso/玩客云文件管理界面与API调用指南-v2.md`（apihub 为机器接入首选通道；发 Key 流程见本 skill「发 Key 流程」节）
