# apihub 接入示例 — 玩客云文件库 API（网址 + API Key）

设备只需要两样东西：**接入网址** 和 **API Key**。Key 在管理后台生成，可控制生效时间、目录范围、只读/读写、限流与上传上限。

## 1. 接入网址（三选一）

| 通道 | 网址 | 适用 |
|---|---|---|
| 固定域名（推荐起步） | `https://onecloud.taildd411c.ts.net:10000` | 任何网络可用；带宽小（管理/小文件/脚本） |
| 公网 IPv6 直达 | `http://[2408:832e:6490:8a41::1000]:8096` | 大文件（上行快）；前缀约 3 天一变，可自动探测 |
| 内网直连 | `http://<lan-ip>:8096` | 家庭 LAN |

自动选路：`GET /api/v1/endpoint.json`（免 Key，实时返回当前 v6 地址与固定域名）。

## 2. 认证头（二选一）

```
Authorization: Bearer <API Key>
X-API-Key: <API Key>
```

## 3. curl 示例

```bash
B="https://onecloud.taildd411c.ts.net:10000"   # 或 v6/内网网址
K="你的API Key"

# 我是谁（看这个 Key 的权限/范围/剩余有效期）
curl -s -H "Authorization: Bearer $K" "$B/api/v1/whoami"

# 浏览目录（depth=1..5）
curl -s -H "Authorization: Bearer $K" "$B/api/v1/list?path=/agent-cloud&depth=1"

# 下载（支持断点续传，蜂窝友好）
curl -s -C - -H "Authorization: Bearer $K" "$B/api/v1/get?path=/devices/手机/a.bin" -o a.bin

# 上传（raw body；overwrite=0 可拒绝覆盖）
curl -s -H "Authorization: Bearer $K" -T photo.jpg "$B/api/v1/put?path=/devices/手机/photo.jpg"

# 删除（默认软删进回收站 /.trash；加 &perm=1 彻底删）
curl -s -X POST -H "Authorization: Bearer $K" "$B/api/v1/delete?path=/devices/手机/old.txt"

# 移动 / 改名
curl -s -X POST -H "Authorization: Bearer $K" "$B/api/v1/move?from=/devices/手机/a.txt&to=/devices/手机/b.txt"
```

## 4. Python 示例

```python
import requests
B = "https://onecloud.taildd411c.ts.net:10000"
H = {"Authorization": "Bearer 你的API Key"}

items = requests.get(B + "/api/v1/list", params={"path": "/devices", "depth": 1}, headers=H).json()["entries"]

with requests.get(B + "/api/v1/get", params={"path": items[0]["path"]}, headers=H, stream=True) as r:
    with open(items[0]["name"], "wb") as f:
        for chunk in r.iter_content(1 << 20):
            f.write(chunk)

with open("big.zip", "rb") as f:
    print(requests.put(B + "/api/v1/put", params={"path": "/devices/我的电脑/big.zip"}, data=f, headers=H).json())
```

## 5. 端点一览

`ping` / `endpoint.json` / `help.txt` / `whoami` / `list?path=&depth=` / `stat?path=` /
`get?path=[&dl=1]`（Range 续传）/ `put?path=[&overwrite=0]`（PUT 或 POST raw body）/
`mkdir?path=` / `delete?path=[&perm=1]` / `move?from=&to=`

错误码：`401` 缺/错 Key（连续错 30 次/分钟临时封 60s）；`403` 过期/未生效/停用/越界/只读/IP 不在白名单；`413` 超上传限额；`429` 限流；`416` Range 越界。

## 6. 管理后台（发 Key / 管 Key）

- 地址：`http://<lan-ip>:8096/admin/`（或 Tailnet 内 `http://<ts-ip>:8096/admin/`）
- **仅内网 / Tailnet / SSH 隧道可达**；公网经固定域名访问 `/admin` 一律 403（实测已验证）
- 口令：本地工作站 `<cred-dir>/apihub-admin`（机上只存哈希）
- 功能：新建 Key（名称/目录范围/只读读写/生效时间/到期预设或自定义/IP 白名单/限流/上传上限/备注）、
  编辑、停用启用、换发（旧 Key 立即失效）、撤销、用量与最后访问、访问日志、通道网址一键复制
- 完整 Key **只在创建时显示一次**，服务端仅存 SHA-256

## 7. 安全要点

- Key = `ocapi_` + 256bit 随机；泄露可在后台秒撤销/换发，不影响其他 Key
- 每个 Key 独立目录范围（前缀强制）+ 只读/读写 + 可选源 IP 白名单 + 限流 + 上传限额
- 路径双重防护：逻辑归一防 `../` + realpath 锚定文件库根；`.trash`/`.snapshots` 任何 Key 不可见
- 删除默认软删进回收站，可找回；`perm=1` 才彻底删
- 公网新开端口仅 TCP 8096（v6 直达）与 funnel 10000（经 Tailscale 加密 ingress），OCGuard 白名单收口
