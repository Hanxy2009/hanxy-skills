# -*- coding: utf-8 -*-
"""步骤 1：探测视频元数据 + 场景检测，产出 probe.json。

用法:
  python probe_video.py <视频路径> [--out 输出目录] [--scene-threshold 0.3]
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from common import (default_outdir, detect_scenes, ffprobe_json, run_path_check,
                    setup_stdout, summarize_probe)


def main() -> int:
    setup_stdout()
    ap = argparse.ArgumentParser()
    ap.add_argument("video", type=Path)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--scene-threshold", type=float, default=0.3,
                    help="场景切换阈值 0~1，越低越敏感（默认 0.3）")
    args = ap.parse_args()
    run_path_check()

    video = args.video.resolve()
    if not video.exists():
        print(f"[错误] 视频不存在: {video}")
        return 1
    out = (args.out or default_outdir(video)).resolve()
    out.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    raw = ffprobe_json(video)
    info = summarize_probe(raw)
    print(f"[1/2] 元数据: {info['duration_sec']:.1f}s, "
          f"{info.get('video', {}).get('width')}x{info.get('video', {}).get('height')}, "
          f"音轨={'有' if 'audio' in info else '无'}")

    if "audio" not in info:
        print("[警告] 该视频没有音轨，转写步骤将无内容可转")

    print(f"[2/2] 场景检测（阈值 {args.scene_threshold}）…")
    try:
        scenes = detect_scenes(video, args.scene_threshold)
    except RuntimeError as e:
        print(f"[警告] {e}；继续（extract_frames 会退回均匀抽帧）")
        scenes = []
    info["scene_times"] = scenes
    info["scene_count"] = len(scenes)
    info["video_path"] = str(video)

    dest = out / "probe.json"
    dest.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"完成: 场景切换 {len(scenes)} 个，耗时 {time.time() - t0:.1f}s -> {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
