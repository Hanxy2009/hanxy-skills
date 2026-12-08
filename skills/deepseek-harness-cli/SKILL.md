---
name: deepseek-harness-cli
description: DeepSeek Harness (dsh) CLI 在 本地工作站的安装、凭据分层、headless 无头调用、web 手机远控、与 ZCode 双向任务分配。装 dsh/换模型/手机派任务/双机接力时使用。
metadata:
  type: project
---

# DSH CLI（本地工作站）部署与任务分配配方

2026-11-04 全量实机验证。相关 skill：`dsh-desktop-management`（远程工作站 Desktop 版）、云库 `memory:phone-zcode/deepseek-harness-deployment`（手机机 0.2.0-rc.2，其手搓 provider patch 在 0.2.1+ 已不需要）。

## 本机现状

- **版本**：`@deepseek-ai/dsh` 0.2.1-rc.5（npm `latest`；alpha=0.2.2-alpha.3 不用），全局 npm 装于 `C:\Users\WU\AppData\Roaming\npm`
- **模型**：内置 provider `deepseek-official`→`deepseek`（api.deepseek.com）；可用模型 `deepseek-flash`（V4.1-Flash，1M ctx，支持图片）、`deepseek-v4-pro`（纯文本）。默认已配 deepseek-flash
- **数据目录**：`~/.dsh/`（.env、.credentials.yaml、profiles/、sessions/、skills/ junction、AGENTS.md）

## 安装（Windows 踩坑）

```bash
npm install -g @deepseek-ai/dsh@<latest-rc>
# npm allow-scripts 会拦 5 个带脚本的包（dsh-subprocess-local/node-pty/koffi 等），必须补跑：
npm install -g @deepseek-ai/dsh@<同版本> --allow-scripts=@deepseek-ai/dsh-subprocess-local,koffi,node-pty,@google/genai,protobufjs
```
- 不补跑 node-pty/koffi 会缺原生模块；koffi 编译慢（>5min），超时转后台等通知
- 出厂 profile 模板：`acp / web / headless / sdk / sdk-minimal`（CLI 无 tui，desktop 才有）；首次 `dsh <profile>` 自动初始化

## 凭据分层（关键语义）

优先级：`.credentials.yaml` > 进程环境 > `<cwd>/.env` > `~/.dsh/.env`。
- **headless profile 禁用 credentials-local 服务**，`.credentials.yaml` 不读！持久层=`~/.dsh/.env` 写 `DEEPSEEK_API_KEY=sk-...`（本机已配）
- web/tui profile 启用 credentials 服务；`refs:` 节=环境变量名→值，`records:` 节=`llm-pi-ai/<providerId>`→`{kind: api-key, key: ...}`（web Models 页写的格式）
- 密钥只存上述文件，不得写进任何记录/产物

## headless 无头（任务分配主力）

```bash
dsh headless "任务文本"            # 一次性回答后退出；stdout=答案，stderr=诊断
dsh headless --json "任务"         # NDJSON 事件流（机器可读）
dsh headless --session-id <id> "继续"   # 续接会话；会话按 cwd 绑定存储（~/.dsh/sessions/<cwd slug>/）
echo "任务" | dsh headless -       # stdin 读任务
```
- 换 cwd 找不到会话会报 "was recorded in X, not Y"，回原目录即可
- skills/AGENTS.md 注入实测 ✓：junction 后 181 个 skill 可见、全局指令可答

## skills 全量共享（已建成）

- `C:\Users\WU\.dsh\skills` = junction → `C:\Users\WU\.zcode\skills`（193 个热同步）
- `C:\Users\WU\.dsh\AGENTS.md` = 复制自 `C:\Users\WU\.zcode\AGENTS.md`（6.5KB<64KB 预算；**zcode 侧改完要手动 cp 同步**）
- dsh skill 根探测顺序：`<cwd>/.dsh/skills`、`<cwd>/.agents/skills`、agentsHome、`~/.dsh/skills`

## web 手机远控（已验证）

```bash
dsh web --host <具体IP> --port 8790 --no-open   # 拒绝通配地址（防 RCE 暴露），只绑一块网卡
```
- 启动即打印带 token 的 URL（`?token=...`）；无 token 401、带 token 303→cookie。手机/任何浏览器打开该 URL 即得完整 agent UI
- 本机地址：WLAN=<lan-ip>（家庭 LAN）、Tailscale=<ts-ip>（异地首选，已用此地址起服务）
- 也可 `--tls-cert/--tls-key` 上 HTTPS、`--trusted-host` 给反代加白
- 安全模型：token 是唯一闸门，暴露在 LAN = LAN 内拿到 token 者可 RCE；勿绑公网

## 与 ZCode 双向任务分配

- **zcode→dsh**（已验证）：Bash/shell 里直接 `dsh headless "<子任务>"`，DeepSeek 干活回传
- **dsh→zcode**（已验证）：
  - 包装命令已建：`C:\Users\WU\bin\zcode.cmd`（cmd/PS 用）+ `C:\Users\WU\bin\zcode`（Git Bash 用）→ 内部调 `"C:\Program Files\ZCode\resources\glm\zcode.cjs"`
  - 无头：`zcode -p "任务" --no-color`（--mode 默认 yolo；另有 --json/--attach/--cwd/--resume <sess_>/-c）
  - ⚠️ **安全姿势**：从别的 agent 宿主里调 zcode 必须剥离宿主管道变量并显式指 home，否则 exit=1 甚至把 114MB home（含 credentials）迁移进 cwd：
    ```bash
    env -u ZCODE_OFFICIAL_ENDPOINT ZCODE_HOME='C:\Users\WU\.zcode' zcode.cmd -p "任务" --no-color
    ```
  - cwd 下出现 `.zcode-home/` 即中招：整目录删除（含 credentials.json，防泄漏），再按安全姿势重跑
- 分工建议：dsh=deepseek-flash（1M ctx/看图/便宜）跑长文与图像任务；zcode=GLM 跑本机编排与浏览器/UI 任务

## 排障

- `MISSING_CREDENTIAL ... deepseek-official`：headless 下=`~/.dsh/.env` 没写或没生效；web 下=Models 页或 refs 节没配
- dsh 无输出/版本问题：Node ≥20 必须（本机 26.13.0 ✓）
- 插件装法（desktop 同款）：`dsh plugin --profile <name> add <pkg>`；生态清单见 `dsh-desktop-management` skill
