# -*- coding: utf-8 -*-
"""步骤 4：汇总生成「视频档案」dossier.md，供 agent 阅读理解视频。

用法:
  python build_dossier.py <视频路径> [--out 目录] [--chunk-sec 120]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from common import default_outdir, fmt_short, fmt_ts, setup_stdout


def human_size(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f}{unit}" if unit != "B" else f"{n}B"
        n /= 1024
    return f"{n:.1f}GB"


def build_md(video: Path, out: Path, chunk_sec: float) -> str:
    probe = json.loads((out / "probe.json").read_text(encoding="utf-8"))
    tdata = None
    if (out / "transcript.json").exists():
        tdata = json.loads((out / "transcript.json").read_text(encoding="utf-8"))
    fdata = None
    if (out / "frames_index.json").exists():
        fdata = json.loads((out / "frames_index.json").read_text(encoding="utf-8"))

    dur = probe.get("duration_sec", 0)
    v = probe.get("video", {})
    a = probe.get("audio")
    audio_desc = "无" if not a else (
        "{codec} {rate}Hz {ch}ch".format(codec=a.get("codec"),
                                         rate=a.get("sample_rate"),
                                         ch=a.get("channels")))
    lines: list[str] = []
    ap = lines.append

    ap(f"# 视频档案：{video.name}\n")
    ap("## 基本信息\n")
    ap(f"| 属性 | 值 |\n|---|---|")
    ap(f"| 时长 | {fmt_ts(dur)}（{dur / 60:.1f} 分钟） |")
    ap(f"| 分辨率 | {v.get('width')}x{v.get('height')} @ {v.get('fps')}fps ({v.get('codec')}) |")
    ap(f"| 音轨 | {audio_desc} |")
    ap(f"| 文件大小 | {human_size(probe.get('size_bytes', 0))} |")
    if tdata:
        ap(f"| 语音语言 | {tdata.get('language')}（置信度 {tdata.get('language_probability', 0):.0%}） |")
    ap(f"| 场景切换 | {probe.get('scene_count', 0)} 个 |")

    if fdata:
        sheets = fdata.get("sheets", [])
        cols, rows = fdata.get("tile", [4, 5])
        per = cols * rows
        step = dur / max(len(fdata.get("keyframe_times", [1])), 1)
        ap("\n## 视觉概览（联系表）\n")
        ap(f"共 {len(sheets)} 张，每张 {cols}x{rows} 格、覆盖约 {fmt_short(per * step)}；"
           "每格左下角为该帧时间戳。阅读顺序从左到右、从上到下。\n")
        for i, s in enumerate(sheets):
            cover0 = i * per * step
            cover1 = min(dur, (i + 1) * per * step)
            ap(f"![{s}](sheets/{s})  <!-- 覆盖 {fmt_short(cover0)} - {fmt_short(cover1)} -->")

    if tdata and tdata.get("segments"):
        segs = tdata["segments"]
        n_chunks = max(1, int(dur // chunk_sec) + (1 if dur % chunk_sec else 0))
        ap(f"\n## 转写全文（{tdata.get('language')}，按 ~{int(chunk_sec / 60)} 分钟分块）\n")
        for ci in range(n_chunks):
            lo, hi = ci * chunk_sec, (ci + 1) * chunk_sec
            rows_ = [s for s in segs if s["end"] > lo and s["start"] < hi]
            if not rows_:
                continue
            ap(f"### [{fmt_short(lo)} – {fmt_short(min(hi, dur))}]")
            for s in rows_:
                ap(f"- [{fmt_short(s['start'])}] {s['text']}")
            ap("")
    elif not a:
        ap("\n## 转写\n\n（该视频无音轨）\n")
    else:
        ap("\n## 转写\n\n（未转写：先运行 transcribe.py）\n")

    scenes = probe.get("scene_times", [])
    if scenes:
        ap("\n## 场景切换点\n")
        ap(", ".join(fmt_short(t) for t in scenes))

    ap("\n## 深挖方法（agent 用）\n")
    ap("需要看某时刻的高清画面时：")
    ap("```")
    ap(f"python extract_frames.py \"{video}\" --at \"83,2700\" --out \"{out}\"")
    ap("```")
    ap("输出在 `frames_at/at_HH-MM-SS.jpg`（全分辨率带时间戳）。")
    ap("配合转写时间戳定位：先在上方转写块找到目标内容的大致时间，再回取该时刻帧。")
    return "\n".join(lines) + "\n"


def main() -> int:
    setup_stdout()
    ap = argparse.ArgumentParser()
    ap.add_argument("video", type=Path)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--chunk-sec", type=float, default=120.0)
    args = ap.parse_args()

    video = args.video.resolve()
    out = (args.out or default_outdir(video)).resolve()
    if not (out / "probe.json").exists():
        print(f"[错误] {out} 下没有 probe.json，先运行 probe_video.py")
        return 1
    dest = out / "dossier.md"
    dest.write_text(build_md(video, out, args.chunk_sec), encoding="utf-8")
    print(f"完成 -> {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
