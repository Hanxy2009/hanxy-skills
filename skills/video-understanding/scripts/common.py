# -*- coding: utf-8 -*-
"""共享配置与工具：路径常量、ffmpeg 封装、时间格式化。

所有路径基于本机（Windows）实际安装位置；若迁移机器只需改这里。
运行环境：I:\AI\Environment\miniconda3\envs\ai-main\python.exe（Py3.10，
与 whisper-libs 便携库的 cp310 匹配）。
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

# ---- 本机工具链位置 ----
FFMPEG = Path(r"I:\AI\Environment\tools\ffmpeg\bin\ffmpeg.exe")
FFPROBE = Path(r"I:\AI\Environment\tools\ffmpeg\bin\ffprobe.exe")
WHISPER_LIBS = Path(r"I:\AI\files\whisper-libs")          # 便携 site-packages (cp310)
WHISPER_MODEL_ROOT = Path(r"I:\AI\files\whisper-models")  # HF 缓存格式模型目录
FUNASR_MODEL_ROOT = Path(r"I:\AI\funasr")                 # paraformer-large / fsmn-vad / ct-punc

VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi", ".flv", ".webm", ".ts", ".m4v"}


def setup_stdout() -> None:
    """Windows 控制台默认 GBK，统一转 UTF-8 防中文乱码/崩溃。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run([str(c) for c in cmd], capture_output=True, **kw)


def ffprobe_json(video: Path) -> dict:
    """读取视频元数据（ffprobe JSON 原始输出）。"""
    p = run([FFPROBE, "-v", "error", "-show_format", "-show_streams",
             "-of", "json", video])
    if p.returncode != 0:
        raise RuntimeError(f"ffprobe 失败: {p.stderr.decode('utf-8', 'replace')[:500]}")
    return json.loads(p.stdout.decode("utf-8", "replace"))


def summarize_probe(raw: dict) -> dict:
    """从 ffprobe JSON 提炼关键字段。"""
    fmt = raw.get("format", {})
    info = {
        "duration_sec": round(float(fmt.get("duration", 0)), 3),
        "size_bytes": int(fmt.get("size", 0)),
        "format": fmt.get("format_name", ""),
        "bit_rate": int(fmt["bit_rate"]) if fmt.get("bit_rate", "").isdigit() else None,
    }
    for st in raw.get("streams", []):
        if st.get("codec_type") == "video" and "video" not in info:
            fr = st.get("avg_frame_rate", "0/1")
            try:
                num, den = fr.split("/")
                fps = float(num) / float(den) if float(den) else 0.0
            except Exception:
                fps = 0.0
            info["video"] = {
                "codec": st.get("codec_name"), "width": st.get("width"),
                "height": st.get("height"), "fps": round(fps, 3),
                "pix_fmt": st.get("pix_fmt"),
            }
        elif st.get("codec_type") == "audio" and "audio" not in info:
            info["audio"] = {
                "codec": st.get("codec_name"),
                "sample_rate": st.get("sample_rate"),
                "channels": st.get("channels"),
            }
    return info


SCENE_PTS_RE = re.compile(r"pts_time:([0-9]+\.?[0-9]*)")


def detect_scenes(video: Path, threshold: float = 0.3) -> list[float]:
    """ffmpeg 场景检测：返回镜头切换时间点列表（秒，升序）。

    软件解码整个视频，速度约为实时 5-20 倍；长视频耐心等待。
    """
    vf = f"select='gt(scene,{threshold})',showinfo"
    p = run([FFMPEG, "-hide_banner", "-nostats", "-i", video, "-an", "-sn",
             "-vf", vf, "-f", "null", "-"])
    if p.returncode != 0 and not SCENE_PTS_RE.search(p.stderr.decode("utf-8", "replace")):
        raise RuntimeError("场景检测失败: " + p.stderr.decode("utf-8", "replace")[-500:])
    times = [float(m) for m in SCENE_PTS_RE.findall(p.stderr.decode("utf-8", "replace"))]
    return sorted(set(times))


def fmt_ts(sec: float, ms: bool = False) -> str:
    """秒 -> HH:MM:SS(.mmm) 字符串。"""
    sec = max(0.0, float(sec))
    h, rem = divmod(int(sec), 3600)
    m, s = divmod(rem, 60)
    base = f"{h:02d}:{m:02d}:{s:02d}"
    if ms:
        return f"{base}.{int(round((sec - int(sec)) * 1000)):03d}"
    return base


def fmt_short(sec: float) -> str:
    """秒 -> MM:SS（超过 1 小时则 HH:MM:SS）。"""
    if sec >= 3600:
        return fmt_ts(sec)
    sec = int(sec)
    return f"{sec // 60:02d}:{sec % 60:02d}"


def run_path_check() -> None:
    """确保 ffmpeg/ffprobe 就位，缺失时给出明确指引。"""
    missing = [p for p in (FFMPEG, FFPROBE) if not p.exists()]
    if missing:
        raise RuntimeError("找不到工具: " + ", ".join(map(str, missing)) +
                           "；请检查 common.py 中的路径配置")


def default_outdir(video: Path) -> Path:
    return video.with_name(video.stem + "_dossier")
