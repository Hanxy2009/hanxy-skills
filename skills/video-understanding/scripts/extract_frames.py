# -*- coding: utf-8 -*-
"""步骤 3：关键帧提取 + 联系表（contact sheet）拼图。

两种模式:
  1) 默认: 按 probe.json 的场景切换点抽关键帧（稀疏时自动补均匀采样），
     缩放后用 PIL 烧录时间戳水印，再拼成 4x5 联系表大图（每张覆盖 20 个关键帧）。
  2) --at 00:01:23,00:45:00: 按时间戳回取全分辨率单帧（深挖用）。

用法:
  python extract_frames.py <视频> [--probe probe.json] [--out 目录]
      [--interval 30] [--max-frames 240] [--tile-cols 4] [--tile-rows 5]
      [--thumb-width 480] [--workers 4]
  python extract_frames.py <视频> --at "83,2700" [--out 目录]  # 秒或 HH:MM:SS
"""
from __future__ import annotations

import argparse
import concurrent.futures as futures
import json
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from common import FFMPEG, default_outdir, fmt_short, run, run_path_check, setup_stdout

MIN_GAP_SEC = 2.0  # 关键帧最小间隔，避免场景检测抖动产生重复帧


def parse_ts(text: str) -> float:
    """'83' 或 '01:23' 或 '00:01:23' -> 秒。"""
    parts = text.strip().split(":")
    if len(parts) > 3:
        raise ValueError(f"无法解析时间: {text}")
    nums = [float(p) for p in parts]
    return sum(v * 60 ** i for i, v in enumerate(reversed(nums)))


def load_font(size: int = 22) -> ImageFont.ImageFont:
    for name in ("arialbd.ttf", "arial.ttf", "segoeui.ttf"):
        try:
            return ImageFont.truetype(f"C:/Windows/Fonts/{name}", size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def build_keyframe_times(duration: float, scenes: list[float], interval: float,
                         max_frames: int) -> tuple[list[float], str]:
    """场景点为主、均匀采样补空隙，总量超限时自适应放大间隔。"""
    times = sorted(t for t in scenes if 0 <= t < duration)
    # 去抖：相邻 < MIN_GAP_SEC 的保留前者
    dedup: list[float] = []
    for t in times:
        if not dedup or t - dedup[-1] >= MIN_GAP_SEC:
            dedup.append(t)
    # 补空隙：任何相邻关键帧间隔 > interval 的中点插入（循环直到无大空隙）
    filled = list(dedup)
    if duration > 0:
        anchor = 0.0
        while True:
            prev = 0.0
            gaps: list[float] = []
            for t in filled + [duration]:
                if t - prev > interval:
                    gaps.append((prev + t) / 2)
                prev = t
            if not gaps:
                break
            filled = sorted(set(filled) | set(gaps))
    # 总量超限：均匀重采样
    mode = "scene+fill"
    if len(filled) > max_frames:
        step = duration / max_frames
        filled = [duration * (i + 0.5) / max_frames for i in range(max_frames)]
        mode = f"uniform({mode} 超限重采样, step={step:.0f}s)"
    return filled, mode


def grab_thumb(video: Path, t: float, dest: Path, width: int | None,
               font: ImageFont.ImageFont) -> None:
    """抽单帧缩略图并用 PIL 烧录 MM:SS 水印；width=None 保留全分辨率。"""
    vf = f"scale={width}:-2" if width else "null"
    p = run([FFMPEG, "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", video,
             "-frames:v", "1", "-vf", vf, "-q:v", "4", dest])
    if p.returncode != 0 or not dest.exists():
        raise RuntimeError(f"抽帧失败 @{t:.1f}s: "
                           + p.stderr.decode("utf-8", "replace")[:200])
    img = Image.open(dest).convert("RGB")
    draw = ImageDraw.Draw(img)
    label = fmt_short(t)
    box = draw.textbbox((0, 0), label, font=font)
    tw, th = box[2] - box[0], box[3] - box[1]
    x, y = 8, img.height - th - 16
    draw.rectangle([x - 4, y - 4, x + tw + 4, y + th + 4], fill=(0, 0, 0))
    draw.text((x, y), label, font=font, fill=(255, 255, 255))
    img.save(dest, quality=88)


def make_sheets(thumb_dir: Path, sheet_dir: Path, cols: int, rows: int) -> list[Path]:
    """PIL 拼联系表：按文件名序每 cols*rows 张拼一张，白底细边。"""
    thumbs = sorted(thumb_dir.glob("thumb_*.jpg"))
    if not thumbs:
        raise RuntimeError("没有缩略图可拼")
    sheet_dir.mkdir(exist_ok=True)
    sheets: list[Path] = []
    per = cols * rows
    for si in range(0, len(thumbs), per):
        batch = thumbs[si:si + per]
        w0, h0 = Image.open(batch[0]).size
        margin = 6
        sheet = Image.new("RGB", (cols * (w0 + margin) + margin,
                                  rows * (h0 + margin) + margin), (235, 235, 235))
        for i, tp in enumerate(batch):
            r, c = divmod(i, cols)
            sheet.paste(Image.open(tp), (margin + c * (w0 + margin),
                                         margin + r * (h0 + margin)))
        dest = sheet_dir / f"sheet_{len(sheets) + 1:02d}.jpg"
        sheet.save(dest, quality=85)
        sheets.append(dest)
    return sheets


def main() -> int:
    setup_stdout()
    ap = argparse.ArgumentParser()
    ap.add_argument("video", type=Path)
    ap.add_argument("--probe", type=Path, default=None, help="probe.json 路径")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--interval", type=float, default=30.0,
                    help="场景稀疏时的补采样最大间隔秒（默认 30）")
    ap.add_argument("--max-frames", type=int, default=240)
    ap.add_argument("--tile-cols", type=int, default=4)
    ap.add_argument("--tile-rows", type=int, default=5)
    ap.add_argument("--thumb-width", type=int, default=480)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--at", default=None,
                    help="按时间戳回取全分辨率帧，逗号分隔: '83,01:23,2700'")
    args = ap.parse_args()
    run_path_check()

    video = args.video.resolve()
    if not video.exists():
        print(f"[错误] 视频不存在: {video}")
        return 1
    out = (args.out or default_outdir(video)).resolve()

    # ---- 模式 2: 定点回取 ----
    if args.at:
        frames_dir = out / "frames_at"
        frames_dir.mkdir(parents=True, exist_ok=True)
        font = load_font(28)
        for expr in args.at.split(","):
            t = parse_ts(expr)
            dest = frames_dir / f"at_{fmt_short(t).replace(':', '-')}.jpg"
            grab_thumb(video, t, dest, None, font)  # 全分辨率
            print(f"回取 {fmt_short(t)} -> {dest}")
        return 0

    # ---- 模式 1: 关键帧 + 联系表 ----
    probe_path = args.probe or (out / "probe.json")
    duration, scenes = 0.0, []
    if probe_path.exists():
        data = json.loads(probe_path.read_text(encoding="utf-8"))
        duration, scenes = data.get("duration_sec", 0.0), data.get("scene_times", [])
    if duration <= 0:
        print("[错误] 缺少有效 probe.json（先跑 probe_video.py）")
        return 1

    t0 = time.time()
    times, mode = build_keyframe_times(duration, scenes, args.interval, args.max_frames)
    thumb_dir = out / "thumbs"
    thumb_dir.mkdir(parents=True, exist_ok=True)
    font = load_font(22)
    print(f"计划抽帧 {len(times)} 个（{mode}）…")
    jobs = [(t, thumb_dir / f"thumb_{i + 1:04d}.jpg") for i, t in enumerate(times)]
    with futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = [ex.submit(grab_thumb, video, t, dest, args.thumb_width, font)
                for t, dest in jobs]
        for n, f in enumerate(futures.as_completed(futs), 1):
            f.result()  # 失败直接抛
            if n % 40 == 0 or n == len(futs):
                print(f"  抽帧 {n}/{len(futs)}")

    sheets = make_sheets(thumb_dir, out / "sheets", args.tile_cols, args.tile_rows)
    (out / "frames_index.json").write_text(json.dumps(
        {"mode": mode, "keyframe_times": [round(t, 2) for t in times],
         "sheets": [s.name for s in sheets],
         "tile": [args.tile_cols, args.tile_rows]}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    print(f"完成: {len(times)} 帧 -> {len(sheets)} 张联系表 "
          f"(每张 {args.tile_cols}x{args.tile_rows})，耗时 {time.time() - t0:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
