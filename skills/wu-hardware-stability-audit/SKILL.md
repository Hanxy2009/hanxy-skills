---
name: wu-hardware-stability-audit
description: 本地工作站硬件/日志全面检查与磁盘稳定性维护 playbook——SMART/可靠性计数器、USB 双盘位盒掉盘归因、exFAT dirty 修复、USB 电源管理、SMB 共享路径修复
metadata:
  type: project
---

# wu-hardware-stability-audit（本地工作站硬件与磁盘稳定性巡检）

**首次投产** 2026-12-15（00:20–00:50 夜间巡检）。适用：用户说“检查硬件/日志、稳定性维护、
磁盘/U盘状态”，或 <data-drive>:/F: 掉盘、Python 0xc0000006、重启卡 6 分钟、D: dirty 等。

## 一、巡检步骤（按顺序，先只读后改动）

1. **磁盘清单**（`Get-PhysicalDisk` / `Get-Disk` / `Get-Volume` / `Get-Partition`）。
   记 BusType、MediaType、卷标、盘符、Health/OperationalStatus。**按卷标认盘，不按盘符**。
2. **SMART**：
   - 内置 SATA/NVMe：`C:\Program Files\smartmontools\bin\smartctl.exe --scan-open`，
     再 `smartctl -a <dev> -d ata|nvme|scsi`。
   - `Get-PhysicalDisk | Get-StorageReliabilityCounter` 需要**管理员**（非管理员报
     “无法从客户端中访问 CIM 资源”）。
   - USB 硬盘盒/A 口盘通常 `SMART support: Unavailable`（桥接不透传）——**不能据此判坏**，
     要看可靠性计数器（温度/读错误/PowerOnHours/延迟峰值）+ 系统事件日志。
3. **事件日志**（System，14 天）：
   - `Ntfs 140`（事务日志刷盘失败，卷/设备/型号写在消息里）、`Ntfs 50`
   - `disk 51`（分页错误）/ `disk 153`（I/O 重试）/ `disk 7`
   - `UASPStor 129`（UASP 设备重置）/ `storahci`、`storport`
   - `Microsoft-Windows-WHEA-Logger 17`（已更正 PCIe 错误）
   - `Kernel-Power 41` + `EventLog 6008`（意外关机）；`Volsnap 67`（VSS 超时）
   - 应用日志：`Application Error 1000/1005`（`0xc0000006` = in-page error，常见于掉盘的
     mmap 文件；`0xc0000005` 另论）。
   - 按 Ntfs 140 做 **episode 聚类**（间隔 >5min 切段），并核对 VolumeId 与 Device 型号——
     盘符会漂移，**以设备 GUID/型号为准**。
4. **USB 拓扑**：对每块 USB 盘取 `DEVPKEY_Device_Parent` 一路向上（`DEVPKEY_Device_LocationInfo`）。
   本次发现 <data-drive>:/F: 两块 KESU 是同一 `USB\VID_2109&PID_0561`（KESU USB3.0 双盘位盒，
   UASP，Port_#0019）的 LUN0/LUN1 → 整盒 reset 会同时掉两块盘。
5. **电源策略**：`powercfg /query SCHEME_CURRENT` 查
   - USB 选择性暂停 `2a737441-.../48e6b7a6-...`
   - 硬盘空闲关闭 `0012ee47-.../6738e2c4-...`
   - PCIe ASPM `501a4d13-.../ee12f906-...`
   还要查根集线器 `MSPower_DeviceEnable` 与设备注册表 `EnhancedPowerManagementEnabled`。
6. **文件系统**：`fsutil dirty query X:`（需管理员查 C:）；`Get-Volume` 的 Health/Op。
   dirty 卷先 `chkdsk X:`（只读）评估，再 `chkdsk X: /f /x` 修复（本次 D: exFAT 238GB 52s）。
7. **SMB**：`Get-SmbShare` + 注册表 `HKLM\SYSTEM\CurrentControlSet\Services\LanmanServer\Shares`
   （未成功加载的共享只在注册表里）。路径失效时改 Path（如 D:→E:），下次 Server 启动生效。
8. **I/O 验证**：对每块盘写读 128MB 临时文件并删除，记录耗时；维护后查新增存储事件数=0。

## 二、2026-12-15 本机基线结论（更新记忆用）

- 5 盘全部 Healthy；C: Samsung NVMe（SMART PASSED，3% 磨损，54℃，媒体错误 0，
  Error Info Log 1846 条不影响健康）；Disk0 Getrich SATA SSD（40℃，12596h，
  111.3GB GPT APFS 分区 + EFI，疑似 macOS/hackintosh 盘）；D: aigo U397 exFAT
  （dirty 已清，Healthy）；<data-drive>:/F: KESU 双盘位盒（NTFS Healthy，无 SMART 透传，读错误 0）。
- 事故：12-10/11/13 UASP reset ×16 → E/F 掉盘 → Ntfs 140 ×13293、disk 51/153 各 14、
  Python sqlite 0xc0000006、Kernel-Power 41（09:00 重启拖 6 分钟）。
- 处置：USB 选择性暂停=0、硬盘空闲=从不、PCIe ASPM=0（AC/DC）；ROOT_HUB30 关电源禁用；
  KESU 盒/aigo `EnhancedPowerManagementEnabled=0`；D: chkdsk 修复；wu-libs/wu-bhouse-data
  共享改 E: 路径；zguard 优先级 BELOW→ABOVE_NORMAL。
- WHEA 17 ×32 定位为 **Intel 7265 Wi-Fi**（PCIe Root Port #6）已更正错误，与磁盘无关。
- 待观察：03:30 备份写 E: 是否再 reset；F: 仅剩 55GB；8GB 内存对午夜负载不足。

## 三、附带检查：有线网链路（e1dexpress 27/32/35）

- `Get-NetAdapter` 看 `LinkSpeed`；`Get-WinEvent ProviderName='e1dexpress'` 看 id 27（断链）、
  32（1Gbps）、35（10Mbps）。
- 2026-12-15 实测：I219-V 在 23:31/23:44 两次断链后只有 10Mbps；关 EEE/ULPM/
  ReduceSpeedOnPowerDown 无效；强制 100M/1G 都 Disconnected，Auto 才回 10M →
  网线/水晶头/交换机口物理层故障，需换线换口（重启可暂时回 1Gbps，勿误判已修好）。

## 三.5 巡检分工（2026-12-16 交接）与修复后验证

- **分工**：硬件实测与 `hardware-status` 写回由本 skill（手动/本会话）负责；周巡检
  automation-d8c6c709（周三/周六 03:00）自 2026-12-16 起只读 memory，不再做硬件实测/写回。
  存储只读引用 `storageroute.py`（按卷标，不按盘符）。
- **修复后验证（2026-12-16 12:48，自 12-15 00:42 USB 电源修复后经历 03:30 备份 + 09:00 重启）**：
  - 存储事件 `Ntfs 140` / `UASPStor 129` / `disk 153` / `disk 51` 全部 = 0；D/E/F Healthy、dirty 无；
    启动时 `Ntfs 98` = 卷健康，属正常（不是故障）。
  - `BackupLocalZCode` 12-16 03:30 result=0；脚本按卷标 `KESU2`→F:，日志
    `F:\clouddisk\meta\backup-20261216.log`，目标 `F:\clouddisk\backup\server-pc` 03:32 已更新。
  - Pi power-relay :8337 systemd active（<pi-node> <lan-ip>）；CH340 `1a86:7523` 仍不在 Pi，
    待用户找回插回；插回后无需重启服务。
  - 空间 D 133GB / E 71GB / F 200GB（E/F 较 12-15 有变化，按卷标核对）。
- **待办**：CH340 插回 Pi；盘盒/电源/USB 线观察（备份再出现 UASP reset 则换口/线/盒）；空间与备份落点关注。

## 四、坑

1. **不要用盘符写死卷身份**：Ntfs 140 里 VolumeId E: 可能对应今天另一块盘；看 DeviceName/型号/GUID。
2. **双盘位盒连坐**：disk 153 同时报 Disk2 和 Disk3 → 查同一 parent USB 设备，而不是分别换盘。
3. **只读 chkdsk 说“没有发现问题”也可能仍有 dirty 位**：必须 `/f` 才清除（exFAT 也适用）。
4. **提权**：本机 UAC 静默（`ConsentPromptBehaviorAdmin=0`）；`Start-Process -Verb RunAs -Wait`
   会等待守护子进程而挂住，长驻进程用不带 `-Wait` 或轮询文件。
5. **中文 .ps1 必须 UTF-8 BOM**；编辑工具保存后可能双 BOM 或丢 BOM，运行前用
   `Parser::ParseFile` 检查；避免在脚本里写 `"$d: ERR"`（要 `${d}`）。
6. **WMI root\wmi 查询可能卡住**（MSPower_DeviceEnable）；加 `-OperationTimeoutSec 15`，
   或改用 `powercfg` + 注册表。
7. **USB 盘禁止放索引/DB**（见 storage-routing）；掉盘时的 sqlite mmap 会直接 0xc0000006。

## 五、相关

- skill `storage-routing`（卷标定位/落盘分流）、`zcode-resource-reserve`（zguard）、
  `safe-cleanup`（清理）
- 证据/报告：`workspace/<session>/硬件与日志检查-20261215.md` 及同目录 txt
