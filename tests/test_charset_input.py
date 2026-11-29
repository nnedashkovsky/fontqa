"""Own character sets: five ways to write one set, and the check that holds a font to it."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.charset_input import CharsetError, name_of, parse  # noqa: E402

SET = {0x41, 0x42, 0x43, 0xC0, 0xC9, 0x20AC, 0x7A}

FORMS = {
    "characters": ("ABC ÀÉ€\nz", None),
    "codes": ("U+0041 U+0042 U+0043 0xC0 0xC9 0x20AC 0x7A", None),
    "ranges and names": ("U+0041-0043 u00C0 uni00C9 Euro z", None),
    "glyph names": ("A B C Agrave Eacute Euro z uni20AC", None),
    "name list": ("%%FONTLAB NAMELIST\n0x0041 A\n0x0042 B\n# comment\n0x0043 C\n0x00C0 Agrave\n0xC9\n0x20AC Euro\n0x7A z", "House.nam"),
}


@pytest.mark.parametrize("form", sorted(FORMS))
def test_every_form_gives_the_same_set(form):
    text, filename = FORMS[form]
    assert parse(text, filename) == SET


def test_letters_that_look_like_hex_are_letters():
    assert parse("ABC DEF") == {ord(c) for c in "ABCDEF"}


def test_a_mistake_is_an_error_not_a_gap():
    with pytest.raises(CharsetError):
        parse("U+0041 NoSuchGlyph.name")
    with pytest.raises(CharsetError):
        parse("U+0410-0400")


def test_name_from_file():
    assert name_of("sets/House Latin.nam") == "House Latin"
    assert name_of("") == "My character set"


def test_required_set_reports_what_is_missing_and_is_silent_when_complete(tmp_path):
    from test_checks import inspect, one
    one(tmp_path)
    full = inspect(tmp_path, only=["charset.required"], charsets={"House Latin": parse("ABC ÀÉ")})
    assert not full["issues"]
    short = inspect(tmp_path, only=["charset.required"], charsets={"House Latin": parse("ABC ÀÉ€ Ā")})
    [issue] = short["issues"]
    assert "House Latin" in issue["summary"] and "1 character of" in issue["summary"]
    assert issue["glyphs"] == ["U+0100 Ā"]
    names = short["charsets"]["sets"]
    assert list(names)[0] == "House Latin" and names["House Latin"]["group"] == "Yours"
    assert short["charsets"]["groups"][0]["have"]["House Latin"] == 6 and names["House Latin"]["total"] == 7  # only Ā is missing


def test_without_a_set_the_check_is_not_performed(tmp_path):
    from test_checks import inspect, one
    one(tmp_path)
    result = inspect(tmp_path, only=["charset.required"])
    assert "The project's own character sets are complete" in result["summary"]["not_performed"]
