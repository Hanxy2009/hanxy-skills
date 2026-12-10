---
name: github-device-auth-cn
description: 国内网络下 GitHub 设备授权（device flow）与 API 直推的实战流程。当 GitHub 网页能开但 git clone/push 不通、gh auth login 超时、需要复用浏览器已登录账号完成认证时使用。含「浏览器授权+curl抢窗口换token」组合拳与 Git Data API 批量上传。
---

# 国内网络下 GitHub 认证与推送（2026-12-08 实战验证）

## 何时用
- `gh auth login` 报 `read tcp ...:443 timeout`（DNS 解析到坏 IP）
- `git clone/push https://github.com` 间歇失败，但浏览器能打开 github.com
- 用户已在 Edge/Chrome 登录 GitHub，需要复用登录态完成设备授权

## 核心结论（本地工作站实测）
1. **api.github.com 通常畅通**（与 github.com 主站不同 IP/线路），0.7s 级。**一切能用 API 完成的都走 API**。
2. github.com:443 的可用 IP 是**分钟级活性窗口**，`--resolve` 探测到能用就要立刻用。
3. devic flow 的坑：**device_code 有效期 15 分钟**，过期后确认页 Authorize 按钮变 `disabled`。
4. **并行狂轮询 token 会触发 `slow_down`**（interval 以千秒计），必须单发、≥8s 间隔。
5. SSH key 上传成功 + `Server accepts key` 但 `Permission denied` → 账号侧问题（邮箱验证/风控），此时改用 Git Data API 推送。

## 流程 A：拿 token（复用浏览器登录态）

```bash
# 1) 探测活 IP（并发 3s 超时）
IPS="140.82.112.3 140.82.112.4 140.82.113.3 140.82.114.3 140.82.116.3 140.82.116.4 20.27.177.113 20.200.245.247 20.205.243.166"
for ip in $IPS; do code=$(curl -s -o /dev/null -w "%{http_code}" --resolve github.com:443:$ip --max-time 3 https://github.com/login/device); [ "$code" = "302" ] && echo "ALIVE $ip"; done

# 2) 用活 IP 发 device code（gh CLI 的 client_id）
curl -sL --resolve github.com:443:<ALIVE_IP> -X POST https://github.com/login/device/code \
  -H "Accept: application/json" \
  -d "client_id=178c6fc778ccc68e1d6a&scope=repo%20read%3Aorg%20workflow%20gist%20admin%3Apublic_key"
# → 拿 device_code + user_code，15 分钟内必须走完

# 3) 浏览器（computer-use）打开 https://github.com/login/device
#    用 --host-resolver-rules="MAP github.com <ALIVE_IP>" 启动 Edge 才稳
#    Continue as <user> → 输码 → Enter → Authorize 页面
#    注意：GitHub 的确认页 click 可能报 surface_replaced，改用 **坐标点击**（截图定位按钮中心）

# 4) 点完 Authorize 立刻交换 token（不要轮询！）
curl -s --resolve github.com:443:<ALIVE_IP> -X POST https://github.com/login/oauth/access_token \
  -H "Accept: application/json" \
  -d "client_id=178c6fc778ccc68e1d6a&device_code=<DC>&grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Adevice_code"
```

## 流程 B：无 SSH 时用 Git Data API 推整个仓库

```python
# 建仓
POST /user/repos {"name": "...", "public": true, "license_template": "mit"}
# 取当前 ref/tree
GET /repos/{o}/{r}/git/ref/heads/main → commit sha
GET /repos/{o}/{r}/git/commits/{sha} → tree sha
# 串行建 blob（350ms 间隔，避免 403 二级限流）
POST /repos/{o}/{r}/git/blobs {"content": base64, "encoding": "base64"} → blob sha
# 建 tree → commit → PATCH ref
POST /repos/{o}/{r}/git/trees {"base_tree": ..., "tree": [...]}
POST /repos/{o}/{r}/git/commits {"message": ..., "tree": ..., "parents": [base]}
PATCH /repos/{o}/{r}/git/refs/heads/main {"sha": commit, "force": false}
```
完整可复用脚本：`%LOCALAPPDATA%\Temp\gh_upload2.py`（414 文件约 6 分钟）。

## 坑表
| 现象 | 根因 | 解法 |
|---|---|---|
| `gh auth login` 超时 | DNS 给到坏 IP（20.6.7.17） | 浏览器授权 + curl --resolve |
| Authorize 按钮 disabled | device_code 超 15 分钟 | 重新发码，全流程压到 15 分钟内 |
| `slow_down` interval≈1915s | 并行轮询 token | 单发、≥8s 间隔；已锁就换新 device_code |
| computer-use click 报 surface_replaced | 页面动画/重绘 | 截图定位后用 **坐标点击** `app.click([x,y])` |
| SSH `Server accepts key` 但仍 Permission denied | 账号邮箱未验证/风控 | 用 Git Data API 推送，同时让用户在网页验证邮箱 |
| Git blobs 403 | 并发过高触发二级限流 | 串行 + 350ms，遇 403 退避 20s×n |

## 验证清单
- `curl -H "Authorization: Bearer $TOKEN" https://api.github.com/user` → login 正确
- 仓库 `git/trees/main?recursive=1` 文件数 == 本地文件数
- `raw.githubusercontent.com/<repo>/main/README.md` 能拉到且内容正确
