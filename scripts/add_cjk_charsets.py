#!/usr/bin/env python3
"""Add the East Asian legacy character sets to core/data/charsets.json, from Python's own codecs (no download).

    python scripts/add_cjk_charsets.py

Each set is every printable character the code page can encode (private-use user-defined areas left out):
  Traditional Chinese  Big5 as Windows has it (cp950), and Big5-HKSCS as of 2004 (Python's codec)
  Simplified Chinese   GBK (cp936)
  Japanese             Shift JIS with the Windows extensions (cp932)
  Korean               KS X 1001 with the Windows extension (cp949)
The current HKSCS standard and the WHATWG Big5 table are newer than these codecs: load them as your own set.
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
         "the current HKSCS adds more, load it as your own set"),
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


def main():
    with open(TARGET, encoding="utf-8") as fh:
        raw = json.load(fh)
    for name, codec, note in SETS:
        cps = printable(codec)
        raw[name] = cs.encode(cps)
        raw["_meta"][name] = {"script": "Hani", "group": "East Asian", "note": note, "optional": True}
        print(f"{name}: {len(cps)} characters")
    raw["_source"] = raw["_source"].rstrip(".") + "; East Asian legacy code pages (Python codecs)"
    with open(TARGET, "w", encoding="utf-8") as fh:
        json.dump(raw, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"{os.path.getsize(TARGET) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
