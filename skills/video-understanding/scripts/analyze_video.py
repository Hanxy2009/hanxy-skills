# -*- coding: utf-8 -*-
"""一键编排：probe -> transcribe -> extract_frames -> build_dossier。

用法（用 ai-main 的 Python 运行）:
  <work-drive>:/AI/Environment/miniconda3/envs/ai-main/python.exe analyze_video.py <视频> [选项]
      [--out 目录] [--model small] [--language auto] [--chunk-sec 120]
      [--interval 30] [--max-frames 240] [--skip-transcribe] [--keep-wav]

产物（默认 <视频名>_dossier/ 目录）:
  probe.json  transcript.json/.srt  thumbs/  sheets/  frames_index.json  dossier.md

单实例锁: 以输出目录为键加锁（<out>/.analyze.lock），同一输出目录不允许并发分析，
防止重复启动的多条管线并发写同一目录（实测后果：CPU 100%、输出互相覆盖损坏）。
锁内记录持有者 PID；进程被强杀后留下过期锁，下次启动会自动清除。
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

from common import default_outdir, setup_stdout

HERE = Path(__file__).resolve().parent


class DirLock:
    """基于锁文件的单实例锁。锁文件内容 = 持有者 PID。"""

    def __init__(self, path: Path):
        self.path = path
        self.acquired = False

    def acquire(self) -> bool:
        if self.path.exists():
            try:
                pid = int(self.path.read_text().strip() or "0")
            except ValueError:
                pid = 0
            alive = False
            if pid > 0:
                try:
                    os.kill(pid, 0)  # 只探测不发送信号
                    alive = True
                except OSError:
                    alive = False
            if alive:
                return False
            print(f"[锁] 清除过期锁（持有者 pid={pid} 已不存在）")
            self.path.unlink(missing_ok=True)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(str(os.getpid()))
        self.acquired = True
        return True

    def release(self) -> None:
        if self.acquired:
            self.path.unlink(missing_ok=True)
            self.acquired = False


def run_step(script: str, video: Path, extra: list[str]) -> None:
    t0 = time.time()
    print(f"\n===== {script} =====")
    p = subprocess.run([sys.executable, str(HERE / script), str(video), *extra])
    if p.returncode != 0:
        raise SystemExit(f"[中止] {script} 退出码 {p.returncode}（耗时 {time.time() - t0:.0f}s）")
    print(f"----- {script} 完成（{time.time() - t0:.0f}s）-----")


def main() -> int:
    setup_stdout()
    ap = argparse.ArgumentParser()
    ap.add_argument("video", type=Path)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--model", default="small")
    ap.add_argument("--language", default="auto")
    ap.add_argument("--chunk-sec", type=float, default=120.0)
    ap.add_argument("--interval", type=float, default=30.0)
    ap.add_argument("--max-frames", type=int, default=240)
    ap.add_argument("--scene-threshold", type=float, default=0.3)
    ap.add_argument("--keep-wav", action="store_true")
    ap.add_argument("--skip-transcribe", action="store_true",
                    help="无音轨或已有转写时跳过步骤 2")
    args = ap.parse_args()

    video = args.video.resolve()
    if not video.exists():
        print(f"[错误] 视频不存在: {video}")
        return 1
    out = (args.out or default_outdir(video)).resolve()
    out_arg = ["--out", str(out)]

    lock = DirLock(out / ".analyze.lock")
    if not lock.acquire():
        try:
            holder = int((out / ".analyze.lock").read_text().strip())
        except (ValueError, OSError):
            holder = 0
        print(f"[中止] 输出目录已在分析中（锁持有者 pid={holder}）：{out}")
        print("       同一输出目录禁止并发分析；若确认没有在跑，请删除锁文件后重试：")
        print(f"       rm \"{out / '.analyze.lock'}\"")
        return 2
    try:
        return _run_pipeline(video, out, out_arg, args, t0=time.time())
    finally:
        lock.release()


def _run_pipeline(video: Path, out: Path, out_arg: list[str], args, t0: float) -> int:
    run_step("probe_video.py", video,
             out_arg + ["--scene-threshold", str(args.scene_threshold)])
    if not args.skip_transcribe:
        run_step("transcribe.py", video,
                 out_arg + ["--model", args.model, "--language", args.language]
                 + (["--keep-wav"] if args.keep_wav else []))
    run_step("extract_frames.py", video,
             out_arg + ["--interval", str(args.interval),
                        "--max-frames", str(args.max_frames)])
    run_step("build_dossier.py", video, out_arg + ["--chunk-sec", str(args.chunk_sec)])

    print(f"\n✅ 全链路完成，总耗时 {time.time() - t0:.0f}s")
    print(f"   视频档案: {out / 'dossier.md'}  <- agent 从这里开始阅读")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
