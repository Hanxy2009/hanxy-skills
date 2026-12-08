# -*- coding: utf-8 -*-
"""由 transcripts/*.json 生成每个训练的转写 docx（零依赖，手写 OOXML）
用法: python make_docx.py
输出: <work-drive>:/AI/files/zhizhuma_listen/docx/{顺序}_{标题}_转写.docx
"""
import json, os, re, zipfile

WORK = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(WORK)
OUT = os.path.join(ROOT, "docx")
os.makedirs(OUT, exist_ok=True)

CT = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""

RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""

def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

def para(text, bold=False, size=None, space_after=120, italic=False):
    rpr = ""
    if bold or size or italic:
        rpr = '<w:rPr>' + ('<w:b/>' if bold else '') + ('<w:i/>' if italic else '') + \
              (f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>' if size else '') + '</w:rPr>'
    return (f'<w:p><w:pPr><w:spacing w:after="{space_after}"/></w:pPr>'
            f'<w:r>{rpr}<w:t xml:space="preserve">{esc(text)}</w:t></w:r></w:p>')

def fmt_ts(sec):
    m, s = divmod(int(sec), 60)
    return f"{m:02d}:{s:02d}"

def build_docx(path, paras_xml):
    document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                '<w:body>' + "".join(paras_xml) +
                '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/>'
                '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>'
                '</w:body></w:document>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CT)
        z.writestr("_rels/.rels", RELS)
        z.writestr("word/document.xml", document)

def sanitize(name):
    return re.sub(r'[\\/:*?"<>|]', '_', name).strip()

def main():
    cat = json.load(open(os.path.join(WORK, "catalog_merged.json"), encoding="utf-8"))
    made = 0
    missing = []
    for n in sorted(cat.keys(), key=int):
        nn = int(n)
        full = cat[n][0]
        title = full["t"]
        jpath = os.path.join(ROOT, "transcripts", f"{nn:02d}.json")
        if not os.path.exists(jpath):
            missing.append(nn)
            continue
        data = json.load(open(jpath, encoding="utf-8"))
        dur = data.get("duration") or full["times"]
        paras = [
            para(f"《恋上听力》高三模拟训练 · 听力转写（目录第{nn:02d}项）", bold=True, size="32"),
            para(f"音频标题：{title}", size="22"),
            para(f"音频时长：约 {int(dur)//60} 分 {int(dur)%60} 秒　|　生成方式：本地 faster-whisper small 转写（英文）", size="18", italic=True),
            para("─" * 40, size="18"),
        ]
        for seg in data["segments"]:
            txt = seg["text"].strip()
            if not txt:
                continue
            paras.append(para(f"[{fmt_ts(seg['start'])}] {txt}"))
        # 仅当标题以「顺序号+空格」开头时才剥离（如 "62 2022年..."），避免误删真题年份
        short = re.sub(rf"^{nn:02d}\s+", "", title)
        short = re.sub(rf"^{nn}\s+", "", short)
        fn = f"{nn:02d}_{sanitize(short)}_转写.docx"
        build_docx(os.path.join(OUT, fn), paras)
        made += 1
    print(f"made={made} missing_transcript={missing}", flush=True)

if __name__ == "__main__":
    main()
