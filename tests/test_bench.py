"""The test bench (core/bench.py): what a font does with a text, and where each kerning value comes from."""

import os

import pytest

import fontkit as fk
from core import bench, inventory, languages
from core.samples import SENTENCES
from test_checks import LANGS, W, features_font, one

KERNING = LANGS + """
@A = [uni0041 uni00C1];
@V = [uni0056 uni0057];
feature kern {
  pos uni0041 uni0056 -80;
  pos @A @V -50;
  subtable;
  pos [uni0041 uni0054] [uni0056 uni006F] -30;
} kern;
"""
SWAPS = LANGS + """
feature liga { sub uni0066 uni0069 by uni0066_uni0069; } liga;
feature salt { sub uni0061 from [uni0061.a uni0061.b]; } salt;
feature ss01 { featureNames { name "Round a"; }; sub uni0061 by uni0061.a; } ss01;
"""
ALTS = {"uni0066_uni0069": (900, fk.CAP), "uni0061.a": (600, 500), "uni0061.b": (650, 500)}


@pytest.fixture(autouse=True)
def fresh():
    bench.reset()
    yield
    bench.reset()


def opened(path):
    """call() for one file, with its facts sent once, as the page does."""
    facts = inventory.facts_for([(path, os.path.basename(path))])[0]
    first = [facts]
    return lambda fn, /, **args: bench.call(fn, path, first.pop() if first else None, args)


def pair(answer, a, b):
    return next(p for p in answer["pairs"] if (p["a"], p["b"]) == (a, b))


# ------------------------------------------------------------------ kerning

def test_kerning_names_the_rule_behind_the_value(tmp_path):
    ask = opened(one(tmp_path, fea=KERNING))
    got = ask("kerning", text="AV AW \u00c1V To HH")
    exception = pair(got, "uni0041", "uni0056")
    assert exception["value"] == -80
    assert [s["kind"] for s in exception["sources"]] == ["pair"]
    # the class rule and the third subtable hold a value for the same pair that is never reached
    assert {h["value"] for h in exception["hidden"]} == {-50, -30}
    by_class = pair(got, "uni0041", "uni0057")
    assert by_class["value"] == -50 and by_class["sources"][0]["kind"] == "class"
    assert by_class["sources"][0]["left"] == ["uni0041", "uni00C1"] and by_class["sources"][0]["right"] == ["uni0056", "uni0057"]
    assert pair(got, "uni00C1", "uni0056")["value"] == -50
    later = pair(got, "uni0054", "uni006F")
    assert later["value"] == -30 and later["sources"][0]["subtable"] > by_class["sources"][0]["subtable"]
    nothing = pair(got, "uni0048", "uni0048")
    assert nothing["value"] == 0 and not nothing["sources"] and not nothing["hidden"]


def test_the_applied_value_is_the_sum_of_the_rules_found(tmp_path):
    ask = opened(one(tmp_path, fea=KERNING))
    # no pair whose second glyph is without a class: HarfBuzz 8 looks further for those, 11 does not
    for p in ask("kerning", text="AVAW To WAVE \u00c1W")["pairs"]:
        assert p["value"] == sum(s["value"] for s in p["sources"]), p


def test_kerning_of_the_old_table(tmp_path):
    from test_checks import add_legacy_kern
    got = opened(one(tmp_path, mutate=add_legacy_kern))("kerning", text="AV")
    assert got["table"] == "kern"
    assert got["pairs"][0]["value"] == -50 and got["pairs"][0]["sources"][0]["kind"] == "table"
    row = opened(one(tmp_path, mutate=add_legacy_kern))("kerning", text="AVAV")["pairs"]
    assert [p["value"] for p in row] == [-50, 0, -50]


def test_kerning_from_right_to_left(tmp_path):
    fea = "languagesystem DFLT dflt;\nlanguagesystem hebr dflt;\nfeature kern { pos uni05D0 <-40 0 -40 0> uni05D1 <0 0 0 0>; } kern;\n"
    ask = opened(one(tmp_path, chars=W + [0x5D0, 0x5D1, 0x5D2], fea=fea))
    got = ask("kerning", text="\u05d0\u05d1\u05d2")["pairs"]
    assert [(p["a"], p["b"], p["value"], p["rtl"]) for p in got] == [("uni05D0", "uni05D1", -40, True), ("uni05D1", "uni05D2", 0, True)]
    assert [g["g"] for g in ask("line", text="\u05d0\u05d1\u05d2")["glyphs"]] == ["uni05D2", "uni05D1", "uni05D0"]


def test_a_font_without_kerning(tmp_path):
    got = opened(one(tmp_path))("kerning", text="AV")
    assert got["table"] == "" and got["pairs"][0]["value"] == 0


def test_kerning_that_varies(tmp_path):
    fea = LANGS + "feature kern { pos uni0041 uni0056 %d; } kern;\n"
    path = fk.variable(tmp_path, statics=False, feas=(fea % -20, fea % -80))[0]
    ask = opened(path)
    values = [ask("kerning", text="AV", location={"wght": w})["pairs"][0]["value"] for w in (400, 550, 700)]
    assert values == [-20, -50, -80]
    assert ask("kerning", text="AV", location={"wght": 700})["pairs"][0]["sources"][0]["varies"]


def test_hidden_pairs_give_a_text(tmp_path):
    ask = opened(one(tmp_path, fea=LANGS + "feature kern {\n  pos [uni0041 uni0056] [uni0041 uni0056] -50;\n  subtable;\n"
                                           "  pos [uni0041 uni0054] [uni0054 uni0059] -30;\n} kern;\n"))
    text = ask("hidden_pairs")["text"]
    assert "AT" in text and "AY" in text
    assert any(p["hidden"] for p in ask("kerning", text=text)["pairs"])


# ------------------------------------------------------------------ features

def test_before_and_after_a_ligature(tmp_path):
    ask = opened(one(tmp_path, chars=W, extra_glyphs=ALTS, fea=SWAPS))
    parts = ask("before_after", text="Hfi!", tag="liga")["parts"]
    assert [p["change"] for p in parts] == ["", "glyphs", ""]
    assert parts[1]["text"] == "fi"
    assert [x["g"] for x in parts[1]["off"]] == ["uni0066", "uni0069"] and [x["g"] for x in parts[1]["on"]] == ["uni0066_uni0069"]


def test_an_alternate_is_chosen_by_its_number(tmp_path):
    ask = opened(one(tmp_path, chars=W, extra_glyphs=ALTS, fea=SWAPS))
    on = lambda n: ask("before_after", text="a", tag="salt", value=n)["parts"][0]["on"][0]["g"]
    assert (on(1), on(2)) == ("uni0061.a", "uni0061.b")
    assert ask("feature_rows", tag="salt")["choices"] == 2


def test_features_with_names_and_contents(tmp_path):
    ask = opened(one(tmp_path, chars=W, extra_glyphs=ALTS, fea=SWAPS))
    feats = {f["tag"]: f for f in ask("features")}
    assert feats["ss01"]["own"] == "Round a" and feats["ss01"]["name"] == "Stylistic set 1"
    assert feats["liga"]["count"] == 1
    rows = ask("feature_rows", tag="liga")
    assert rows["total"] == 1 and rows["rows"][0]["kind"] == "ligature" and rows["sample"] == "fi"


# ------------------------------------------------------------------ glyphs

def test_one_glyph(tmp_path):
    ask = opened(features_font(tmp_path))
    g = ask("glyph", name="uni0041")
    assert g["codes"] == [[0x41, "LATIN CAPITAL LETTER A"]] and g["contours"] == 1 and len(g["nodes"]) == 4
    assert (g["lsb"], g["rsb"]) == (g["box"][0], g["w"] - g["box"][2])
    assert g["anchors"] == [{"at": [300, 700], "role": "takes", "with": ["uni0301"], "count": 1}]
    figure = ask("glyph", name="uni0030")
    assert {"tag": "tnum", "kind": "one to one", "in": ["uni0030"], "out": ["uni0030.tf"]} in figure["becomes"]
    assert ask("glyph", name="uni0030.tf")["made_by"][0]["in"] == ["uni0030"]


def test_the_index_lists_every_glyph_in_font_order(tmp_path):
    path = features_font(tmp_path)
    from fontTools.ttLib import TTFont
    rows = opened(path)("index")["glyphs"]
    assert [r[0] for r in rows] == TTFont(path).getGlyphOrder()
    assert next(r for r in rows if r[0] == "uni0041")[1] == [0x41]


def test_outlines_follow_the_axes(tmp_path):
    ask = opened(fk.variable(tmp_path, statics=False)[0])
    at = lambda w: ask("outlines", names=["uni0041"], location={"wght": w})["uni0041"]["box"]
    assert at(400) != at(550) != at(700)


def test_a_line_over_its_static(tmp_path):
    paths = fk.variable(tmp_path)
    vf = opened(paths[0])("line", text="Han", location={"wght": 700})
    static = opened(next(p for p in paths if p.endswith("Bold.ttf")))("line", text="Han")
    assert [g["ax"] for g in vf["glyphs"]] == [g["ax"] for g in static["glyphs"]]


@pytest.mark.parametrize("flavor", ["woff", "woff2"])
def test_a_packed_font_is_shaped_too(tmp_path, flavor):
    path = one(tmp_path, f"T-Regular.{flavor}", fea=KERNING, flavor=flavor)
    assert opened(path)("kerning", text="AV")["pairs"][0]["value"] == -80


def test_places_of_characters_beyond_the_basic_plane(tmp_path):
    ask = opened(one(tmp_path, chars=W + [0x1F600]))
    assert [g["c"] for g in ask("line", text="A\U0001f600V")["glyphs"]] == [0, 1, 2]


def test_a_new_set_forgets_the_old_fonts(tmp_path):
    path = one(tmp_path, fea=KERNING)
    assert opened(path)("kerning", text="AV")["pairs"][0]["value"] == -80
    one(tmp_path)  # the same path, another font
    bench.reset()
    assert opened(path)("kerning", text="AV")["pairs"][0]["value"] == 0


# ------------------------------------------------------------------ texts

# CLDR lists the characters in common use; these two stand in the classical text and nowhere in a newspaper
CLASSICAL = {"zh-Hans": set("昃盈"), "zh-Hant": set("昃盈")}


def alphabet(lang):
    return {c for lo, up in lang["letters"] for c in (lo or "") + (up or "")}


@pytest.mark.parametrize("tag", sorted(SENTENCES))
def test_a_sentence_uses_the_letters_of_its_language(tag):
    lang = next(x for x in languages.database()["languages"] if x["tag"] == tag)
    letters = CLASSICAL.get(tag, set()) | alphabet(lang) | set("abcdefghijklmnopqrstuvwxyz" if lang["script"] == "Latn" else "")
    folded = {c.lower() for c in letters} | letters
    strange = {c for c in SENTENCES[tag] if c.isalpha() and c.lower() not in folded and c not in folded}
    assert not strange, f"{tag}: {sorted(strange)}"


def test_samples_need_only_what_the_font_has(tmp_path):
    ask = opened(one(tmp_path))
    got = ask("samples")
    assert {"Languages", "Spacing", "Kerning", "Figures", "Alphabets"} <= {s["group"] for s in got}
    for s in got:
        if s["group"] in ("Languages", "Spacing"):
            assert all(ord(c) in W for c in s["text"]), s["name"]
    assert not any("Cyrillic" in s["name"] or "Greek" in s["name"] for s in got)
