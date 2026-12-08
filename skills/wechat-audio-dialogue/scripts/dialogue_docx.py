#!/usr/bin/env python3
"""
将音频转写结果生成多人物对话格式的 Word (docx) 文档。

用法:
    python dialogue_docx.py <转写JSON路径> <输出DOCX路径> [--mode auto|manual]

说明:
    - auto 模式: 自动根据"问句/答句"模式分配说话人（适合访谈类节目）
    - manual 模式: 需要提供说话人映射文件 (JSON)
"""

import os
import sys
import json
import argparse
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH


def load_transcript(json_path: str) -> dict:
    """加载转写 JSON"""
    with open(json_path, "r", encoding="utf-8") as f:
        return json.load(f)


def auto_assign_speakers(segments: list, language: str = "en") -> list:
    """
    自动分配说话人（适用于访谈/对话类节目）。

    策略:
    - 问句 → 主持人/采访者 (Speaker A)
    - 答句 → 嘉宾 (Speaker B, Speaker C, ...)
    - 连续同类型句子合并为同一说话人

    注意: 这是启发式分配，可能不准确，建议人工校对。
    """
    dialogue = []
    current_speaker = None
    current_text = []

    # 简单的问句判断
    def is_question(text: str) -> bool:
        if "?" in text:
            return True
        # 英语常见提问开头
        text_lower = text.lower().strip()
        question_starts = [
            "do ", "does ", "did ", "is ", "are ", "was ", "were ",
            "have ", "has ", "had ", "can ", "could ", "will ",
            "would ", "shall ", "should ", "may ", "might ", "must ",
            "what ", "when ", "where ", "who ", "whom ", "whose ",
            "which ", "why ", "how ",
        ]
        for start in question_starts:
            if text_lower.startswith(start):
                return True
        return False

    # 记录嘉宾索引（用于多嘉宾区分）
    guest_index = 0
    last_was_question = False

    for seg in segments:
        text = seg["text"].strip()
        is_q = is_question(text)

        if is_q:
            speaker = "主持人"
            last_was_question = True
        else:
            # 答句：如果上一句是问题，切换到下一个嘉宾（简化：只有两个嘉宾轮换）
            if last_was_question:
                guest_index = (guest_index + 1) % 2
                last_was_question = False
            speaker = f"嘉宾{chr(65 + guest_index)}"  # 嘉宾A, 嘉宾B

        if speaker == current_speaker:
            current_text.append(text)
        else:
            if current_speaker is not None:
                dialogue.append({
                    "speaker": current_speaker,
                    "text": " ".join(current_text)
                })
            current_speaker = speaker
            current_text = [text]

    if current_speaker is not None:
        dialogue.append({
            "speaker": current_speaker,
            "text": " ".join(current_text)
        })

    return dialogue


def manual_assign_speakers(segments: list, speaker_map: dict) -> list:
    """
    根据手动映射分配说话人。

    speaker_map: {segment_id: speaker_name}
    """
    dialogue = []
    current_speaker = None
    current_text = []

    for i, seg in enumerate(segments):
        speaker = speaker_map.get(str(i), f"未知{i}")
        text = seg["text"].strip()

        if speaker == current_speaker:
            current_text.append(text)
        else:
            if current_speaker is not None:
                dialogue.append({
                    "speaker": current_speaker,
                    "text": " ".join(current_text)
                })
            current_speaker = speaker
            current_text = [text]

    if current_speaker is not None:
        dialogue.append({
            "speaker": current_speaker,
            "text": " ".join(current_text)
        })

    return dialogue


def generate_docx(dialogue: list, output_path: str,
                  title: str = "音频对话稿",
                  subtitle: str = "",
                  info: dict = None,
                  characters: list = None):
    """生成 Word 文档"""

    doc = Document()

    # 默认字体
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    # 标题
    h = doc.add_heading(title, level=0)
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER

    if subtitle:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(subtitle)
        run.italic = True
        run.font.size = Pt(12)
        run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)

    doc.add_paragraph()

    # 基本信息
    if info:
        p = doc.add_paragraph()
        for key, value in info.items():
            p.add_run(f"{key}：").bold = True
            p.add_run(f"{value}\n")
        doc.add_paragraph()

    # 人物介绍
    if characters:
        doc.add_heading("人物介绍", level=1)
        for name, desc in characters:
            p = doc.add_paragraph(style="List Bullet")
            p.add_run(f"{name}：").bold = True
            p.add_run(desc)
        doc.add_paragraph()

    # 对话内容
    doc.add_heading("对话全文", level=1)

    # 为不同说话人分配颜色
    speakers = list(set(item["speaker"] for item in dialogue))
    colors = [
        RGBColor(0x1E, 0x2A, 0x5E),  # 深蓝
        RGBColor(0xC9, 0xA2, 0x27),  # 金色
        RGBColor(0x4A, 0x7C, 0x59),  # 深绿
        RGBColor(0x8B, 0x45, 0x13),  # 棕色
        RGBColor(0x6B, 0x3D, 0x8F),  # 紫色
        RGBColor(0xC0, 0x39, 0x2B),  # 红色
    ]
    speaker_colors = {sp: colors[i % len(colors)] for i, sp in enumerate(speakers)}

    for item in dialogue:
        speaker = item["speaker"]
        text = item["text"]

        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(2)

        speaker_run = p.add_run(f"{speaker}：")
        speaker_run.bold = True
        speaker_run.font.color.rgb = speaker_colors.get(speaker, RGBColor(0, 0, 0))
        speaker_run.font.size = Pt(11)

        text_run = p.add_run(text)
        text_run.font.size = Pt(11)

    # 结尾
    doc.add_paragraph()
    footnote = doc.add_paragraph()
    footnote.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footnote.add_run("— 转录完成 —")
    run.italic = True
    run.font.size = Pt(10)
    run.font.color.rgb = RGBColor(0x99, 0x99, 0x99)

    doc.save(output_path)
    print(f"DOCX 已保存: {output_path}")
    print(f"对话轮次: {len(dialogue)}")


def main():
    parser = argparse.ArgumentParser(description="生成多人物对话 Word 文档")
    parser.add_argument("transcript_json", help="转写结果 JSON 路径")
    parser.add_argument("output_docx", help="输出 DOCX 路径")
    parser.add_argument("--mode", default="auto",
                        choices=["auto", "manual"],
                        help="说话人分配模式 (默认: auto)")
    parser.add_argument("--speaker-map", default=None,
                        help="手动说话人映射 JSON 文件路径 (manual 模式必需)")
    parser.add_argument("--title", default="音频对话稿",
                        help="文档标题")
    parser.add_argument("--subtitle", default="",
                        help="文档副标题")

    args = parser.parse_args()

    if not os.path.isfile(args.transcript_json):
        print(f"错误: 文件不存在: {args.transcript_json}")
        sys.exit(1)

    data = load_transcript(args.transcript_json)
    segments = data["segments"]

    if args.mode == "manual":
        if not args.speaker_map or not os.path.isfile(args.speaker_map):
            print("错误: manual 模式需要提供 --speaker-map 参数")
            sys.exit(1)
        with open(args.speaker_map, "r", encoding="utf-8") as f:
            speaker_map = json.load(f)
        dialogue = manual_assign_speakers(segments, speaker_map)
    else:
        dialogue = auto_assign_speakers(segments, data.get("language", "en"))

    info = {
        "音频来源": os.path.basename(data.get("audio_path", "")),
        "音频时长": f"约 {int(data.get('duration', 0) // 60)} 分 {int(data.get('duration', 0) % 60)} 秒",
        "对话语言": data.get("language", "未知"),
        "说话人数": len(set(d["speaker"] for d in dialogue)),
    }

    generate_docx(
        dialogue=dialogue,
        output_path=args.output_docx,
        title=args.title,
        subtitle=args.subtitle,
        info=info,
    )


if __name__ == "__main__":
    main()
