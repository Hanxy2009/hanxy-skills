# Skill: docker-selective-start — Docker 容器选择性启动

Docker Desktop 启动时不再全量拉起容器；按需用分组脚本启动所需服务。零依赖 Python 脚本 + restart 策略治理。

## 环境事实（2026-10-01 实测）

- Docker Desktop 4.85.0，WSL2 后端，数据盘 `I:\AI\docker-desktop-data`；设置 `AutoStart: false`（登录时不自动拉起 Docker 本身）
- 容器 5 个：immich 四件套（compose 管理，`I:\AI\files\immich`）+ duix 数字人（独立 docker run）
- 原问题根源：所有容器 `restart=always` → Docker 引擎一启动就全部拉起（immich ML + duix 白占 GPU 显存）
- 已治理：运行态 `docker update --restart no <名>` **和** compose 文件改 `restart: "no"`，两处必须同步，否则下次 `compose up -d` 会按 compose 文件复发
- Docker Desktop 自愈能力强：`wsl --terminate docker-desktop` 杀掉引擎后几秒内自动重建 distro 并重启 dockerd

## 核心规则

1. **容器一律 `restart: no`**。`always` / `unless-stopped` 都会在引擎启动时自动拉起，违背选择性启动。compose 里必须写成 `restart: "no"`（**带引号**——YAML 1.1 中裸 `no` 会解析成布尔值导致报错）
2. **启停一律走脚本**：`docker_pick.py start <组|容器>`，组内按依赖序启动并等待 healthy
3. **策略决策点在 dockerd 启动时**。验证引擎是否真重启要看 dockerd 进程存活时长：`wsl -d docker-desktop -- sh -c "ps -o etime,comm | grep dockerd"`；**不要看 /proc/uptime**——WSL2 所有发行版共享一个内核 VM，terminate 单个 distro 不重置 uptime
4. `docker desktop restart` 只重启应用层，不断引擎（dockerd uptime 不归零），不能当验证手段；硬手段是 `wsl --terminate docker-desktop`
5. GPU 容器（duix）stop 很慢：等满 60s 优雅期再 SIGKILL 释放显存，`Exited (137)` 是正常结果；脚本 subprocess 已给 +240s 裕量

## 脚本用法

全路径：`<home>\.zcode\skills\docker-selective-start\scripts\docker_pick.py`（零依赖，仅标准库 + docker CLI）

| 命令 | 作用 |
|---|---|
| `docker_pick.py list` | 全部容器一览（组 / 策略 / 状态） |
| `docker_pick.py groups` | 分组与运行标记 `[x]/[ ]` |
| `docker_pick.py status` | 仅看运行中的容器 |
| `docker_pick.py start immich [duix ...]` | 按组/容器启动（依赖序），等 healthy（默认 180s，`--wait N` 可调） |
| `docker_pick.py stop immich [duix ...]` | 倒序停止（`--timeout N` 优雅期，默认 60s） |
| `docker_pick.py restart duix` | 先停后起 |

- **分组定义**在同目录 `groups.json`：组名 → 容器数组，**数组顺序 = 启动顺序（依赖在前）**。新增容器改 json 即可，无需改代码；不在组里的容器也可直接按容器名操作
- 未就绪返回码 2（部分容器超时未 healthy），失败 1，成功 0

## 新增容器的接入流程

1. 容器创建时策略给 `no`（compose `restart: "no"` 或 `docker run --restart no`）；存量容器 `docker update --restart no <名>`
2. `groups.json` 加新组或挂进现有组（顺序 = 依赖序，如数据库在前）
3. `docker_pick.py groups` 确认生效，此后按需启停

## 验证记录（2026-10-01 两轮全通过）

1. `docker update --restart no` ×5 + compose 4 处改 `"no"`，`docker compose config` 校验通过
2. 第一轮：`wsl --terminate docker-desktop` 强杀引擎 → dockerd etime 2:38 确认真重启 → **5 容器全部 exited，0 自启** ✅
3. 第二轮：Docker Desktop 应用级冷启动（`docker desktop start`）→ 再次 **0 自启** ✅
4. 按需拉起：`start immich` → postgres→redis→ML→server 依赖序全部 healthy ✅；`start duix` / `stop duix` 单容器启停 ✅（首测 stop 因脚本 subprocess 超时 120s 不够而误报失败，已修 +240s 裕量并复测通过）
