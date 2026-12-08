---
name: nfc-card-reading
description: 用 Proxmark3(Iceman)/ChameleonUltra 无头读取、破解、克隆小区门禁卡与电梯卡。触发词：NFC、门禁卡、电梯卡、IC卡、ID卡、复制卡、Mifare、读卡器。覆盖硬件清单、环境部署、卡类型决策树、无头命令管线与坑位。
---

# NFC 门禁/电梯卡无头读写管线

合规前提：仅处理用户自有/获授权卡片。CPU国密卡与滚动码系统不可复制，先分类再承诺。

## 环境布局（2026-10-17 已实测跑通）

**本机已部署**：`I:\AI\nfc-toolkit\pm3-client\`（proxmarkbuilds rrg_other 2026-08-02 构建，Qt6+MSYS DLL 结构）。设备 AT91SAM7S512（512K Easy 版），OS 固件已刷至与客户端同版（v4.21611-636-gda509461b 2026-08-02），bootrom 保持原厂 2024-11（兼容，无需动）。hf/lf search 全链路验证通过。

**无头调用配方（Git Bash，每次调用都要 export）**：
```bash
cd /i/AI/nfc-toolkit/pm3-client/client
export QT_PLUGIN_PATH="$(pwd -W)\\libs\\" QT_QPA_PLATFORM_PLUGIN_PATH="$(pwd -W)\\libs\\" MSYSTEM=MINGW64
export PATH="$(pwd)/libs:$(pwd)/libs/shell:$PATH"
./proxmark3.exe -p COM4 -c "hf search"     # 当前 COM 口先确认，刷机后会漂移
```

- 坑：直接跑报 `libreadline8.dll` 缺失——DLL 在 `client/libs\`（Qt6）和 `client\libs\shell\`（msys-*），setup.bat 的作用就是设 PATH，bash 里手工复刻即可
- 坑：刷机后 USB 重枚举 **COM 号会漂移**（实测 COM3→COM4），序列号从 `ICEMAN__0E75...` 变纯 `ICEMAN`；先 PowerShell `GetPortNames` 再连
- 坑：原始串口探活（PowerShell SerialPort 写 newline）**无回话是正常的**——Iceman CDC 走协议帧不是裸控制台，别误判设备死
- 坑：MSYS 管道里 `echo $?` 拿到的是 head 的退出码；真实退出码用 `> file 2>&1; echo $?`
- 刷固件（capabilities 版本不匹配时）：`./proxmark3.exe -p COM4 --flash --image fullimage.elf -w`，全自动进 bootloader，日志尾部 `All done` 即成功；不动 bootrom 最稳
- proxmarkbuilds 包内 `Windows Driver` 文件夹 Win10/11 不需要装（usbser 内置）

## 本地工作站部署（2026-11-16 实测跑通：读卡机从 MSI 挪插 本地工作站）

- 本地工作站无 I: 盘，客户端**不要**从 proxmarkbuilds 下最新构建（会与 2026-08-02 固件版本错配报协议错）。MSI 在线时直接取配平版：`python C:\Users\WU\bin\msi_fetch.py "I:\AI\nfc-toolkit\pm3-client" --dir --dest C:\Users\WU\AI\nfc-toolkit --no-shutdown`（194.7MB；MSI 本来就开着时加 `--no-shutdown` 保持原状——不是自己开的机不替它做关机决定）
- 设备识别：`USB\VID_9AC4&PID_4B8F\ICEMAN`（CDC，Win11 免驱动直枚举）；COM 口每次先探
- 无头配方同上节，仅路径换 `cd <home>/AI/nfc-toolkit/pm3-client/client`
- **坑：连接后首条 mf 命令偶发 exit 127 崩溃**（报 `Failed to get current device debug level`）——设备没死，原命令重跑一遍即好（实测 `hf mf info` 第一把崩第二把成）
- **坑（重大，别重复）：`hf mf sen` 在 FM11RF08（非 S 版）上不触发静态 nonce 后门**，会静默掉进默认密钥字典循环（2510 分片，小时级）；且 `hf mf info` 报出后门密钥（本卡 `A31667A8CEC1`）**不代表 sen 可用**——那是 S 版专属通道。判型见 FM11RF08 无 S → 跳过 sen，直接 nested
- 已知任一扇区密钥时可跳过 chk：`hf mf info` 本身会试默认密钥并回报（本卡直接给出 Sector 0 = FFFFFFFFFFFF），一步到位 `hf mf nested --1k --blk 3 -a -k FFFFFFFFFFFF`，9 秒 32/32 全破
- **低成本梯控密钥模板跨卡复用实锤**：卡 3253D102 与 10-17 电梯卡同款规律密钥布局（S1-S5=`FFFFFF545846`、S10-S12=`DFBCFADFBCFA`、S12 同为高熵滚动嫌疑区）→ 同一套系统，破一张≈推平同批
- analyze_dump.py 的 BCC 校验会**误报**（卡 3253D102 的 BCC=0xB2 实为正确，脚本算得 3A）——以手工异或为准：BCC = UID0^UID1^UID2^UID3
- 产物：dump eml/bin + 报告 `NFC卡读取报告_3253D102.md`（本地工作站 workspace）

## 克隆写入管线（2026-11-16 双卡型实测：Gen1a cload / Gen2 批量 wrbl）

**Gen1a（魔法后门卡）一键克隆**：
```
hf mf cload -f <dump.bin>        # 64 块含 0 块 UID 整卡写入，报 "Card loaded 64 blocks"
hf mf cview                      # 后门裸读全卡验证（不走认证）
hf mf csetblk --blk N -d <hex>   # 单块后门重写（修复用）
```

**Gen2/CUID：cload 不可用**（报 `wupC1 error`，Gen1a 唤醒指令对 Gen2 无效、卡无损），走批量 wrbl：
```
hf mf wrbl --blk 0 --force -a -k FFFFFFFFFFFF -d <32hex>   # 0 块必须 --force 才放行
hf mf wrbl --blk N -a -k FFFFFFFFFFFF -d <32hex>           # 出厂全默认密钥认证；块序升序=每扇区尾块（改密的块）最后写
```
实测 64 块两批（每批 32 条，分号连 `-c`）零错误；验证=用最终密钥标准 rdbl 全卡重读（真实读头路径）+ 与原卡标准视图逐字节比对，Gen2 无后门读，标准认证全过本身就是密钥全对的证明。

**验证纪律（双卡型通用）**：
- **坑（重大，静默失败之王）：`rdbl` 读出的尾块 KeyA 是掩码视图 `000000000000`，不是真实数据**。把这种 dump 直接写入白卡 → 写入"成功"且比对"全对"（两边都是掩码值），但**全卡标准认证全失败**——真实读头会拒卡。必须用 nested 恢复的密钥重建 16 个尾块 KeyA（KeyB 在 FF0780 配置下可读、是真实值，可作交叉验证：重建前断言 `尾块[20:32] == nested KeyB`）。
- **批量 `-c` 命令的 rdbl 输出标签偶发整体 +1 错位**（实测：同一命令文件单跑标签正确、批跑标签=blk+1 但数据内容仍按命令序对位，且首命令输出缺失；复跑恢复正常）。比对时**不要信标签，用文件顺序做内容锚定**（首条=UID 块自校验），或拆小批/单命令复核疑点。
- Gen1a 验证双通道=①cview 裸读比对 ②标准认证抽查；Gen2 无①，标准认证全过即密钥全对。
- **坑：廉价 Gen1a 有"死扇区"硬件缺陷**（实测：某卡仅 S1 认证电路坏）。识别特征=内容经 cview 验证完全正确、同密钥邻扇区认证 OK、目标扇区全块 KeyA+KeyB 双失败、整卡重写+`csetblk` 单块重写+多次断电循环均无效。无解，**换卡**，优选 Gen2/CUID（Gen1a 是缺陷重灾区）。
- cview 输出续行（同扇区第 2-4 块）首列扇区号为空格，解析正则扇区列要加可选分组：`\[=\]\s+(?:(\d+)\s+)?\|\s+(\d+)\s+\|\s+((?:[0-9A-F]{2} ){15}[0-9A-F]{2})`
- 块 0 的 BCC 必须与 UID 自洽（`BCC=UID0^UID1^UID2^UID3`），否则魔法卡可能变砖（wrbl 帮助原话：invalid block 0 = GEN2 卡不可检测）。
- 换卡重写不必重新 dump：`card_3253D102_fixed.bin` 这类含真实 KeyA 的修正 dump 就是标准克隆源，直接对任何魔法卡重跑写入。

## 环境布局（2026-10-03 初建，到货前规划）

- `I:\AI\nfc-toolkit\bootstrap_windows.bat` — 一键部署：从 proxmarkbuilds.org 拉最新 Iceman Windows 客户端（`latest/rrg_other.php`=Easy 等非RDV4，`latest/rdv4.php`=RDV4/PM3 X，永久重定向最新构建）→ 解压到 `pm3-client\` → git clone RfidResearchGroup/ChameleonUltra（gh-proxy 兜底）→ pip 装 pyserial+bleak
- `I:\AI\nfc-toolkit\analyze_dump.py` — 解析 `.eml/.bin/.json` dump：扇区分组、尾块密钥标注、BCC/UID 校验、数值块/日期/文本字段发现
- 硬件到货后：跑 bootstrap → 设备管理器看 COM 口 → `pm3-client\proxmark3.exe -p COMx -c "hw version"` 验证 → 首次刷固件 `pm3-flash-all.bat`

## 卡类型决策树（拿到卡先跑）

```
proxmark3.exe -p COMx -c "hf search"     # 高频 13.56MHz
proxmark3.exe -p COMx -c "lf search"     # 低频 125kHz（老小区ID卡）
```

- MIFARE Classic 1K/4K → 走 autopwn 管线 ✅
- MIFARE Ultralight/NTAG → `hf mfu info` + `hf mfu dump`；有密码试默认 `FFFFFFFF`/字典
- ISO14443-4/CPU（有 ATS）→ 大概率国密SM1/SM4 一卡一密 ❌ 停止，报告用户只能补卡
- EM4100（LF）→ `lf em 410x read` 直接读号 → 写 T5577：`lf t55xx write b 0 d <id对应的配置>`（或 `lf em 410x clone`）
- FM11RF08S（复旦微）：**不要走 autopwn**，直接 `hf mf sen`（见下节），9 秒恢复全卡密钥
- FM11RF08（复旦微，**无 S**）：**sen 快车道不可用**（掉默认密钥字典死循环，见 本地工作站部署节）——有已知密钥直接 nested，否则 chk→nested 两步法

## M1 克隆标准管线（全部无头单命令）

```
hf mf autopwn                    # 默认密钥→nested→hardnested 一键；密钥+dump 落盘(文件名含UID)
hf mf dump -f <name>             # 已知密钥时手动全卡 dump
hf mf wipe --gen2                # CUID/Gen2 白卡初始化
hf mf restore --uid <原卡UID>     # 数据写回白卡 → 克隆完成
```

### 实测坑（2026-10-17，PM3 Easy + 复旦 FM11RF08 电梯卡）

- **`hf mf autopwn` 在本机 Qt6 客户端崩溃（exit 127）**：改两步法——`hf mf chk --1k` 先扫默认密钥（7 秒），再 `hf mf nested --1k --blk 3 -a -k <已破密钥>`（8 秒），16 扇区全破。
- **`hf mf dump -k keyfile` 报全卡 Auth error 但数据其实可读**：keyfile 需 **32 行**（16 扇区 × A/B 交替），行数不足报 "Key file is too small"；即便行数够本机仍失败。**可靠替代**：用 `-c` 批量 `hf mf rdbl --blk N -a -k <key>`（每批 ≤32 条），再脚本正则 `\[=\]\s+(\d+)\s+\|\s+((?:[0-9A-F]{2} ){15}[0-9A-F]{2})` 重建 1024B bin。`-s` 脚本模式会卡在交互等待，勿用。
- **卡必须贴住 HF 天线面**：低频报 `signal looks like noise` + 高频 `Can't select card` 同时出现 = 卡没进入感应场，不是设备故障（先 `hw tune` 证天线 OK：LF≈24V / HF≈6.5V）。
- **中国电梯卡快速判型**：`hf mf info` 看指纹（Fudan FM11RF08 很常见）+ PRNG（weak=好破）+ Magic Tag 信息。密钥若有 `FFFFFF545846` / `DFBCFADFBCFA` 这类规律值，是低成本梯控，通常无真滚动码。
- **滚动码判定只能靠 diff**：静态读两次不变 ≠ 没有滚动码（读头只在刷卡时改写）。标准流程=基准 dump → 用户刷卡一次 → 重读 diff → 变动块=计数器，相邻变动=MAC。康拓2/大华AA 已知有滚动码；康拓1 无。数据布局参考：康拓1 在 S1（类型字节 10=用户卡 / 20=物业卡，后跟发卡序号、房号、楼层位图 0F 类）+ S1B1 日期校验。
- **滚动码实测案例（2026-10-17，FM11RF08 电梯卡）**：刷卡一次后全卡 64 块仅 **S12 的 R1+R2 整块 16B 全换**，其余全静态 → 机制=读头持密钥每次重写"密文+MAC"，不是简单计数器+1。排除检验：MD5/SHA1/SHA256/CRC32(R1) 全不匹配；用 M1 扇区密钥派生 64 组 DES/3DES/AES 密钥解密全部无结构 → **MAC 密钥独立于扇区密钥、不可从卡获得**。这类卡（B/C 型"记历史+单调递增"）克隆后会与原卡互相踩踏，只有"用前同步 S12 R1/R2"可续命；A 型（只验MAC不记历史）才可永久克隆——需写卡实测判定。报告：`I:\AI\files\NFC电梯卡1滚动码实测定位报告.md`

## CPU 卡（SAK=28）识别与信息获取管线（2026-10-17 实测 FM1208-10）

**判据**：`hf search` 报 SAK **0x28** + 有 ATS + 历史字节 → CPU 卡（不是纯 M1）。`hf mf info` 指纹常见 Fudan FM1208-10 / FM1216 / SmartMX。UID 照样是 ONUID 时说明也是写号卡。

**M1 层先扫**（常是空壳）：`hf mf chk --1k` → 若 16/16 默认密钥且数据全零，只有 block 0，则业务数据全在 CPU 层，M1 只是给老读头看卡号的壳。

**CPU 层 APDU 探测（全部只读，每条都带 `-s`）**：
```
hf 14a apdu -s -d 00A40000023F00                  # SELECT MF → EMV 风格 FCI（常返回 "1PAY.SYS.DDF01"）
hf 14a apdu -s -d 80CA000009                     # GET DATA 卡号（先用 Le=00 探测，6Cxx 会告诉你正确 Le）
hf 14a apdu -s -d 0084000008                     # GET CHALLENGE → 8B 真随机（连读三次比对，全不同=真挑战）
hf 14a apdu -s -d 0082000008000000000000000000   # EXT AUTH 假MAC → 6984=密钥存在但MAC错；P2=00/01/02 常有3组密钥
hf 14a apdu -s -d 00B2010C00                     # READ RECORD：6986=无当前EF，6A82=文件不存在
```
- `hf 14a apdu -t` 是 TLV 开关**不带参数**，写 `-t 1` 会 unexpected argument。
- 状态字速查：`6A82` 文件不存在 / `6986` 无当前 EF / `6984` 认证数据无效（=密钥存在）/ `6A88` 未加载该密钥 / `6E00` CLA 不支持 / `6Cxx` Le 错，xx 是正确长度 / `6D00` INS 不支持。
- PBOC 标准 AID `A0000003330101xx` 全 6A82 = 无真实支付应用，只是 COS 借用了 EMV 的目录名。
- **边界**：CPU 卡密钥物理不可读；`00 88` 内部认证常返回 6A88（卡不向外证明自己）。只读条件下能拿到的就这些——芯片/UID/ATS/命令矩阵/命令能力/认证类型，业务数据在认证后，纯技术无解。
- 实测输出样例与完整结论：`I:\AI\files\NFC第二张电梯卡CPU卡分析报告.md`

白卡选择：UID卡（仅纯UID系统，便宜）< CUID（0块可反复写，主力）< Gen2/GTU/Gen4（兼容性好，贵）。写入报错 99% 是把白卡买成了普通卡。

## ChameleonUltra 模拟（免带白卡）

- CLI：`ChameleonUltra\software\scripting\`（无 PyPI 包）；USB=serial COM，BLE=bleak
- 流程：`hf 14a read` 确认连接 → 用 PM3 的 dump → `hf mf eload -f <dump> --slot 1` 灌槽 → `slot` 切换激活 → 设备变身高仿卡
- 关键：PM3 负责"读/破"，CU 负责"模拟"，两者互补不是替代

## FM11RF08S 静态 nonce：9 秒全卡破译（2026-10-25 实测，饭卡）

**判据**：`hf mf info` 指纹 `Fudan FM11RF08S 0490` + `Static enc nonce: yes` + `Backdoor key..... A396EFA4E24F`。

```
hf mf sen --keep-nonces      # 一次命令搞定：恢复密钥→在线验证→落盘 key.bin + dump.bin
```

- 实测 9 秒恢复 **34/34** 把密钥（16 扇区 × A/B + 隐藏 sector 32），dump 1024B 与 key 204B 自动写到 `C:\Users\<user>\hf-mf-<UID>-{dump,key}.bin`。
- **后门密钥 `A396EFA4E24F` 不能当普通 KeyA/KeyB 用**：直接 `hf mf rdbl -a -k A396EFA4E24F` 全扇区 Auth error。它必须走 `sen` 的静态 nonce 证据链（别在这上面浪费试错时间）。
- 隐藏扇区 32 的块 128–130 读会报 `Cmd 0x30 Cmd Error 04`，只有尾块 131 可读（厂商保留区，无业务数据），不影响 dump。
- 同批次校园卡常见 `KeyA = KeyB` 且业务扇区共用一把自定义密钥（本例 `015841677108`）→ 一张卡破译即可横向推平同批卡，属真实安全缺陷，评估报告要写出来。
- 钱包字段识别技巧：找**两份逐字节相同的扇区**（主+备份），余额取小端 u16（单位分），累计消费与余额相加应等于总充值额；最后交易块用 BCD 日期（`26 10 24` = 2026-10-24）+ 小端金额。改动前后各 dump 一次做 diff 才能钉死流水号/计数器字段。

## 分析电梯卡数据

`python analyze_dump.py <dump.eml>`：
- 全默认密钥扇区（KeyA=FFFFFFFFFFFF）= 未加密区，数据明文可读
- 电梯卡常见：数据扇区存楼层位图/有效期/计数值；文本与 BCD 日期字段脚本自动高亮
- 多次刷卡后重 dump 对比 → 变化的字段=滚动码/计数器 ⚠ 只整卡克隆，勿手改数据（校验失败→新卡失效甚至原卡拉黑）

## 坑位表

| 坑 | 处理 |
|---|---|
| Windows 解压 7z | 本机无独立 7-Zip，用 `C:\Program Files\WinRAR\WinRAR.exe` 或 Intel 自带 7z（bootstrap 已内置回退） |
| COM 口漂移 | 换 USB 口会变号，每次先 `-c "hw version"` 探活；Git Bash 下 `-p COM5` 直接可用 |
| 客户端/固件版本不匹配 | proxmarkbuilds 客户端较新而设备固件旧 → 报协议错；重刷 fullimage 或下历史版本 |
| Easy 硬件刷 RDV4 固件变砖 | 固件分平台：Easy 用 `rrg_other`，PM3 X/RDV4 用 `rdv4`，bootstrap 参数区分 |
| PN532 libnfc 串口 | `libnfc.conf` 写 `connstring = pn532_uart:COM3`，模块跳线 HSU 档；只支持高频 |
| autopwn 卡死在 hardnested | 大空卡字典耗时长，加 `-f` 指定输出防丢；部分老固件 nested 更快 |
| ID 卡写入 T5577 后刷不开 | 读头有芯片类型/防火墙校验（ID 防火墙）；换 **F8268 过防火墙卡**重写（锁匠社区结论：穿透全 ID 防火墙主要靠它）；普通场景仍用 T5577（PM3 `lf t55xx` 一等公民支持），8268 只是特攻备件，部分读头反而可能不认 |
| PM3 插上显示"未知USB设备(设备描述符请求失败)" CM_PROB_FAILED_POST_START | 2026-10-17 实测：设备插在外接 USB hub（父设备 VID_05E3）供电不足所致。排查序：①换主板后置直插口（别走 hub/前面板）②换确认数据线（纯充电线不枚举）③按住 BOOT 键再插 ④Win11 走 Windows Update 装 CH340（VID_1A86）/CP2102（VID_10C4），兜底 Zadig（已存 I:\AI\nfc-toolkit\drivers\zadig.exe）⑤pnputil /restart-device 需管理员，沙箱会拒绝 |
| `hf mf sen` 卡死在字典循环 | FM11RF08 非 S 版专属：sen 找不到静态 nonce 后静默转入 2510 分片默认密钥字典（小时级）。识别特征=日志反复刷 `Search default-key dictionary`。及时杀进程释放 COM，改 nested |
| 连接后首命令 exit 127 | Qt6 客户端偶发崩溃（报 `Failed to get current device debug level`），原命令原样重跑即好；不是设备死、不是 COM 被占 |
| 克隆后全卡认证失败 | 源 dump 尾块 KeyA 是 rdbl 掩码视图（000000000000），非真实值——用 nested 密钥重建尾块再写（见克隆写入管线节） |
| 克隆卡某扇区认证永败 | Gen1a 死扇区硬件缺陷：同密钥邻扇区 OK、目标扇区 KeyA/KeyB 双败、重写无效 → 换卡优选 Gen2/CUID |
| 批量命令中某条 Auth error 而前后都过 | 先复测排除首命令抖动（该客户端首命令偶发失败），别急着判定扇区坏；单命令重跑两次再下结论 |
| 淘宝选购话术 | 问清「带 Iceman 固件吗」「Easy 还是 RDV4 方案」「送 CUID 卡吗」；PM3 X 认准 MTools Tec 商店 |

## 参考资料

调研报告（含来源链接）：`I:\AI\files\NFC门禁卡读取调研报告.md`
核心教程：zhangshuqiao.org 2025-02 PM3 复制 IC 卡 / fghrsh.net PM3 Easy 电梯卡实战 / proxmark3x.mtoolstec.com
