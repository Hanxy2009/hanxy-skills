# -*- coding: utf-8 -*-
"""合成大文档：全部 64 套听力原文（M/W 双人转写） -> 一个 docx
模式沿用样例（宋体五号正文、双栏、每 Text 一节、M/W 加粗标签）；
黑白打印优化：纯黑标签、栏间细分隔线、紧凑行距、窄页边距、前置简目。
输出: docx_merged/恋上听力_高三听力原文合集_64套_双人转写.docx
"""
import json, os, re, zipfile

WORK = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(WORK)
OUT = os.path.join(ROOT, "docx_merged")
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

FONTS = '<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="宋体" w:cs="Calibri"/>'
PGSZ = '<w:pgSz w:w="11906" w:h="16838"/>'
PGMAR = '<w:pgMar w:top="851" w:right="851" w:bottom="851" w:left="851" w:header="567" w:footer="567" w:gutter="0"/>'

def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;"))

def run(text, bold=False, size=21, italic=False, border_bottom=False):
    rpr = "<w:rPr>" + FONTS + ("<w:b/>" if bold else "") + ("<w:i/>" if italic else "")
    if size != 21:
        rpr += f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
    rpr += "</w:rPr>"
    return f'<w:r>{rpr}<w:t xml:space="preserve">{esc(text)}</w:t></w:r>'

def para(runs_xml, before=0, after=40, keep_next=False, sect_pr=None,
         border_bottom=False):
    ppr = f'<w:spacing w:before="{before}" w:after="{after}"/>'
    if keep_next:
        ppr += "<w:keepNext/>"
    if border_bottom:
        ppr += ('<w:pBdr><w:bottom w:val="single" w:sz="4" w:space="2" w:color="000000"/></w:pBdr>')
    ppr += "<w:jc w:val=\"left\"/>"
    if sect_pr:
        ppr += sect_pr
    return f"<w:p><w:pPr>{ppr}</w:pPr>{runs_xml}</w:p>"

SECT_TITLE = ('<w:sectPr><w:type w:val="continuous"/><w:cols w:num="1" w:space="360"/>'
              + PGSZ + PGMAR + "</w:sectPr>")
SECT_BODY = ('<w:sectPr><w:type w:val="continuous"/>'
             '<w:cols w:num="2" w:space="360" w:equalWidth="1" w:sep="1"/>'
             + PGSZ + PGMAR + "</w:sectPr>")

def sanitize(name):
    return re.sub(r'[\\/:*?"<>|]', "_", name).strip()

def short_title(nn, title):
    s = re.sub(rf"^{nn:02d}\s+", "", title)
    s = re.sub(rf"^{nn}\s+", "", s)
    return s

def main():
    cat = json.load(open(os.path.join(WORK, "catalog_merged.json"), encoding="utf-8"))
    trainings = []
    for n in sorted(cat.keys(), key=int):
        nn = int(n)
        jpath = os.path.join(ROOT, "transcripts_mw", f"{nn:02d}.json")
        if not os.path.exists(jpath):
            print(f"skip {nn}: no transcript")
            continue
        data = json.load(open(jpath, encoding="utf-8"))
        texts = sorted(data.get("texts", []), key=lambda x: x.get("text_no", 0))
        trainings.append((nn, cat[n][0]["t"], texts))

    paras = []
    # ── 单栏标题区 ──
    paras.append(para(run("《恋上听力》高三模拟训练 · 听力原文合集（全 64 套）",
                          bold=True, size="30"), after=40, border_bottom=True))
    paras.append(para(run("双人转写：M = 男声，W = 女声　|　每套按 Text 1-10 分节　|　"
                          "序号 = 图书目录顺序　|　本地 faster-whisper 转写",
                          size="17", italic=True), after=120))
    paras.append(para(run("目 录", bold=True, size="21"), after=40, keep_next=True))
    toc_runs = []
    for nn, title, _ in trainings:
        toc_runs.append(run(f"{nn:02d} {short_title(nn, title)}", size="17"))
        toc_runs.append(run("　", size="17"))
    # 目录放进双栏区更省页：先切双栏
    paras.append(para("", sect_pr=SECT_TITLE))
    # ── 双栏正文区 ──
    # 目录（两栏细字）
    for i in range(0, len(toc_runs), 2):
        pass  # 目录条目逐行排（每行一条），两栏自动流
    for nn, title, _ in trainings:
        paras.append(para(run(f"{nn:02d} {short_title(nn, title)}", size="17"), after=20))
    paras.append(para(run("─" * 24, size="17"), before=40, after=80))
    # 正文
    for nn, title, texts in trainings:
        paras.append(para(run(f"{nn:02d}　{short_title(nn, title)}", bold=True, size="24"),
                          before=200, after=60, keep_next=True, border_bottom=True))
        for t in texts:
            tno = t.get("text_no")
            paras.append(para(run(f"Text {tno}", bold=True, size="21"),
                              before=100, after=40, keep_next=True))
            for line in t.get("lines", []):
                body = line.get("text", "").strip()
                if not body:
                    continue
                spk = line.get("spk", "M")
                paras.append(para(run(f"{spk}: ", bold=True) + run(body), after=30))
    # 末尾落款
    paras.append(para(run("—— 全书完 · 共 64 套 ——", italic=True, size="17"),
                       before=160))

    document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                '<w:body>' + "".join(paras) + SECT_BODY + "</w:body></w:document>")
    fn = "恋上听力_高三听力原文合集_64套_双人转写.docx"
    path = os.path.join(OUT, fn)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CT)
        z.writestr("_rels/.rels", RELS)
        z.writestr("word/document.xml", document)
    print("written:", path, os.path.getsize(path), "bytes;",
          "paras:", len(paras), "trainings:", len(trainings))

if __name__ == "__main__":
    main()
