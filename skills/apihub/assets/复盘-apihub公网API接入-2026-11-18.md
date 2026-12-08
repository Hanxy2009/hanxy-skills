# 技术复盘 — 玩客云文件库 API 公网接入（apihub）2026-11-18

## ① 技术流程（每步为什么）

1. **先查云库再动手**：`wkycloud recall` 命中 filehub/entry-gateway/dropgate/OCGuard 全部既有事实卡，确认「基站=玩客云、v6 快而漂、funnel 稳而慢、8093-8095 已公网化」——新通道设计直接复用这套哲学（8096+funnel 独立端口），不另起炉灶。
2. **独立网关而非代理 filehub**：filehub 容器当前 inactive 且其 API 面向 Web 会话（Cookie/SSO/Basic）。API Key 场景要的是「无会话、可按 key 强制范围」，故原生实现纯标准库服务，鉴权在落盘前完成，范围控制不可能被后端绕过；同时不依赖容器存活。
3. **key 只存 SHA-256**：256bit 随机串不可逆推；创建时一次性明文展示；换发/撤销即时生效（内存索引重建）。
4. **后台=可信源+会话双门槛**：用户选定「仅内网+Tailnet」。难点在 funnel 反代后源地址全是 loopback——判定逻辑设计为「loopback+XFF ⇒ 按 XFF 真实源裁决；无 XFF 的 loopback ⇒ 本机/SSH 隧道可信」。
5. **三通道交付**：v6 直达（快、地址漂）+ funnel 固定域名（稳、慢）+ LAN；`endpoint.json` 免鉴权供客户端自动选路，沿用 entry-gateway 的 levels 思路。
6. **验证先行**：断言矩阵 60 项本机跑通→上机带真实数据根再跑→公网用 WebFetch（真实公网出口，非 Tailnet）做后台隔离终审。

## ② 难点与细节坑

- **funnel 8443 公网不通**：`tailscale funnel --https=8443` 本机 serve status 显示正常，但公网 ingress 只转发 443/10000——WebFetch 连接超时才发现。教训：**funnel 端口是否真"通公网"必须用非 Tailnet 出口验证**，本机 curl 会走 tailnet 路径掩盖问题。改 10000 后公网 200。
- **JS 时区换算 6e5/6e4 一字之差**：`getTimezoneOffset()` 是分钟，应乘 6e4；写成 6e5 使默认生效时间被推后 3.33 天，key 创建即"未到生效期"。服务器逻辑全对，是客户端默认值脏——**端到端真建一个 key 走一遍数据面才暴露**（纯协议断言矩阵测不出 UI 默认值 bug）。
- **config.json 被 Windows 默认编码写成 GBK**：`write_text` 未指定 encoding，中文 note 变 0xB4 非法 UTF-8；机上服务读 config 失败会**静默回退 DEFAULT_CONFIG**——表现为服务正常但 `has_pw=false`（管理口令为空！）。教训：跨平台写含中文 JSON 一律显式 `encoding="utf-8"`；**静默回退必须配一条"关键配置生效"断言**（has_pw true）。
- **`innerHTML = a, b, c` 逗号陷阱**：JS 逗号运算符只取第一个值，新建 Key 弹层只剩名称框。截图目检抓到的。
- **keep-alive 下的未读请求体串扰**：411/413/409/403 提前返回时不排空/不断连接，残留 body 会被解析成下一个请求——错误路径统一 `close_connection=True`。
- **`/proc/net/if_inet6` 字段序**：scope 是第 4 列（fl[3]）不是第 3 列；直接抄 entry-gateway 已验证逻辑（网卡名过滤+2xxx 前缀）最稳。
- **enable --now 不重启已 active 单元**：改配置后需显式 `systemctl restart`。
- **paramiko `SSHClient.open_session` 不存在**：走 `get_transport().open_session()`。
- **验证脚本顺序自坑**：坏 key 洪泛测试污染同源 IP 的 429 计数，清场请求被误伤；清场要用有效 key 且放在洪泛前/换语义。

## ③ 可迁移的抽象方法

- **"配置生效"断言**：任何带静默回退的加载逻辑（config 解析失败用默认值），部署校验必须回读关键项（has_pw、root、port），不能只看进程 active。
- **通道分层验证**：协议矩阵（快、全、可重复）→ UI 走查截图（抓默认值/渲染）→ 真实公网出口终审（抓 ingress 转发面差异）。三层各抓一类 bug，互不替代。
- **贵通道只做验证不做开发**：WebFetch/公网测试留给最后一步；日常迭代全在 loopback/LAN。
- **复用同机已验证代码**：GUA 探测、原子写、.upart、.trash、access.log 格式、systemd unit——照抄成熟件而非重写，坑表已替你踩过。
- **不可逆凭据的 UX 契约**：明文只出现一次 + 前缀可显示 + 换发即时失效，把"泄露"的爆炸半径压到单个 key。

## ④ 一般经验

- Windows 写含中文的 UTF-8 文件必须显式 encoding；Linux 侧消费前用 json.load 校验一次。
- JS 里 `x = a, b` 是逗号表达式不是拼接；模板字符串拼 HTML 时逐段加 `+`。
- Tailscale funnel 公网可用端口以实测为准（443/10000），serve status 的"Available on the internet"不代表公网 ingress 已转发该端口。
- 时间戳类默认值 bug 用"创建→立即使用"闭环测试暴露，协议级 mock 测不出来。
