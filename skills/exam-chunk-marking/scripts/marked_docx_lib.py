# -*- coding: utf-8 -*-
"""划词块版试卷渲染库：把「原文 + 分级词块标注」渲染成紧凑美观的 docx。

分段语法（passage 段落的 seg 列表）：
  "普通文本"                       → 正文
  ("词块", "m", "中文释义")         → 必画词块：绿荧光 + 加粗，后随蓝色小字释义
  ("词块", "e", "中文释义"|None)    → 扩充词块：深绿加粗 + 虚线下划线（不用荧光）
  ("答案", "a", "考点/释义"|None)   → 填入答案（完形/语填/七选五）：红加粗
  ("词",  "l", "红笔注"|None)       → 红笔逻辑词/强调：红加粗
"""
from docx import Document
from docx.shared import Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX, WD_UNDERLINE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

# ---- 配色 ----
INK = RGBColor(0x1F, 0x29, 0x37)       # 正文深灰黑
GRAY = RGBColor(0x6B, 0x72, 0x80)      # 次要
LIGHT = RGBColor(0x9C, 0xA3, 0xAF)     # 浅灰标签
NAVY = RGBColor(0x1E, 0x2A, 0x5E)      # 深蓝标题
GOLD = RGBColor(0xC9, 0xA2, 0x27)      # 描金
BLUE = RGBColor(0x25, 0x63, 0xEB)      # 随文释义
RED = RGBColor(0xC0, 0x26, 0x26)       # 红笔/答案
GREEN = RGBColor(0x15, 0x80, 0x3D)     # 正确项/扩充
DARKGREEN = RGBColor(0x16, 0x65, 0x34) # 扩充词块字色
PINK = WD_COLOR_INDEX.PINK
GREENHL = WD_COLOR_INDEX.BRIGHT_GREEN

def _set_font(run, size=10.5, bold=False, color=INK, italic=False):
    f = run.font
    f.name = "Calibri"
    f.size = Pt(size)
    f.bold = bold
    f.italic = italic
    f.color.rgb = color
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")

def _shade(par, hexcolor):
    pPr = par._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:fill"), hexcolor)
    pPr.append(shd)

def _bottom_border(par, color="C9A227", size=8):
    pPr = par._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    b = OxmlElement("w:bottom")
    b.set(qn("w:val"), "single"); b.set(qn("w:sz"), str(size))
    b.set(qn("w:space"), "2"); b.set(qn("w:color"), color)
    pbdr.append(b); pPr.append(pbdr)

def seg_runs(par, segs, base_size=10.5):
    """把 seg 列表写进段落。seg: str | (text, tier, gloss)"""
    for seg in segs:
        if isinstance(seg, str):
            r = par.add_run(seg); _set_font(r, base_size)
            continue
        text, tier, gloss = seg
        r = par.add_run(text)
        if tier == "m":
            _set_font(r, base_size, bold=True)
            r.font.highlight_color = GREENHL
        elif tier == "e":
            _set_font(r, base_size, bold=True, color=DARKGREEN)
            r.font.underline = WD_UNDERLINE.DOTTED
        elif tier == "a":
            _set_font(r, base_size, bold=True, color=RED)
        elif tier == "l":
            _set_font(r, base_size, bold=True, color=RED)
        else:
            _set_font(r, base_size)
        if gloss:
            g = par.add_run("（" + gloss + "）")
            _set_font(g, 8.5, color=BLUE)

def add_para(doc, segs=None, size=10.5, align="justify", indent=None,
             space_after=4, space_before=0, line=1.25):
    par = doc.add_paragraph()
    pf = par.paragraph_format
    pf.space_after = Pt(space_after); pf.space_before = Pt(space_before)
    pf.line_spacing = line
    pf.alignment = {"justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
                    "left": WD_ALIGN_PARAGRAPH.LEFT,
                    "center": WD_ALIGN_PARAGRAPH.CENTER}[align]
    if indent:
        pf.first_line_indent = Pt(indent)
    if segs:
        seg_runs(par, segs, size)
    return par

def h_section(doc, text):
    par = doc.add_paragraph()
    pf = par.paragraph_format
    pf.space_before = Pt(10); pf.space_after = Pt(3); pf.keep_with_next = True
    r = par.add_run("▍"); _set_font(r, 12, bold=True, color=GOLD)
    r = par.add_run(text); _set_font(r, 12, bold=True, color=NAVY)
    return par

def h_passage(doc, text):
    par = doc.add_paragraph()
    pf = par.paragraph_format
    pf.space_before = Pt(6); pf.space_after = Pt(2); pf.keep_with_next = True
    r = par.add_run(text); _set_font(r, 11, bold=True, color=INK)
    return par

def meta_line(doc, theme, genre, answers):
    par = doc.add_paragraph()
    pf = par.paragraph_format; pf.space_after = Pt(3); pf.keep_with_next = True
    r = par.add_run("【主题】" + theme + "　【体裁】" + genre + "　")
    _set_font(r, 9, color=GRAY)
    r = par.add_run("【答案】" + answers)
    _set_font(r, 9, bold=True, color=RED)
    return par

def q_line(doc, num, qtype, stem, ans_letter, ans_text, gloss=None, extra=None):
    par = doc.add_paragraph()
    pf = par.paragraph_format; pf.space_after = Pt(1)
    pf.left_indent = Pt(14); pf.first_line_indent = Pt(-14)
    r = par.add_run(num + "　"); _set_font(r, 10, bold=True)
    if qtype:
        r = par.add_run("（" + qtype + "）"); _set_font(r, 9, color=LIGHT)
    r = par.add_run(stem); _set_font(r, 10)
    r = par.add_run("　→　" + ans_letter + ". ")
    _set_font(r, 10, bold=True, color=GREEN)
    r = par.add_run(ans_text); _set_font(r, 10, bold=True, color=GREEN)
    if gloss:
        r = par.add_run("（" + gloss + "）"); _set_font(r, 8.5, color=BLUE)
    if extra:
        r = par.add_run("　" + extra); _set_font(r, 8.5, color=GRAY)
    return par

def opt_line(doc, num, correct_letter, correct_text, gloss, distractors):
    """完形选项行：21 ✓D genuine（真正的）｜risky 有风险的 / harmless 无害的 / ..."""
    par = doc.add_paragraph()
    pf = par.paragraph_format; pf.space_after = Pt(1)
    pf.left_indent = Pt(14); pf.first_line_indent = Pt(-14)
    r = par.add_run(num + "　"); _set_font(r, 10, bold=True)
    r = par.add_run("✓" + correct_letter + ". "); _set_font(r, 10, bold=True, color=GREEN)
    r = par.add_run(correct_text); _set_font(r, 10, bold=True, color=GREEN)
    if gloss:
        r = par.add_run("（" + gloss + "）"); _set_font(r, 8.5, color=BLUE)
    if distractors:
        r = par.add_run("　" + distractors); _set_font(r, 8.5, color=GRAY)
    return par

def gap7_options(doc, options, picked):
    """七选五选项：options = [(letter, text, gloss|None)], picked = [letters]"""
    for letter, text, gloss in options:
        par = doc.add_paragraph()
        pf = par.paragraph_format; pf.space_after = Pt(1)
        pf.left_indent = Pt(14); pf.first_line_indent = Pt(-14)
        on = letter in picked
        r = par.add_run(("✓" if on else "") + letter + ". ")
        _set_font(r, 10, bold=on, color=(GREEN if on else LIGHT))
        r = par.add_run(text); _set_font(r, 10, bold=on, color=(INK if on else GRAY))
        if gloss:
            r = par.add_run("（" + gloss + "）"); _set_font(r, 8.5, color=BLUE)

def note_line(doc, text, color=RED, size=9, prefix="红笔要点："):
    par = doc.add_paragraph()
    pf = par.paragraph_format; pf.space_before = Pt(2); pf.space_after = Pt(6)
    if prefix:
        r = par.add_run(prefix); _set_font(r, size, bold=True, color=color)
    r = par.add_run(text); _set_font(r, size, color=color)
    return par

def writing_prompt(doc, text):
    par = doc.add_paragraph()
    pf = par.paragraph_format; pf.space_after = Pt(3); pf.keep_with_next = True
    r = par.add_run(text); _set_font(r, 9.5, color=GRAY, italic=True)
    return par

def add_footer_pagenum(doc):
    sec = doc.sections[0]
    p = sec.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run()
    _set_font(r, 9, color=GRAY)
    fld = OxmlElement("w:fldSimple"); fld.set(qn("w:instr"), "PAGE")
    r._element.addnext(fld)

def new_doc():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.top_margin = sec.bottom_margin = Cm(1.8)
    sec.left_margin = sec.right_margin = Cm(2.0)
    style = doc.styles["Normal"]
    style.font.name = "Calibri"; style.font.size = Pt(10.5)
    style.element.rPr.rFonts.set(qn("w:eastAsia"), "微软雅黑")
    return doc

def doc_head(doc, title, subtitle):
    par = add_para(doc, align="center", space_after=2, space_before=0, line=1.15)
    r = par.add_run(title); _set_font(r, 15, bold=True, color=NAVY)
    par = add_para(doc, align="center", space_after=2)
    r = par.add_run(subtitle); _set_font(r, 9, color=GRAY)
    # 图例
    par = add_para(doc, align="center", space_after=6)
    r = par.add_run("图例："); _set_font(r, 8.5, color=GRAY)
    r = par.add_run("绿荧光=必画词块"); _set_font(r, 8.5, bold=True)
    r.font.highlight_color = GREENHL
    r = par.add_run("　深绿虚线=扩充词块　"); _set_font(r, 8.5, bold=True, color=DARKGREEN)
    r = par.add_run("蓝小字=随文释义　"); _set_font(r, 8.5, color=BLUE)
    r = par.add_run("红字=答案/红笔要点　"); _set_font(r, 8.5, bold=True, color=RED)
    r = par.add_run("粉荧光=范文佳句"); _set_font(r, 8.5, bold=True)
    r.font.highlight_color = PINK
    _bottom_border(par)

def hl_sentence(par, sentence, tag=None, hl=PINK):
    """范文佳句：粉荧光 + 可选蓝色标签。"""
    r = par.add_run(sentence); _set_font(r, 10.5)
    r.font.highlight_color = hl
    if tag:
        r = par.add_run("【" + tag + "】"); _set_font(r, 8.5, color=BLUE)

def save(doc, path):
    add_footer_pagenum(doc)
    doc.save(path)
    print("saved ->", path)

set_font = _set_font
