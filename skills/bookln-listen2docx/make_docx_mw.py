# -*- coding: utf-8 -*-
"""由 transcripts_mw/*.json 生成双栏 M/W 转写 docx（零依赖 OOXML）
排版：标题区单栏，正文双栏；每个 Text 一个小节；行格式 `M: ...` / `W: ...`；无时间戳。
输出: docx_mw/{顺序}_{标题}_双人转写.docx
"""
import json, os, re, zipfile

WORK = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(WORK)
OUT = os.path.join(ROOT, "docx_mw")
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

PGSZ = '<w:pgSz w:w="11906" w:h="16838"/>'
PGMAR = '<w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134"/>'

def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;"))

def run(text, bold=False, size=None, color=None, italic=False):
    rpr = "<w:rPr>" + ("<w:b/>" if bold else "") + ("<w:i/>" if italic else "")
    if color:
        rpr += f'<w:color w:val="{color}"/>'
    if size:
        rpr += f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
    rpr += "</w:rPr>"
    return f'<w:r>{rpr}<w:t xml:space="preserve">{esc(text)}</w:t></w:r>'

def para(runs_xml, before=0, after=120, keep_next=False, sect_pr=None):
    ppr = f'<w:spacing w:before="{before}" w:after="{after}"/>'
    if keep_next:
        ppr += "<w:keepNext/>"
    if sect_pr:
        ppr += sect_pr
    return f"<w:p><w:pPr>{ppr}</w:pPr>{runs_xml}</w:p>"

SECT1 = ('<w:sectPr><w:type w:val="continuous"/><w:cols w:num="1" w:space="425"/>'
         + PGSZ + PGMAR + "</w:sectPr>")
SECT2 = ('<w:sectPr><w:type w:val="continuous"/><w:cols w:num="2" w:space="425" w:equalWidth="1"/>'
         + PGSZ + PGMAR + "</w:sectPr>")

SPK_COLOR = {"M": "1F4E79", "W": "A64D2A"}  # 深蓝 / 赭红，打印友好

def sanitize(name):
    return re.sub(r'[\\/:*?"<>|]', "_", name).strip()

def main():
    cat = json.load(open(os.path.join(WORK, "catalog_merged.json"), encoding="utf-8"))
    made = 0
    missing = []
    for n in sorted(cat.keys(), key=int):
        nn = int(n)
        title = cat[n][0]["t"]
        jpath = os.path.join(ROOT, "transcripts_mw", f"{nn:02d}.json")
        if not os.path.exists(jpath):
            missing.append(nn)
            continue
        data = json.load(open(jpath, encoding="utf-8"))
        short = re.sub(rf"^{nn:02d}\s+", "", title)
        short = re.sub(rf"^{nn}\s+", "", short)
        paras = [
            para(run(f"《恋上听力》高三模拟训练 · 目录第{nn:02d}项", bold=True, size="32"), after=60),
            para(run(short, bold=True, size="26"), after=60),
            para(run("说话人：M = 男声，W = 女声　|　本地 faster-whisper 转写　|　按 Text 分节",
                     size="17", italic=True), after=160),
            para("", sect_pr=SECT1),  # 单栏标题区结束，此后双栏
        ]
        for t in sorted(data.get("texts", []), key=lambda x: x.get("text_no", 0)):
            tno = t.get("text_no")
            paras.append(para(run(f"Text {tno}", bold=True, size="23"),
                              before=200, after=80, keep_next=True))
            for line in t.get("lines", []):
                spk = line.get("spk", "M")
                body = line.get("text", "").strip()
                if not body:
                    continue
                paras.append(para(run(f"{spk}: ", bold=True, color=SPK_COLOR.get(spk))
                                  + run(body), after=60))
        fn = f"{nn:02d}_{sanitize(short)}_双人转写.docx"
        document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                    '<w:body>' + "".join(paras) + SECT2 + "</w:body></w:document>")
        with zipfile.ZipFile(os.path.join(OUT, fn), "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", CT)
            z.writestr("_rels/.rels", RELS)
            z.writestr("word/document.xml", document)
        made += 1
    print(f"made={made} missing={missing}", flush=True)

if __name__ == "__main__":
    main()
