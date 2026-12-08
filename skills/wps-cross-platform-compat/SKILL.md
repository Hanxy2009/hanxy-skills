---
name: wps-cross-platform-compat
description: WPS/Office 文档 Windows 正常、Linux 错位的诊断与修复；Windows 字体打包+Linux 一键安装工具链 winfonts-toolkit（分档/一键装/合法兜底别名）
metadata:
  type: project
---

# WPS / Office 文档跨平台排版错位（Win 正常 → Linux 错位）

**触发条件**：Windows 端显示正常的 PPTX/DOCX 到 Linux（WPS/LibreOffice）出现文字换行错位、
元素下移、字号忽大忽小；或需要给校内 Linux 机器批量配字体。

## 成因（2026-10-15 本机 WSL 实测钉死）

1. **字体缺失（主因）**：fontconfig **按名匹配**，名字不存在就**整体失败**——
   实测装了 Noto CJK 后 `fc-match "Microsoft YaHei"` 仍落 DejaVu Sans。
   于是西文用替换字体 + 中文逐字回退 → 混排断点偏移。
   实测 `C:\Windows\Fonts` 有 518 个字体族，**492 个**在本机 Linux 无法解析。
2. **行高度量差**：Noto CJK 单倍行距 1.448em vs 雅黑 1.320em = **每行 +9.7%** → 纵向错位。
3. **normAutofit 渲染端现算**：`fit:"shrink"` 的缩放打开时才算，两端字体不同 → 结果不同。

## 解决：winfonts-toolkit（`I:/AI/files/winfonts-toolkit`）

**打包 + 一键安装**，实测净室复验 49 族 0 MISS → 49 OK。

```bash
# A. Windows 侧打包：双击 collect-fonts.bat（纯 ASCII 启动器）
#    或 WSL 一步：
python3 collect_winfonts.py --source /mnt/c/Windows/Fonts --profile recommended --out bundle
# B. Linux 侧一键装：
sh install_winfonts.sh bundle                 # 用户级，无需 root
sudo sh install_winfonts.sh bundle --system   # 全机
sh install_winfonts.sh bundle --verify-only   # 只验证（缺字体退出码 1）
sh install_winfonts.sh --uninstall --system --yes
# C. 完全合规路线（不用微软字体）：
python3 gen_fontconfig_fallback.py            # 别名映射缺失族→开源字体，--uninstall 撤销
```

**分档**：`cn-core`147MB（雅黑/宋体/黑体/楷体/仿宋/等线）/`latin-core`40MB/`symbols`0.7MB/
`ui-segoe`23MB 默认开；`cn-art`/`cn-tw`/`cn-han-rare`/`latin-unicode`/`cjk-other`/`rare-script` 默认关。
profile：`slim`147MB / `recommended`211MB / `full`555MB。**symbols 档只有 0.7MB 但最容易漏**
（Wingdings/Webdings/Symbol/Marlett 缺失 → 项目符号与图标乱码）。

**fontconfig 兜底（Track B）实测效果**：`Microsoft YaHei → Noto Sans CJK SC`、
`SimSun → Noto Serif CJK SC`（此前都是 DejaVu）。西文优先度量兼容替代：
Arial→Liberation Sans、Calibri→Carlito、Cambria→Caladea、Georgia→Gelasio。

## 踩过的坑（都已修）

- **Windows Python 文本模式把 `\n` 写成 `\r\n`** → `families.txt` 族名尾部带 CR →
  `fc-match "Microsoft YaHei\r"` 全部假 MISS。修法：写文件用 `newline='\n'`，
  读的 sh 侧再 `tr -d '\r'` 双保险。
- **`py` 启动器可能坏**：本机 `py --version` 正常但 `py -c "print()"` 零输出、退出码 49。
  修法：bat 优先 `python`，并用收集器 `--list` **真实试跑**验证解释器（`--version` 探针不够）。
- **`fc-query` 是取字体族名的正解**：能读 `.ttc` 内每个面（`msyh.ttc` → YaHei + YaHei UI）
  及索引，据此建「族名→文件」清单。`.fon` 是废弃位图字体，跳过。
- **WSL `/tmp` 会被清**（发行版重启）：bundle 别建在 /tmp，建在工作目录。
- 微软字体拷贝仅限自有/本校机器，**不得再分发**；安装器会显示许可并要确认。
- 内嵌字体（embedTrueType）Linux WPS 读取不可靠，不能当唯一保险。

## 相关

体检某个具体 PPT 缺哪些字体：`sh I:/AI/files/wps_linux_compat/check_and_fix_fonts.sh check 文件.pptx`。
调查报告：[WPS跨平台排版错位调研报告](../wps_linux_compat/WPS跨平台排版错位调研报告.md)。相关 [[pptxgenjs-ppt-pipeline]]
