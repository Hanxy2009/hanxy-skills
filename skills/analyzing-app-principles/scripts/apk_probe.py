#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apk_probe — 零依赖 APK 取证工具（用于鉴定来源不明的安装包 / 分析应用原理）

用法：
  python apk_probe.py info    <app.apk>              # 包名/版本/SDK/ABI/debug/导出组件/权限
  python apk_probe.py manifest<app.apk>              # 解析二进制 AndroidManifest.xml
  python apk_probe.py sign    <app.apk>              # 签名方案 + 证书主体（v1/v2/v3）
  python apk_probe.py assets  <app.apk> [--top N]    # assets/lib 清单（含 zstd 声明解压体积）
  python apk_probe.py compare <official.apk> <suspect.apk>   # 逐条 CRC32 比对（判定"原地改写"）
  python apk_probe.py urls    <app.apk>              # 从 dex 抽 URL/域名（看联网行为）

为什么需要它：本机通常没有 java/aapt/apktool，而这些判断又全靠二进制事实。
本文件刻意零第三方依赖（不 import cryptography / zstandard）。

两个已知会让人翻车的偏移基准（踩过两次，写在这里省得再踩）：
  1) 二进制 XML 的字符串池：stringCount/flags/stringsStart 从 **chunk 起点 + 8** 开始读；
     而 stringsStart 是相对 **chunk 起点** 的偏移（不是相对 header 末尾）。
  2) XML 节点（START_ELEMENT）：属性表在 **chunk + 16**（attrExt）之后，起点 = body + attrStart；
     每条属性 20 字节（ns/name/raw 各 4 + Res_value 8）。
  3) 签名块：'APK Sig Block 42' 之前 8 字节是块长度，块内每条 pair 是 u64 长度 + u32 id + 数据。
  4) zstd 帧头：Single_Segment_Flag=1 时**没有** Window_Descriptor 字节，
     Dictionary_ID 长度由 FHD 低 2 位决定（0/1/2/4）——算错会读出天文数字。
"""
import io
import json
import os
import re
import struct
import sys
import zipfile
import hashlib
from collections import Counter

# ---------------------------------------------------------------- AXML

TYPE_STRING, TYPE_REFERENCE, TYPE_ATTRIBUTE = 0x03, 0x01, 0x02
TYPE_INT_DEC, TYPE_INT_HEX, TYPE_INT_BOOLEAN = 0x10, 0x11, 0x12
TYPE_COLOR = (0x1C, 0x1D, 0x1E, 0x1F)


def _read_pool(data, off):
    """读一个 ResStringPool（off = chunk 起点）-> list[str]"""
    sbody = off + 8                      # 计数从 chunk+8 开始
    scount, _sc, flags, sstart, _st = struct.unpack_from("<IIIII", data, sbody)
    utf8 = (flags & (1 << 8)) != 0
    offs = struct.unpack_from("<%dI" % scount, data, sbody + 20)
    out = []
    for o in offs:
        p = off + sstart + o             # stringsStart 相对 chunk 起点
        if utf8:
            n = data[p]
            if n & 0x80:
                n = ((n & 0x7F) << 8) | data[p + 1]; p += 2
            else:
                p += 1
            n2 = data[p]
            if n2 & 0x80:
                n2 = ((n2 & 0x7F) << 8) | data[p + 1]; p += 2
            else:
                p += 1
            out.append(data[p:p + n2].decode("utf-8", "replace"))
        else:
            n = struct.unpack_from("<H", data, p)[0]
            if n & 0x8000:
                n = ((n & 0x7FFF) << 16) | struct.unpack_from("<H", data, p + 2)[0]; p += 4
            else:
                p += 2
            out.append(data[p:p + n * 2].decode("utf-16-le", "replace"))
    return out


def parse_axml(data):
    """解析二进制 XML -> [(depth, tag, [(attr, value)], text)]"""
    magic = struct.unpack_from("<I", data, 0)[0]
    if magic != 0x00080003:
        raise ValueError("not a binary AndroidManifest.xml (magic %08x)" % magic)
    strings, out, depth, off = [], [], 0, 8
    while off < len(data):
        ctype, chdr, csize = struct.unpack_from("<HHI", data, off)
        if csize == 0:
            break
        if ctype == 0x0001:                                    # string pool
            strings = _read_pool(data, off)
        elif ctype == 0x0102:                                  # START_ELEMENT
            body = off + chdr                                  # = chunk+16
            _ns, name = struct.unpack_from("<ii", data, body)
            attr_start, attr_size, attr_count = struct.unpack_from("<HHH", data, body + 8)
            attrs = []
            ap = body + attr_start
            for _ in range(attr_count):
                _ns, a_name, a_raw, a_size, _r0, a_dtype, a_data = struct.unpack_from("<iiiHBBI", data, ap)
                ap += attr_size or 20
                nm = strings[a_name] if 0 <= a_name < len(strings) else "?"
                if a_dtype == TYPE_STRING:
                    val = strings[a_data] if 0 <= a_data < len(strings) else ""
                elif a_dtype == TYPE_INT_BOOLEAN:
                    val = "true" if a_data else "false"
                elif a_dtype in (TYPE_INT_DEC, TYPE_INT_HEX):
                    val = str(a_data)
                elif a_dtype == TYPE_REFERENCE:
                    val = "@ref/0x%08x" % a_data
                elif a_dtype in TYPE_COLOR:
                    val = "#%08x" % a_data
                elif 0 <= a_raw < len(strings):
                    val = strings[a_raw]
                else:
                    val = "type=0x%02x data=%d" % (a_dtype, a_data)
                attrs.append((nm, val))
            out.append((depth, strings[name] if 0 <= name < len(strings) else "?", attrs, None))
            depth += 1
        elif ctype == 0x0103:                                  # END_ELEMENT
            depth -= 1
        elif ctype == 0x0104:                                  # CDATA
            d = struct.unpack_from("<i", data, off + chdr)[0]
            if out:
                out[-1] = (out[-1][0], out[-1][1], out[-1][2],
                           strings[d] if 0 <= d < len(strings) else "")
        off += csize
    return out


def arsc_global_strings(data):
    """resources.arsc 的全局字符串池（chunk 0x0002 的第一个子块）。"""
    ctype, chdr, _csize = struct.unpack_from("<HHI", data, 0)
    if ctype != 0x0002:
        return []
    try:
        return _read_pool(data, chdr)
    except Exception:
        return []


# ---------------------------------------------------------------- 签名

SIG_BLOCK_IDS = {0x7109871A: "v2", 0x2B09189E: "v3", 0xF05368C0: "v3.1", 0x42726577: "verity-padding"}

_OID_NAMES = {
    "1.2.840.113549.1.1.5": "sha1WithRSA", "1.2.840.113549.1.1.11": "sha256WithRSA",
    "1.2.840.113549.1.1.12": "sha384WithRSA", "1.2.840.113549.1.1.13": "sha512WithRSA",
    "1.2.840.10045.4.3.2": "ecdsa-with-SHA256", "1.2.840.10045.4.3.4": "ecdsa-with-SHA512",
}
_RDN_NAMES = {"2.5.4.3": "CN", "2.5.4.6": "C", "2.5.4.7": "L", "2.5.4.8": "ST",
              "2.5.4.10": "O", "2.5.4.11": "OU", "1.2.840.113549.1.9.1": "emailAddress"}


def _der_read(buf, pos):
    """返回 (tag, content_start, content_len, next_pos)。"""
    tag = buf[pos]
    ln = buf[pos + 1]
    pos += 2
    if ln & 0x80:
        n = ln & 0x7F
        ln = int.from_bytes(buf[pos:pos + n], "big")
        pos += n
    return tag, pos, ln, pos + ln


def _oid_to_str(buf):
    first = buf[0]
    parts = [str(first // 40), str(first % 40)]
    val = 0
    for b in buf[1:]:
        val = (val << 7) | (b & 0x7F)
        if not b & 0x80:
            parts.append(str(val)); val = 0
    return ".".join(parts)


def _parse_cert(der):
    """极简 X.509 解析：serial / sigalg / issuer / subject / validity。无需第三方库。"""
    try:
        tag, p, ln, _ = _der_read(der, 0)
        assert tag == 0x30, "not SEQUENCE"
        tag, p, ln, _ = _der_read(der, p)          # tbsCertificate
        tbs, tp, tln = der[p], p, ln
        if tbs & 0x20:                              # [0] version 可选
            _t, tp, _l, nxt = _der_read(der, tp)
            tp = nxt
        # serial
        _t, sp, sl, nxt = _der_read(der, tp); serial = int.from_bytes(der[sp:sp + sl], "big"); tp = nxt
        # signature algorithm
        _t, ap, al, nxt = _der_read(der, tp)
        _t2, op, ol, _ = _der_read(der, ap)
        sigalg = _OID_NAMES.get(_oid_to_str(der[op:op + ol]), _oid_to_str(der[op:op + ol]))
        tp = nxt

        def name_of(start, ln):
            """Name ::= SEQUENCE OF RDN；RDN ::= SET OF {OID, value}"""
            items, q, end = [], start, start + ln
            while q < end:
                _t, sp, sl, nq = _der_read(der, q)              # SET
                r = sp
                while r < sp + sl:
                    _t3, seqp, _seql, nr = _der_read(der, r)     # AttributeTypeAndValue SEQUENCE
                    _t4, oidp, oidl, vq = _der_read(der, seqp)   # OID
                    _t5, vp, vl, _ = _der_read(der, vq)          # value
                    oid = _oid_to_str(der[oidp:oidp + oidl])
                    items.append((_RDN_NAMES.get(oid, oid), der[vp:vp + vl].decode("utf-8", "replace")))
                    r = nr
                q = nq
            return items

        def fmt_time(s):
            s = s.strip()
            if s.endswith("Z"):
                if len(s) == 13:                                # UTCTime YYMMDDHHMMSS Z
                    return "20%s-%s-%s %s:%s:%s UTC" % (s[0:2], s[2:4], s[4:6], s[6:8], s[8:10], s[10:12])
                if len(s) == 15:                                # GeneralizedTime
                    return "%s-%s-%s %s:%s:%s UTC" % (s[0:4], s[4:6], s[6:8], s[8:10], s[10:12], s[12:14])
            return s

        _t, ip, il, nxt = _der_read(der, tp); issuer = name_of(ip, il); tp = nxt
        _t, vp, vl, nxt = _der_read(der, tp)        # validity
        q = vp
        vals = []
        for _ in range(2):
            _t2, sp2, sl2, nq = _der_read(der, q)
            vals.append(fmt_time(der[sp2:sp2 + sl2].decode("ascii", "replace")))
            q = nq
        tp = nxt
        _t, sp3, sl3, _ = _der_read(der, tp); subject = name_of(sp3, sl3)
        return {"serial": hex(serial), "sigalg": sigalg, "issuer": issuer,
                "subject": subject, "not_before": vals[0], "not_after": vals[1]}
    except Exception as e:
        return {"parse_error": str(e)}


def _plausible_cert(c):
    """给 DER 扫描结果做严格校验——PKCS#7 里会混进一堆长得像证书的结构。"""
    if not isinstance(c.get("subject"), list) or not c["subject"]:
        return False
    if not isinstance(c.get("issuer"), list) or not c["issuer"]:
        return False
    if c.get("sigalg") not in set(_OID_NAMES.values()):
        return False
    if not re.match(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} UTC$", str(c.get("not_before", ""))):
        return False
    serial = str(c.get("serial", ""))
    return serial.startswith("0x") and 3 <= len(serial) <= 42          # 1~20 字节的序号（0x1 是合法的小序号）


def _find_certs(buf):
    out, i = [], 0
    while True:
        i = buf.find(b"\x30\x82", i)
        if i < 0:
            break
        total = struct.unpack_from(">H", buf, i + 2)[0] + 4
        blob = buf[i:i + total]
        if len(blob) == total:
            c = _parse_cert(blob)
            if _plausible_cert(c):
                out.append((blob, c))
                i += total
                continue
        i += 2
    return out


def _fmt_name(items):
    return ",".join("%s=%s" % (k, v) for k, v in items)


def apk_signature(path):
    data = open(path, "rb").read()
    result = {"schemes": [], "certs": []}
    try:
        eocd = data.rfind(b"PK\x05\x06")
        cd_off = struct.unpack_from("<I", data, eocd + 16)[0]
        pos = data.rfind(b"APK Sig Block 42", 0, cd_off + 16)
        if pos > 0:
            size2 = struct.unpack_from("<Q", data, pos - 8)[0]
            start, off, end = pos + 8 - size2, pos + 8 - size2 + 8, pos - 8
            while off < end:
                ln = struct.unpack_from("<Q", data, off)[0]
                sid = struct.unpack_from("<I", data, off + 8)[0]
                result["schemes"].append(SIG_BLOCK_IDS.get(sid, hex(sid)))
                if sid in (0x7109871A, 0x2B09189E, 0xF05368C0):
                    for blob, cert in _find_certs(data[off + 12:off + 8 + ln]):
                        cert["scheme"] = SIG_BLOCK_IDS.get(sid, hex(sid))
                        cert["sha256"] = hashlib.sha256(blob).hexdigest()
                        result["certs"].append(cert)
                off += 8 + ln
    except Exception as e:
        result["error"] = str(e)
    # v1（JAR 签名）
    z = zipfile.ZipFile(path)
    for n in z.namelist():
        if n.startswith("META-INF/") and n.upper().endswith((".RSA", ".DSA", ".EC")):
            result["schemes"].append("v1(" + os.path.basename(n) + ")")
            for blob, cert in _find_certs(z.read(n)):
                cert["scheme"] = "v1"
                cert["sha256"] = hashlib.sha256(blob).hexdigest()
                result["certs"].append(cert)
    return result


# ---------------------------------------------------------------- zstd 帧头

def zstd_declared_size(head):
    """读 zstd 帧头声明的解压体积；不可知时返回 None。"""
    if len(head) < 6 or struct.unpack_from("<I", head, 0)[0] != 0xFD2FB528:
        return None
    fhd = head[4]
    fcs_flag, single_seg, dict_flag = fhd >> 6, (fhd >> 5) & 1, fhd & 0x03
    pos = 5
    if not single_seg:
        pos += 1                                   # Window_Descriptor 仅在 !single_seg 时存在
    pos += (0, 1, 2, 4)[dict_flag]                 # Dictionary_ID
    try:
        if fcs_flag == 0:
            return head[pos] if single_seg else None
        if fcs_flag == 1:
            return struct.unpack_from("<H", head, pos)[0] + 256
        if fcs_flag == 2:
            return struct.unpack_from("<I", head, pos)[0]
        return struct.unpack_from("<Q", head, pos)[0]
    except Exception:
        return None


# ---------------------------------------------------------------- 子命令

def cmd_info(path):
    z = zipfile.ZipFile(path)
    nodes = parse_axml(z.read("AndroidManifest.xml"))
    root = nodes[0][2] if nodes else []
    d = dict(root)
    app = next((a for _dep, t, a, _x in nodes if t == "application"), [])
    da = dict(app)
    sdk = next((dict(a) for _dep, t, a, _x in nodes if t == "uses-sdk"), {})
    perms = [dict(a).get("name", "") for _dep, t, a, _x in nodes if t == "uses-permission"]
    exporters = []
    for i, (dep, t, a, _x) in enumerate(nodes):
        if t not in ("activity", "activity-alias", "service", "provider", "receiver"):
            continue
        ad = dict(a)
        has_filter = any(nodes[j][0] > dep and nodes[j][1] == "intent-filter"
                         for j in range(i + 1, len(nodes)))
        if ad.get("exported") == "true" or has_filter:
            exporters.append("%s:%s%s" % (t, str(ad.get("name", "?")).split("/")[-1],
                                          "[exported]" if ad.get("exported") == "true" else "[filter]"))
    libs = sorted({n.split("/")[2] for n in z.namelist() if n.startswith("lib/")})
    dexes = [n for n in z.namelist() if re.match(r"classes\d*\.dex$", n)]
    label = None
    pkg = str(d.get("package", ""))
    try:
        strs = arsc_global_strings(z.read("resources.arsc"))
        m = re.match(r"@ref/0x([0-9a-f]+)", str(da.get("label", "")))
        if m:
            idx = int(m.group(1), 16)
            if idx < len(strs):
                label = "%s（资源表 ID 直取，需自洽校验）" % strs[idx]
        if label is None and pkg:
            tail = pkg.split(".")[-1]
            cands = [s for s in strs if s and len(s) < 40 and tail.lower() in s.lower()]
            if cands:
                label = "%s（按包名启发式匹配全局字符串池，非权威）" % sorted(cands, key=len)[0]
    except Exception:
        pass
    size = os.path.getsize(path)
    print("APK        : %s" % path)
    print("  size     : %s bytes (%.1f MiB)" % (f"{size:,}", size / 1048576))
    print("  sha256   : %s" % hashlib.sha256(open(path, "rb").read()).hexdigest())
    print("  package  : %s" % d.get("package"))
    print("  version  : %s (code %s)" % (d.get("versionName"), d.get("versionCode")))
    print("  sdk      : min %s / target %s / compile %s" %
          (sdk.get("minSdkVersion"), sdk.get("targetSdkVersion"), d.get("compileSdkVersion")))
    print("  label    : %s" % label)
    print("  debug    : %s   extractNativeLibs=%s" % (da.get("debuggable"), da.get("extractNativeLibs")))
    print("  abis     : %s" % (", ".join(libs) or "无 .so"))
    print("  dex      : %d 个 %s" % (len(dexes), sorted(dexes) if len(dexes) > 1 else ""))
    print("  assets   : %d 项" % len([n for n in z.namelist() if n.startswith("assets/")]))
    print("  perms    : %s" % (", ".join(p.split(".")[-1] for p in perms if p) or "无"))
    print("  exported : %s" % (", ".join(exporters) or "无"))


def cmd_manifest(path):
    z = zipfile.ZipFile(path)
    keep = ("manifest", "uses-sdk", "application", "activity", "activity-alias", "service",
            "provider", "receiver", "uses-permission", "uses-feature", "meta-data", "intent-filter",
            "uses-library", "queries", "permission")
    for depth, tag, attrs, _text in parse_axml(z.read("AndroidManifest.xml")):
        if tag in keep:
            a = " ".join('%s="%s"' % kv for kv in attrs)
            print("  " * depth + "<%s %s>" % (tag, a[:400] + (" ..." if len(a) > 400 else "")))


def cmd_sign(path):
    r = apk_signature(path)
    print("APK: %s (%s bytes)" % (path, f"{os.path.getsize(path):,}"))
    print("  方案: %s" % ", ".join(r["schemes"]))
    seen = set()
    for c in r["certs"]:
        if c["sha256"] in seen:
            continue
        seen.add(c["sha256"])
        print("  [%s] cert sha256=%s" % (c.get("scheme"), c["sha256"]))
        print("        subject: %s" % (_fmt_name(c["subject"]) if isinstance(c["subject"], list) else c["subject"]))
        print("        issuer : %s" % (_fmt_name(c["issuer"]) if isinstance(c["issuer"], list) else c["issuer"]))
        print("        serial : %s" % c.get("serial"))
        print("        valid  : %s -> %s" % (c.get("not_before"), c.get("not_after")))
        print("        sigalg : %s" % c.get("sigalg"))
    # 各方案的签名人是否一致（不一致 = 值得警惕的信号）
    by_scheme = {}
    for c in r["certs"]:
        by_scheme.setdefault(c.get("scheme"), set()).add(c["sha256"])
    flat = {h for s in by_scheme.values() for h in s}
    if len(by_scheme) > 1:
        print("  ⇒ v1/v2/v3 签名人%s（各方案证书集合：%s）"
              % ("一致" if len(flat) == 1 else "**不一致——请追查原因**",
                 ", ".join("%s:%d个" % (k, len(v)) for k, v in by_scheme.items())))
    serials = {c.get("serial") for c in r["certs"]}
    if "0x936eacbe07f201df" in serials or "0xf300d060" in str(serials):
        print("  ⚠ 命中 Android SDK 公共 debug keystore（serial 0x936eacbe07f201df，私钥全网公开）："
              "任何人都能伪造同名同签名的『合法升级』覆盖安装本应用。")
    if any(k in str(serials) for k in ("0x1",)) and len(r["schemes"]) == 1:
        print("  · 提示：只带 v2 且序号 0x1，常见于开发者自建 debug keystore（与上面的公共 key 不同）。")


def cmd_assets(path, top=40):
    z = zipfile.ZipFile(path)
    rows = []
    for i in z.infolist():
        if i.filename.startswith(("assets/", "lib/")):
            extra = ""
            if i.filename.endswith((".tzst", ".zst", ".tzst".replace("tzst", "zst"))):
                with z.open(i.filename) as f:
                    sz = zstd_declared_size(f.read(20))
                extra = "  (zstd 声明 %s)" % (f"{sz/1048576:.1f} MB" if sz else "未知")
            rows.append((i.file_size, i.filename, extra))
    rows.sort(reverse=True)
    print("APK: %s — assets/lib 按体积排序（top %d / 共 %d）" % (path, top, len(rows)))
    for sz, name, extra in rows[:top]:
        print("  %9.2f MB  %s%s" % (sz / 1048576, name, extra))


def cmd_compare(a_path, b_path):
    a, b = zipfile.ZipFile(a_path), zipfile.ZipFile(b_path)
    ka = {i.filename: i for i in a.infolist()}
    kb = {i.filename: i for i in b.infolist()}
    common = set(ka) & set(kb)
    same = [n for n in common if ka[n].file_size == kb[n].file_size and ka[n].CRC == kb[n].CRC]
    changed = sorted(n for n in common if n not in set(same))
    only_a, only_b = sorted(set(ka) - set(kb)), sorted(set(kb) - set(ka))
    print("A(参照/官方) : %s  %s bytes" % (a_path, f"{os.path.getsize(a_path):,}"))
    print("B(待鉴定)   : %s  %s bytes" % (b_path, f"{os.path.getsize(b_path):,}"))
    print("  共同条目 %d ：字节一致 %d，被改 %d；仅 A 有 %d；仅 B 有 %d"
          % (len(common), len(same), len(changed), len(only_a), len(only_b)))
    if common and len(same) / len(common) > 0.9:
        print("  ⇒ 高度一致：B 很可能是对 A 的『原地改写』（改包/汉化/整合），而非独立构建")
    if changed:
        print("  --- 被改 ---")
        for n in changed:
            print("    ~ %-46s %10d -> %d" % (n[:46], ka[n].file_size, kb[n].file_size))
    for tag, lst, m in (("仅 A 有（被删）", only_a, ka), ("仅 B 有（新增）", only_b, kb)):
        if lst:
            print("  --- %s ---" % tag)
            for n in lst:
                print("    %s %-46s %10d" % ("-" if m is ka else "+", n[:46], m[n].file_size))


def cmd_urls(path, min_len=6):
    z = zipfile.ZipFile(path)
    pat = re.compile(rb"(?:https?://|wss?://)[\x21-\x7e]{%d,}" % min_len)
    dom = re.compile(rb"\b(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+(?:com|cn|net|org|io|top|xyz|vip|club|app|dev|me|cc)\b")
    hits, seen = Counter(), set()
    for n in z.namelist():
        if not re.match(r"classes\d*\.dex$", n) and not n.endswith(".so") and not n.startswith("assets/"):
            continue
        if z.getinfo(n).file_size > 200 * 1048576:
            continue
        data = z.read(n)
        for m in pat.finditer(data):
            s = m.group().decode("latin1")
            if s not in seen:
                seen.add(s); hits[s] += 1
        for m in dom.finditer(data):
            s = m.group().decode("latin1")
            if s not in seen:
                seen.add(s); hits[s] += 1
    print("APK: %s — dex/so/assets 中的 URL 与域名（共 %d 条）" % (path, len(hits)))
    for s, c in hits.most_common(200):
        print("  %4d×  %s" % (c, s))


def main(argv):
    if len(argv) < 3:
        print(__doc__)
        return 1
    cmd, args = argv[1], argv[2:]
    if cmd == "info":
        cmd_info(args[0])
    elif cmd == "manifest":
        cmd_manifest(args[0])
    elif cmd == "sign":
        cmd_sign(args[0])
    elif cmd == "assets":
        top = int(args[args.index("--top") + 1]) if "--top" in args else 40
        cmd_assets(args[0], top)
    elif cmd == "compare":
        cmd_compare(args[0], args[1])
    elif cmd == "urls":
        cmd_urls(args[0])
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
