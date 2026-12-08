# -*- coding: utf-8 -*-
"""PPT 验收机检（V5 管线 S3，2026-12-06）。用法: python ppt_machine_check.py <file.pptx>
按用户全局偏好 8 条做程序化检查；输出 P0/P1 问题清单与 JSON 结论。
机检通过 ≠ 验收通过：审美/教学设计仍需 opus 终审。"""
import sys, io, json, re, zipfile

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
from pptx import Presentation
from pptx.util import Emu

EMU_169 = (12192000, 6858000)  # 16:9 标准画幅


def main(path):
    prs = Presentation(path)
    issues = []  # (level, item, msg)
    # 1 16:9
    if (prs.slide_width, prs.slide_height) != EMU_169:
        issues.append(('P0', 'aspect', f'画幅 {prs.slide_width}x{prs.slide_height} 非 16:9 标准 EMU'))
    n = len(prs.slides)
    z = zipfile.ZipFile(path)
    blank, tiny, no_anim_q_pages = [], [], []
    q_pages = 0
    for i, slide in enumerate(prs.slides, 1):
        texts = []
        for sh in slide.shapes:
            if sh.has_text_frame:
                t = sh.text_frame.text.strip()
                if t:
                    texts.append(t)
                # 5 大字号：最小字号阈值
                for p in sh.text_frame.paragraphs:
                    for r in p.runs:
                        if r.font.size is not None and r.font.size.pt < 14:
                            tiny.append((i, round(r.font.size.pt, 1), r.text[:12]))
        if not texts:
            blank.append(i)
        # 4 每页一题（启发式：题号样式）
        joined = ' '.join(texts)
        if re.search(r'第?\s*\d+\s*[题章]|[A-D][.、]', joined) and '题' in joined:
            q_pages += 1
        # 6 顺序动画：timing XML 存在性（题目页应有动画序列）
        xml = slide._element.xml
        has_timing = '<p:timing' in xml or 'p:par' in xml or 'anim' in xml.lower()
        if '题' in joined and not has_timing:
            no_anim_q_pages.append(i)
    # 2 文本可编辑（启发式：整页图无字 = 疑似文字截图）
    for i, slide in enumerate(prs.slides, 1):
        pics = sum(1 for sh in slide.shapes if sh.shape_type == 13)
        txts = sum(1 for sh in slide.shapes if sh.has_text_frame and sh.text_frame.text.strip())
        if pics >= 1 and txts == 0:
            issues.append(('P1', 'editable', f'Slide {i}: 全页图片无文本对象，疑似文字截图'))
    if blank:
        issues.append(('P0', 'blank', f'空白页: {blank}'))
    if tiny:
        issues.append(('P1', 'font-size', f'字号<14pt 共{len(tiny)}处，最小示例: {tiny[:5]}'))
    if no_anim_q_pages:
        issues.append(('P1', 'animation', f'题目页无动画序列(答案顺序呈现无法控制): {no_anim_q_pages[:8]}'))

    result = {'file': path, 'slides': n, 'aspect': f'{prs.slide_width/prs.slide_height:.3f}',
              'question_pages': q_pages, 'p0': sum(1 for lv, _, _ in issues if lv == 'P0'),
              'p1': sum(1 for lv, _, _ in issues if lv == 'P1'), 'issues': [f'[{lv}][{it}] {m}' for lv, it, m in issues]}
    print(json.dumps(result, ensure_ascii=False, indent=1))
    for line in result['issues']:
        print(line)
    print('MACHINE_CHECK:', 'PASS' if result['p0'] == 0 else 'FAIL(P0>0)')
    return 0 if result['p0'] == 0 else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
