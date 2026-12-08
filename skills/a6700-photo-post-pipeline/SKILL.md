---
name: a6700-photo-post-pipeline
description: 本地工作站上 agent 自实施的索尼 a6700 照片 RAW 后期管线（rawpy 低占用直出/曝光包围HDR融合）与 QSV 视频转码参数，及对应的前期拍摄格式建议（RAW&JPEG/包围/HLG）。Invoke when 用户要批量处理 ARW/RAW 照片、做包围HDR合成、转码视频且要求低CPU占用，或问 a6700 拍摄格式/包围/HDR 直出怎么设置。
metadata:
  agent_created: true
  verified: 2026-11-01 本地工作站实测（样张 raw.pixls.us Sony ILCE-6700）
---

# a6700 照片后期管线 + QSV 视频转码（本地工作站）

完整调研报告：`C:\Users\WU\.zcode\workspace\1793498282960-50a1c370-9d42-4eca-8b33-341c23a930ff\a6700-postlab\a6700调研与后期方案报告.md`
脚本骨架：同目录 `scripts\a6700_develop.py`（直出+HDR融合+CPU监控三合一）

## 0. 先记四条结论

1. **LibRaw 0.22.2（rawpy 0.28）完整支持 a6700 26MP 无损压缩 14-bit ARW**，全分辨率 AHD 直出 3.0s/张。
2. **低占用三板斧缺一不可**：`OMP_NUM_THREADS=2`（必须在 `import rawpy` 前设）+ `psutil.BELOW_NORMAL_PRIORITY_CLASS` + 8-bit 查表调色。实测 CPU avg 61% / max 79%，从未压满。
3. **视频转码一律 QSV**（i3-9100T 核显）：`hevc_qsv -global_quality 23` = 3.0× 实时、CPU 仅 49%；x265 软编 slower 档 0.1× 实时属禁用；剪切永远 `-c copy`。
4. **a6700 无机身 HDR 合成**：包围（连续阶段曝光 0.7EV×3）出片交给本机 Mertens 融合（2000px 降采样域 1.6s，numpy 峰值 96MB）。

## 1. RAW 直出管线要点（脚本已实现）

```python
os.environ.setdefault("OMP_NUM_THREADS", "2")   # 在 import rawpy 之前！
import rawpy
with rawpy.imread(arw) as raw:
    rgb = raw.postprocess(use_camera_wb=True, half_size=False, output_bps=8,
                          demosaic_algorithm=rawpy.DemosaicAlgorithm.AHD)
# 创意外观方向: 256项LUT(对比/伽马/黑位) + 灰度域饱和度; 批量逐张串行, 张间 sleep 0.5
```

- rawpy 0.28 的枚举是 `DemosaicAlgorithm.LINEAR`（没有 BILINEAR）
- `threading.Thread` 子类里别用 `self._stop` 当 Event 名（覆盖 CPython 内部 `Thread._stop`，join 时炸 `'Event' object is not callable`）
- half_size=True = 6.5MP 预览级，~1s/张
- HDR 融合：单张模拟 ±EV 用线性域乘系数（demo）；真实 3-5 张包围 ARW 各自 postprocess 后进同一 Mertens 简化版（权重=梯度×高斯曝光）

## 2. ffmpeg 剪辑/转码速查（本地工作站实测 1080p25/20s）

| 用途 | 命令 | 成绩 |
|---|---|---|
| 无损剪切 | `-ss 5 -to 11 -i src.mp4 -c copy` | 秒级 |
| 转码首选 | `-c:v hevc_qsv -global_quality 23 -c:a copy` | 3.0×实时 CPU 49% |
| 兼容向 | `-c:v h264_qsv -b:v 25M -c:a copy` | 4.3×实时 CPU 59% |
| 软编兜底 | `-c:v libx264 -threads 2 -preset veryfast` | 3.4×实时 CPU 86% |
| 禁用 | x265 `-preset slower` + pools=2 | 0.1×实时 ❌ |

拼接用 concat demuxer + `-c copy`；CPU 采样用 `psutil.cpu_percent(0.5)` 起线程监控。

## 3. 前期拍摄格式建议（给机主的口诀）

- 默认 **RAW&JPEG（无损压缩）**；纯分享场合 JPEG(4:2:2) 细
- 大光比：单张 RAW + 保险开 连续阶段曝光 0.7EV×3（M+ISO AUTO 时以 ISO 偏移实现）
- 人像：MR1 存"PT/IN创意外观 + 美肤中 + 人眼AF"；美肤只进 JPG，RAW 留精修
- HLG 直出（社区所谓"社区HDR"）：HEIF(4:2:2)+HLG静态影像开+Gamma显示辅助开；仅 iPhone 相册/微信原图链路显 HDR，重要场景同时补拍 RAW（HLG 模式无 RAW）
- 电子快门/静音模式 + 已压缩RAW = 12-bit（日常用电子前帘保 14-bit）

## 4. 踩坑与边界

- raw.pixls.us 下载：`getfile.php` 会返回报错文本，直接 `data/<厂商>/<机型>/<文件>` 带 `-L` + 浏览器 UA 才 200
- 本地工作站 8GB 内存紧张（开工时 free 常剩 0.6GB）：批量处理必须逐张、8-bit、禁 float 大矩阵；26MP float32 RGB 单副本 ~300MB
- HEIF(.HIF) 进 Pillow 管线需 `pip install pillow-heif`（未装未测）
- 局部精修/AI降噪超预算：需 opencv（~40MB）或 ONNX 小模型，按需再装
- 相关 skill：[[a6700-slog3-toolkit]]（视频 S-Log3，远程工作站 NVENC 方案）；本地工作站视频替代答案=QSV
