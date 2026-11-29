"""A character set written by a person: text, code points, glyph names or a FontLab .nam file.

    parse("ABC ÀÉ€")                    characters (spaces and line breaks are ignored)
    parse("U+0041 U+0410-044F 0x20AC")  code points and ranges (U+ or 0x is required: "ABC" is three letters)
    parse("A Aacute uni20AC u1F600")    glyph names: uniXXXX, uXXXXX, Adobe Glyph List names
    parse(text, "House.nam")            FontLab name list: "0x0041 A" per line, % and # start comments

A text with at least one U+/0x code or uniXXXX/uXXXXX name is read as a list of tokens (every other token is an
Adobe Glyph List name, or a single character); any other text is read as characters. A name that is none of these is
an error: a mistake in a set must not become a silent gap.
"""

import re

from fontTools import agl

CODE = re.compile(r"^(?:U\+|0x)([0-9A-Fa-f]{1,6})(?:-(?:U\+|0x)?([0-9A-Fa-f]{1,6}))?$", re.I)
UNI = re.compile(r"^uni((?:[0-9A-F]{4})+)$")
UNI_LONG = re.compile(r"^u([0-9A-F]{4,6})$")


class CharsetError(ValueError):
    pass


def _code(token):
    m = CODE.match(token)
    if not m:
        return None
    lo = int(m.group(1), 16)
    hi = int(m.group(2), 16) if m.group(2) else lo
    if lo > hi or hi > 0x10FFFF:
        raise CharsetError(f"not a valid range: {token}")
    return set(range(lo, hi + 1))


def _name(token):
    m = UNI.match(token)
    if m:
        digits = m.group(1)
        return {int(digits[i:i + 4], 16) for i in range(0, len(digits), 4)}
    m = UNI_LONG.match(token)
    if m:
        return {int(m.group(1), 16)}
    base = token.split(".")[0]  # alternates (a.sc) are not characters; the base name is
    try:
        text = agl.toUnicode(base)
    except Exception:
        text = ""
    if text and base not in ("", ".notdef"):
        return {ord(c) for c in text}
    return None


def parse(text, filename=None):
    """The set of code points the text describes."""
    out = set()
    if filename and filename.lower().endswith(".nam"):
        for line in text.splitlines():
            line = line.strip()
            if not line or line[0] in "%#":
                continue
            first = line.split()[0]
            got = _code(first) or _code("0x" + first) if re.match(r"^[0-9A-Fa-f]+$", first) else _code(first)
            if got is None:
                raise CharsetError(f"not a code point in the name list: {line[:40]!r}")
            out |= got
        return out
    tokens = re.split(r"[\s,;]+", text.strip())
    tokens = [t for t in tokens if t]
    if any(_code(t) is not None or UNI.match(t) or UNI_LONG.match(t) for t in tokens):
        for t in tokens:
            got = _code(t)
            if got is None:
                got = _name(t) if len(t) > 1 else {ord(t)}
            if got is None:
                raise CharsetError(f"not a character, code point or glyph name: {t!r}")
            out |= got
        return out
    return {ord(c) for c in text if not c.isspace()}


def name_of(filename, fallback="My character set"):
    """A set's name from its file name: 'House Latin.nam' -> 'House Latin'."""
    stem = re.sub(r"\.[A-Za-z0-9]+$", "", (filename or "").split("/")[-1]).strip()
    return stem or fallback
