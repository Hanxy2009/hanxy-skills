# -*- coding: utf-8 -*-
"""步骤 2：音频提取 + faster-whisper 转写，产出 transcript.json / transcript.srt。

用法:
  python transcribe.py <视频路径> [--out 目录] [--model small] [--language auto]
                       [--device cuda] [--beam 1]

模型缓存: I:\\AI\\files\\whisper-models（已含 small；medium/large-v3 首次运行自动下载，
走 HF_ENDPOINT=https://hf-mirror.com 镜像）。
FunASR 中文高精度路径见 SKILL.md（funasr 包未随本链路安装，--engine funasr 为预留桩）。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from common import (FFMPEG, FUNASR_MODEL_ROOT, WHISPER_LIBS, WHISPER_MODEL_ROOT,
                    default_outdir, fmt_ts, run, run_path_check, setup_stdout)


def extract_audio(video: Path, wav: Path) -> None:
    """16kHz 单声道 wav（whisper 标准输入）。"""
    p = run([FFMPEG, "-y", "-v", "error", "-i", video, "-vn", "-ac", "1",
             "-ar", "16000", "-c:a", "pcm_s16le", wav])
    if p.returncode != 0:
        raise RuntimeError("音频提取失败: " + p.stderr.decode("utf-8", "replace")[:400])


def write_srt(segments: list[dict], dest: Path) -> None:
    def block(i: int, s: dict) -> str:
        t0 = fmt_ts(s["start"], ms=True).replace(".", ",")
        t1 = fmt_ts(s["end"], ms=True).replace(".", ",")
        return f"{i}\n{t0} --> {t1}\n{s['text'].strip()}\n"

    dest.write_text("\n".join(block(i + 1, s) for i, s in enumerate(segments)),
                    encoding="utf-8")


def main() -> int:
    setup_stdout()
    ap = argparse.ArgumentParser()
    ap.add_argument("video", type=Path)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--model", default="small",
                    help="tiny/base/small/medium/large-v3（默认 small）")
    ap.add_argument("--language", default="auto", help="auto/zh/en/…（默认自动检测）")
    ap.add_argument("--device", default="cuda", choices=["cuda", "cpu"])
    ap.add_argument("--beam", type=int, default=1, help="beam 大小（1=贪心最快）")
    ap.add_argument("--engine", default="whisper", choices=["whisper", "funasr"])
    ap.add_argument("--initial-prompt", default="以下是普通话的简体中文内容。",
                    help="解码偏置；设为 none 则不传。默认偏置简体中文输出")
    ap.add_argument("--keep-wav", action="store_true", help="保留中间 wav")
    args = ap.parse_args()
    run_path_check()

    if args.engine == "funasr":
        print(f"[未启用] FunASR 引擎为预留桩：模型已在 {FUNASR_MODEL_ROOT}"
              "（paraformer-large/fsmn-vad/ct-punc），但需安装 funasr 包后补全适配。"
              "当前请用默认 whisper 引擎。")
        return 2

    video = args.video.resolve()
    if not video.exists():
        print(f"[错误] 视频不存在: {video}")
        return 1
    out = (args.out or default_outdir(video)).resolve()
    out.mkdir(parents=True, exist_ok=True)

    t0 = time.time()
    wav = out / "audio_16k.wav"
    print(f"[1/2] 提取音频 -> {wav.name}")
    extract_audio(video, wav)

    print(f"[2/2] faster-whisper({args.model}, {args.device}, beam={args.beam}) 转写中…")
    sys.path.insert(0, str(WHISPER_LIBS))
    from faster_whisper import WhisperModel  # noqa: E402  (延迟导入)

    model = WhisperModel(args.model, download_root=str(WHISPER_MODEL_ROOT),
                         device=args.device,
                         compute_type="float16" if args.device == "cuda" else "int8")
    segments_iter, info = model.transcribe(
        str(wav),
        beam_size=args.beam,
        language=None if args.language == "auto" else args.language,
        initial_prompt=None if args.initial_prompt.lower() == "none" else args.initial_prompt,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 500},
    )

    segments: list[dict] = []
    last_mark = time.time()
    for seg in segments_iter:  # 生成器边转边收，可打印进度
        segments.append({"start": round(seg.start, 3), "end": round(seg.end, 3),
                         "text": seg.text.strip()})
        if time.time() - last_mark > 30:
            last_mark = time.time()
            print(f"  进度 ~{fmt_ts(seg.end)} / {fmt_ts(info.duration)}")

    (out / "transcript.json").write_text(
        json.dumps({"language": info.language,
                    "language_probability": round(info.language_probability, 3),
                    "duration_sec": info.duration,
                    "model": args.model, "device": args.device,
                    "segments": segments},
                   ensure_ascii=False, indent=1),
        encoding="utf-8")
    write_srt(segments, out / "transcript.srt")
    if not args.keep_wav:
        wav.unlink(missing_ok=True)

    dt = time.time() - t0
    n_chars = sum(len(s["text"]) for s in segments)
    print(f"完成: 语言={info.language}({info.language_probability:.0%}), "
          f"{len(segments)} 段 {n_chars} 字, 音频 {info.duration:.0f}s / "
          f"实际 {dt:.0f}s = {info.duration / max(dt, 0.1):.1f}x 实时")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
