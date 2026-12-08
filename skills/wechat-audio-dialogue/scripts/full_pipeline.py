#!/usr/bin/env python3
"""
完整流水线：微信公众号文章 → 下载 mp3 → 语音转写 → 多人物对话 docx

用法:
    python full_pipeline.py <微信文章URL> [输出目录] [--model small] [--language en]
"""

import os
import sys
import argparse
import json

# 把 scripts 目录加入 path
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

from wechat_audio_dl import fetch_page, extract_audio_info, download_mp3
from audio_transcribe import transcribe
from dialogue_docx import auto_assign_speakers, generate_docx


def run_pipeline(url: str, output_dir: str, model_size: str = "small",
                 language: str = None):
    """执行完整流水线"""

    os.makedirs(output_dir, exist_ok=True)

    print("=" * 60)
    print("  步骤 1/3: 抓取页面并下载音频")
    print("=" * 60)

    html = fetch_page(url)
    print(f"页面大小: {len(html)} bytes")

    audios = extract_audio_info(html)
    if not audios:
        print("错误: 未找到音频")
        sys.exit(1)

    print(f"找到 {len(audios)} 个音频")
    audio_path = None

    for i, a in enumerate(audios):
        print(f"  [{i+1}] {a['name']}")
        output_path = os.path.join(output_dir, f"{a['name']}.mp3")
        if download_mp3(a["fileid"], output_path):
            if audio_path is None:
                audio_path = output_path

    if not audio_path:
        print("错误: 音频下载失败")
        sys.exit(1)

    print(f"\n使用音频: {audio_path}")

    # ===== 步骤 2: 转写 =====
    print("\n" + "=" * 60)
    print("  步骤 2/3: 语音转写 (faster-whisper)")
    print("=" * 60)

    result = transcribe(
        audio_path=audio_path,
        output_dir=output_dir,
        model_size=model_size,
        language=language,
    )

    json_path = os.path.join(
        output_dir,
        f"{os.path.splitext(os.path.basename(audio_path))[0]}_raw.json"
    )

    # ===== 步骤 3: 生成对话 docx =====
    print("\n" + "=" * 60)
    print("  步骤 3/3: 生成多人物对话稿")
    print("=" * 60)

    base_name = os.path.splitext(os.path.basename(audio_path))[0]
    docx_path = os.path.join(output_dir, f"{base_name}_对话稿.docx")

    dialogue = auto_assign_speakers(
        result["segments"],
        result.get("language", "en")
    )

    # 音频信息
    info = {
        "音频来源": "微信公众号文章",
        "音频时长": f"约 {int(result['duration'] // 60)} 分 {int(result['duration'] % 60)} 秒",
        "对话语言": result.get("language", "未知"),
        "参与人物": "、".join(set(d["speaker"] for d in dialogue)),
    }

    # 从页面提取标题
    title = base_name
    subtitle = ""
    import re
    title_match = re.search(r'<title>([^<]+)</title>', html)
    if title_match:
        subtitle = title_match.group(1).strip()

    generate_docx(
        dialogue=dialogue,
        output_path=docx_path,
        title=title,
        subtitle=subtitle,
        info=info,
    )

    # ===== 总结 =====
    print("\n" + "=" * 60)
    print("  全部完成！")
    print("=" * 60)
    print(f"  音频文件: {audio_path}")
    print(f"  转写文本: {json_path}")
    print(f"  对话稿:   {docx_path}")
    print(f"  对话轮次: {len(dialogue)}")


def main():
    parser = argparse.ArgumentParser(
        description="微信公众号音频转对话稿完整流水线"
    )
    parser.add_argument("url", help="微信公众号文章 URL")
    parser.add_argument("output_dir", nargs="?", default=r"i:\AI\files",
                        help="输出目录 (默认: i:\\AI\\files)")
    parser.add_argument("--model", default="small",
                        choices=["tiny", "base", "small", "medium", "large-v3"],
                        help="Whisper 模型大小 (默认: small)")
    parser.add_argument("--language", default=None,
                        help="音频语言 (en/zh/ja 等，默认自动检测)")

    args = parser.parse_args()
    run_pipeline(args.url, args.output_dir, args.model, args.language)


if __name__ == "__main__":
    main()
