# -*- coding: utf-8 -*-
"""运动视频分析：视觉运动强度（OpenCV 光流/帧差）+ 音频能量（librosa）双曲线。

对运动视频（比赛/动作片段）量化"哪里在动、哪里在喊"，为智能抽帧和事件分段提供依据。

用法:
  python motion_analyze.py <视频> [--out 目录] [--sample-fps 5] [--width 640]
产物（写入 --out，默认 <视频名>_dossier）:
  motion_audio.json   每采样点运动分数 + 每0.5s音频RMS/onset + 每秒聚合 + 峰值时刻
  curves.png          运动/音频双曲线叠加图（matplotlib；缺失则 PIL 降级绘制 curves_pil.png）
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from common import default_outdir, setup_stdout


def visual_motion(video: Path, width: int, sample_fps: float) -> tuple[list[dict], float]:
    """降采样光流：返回 [{t, flow, diff}] 列表与视频时长。"""
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise RuntimeError("无法打开视频")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total = cap.get(cv2.CAP_PROP_FRAME_COUNT)
    duration = total / fps if fps else 0.0
    step = max(1, int(round(fps / sample_fps)))
    prev_small = None
    samples: list[dict] = []
    idx = 0
    while True:
        ok = cap.grab()
        if not ok:
            break
        if idx % step == 0:
            ok, frame = cap.retrieve()
            if not ok:
                break
            h, w = frame.shape[:2]
            nh = int(h * width / w) // 2 * 2
            small = cv2.resize(frame, (width, nh), interpolation=cv2.INTER_AREA)
            gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
            gray = cv2.GaussianBlur(gray, (5, 5), 0)
            rec = {"t": round(idx / fps, 3), "flow": 0.0, "diff": 0.0}
            if prev_small is not None:
                flow = cv2.calcOpticalFlowFarneback(
                    prev_small, gray, None, 0.5, 3, 15, 3, 5, 1.2, 0)
                mag = cv2.cartToPolar(flow[..., 0], flow[..., 1])[0]
                rec["flow"] = round(float(mag.mean()), 3)
                d = cv2.absdiff(gray, prev_small)
                rec["diff"] = round(float(d.mean()), 3)
            samples.append(rec)
            prev_small = gray
        idx += 1
    cap.release()
    return samples, duration


def audio_energy(video: Path, out: Path, hop_len: int = 800) -> tuple[np.ndarray, np.ndarray, float]:
    """音频 RMS（每 hop=800 样本 @16k，聚合到 0.5s）与 onset 强度。

    librosa/soundfile 读不了 mp4 容器里的 AAC，先经 ffmpeg 抽 16k wav。
    """
    import librosa
    wav = out / "audio_16k_tmp.wav"
    from common import FFMPEG, run
    p = run([FFMPEG, "-y", "-v", "error", "-i", video, "-vn",
             "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", wav])
    if p.returncode != 0:
        raise RuntimeError("音频抽取失败: " + p.stderr.decode("utf-8", "replace")[:300])
    try:
        y, sr = librosa.load(str(wav), sr=16000, mono=True)
    finally:
        wav.unlink(missing_ok=True)
    rms = librosa.feature.rms(y=y, frame_length=1024, hop_length=hop_len)[0]
    # 聚合到 0.5s 粒度
    n_per = int(round(0.5 * sr / hop_len))
    n_bin = len(rms) // n_per
    rms05 = rms[: n_bin * n_per].reshape(n_bin, n_per).mean(axis=1)
    onset = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop_len)
    onset05 = onset[: n_bin * n_per].reshape(n_bin, n_per).mean(axis=1)
    return rms05, onset05, 0.5


def top_peaks(values: list[float], times: list[float], n: int = 6,
              min_gap: float = 5.0) -> list[float]:
    """取 Top-N 峰值时刻，相邻峰值间隔不小于 min_gap。"""
    order = sorted(range(len(values)), key=lambda i: values[i], reverse=True)
    picked: list[float] = []
    for i in order:
        t = times[i]
        if all(abs(t - p) >= min_gap for p in picked):
            picked.append(t)
        if len(picked) >= n:
            break
    return sorted(round(p, 2) for p in picked)


def normalize(vals: list[float]) -> list[float]:
    lo, hi = min(vals), max(vals)
    return [0.0] * len(vals) if hi - lo < 1e-9 else [(v - lo) / (hi - lo) for v in vals]


def draw_png(dest: Path, motion: list[float], audio: list[float],
             m_t: list[float], a_t: list[float], duration: float) -> None:
    """优先 matplotlib；缺库则 PIL 画简化版。"""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(12, 4), dpi=110)
        ax.plot(m_t, normalize(motion), color="#e0533d", lw=1.6, label="motion (optical flow)")
        ax.plot(a_t, normalize(audio), color="#3d7be0", lw=1.4, label="audio RMS")
        ax.set_xlim(0, duration)
        ax.set_ylim(0, 1.05)
        ax.set_xlabel("time (s)")
        ax.set_ylabel("normalized")
        ax.set_title(dest.stem)
        ax.grid(alpha=0.3)
        ax.legend(loc="upper right")
        fig.tight_layout()
        fig.savefig(dest)
        plt.close(fig)
        return
    except Exception:
        pass
    from PIL import Image, ImageDraw
    W, H = 1200, 320
    img = Image.new("RGB", (W, H), (250, 250, 250))
    dr = ImageDraw.Draw(img)
    for series, color in ((motion, (224, 83, 61)), (audio, (61, 123, 224))):
        ts = m_t if series is motion else a_t
        tmax = max(duration, 0.1)
        vmax = max(max(series), 1e-9)
        pts = [(8 + (t / tmax) * (W - 16), H - 20 - (v / vmax) * (H - 50))
               for t, v in zip(ts, series)]
        dr.line(pts, fill=color, width=2)
    dest_png = dest.with_name("curves_pil.png")
    img.save(dest_png)
    dest.write_bytes(dest_png.read_bytes())  # 统一输出 curves.png 名字
    dest_png.unlink()


def main() -> int:
    setup_stdout()
    ap = argparse.ArgumentParser()
    ap.add_argument("video", type=Path)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--sample-fps", type=float, default=5.0)
    ap.add_argument("--width", type=int, default=640)
    args = ap.parse_args()

    video = args.video.resolve()
    if not video.exists():
        print(f"[错误] 视频不存在: {video}")
        return 1
    out = (args.out or default_outdir(video)).resolve()
    out.mkdir(parents=True, exist_ok=True)

    print(f"[1/3] 视觉运动强度（光流, {args.width}px @ {args.sample_fps}fps）…")
    samples, duration = visual_motion(video, args.width, args.sample_fps)
    m_t = [s["t"] for s in samples]
    m_v = [s["flow"] for s in samples]
    print(f"      {len(samples)} 个采样点, 时长 {duration:.1f}s")

    print("[2/3] 音频能量与 onset …")
    rms05, onset05, hop_t = audio_energy(video, out)
    a_t = [round(i * hop_t, 2) for i in range(len(rms05))]
    a_v = [round(float(v), 5) for v in rms05]

    # 每秒聚合（运动均值 / 音频均值），便于报告引用
    sec_agg = []
    for sec in range(int(duration) + 1):
        mv = [s["flow"] for s in samples if sec <= s["t"] < sec + 1]
        av = [a_v[i] for i, t in enumerate(a_t) if sec <= t < sec + 1]
        sec_agg.append({"sec": sec,
                        "motion": round(sum(mv) / len(mv), 3) if mv else None,
                        "audio": round(sum(av) / len(av), 5) if av else None})

    print("[3/3] 峰值提取与绘图 …")
    m_peaks = top_peaks(m_v, m_t, n=6)
    a_peaks = top_peaks(a_v, a_t, n=6)
    data = {"video": str(video), "duration_sec": round(duration, 2),
            "sample_fps": args.sample_fps, "width": args.width,
            "motion_peaks_sec": m_peaks, "audio_peaks_sec": a_peaks,
            "samples": samples, "audio_05s": list(zip(a_t, a_v)),
            "per_second": sec_agg}
    (out / "motion_audio.json").write_text(
        json.dumps(data, ensure_ascii=False), encoding="utf-8")
    draw_png(out / "curves.png", m_v, a_v, m_t, a_t, duration)
    print(f"完成: 运动峰值 {m_peaks} | 音频峰值 {a_peaks}")
    print(f"  -> {out / 'motion_audio.json'}")
    print(f"  -> {out / 'curves.png'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
