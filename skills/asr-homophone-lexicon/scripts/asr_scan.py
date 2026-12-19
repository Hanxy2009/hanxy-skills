#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""ASR 同音词离线扫描器：对一段文本返回命中的词表条目（JSON）。

用法：
  python asr_scan.py "用户提示文本"
  python asr_scan.py --file prompt.txt
  echo "文本" | python asr_scan.py
  python asr_scan.py --fuzzy "文本"   # 额外做拼音近音扫描（需 pypinyin，供维护词表用）
"""
from __future__ import annotations
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_LEX = os.path.normpath(os.path.join(HERE, "..", "references", "homophone_table.json"))


def load(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def scan(text, doc, fuzzy=False):
    hits = []
    matched_long = []
    for e in doc.get("entries", []):
        canonical = e.get("canonical", "")
        variants = e.get("variants") or []
        req = e.get("require_any") or ""
        excl = e.get("exclude") or ""
        if req and not re.search(req, text):
            continue
        if excl and re.search(excl, text):
            continue
        for wrong in sorted(variants, key=len, reverse=True):
            if not wrong or wrong == canonical or wrong not in text:
                continue
            if any(wrong in longer for longer in matched_long):
                continue
            if wrong.isascii():
                if not re.search(r"(?<![A-Za-z])" + re.escape(wrong) + r"(?![A-Za-z])", text):
                    continue
            matched_long.append(wrong)
            hits.append({
                "id": e.get("id"),
                "wrong": wrong,
                "canonical": canonical,
                "confidence": e.get("confidence"),
                "category": e.get("category"),
                "auto_apply": bool(e.get("auto_apply")),
                "scope": e.get("scope", ""),
                "note": e.get("note", ""),
                "positions": [m.start() for m in re.finditer(re.escape(wrong), text)],
            })
    if fuzzy:
        try:
            from pypinyin import lazy_pinyin
        except Exception:
            return hits
        seen = {(h["wrong"], h["canonical"]) for h in hits}
        for e in doc.get("entries", []):
            canonical = e.get("canonical", "")
            cn = "".join(re.findall(r"[一-鿿]", canonical))
            if not cn:
                continue
            py_c = tuple(lazy_pinyin(cn))
            n = len(cn)
            for run in re.findall(r"[一-鿿]+", text):
                if len(run) < n:
                    continue
                py_run = lazy_pinyin(run)
                for i in range(len(run) - n + 1):
                    sub = run[i:i + n]
                    if sub == cn or (sub, canonical) in seen:
                        continue
                    if tuple(py_run[i:i + n]) == py_c:
                        seen.add((sub, canonical))
                        hits.append({
                            "id": e.get("id"), "wrong": sub, "canonical": canonical,
                            "confidence": "fuzzy", "category": e.get("category"),
                            "auto_apply": False, "scope": e.get("scope", ""),
                            "note": "拼音全等（fuzzy 候选，需人工确认）",
                            "positions": [m.start() for m in re.finditer(re.escape(sub), text)],
                        })
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="?")
    ap.add_argument("--file")
    ap.add_argument("--lexicon", default=DEFAULT_LEX)
    ap.add_argument("--fuzzy", action="store_true")
    args = ap.parse_args()
    if args.file:
        text = open(args.file, "r", encoding="utf-8", errors="replace").read()
    elif args.text is not None:
        text = args.text
    else:
        text = sys.stdin.buffer.read().decode("utf-8", "replace")
    try:
        doc = load(args.lexicon)
    except Exception as ex:
        print(json.dumps({"error": f"cannot load lexicon: {ex}", "hits": []}, ensure_ascii=False))
        return 1
    hits = scan(text, doc, args.fuzzy)
    print(json.dumps({"text_len": len(text), "hits": hits}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
