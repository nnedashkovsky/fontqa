#!/usr/bin/env python3
"""Add the East Asian legacy character sets to core/data/charsets.json, from Python's own codecs (no download).

    python scripts/add_cjk_charsets.py [data-folder]

With a data folder, two newer sets are added from files downloaded on 2026-11-30 (they are not kept in the repository):
  HKSCS2016.json   https://www.digitalpolicy.gov.hk/open_data/ccli/HKSCS2016.json   the 5 033 characters of the current HKSCS,
                   Digital Policy Office of Hong Kong (CCLI), data.gov.hk; only the code points are used
  index-big5.txt   https://encoding.spec.whatwg.org/index-big5.txt                 Big5 as browsers decode it (WHATWG Encoding Standard)

Each set is every printable character the code page can encode (private-use user-defined areas left out):
  Traditional Chinese  Big5 as Windows has it (cp950), and Big5-HKSCS as of 2004 (Python's codec)
  Simplified Chinese   GBK (cp936)
  Japanese             Shift JIS with the Windows extensions (cp932)
  Korean               KS X 1001 with the Windows extension (cp949)
The current HKSCS and the WHATWG Big5 table are newer than these codecs: see the data folder below.
Sets are marked "optional": a delivery that has under 2 % of one does not list it.
"""

import json
import os
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))

from core import charsets as cs  # noqa: E402

TARGET = os.path.join(HERE, "..", "core", "data", "charsets.json")

SETS = [("Traditional Chinese: Big5 (cp950)", "cp950", "Windows' Big5, the Traditional Chinese standard in Taiwan"),
        ("Traditional Chinese: Big5-HKSCS (2004)", "big5hkscs", "Big5 with the Hong Kong additions as of 2004 (Python's codec); "
         "the current set is listed separately"),
        ("Simplified Chinese: GBK (cp936)", "cp936", "GBK, the Simplified Chinese extension of GB 2312"),
        ("Japanese: Shift JIS (cp932)", "cp932", "JIS X 0208 with the Windows extensions"),
        ("Korean: KS X 1001 (cp949)", "cp949", "KS X 1001 with the Windows extension")]


def printable(codec):
    out = set()
    for lead in range(0x81, 0xFF):
        for trail in range(0x40, 0xFF):
            try:
                ch = bytes([lead, trail]).decode(codec)
            except UnicodeDecodeError:
                continue
            if len(ch) == 1 and ord(ch) > 0x7F and unicodedata.category(ch) not in ("Co", "Cc", "Cn", "Cs"):
                out.add(ord(ch))
    for b in range(0xA1, 0xE0):  # single-byte katakana of Shift JIS and the like
        try:
            ch = bytes([b]).decode(codec)
        except UnicodeDecodeError:
            continue
        if len(ch) == 1 and unicodedata.category(ch) not in ("Co", "Cc", "Cn", "Cs"):
            out.add(ord(ch))
    return out


def hkscs_current(folder):
    with open(os.path.join(folder, "HKSCS2016.json"), encoding="utf-8-sig") as fh:
        return {int(r["codepoint"], 16) for r in json.load(fh)}


def whatwg_big5(folder):
    import re
    out = set()
    with open(os.path.join(folder, "index-big5.txt"), encoding="utf-8") as fh:
        for line in fh:
            m = re.match(r"\s*\d+\s+0x([0-9A-Fa-f]+)", line)
            if m and unicodedata.category(chr(int(m.group(1), 16))) not in ("Co", "Cc", "Cn", "Cs"):
                out.add(int(m.group(1), 16))
    return out


def main(folder=None):
    with open(TARGET, encoding="utf-8") as fh:
        raw = json.load(fh)
    for name, codec, note in SETS:
        cps = printable(codec)
        raw[name] = cs.encode(cps)
        raw["_meta"][name] = {"script": "Hani", "group": "East Asian", "note": note, "optional": True}
        print(f"{name}: {len(cps)} characters")
    raw["_source"] = raw["_source"].rstrip(".") + "; East Asian legacy code pages (Python codecs)"
    if folder:
        for name, cps, note in (("Hong Kong: HKSCS (current, 5 033)", hkscs_current(folder),
                                 "the characters of the current Hong Kong Supplementary Character Set (CCLI, Digital Policy Office), "
                                 "which Big5 alone does not contain"),
                                ("Traditional Chinese: Big5 as browsers read it (WHATWG)", whatwg_big5(folder),
                                 "the Big5 table of the WHATWG Encoding Standard: Windows' Big5 plus the HKSCS characters")):
            raw[name] = cs.encode(cps)
            raw["_meta"][name] = {"script": "Hani", "group": "East Asian", "note": note, "optional": True}
            print(f"{name}: {len(cps)} characters")
        raw["_source"] += "; HKSCS-2016 code points (Digital Policy Office, Hong Kong); Big5 index (WHATWG Encoding Standard)"
    with open(TARGET, "w", encoding="utf-8") as fh:
        json.dump(raw, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"{os.path.getsize(TARGET) / 1024:.0f} KB")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
