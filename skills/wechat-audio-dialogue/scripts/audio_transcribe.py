#!/usr/bin/env python3
"""
使用 faster-whisper 进行音频转写（本地离线）。

用法:
    python audio_transcribe.py <音频路径> [输出目录] [--model small] [--language en]

输出:
    - <name>_raw.txt   带时间戳的逐句文本
    - <name>_raw.json  结构化 JSON（含语言、时长、分段信息）
"""

import os
import sys
import json
import argparse

# === 国内 HuggingFace 镜像（解决中国大陆网络问题） ===
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

# === 模型缓存目录（放到 i 盘，避免占用系统盘） ===
DEFAULT_MODEL_DIR = r"i:\AI\files\whisper-models"
os.environ.setdefault("HF_HOME", DEFAULT_MODEL_DIR)


def transcribe(audio_path: str, output_dir: str, model_size: str = "small",
               language: str = None, model_dir: str = None) -> dict:
    """
    转写音频文件。

    返回: {
        "audio_path": ...,
        "language": ...,
        "language_probability": ...,
        "duration": ...,
        "segments": [{"id":, "start":, "end":, "text":}, ...],
    }
    """
    from faster_whisper import WhisperModel

    if model_dir is None:
        model_dir = os.environ.get("HF_HOME", DEFAULT_MODEL_DIR)

    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(model_dir, exist_ok=True)

    print(f"加载模型: {model_size} (缓存目录: {model_dir})")
    model = WhisperModel(
        model_size,
        device="cpu",
        compute_type="int8",
        download_root=model_dir,
    )

    print(f"正在转写: {audio_path}")
    print(f"语言: {language or '自动检测'}")

    segments, info = model.transcribe(
        audio_path,
        beam_size=5,
        vad_filter=True,
        vad_parameters=dict(min_silence_duration_ms=500),
        word_timestamps=False,
        language=language,
    )

    print(f"检测到语言: {info.language} (概率={info.language_probability:.2f})")
    print(f"音频时长: {info.duration:.1f}s ({info.duration/60:.1f}min)")
    print("-" * 60)

    seg_list = []
    full_text_lines = []

    for i, seg in enumerate(segments):
        seg_dict = {
            "id": i,
            "start": round(seg.start, 2),
            "end": round(seg.end, 2),
            "text": seg.text.strip(),
        }
        seg_list.append(seg_dict)
        line = f"[{seg.start:6.2f} - {seg.end:6.2f}]  {seg.text.strip()}"
        full_text_lines.append(line)
        print(line)

    # 生成输出文件名
    base_name = os.path.splitext(os.path.basename(audio_path))[0]
    txt_path = os.path.join(output_dir, f"{base_name}_raw.txt")
    json_path = os.path.join(output_dir, f"{base_name}_raw.json")

    # 保存 txt
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(full_text_lines))

    # 保存 json
    result = {
        "audio_path": audio_path,
        "language": info.language,
        "language_probability": info.language_probability,
        "duration": info.duration,
        "segments": seg_list,
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print("-" * 60)
    print(f"转写完成！共 {len(seg_list)} 段")
    print(f"  TXT:  {txt_path}")
    print(f"  JSON: {json_path}")

    return result


def main():
    parser = argparse.ArgumentParser(description="音频转写工具 (faster-whisper)")
    parser.add_argument("audio", help="音频文件路径 (mp3/wav/m4a 等)")
    parser.add_argument("output_dir", nargs="?", default=os.getcwd(),
                        help="输出目录 (默认: 当前目录)")
    parser.add_argument("--model", default="small",
                        choices=["tiny", "base", "small", "medium", "large-v3"],
                        help="Whisper 模型大小 (默认: small)")
    parser.add_argument("--language", default=None,
                        help="音频语言代码 (en/zh/ja 等，默认自动检测)")
    parser.add_argument("--model-dir", default=None,
                        help=f"模型缓存目录 (默认: {DEFAULT_MODEL_DIR})")

    args = parser.parse_args()

    if not os.path.isfile(args.audio):
        print(f"错误: 音频文件不存在: {args.audio}")
        sys.exit(1)

    transcribe(
        audio_path=args.audio,
        output_dir=args.output_dir,
        model_size=args.model,
        language=args.language,
        model_dir=args.model_dir,
    )


if __name__ == "__main__":
    main()
