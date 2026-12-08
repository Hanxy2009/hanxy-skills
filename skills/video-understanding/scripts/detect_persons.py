# -*- coding: utf-8 -*-
"""人体检测层：transformers 检测模型（RT-DETR → YOLOS 降级链）统计每帧人数/位置。

用途：运动视频理解中量化"多少人、在哪、密度变化"，与光流运动曲线互证。
模型权重从 HF_ENDPOINT（默认 hf-mirror）下载到本地缓存；视频数据不出本机。

用法:
  python detect_persons.py <视频> [--out 目录] [--sample-fps 5] [--width 640]
      [--model rtdetr] [--conf 0.5]
产物: persons.json（每帧人数/框中心/宽度占比 + 每秒聚合 + sports ball 信号）
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from common import default_outdir, setup_stdout

PERSON_IDS = {0}          # COCO: person
BALL_IDS = {32}           # COCO: sports ball
MODELS = {
    "rtdetr": ("PekingU/rtdetr_r50vd", "image_detection"),
    "yolos": ("hustvl/yolos-tiny", "image_detection"),
}


def sample_frames(video: Path, width: int, sample_fps: float):
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise RuntimeError("无法打开视频")
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    step = max(1, int(round(fps / sample_fps)))
    frames, idx = [], 0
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
            frames.append((idx / fps, cv2.cvtColor(small, cv2.COLOR_BGR2RGB)))
        idx += 1
    cap.release()
    return frames


def main() -> int:
    setup_stdout()
    ap = argparse.ArgumentParser()
    ap.add_argument("video", type=Path)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--sample-fps", type=float, default=5.0)
    ap.add_argument("--width", type=int, default=640)
    ap.add_argument("--model", default="rtdetr", choices=list(MODELS))
    ap.add_argument("--conf", type=float, default=0.5)
    args = ap.parse_args()

    video = args.video.resolve()
    if not video.exists():
        print(f"[错误] 视频不存在: {video}")
        return 1
    out = (args.out or default_outdir(video)).resolve()
    out.mkdir(parents=True, exist_ok=True)

    import torch
    from transformers import AutoImageProcessor, AutoModelForObjectDetection
    from PIL import Image

    name, _ = MODELS[args.model]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"[1/3] 加载 {name}（{device}，权重走 HF_ENDPOINT 镜像）…")
    try:
        processor = AutoImageProcessor.from_pretrained(name)
        model = AutoModelForObjectDetection.from_pretrained(name).to(device).eval()
    except Exception as e:
        if args.model == "rtdetr":
            print(f"[降级] RT-DETR 加载失败（{e}），改用 yolos-tiny 重试…")
            args.model = "yolos"
            name = MODELS["yolos"][0]
            processor = AutoImageProcessor.from_pretrained(name)
            model = AutoModelForObjectDetection.from_pretrained(name).to(device).eval()
        else:
            raise
    id2label = model.config.id2label

    print(f"[2/3] 抽帧并推理（{args.sample_fps}fps @ {args.width}px）…")
    frames = sample_frames(video, args.width, args.sample_fps)
    records = []
    with torch.no_grad():
        for t, rgb in frames:
            pil = Image.fromarray(rgb)
            inputs = processor(images=pil, return_tensors="pt").to(device)
            outputs = model(**inputs)
            target = torch.tensor([pil.size[::-1]], device=device)
            results = processor.post_process_object_detection(
                outputs, threshold=args.conf, target_sizes=target)[0]
            persons, balls = [], 0
            for score, label, box in zip(results["scores"].tolist(),
                                         results["labels"].tolist(),
                                         results["boxes"].tolist()):
                if label in PERSON_IDS:
                    x0, y0, x1, y1 = box
                    persons.append({
                        "score": round(score, 3),
                        "cx": round((x0 + x1) / 2 / pil.width, 3),   # 归一化中心
                        "cy": round((y0 + y1) / 2 / pil.height, 3),
                        "wh": round((x1 - x0) / pil.width, 3)})      # 宽度占比≈距离感
                elif label in BALL_IDS:
                    balls += 1
            records.append({"t": round(t, 2), "persons": persons, "balls": balls})

    print("[3/3] 聚合与落盘 …")
    dur = records[-1]["t"] if records else 0
    per_sec = []
    for sec in range(int(dur) + 1):
        rs = [r for r in records if sec <= r["t"] < sec + 1]
        if rs:
            counts = [len(r["persons"]) for r in rs]
            cxs = [p["cx"] for r in rs for p in r["persons"]]
            per_sec.append({
                "sec": sec,
                "persons_avg": round(sum(counts) / len(counts), 1),
                "persons_max": max(counts),
                "cx_mean": round(sum(cxs) / len(cxs), 3) if cxs else None,
                "balls": sum(r["balls"] for r in rs)})

    data = {"video": str(video), "model": name, "conf": args.conf,
            "sample_fps": args.sample_fps, "duration_sec": round(dur, 2),
            "labels_note": "cx/cy=归一化框中心, wh=框宽占比(小=远)",
            "per_second": per_sec, "frames": records}
    (out / "persons.json").write_text(json.dumps(data, ensure_ascii=False),
                                      encoding="utf-8")
    counts = [len(r["persons"]) for r in records]
    ball_secs = [p["sec"] for p in per_sec if p["balls"] > 0]
    print(f"完成: {len(records)} 帧, 人数均值 {sum(counts)/max(len(counts),1):.1f} "
          f"/ 峰值 {max(counts) if counts else 0}, 检到球的秒段 {ball_secs[:8]}"
          f"{'…' if len(ball_secs) > 8 else ''}")
    print(f"  -> {out / 'persons.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
