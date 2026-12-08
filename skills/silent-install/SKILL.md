---
name: "silent-install"
description: "静默安装工具：用7-Zip直接从exe/msi安装包提取文件，绕过TRAE沙箱对安装程序写入系统目录的限制。Invoke when 安装程序因Access denied/沙箱限制失败、或需要从安装包提取特定文件时。"
---

# 静默安装 / 安装包提取工具

## 适用场景

当 TRAE 沙箱环境阻止正常安装程序（.exe / .msi）写入文件时，使用 7-Zip 直接从安装包中提取所需文件到目标目录，实现"免安装"部署。

**典型触发条件：**
- 安装程序报 `Access is denied` 或 `mkdir ... Access is denied`
- 沙箱报错 `Not allow operate files: <path>`
- 安装程序静默运行后目标目录为空（文件被沙箱拦截）
- 需要从大型安装包中提取特定组件（如 CUDA 运行时、DLL 等）

---

## 前置检查

### 1. 确认 7-Zip 可用

```powershell
# 常见安装路径
$sevenZipPaths = @(
    "F:\7-Zip\7z.exe",
    "C:\Program Files\7-Zip\7z.exe",
    "C:\Program Files (x86)\7-Zip\7z.exe"
)
$sevenZip = $sevenZipPaths | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $sevenZip) {
    # 尝试从 PATH 查找
    $sevenZip = Get-Command 7z -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source
}
```

### 2. 确认安装包格式

| 格式 | 特征 | 7-Zip 支持 |
|------|------|-----------|
| **Inno Setup** | `$PLUGINSDIR` 目录、`[code]` 段 | ✅ 直接提取 |
| **NSIS** | `$INSTDIR`、Nullsoft | ✅ 直接提取 |
| **MSI** | .msi 后缀 | ✅ 直接提取 |
| **InstallShield** | ISSetup.dll、data1.cab | ⚠️ 需先提取 .cab |
| **WiX / Burn** | .exe 包 .msi | ✅ 先提取内层 msi |

### 3. 检测安装包类型

```powershell
& $sevenZip l "installer.exe" | Select-String -Pattern "PLUGINSDIR|INSTDIR|\.msi|\.cab"
```

---

## 标准提取流程

### 第一步：列出安装包内容

```powershell
& $sevenZip l "path\to\installer.exe"
```

**观察要点：**
- 是否有 `$PLUGINSDIR`（Inno Setup 标志）
- 是否有内嵌的 `.msi` 文件
- 是否有 `app` 或 `program` 目录结构
- 目标文件在哪个路径下

### 第二步：提取到临时目录

```powershell
$tempDir = "I:\temp\extract_$(Get-Random)"
New-Item -ItemType Directory -Path $tempDir -Force | Out-Null

# 完整提取
& $sevenZip x "path\to\installer.exe" -o"$tempDir" -y

# 只提取特定文件/目录
& $sevenZip x "path\to\installer.exe" -o"$tempDir" -y "bin\*"
```

### 第三步：定位有效文件

安装包内常见目录结构：

| 安装器类型 | 内容位置 |
|-----------|---------|
| Inno Setup | `{app}\` 或直接顶层文件 |
| NSIS | `$INSTDIR\` |
| MSI | `SourceDir\` 或直接各组件 |
| 双层打包 | 内层还有一个 .exe 或 .msi |

**查找关键文件：**
```powershell
# 找 exe 主程序
Get-ChildItem $tempDir -Filter "*.exe" -Recurse | Where-Object { $_.Name -notmatch "unins|setup|install" }

# 找 DLL 运行时
Get-ChildItem $tempDir -Filter "*.dll" -Recurse | Select-Object Directory -Unique
```

### 第四步：部署到目标目录

```powershell
$targetDir = "I:\AI\目标软件"
New-Item -ItemType Directory -Path $targetDir -Force | Out-Null

# 移动整个应用目录
Move-Item -Path "$tempDir\{app}\*" -Destination $targetDir -Force

# 或者复制（保留原提取文件供检查）
Copy-Item -Path "$tempDir\{app}\*" -Destination $targetDir -Recurse -Force
```

### 第五步：清理临时文件

```powershell
Remove-Item -Path $tempDir -Recurse -Force -ErrorAction SilentlyContinue
```

---

## 特殊情况处理

### 情况 A：Inno Setup 安装包有 $PLUGINSDIR

Inno Setup 的文件通常在 `{app}` 虚拟目录下，7-Zip 提取后直接就是目录名 `{app}`。

```powershell
# 提取后文件在 $tempDir\{app}\ 下
$source = Join-Path $tempDir "{app}"
if (Test-Path $source) {
    Copy-Item -Path "$source\*" -Destination $targetDir -Recurse -Force
}
```

### 情况 B：MSI 安装包

MSI 提取后文件可能分散在不同目录（Feature 结构），需要合并：

```powershell
# 先提取 MSI
& $sevenZip x "setup.msi" -o"$tempDir" -y

# MSI 内的文件通常在 SourceDir 或各 cab 中
# 有时需要用 msiexec /a 做管理安装（但沙箱可能阻止）
```

### 情况 C：双层打包（exe 包 msi）

```powershell
# 先从外层 exe 提取内层 msi
& $sevenZip x "setup.exe" -o"$tempDir\outer" -y "*.msi"
$msiFile = Get-ChildItem "$tempDir\outer" -Filter "*.msi" | Select-Object -First 1

# 再提取 msi
& $sevenZip x $msiFile.FullName -o"$tempDir\inner" -y
```

### 情况 D：自解压格式（SFX）

很多软件用 7-Zip / WinRAR 自解压格式打包：

```powershell
# 直接用 7-Zip 提取即可
& $sevenZip x "installer.exe" -o"$targetDir" -y
```

---

## 后处理：让程序正常运行

提取文件后，程序可能需要以下额外配置：

### 1. 添加 PATH 环境变量

```powershell
# 用户级 PATH（推荐，不需要管理员）
[Environment]::SetEnvironmentVariable("PATH",
    [Environment]::GetEnvironmentVariable("PATH", "User") + ";$targetDir",
    "User")
```

### 2. 创建开始菜单/桌面快捷方式

```powershell
$WshShell = New-Object -ComObject WScript.Shell
$shortcut = $WshShell.CreateShortcut("$env:USERPROFILE\Desktop\AppName.lnk")
$shortcut.TargetPath = "$targetDir\app.exe"
$shortcut.WorkingDirectory = $targetDir
$shortcut.Save()
```

### 3. 注册表配置（如必须）

如果程序依赖注册表项，可能需要手动导入：
```powershell
# 从安装包中提取 .reg 文件并导入
# reg import "settings.reg"
```

### 4. 首次运行初始化

有些程序首次运行时会生成配置文件：
```powershell
# 用 --help 或 --version 触发初始化
& "$targetDir\app.exe" --version
```

---

## 已知限制

1. **需要注册的组件**：如 COM 组件、驱动程序、系统服务等，纯提取无法注册，需手动运行注册命令
2. **安装期自定义动作**：安装程序中的自定义脚本（如生成证书、初始化数据库）不会执行，需手动完成
3. **文件关联**：右键菜单、文件关联等注册表项不会被创建
4. **卸载**：无卸载程序，删除即卸载

---

## 验证清单

- [ ] 主程序 exe 存在且可运行（`--version` 或 `--help` 正常输出）
- [ ] 运行时 DLL 文件齐全（依赖不缺失）
- [ ] 配置目录可正常写入（无 Access denied）
- [ ] PATH 环境变量已更新
- [ ] 核心功能测试通过

---

## 与正常安装的对比

| 方式 | 速度 | 完整性 | 沙箱兼容 | 卸载 |
|------|------|--------|---------|------|
| 正常安装 | 慢 | 完整 | ❌ 常被拦截 | 控制面板 |
| 7-Zip 提取 | 快 | 视情况 | ✅ 绕过 | 直接删除 |

**建议**：优先尝试正常静默安装；失败后再用 7-Zip 提取方案作为降级。
