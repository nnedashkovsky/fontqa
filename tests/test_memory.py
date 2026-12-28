"""A run that remembers the last one says what a full run says, to the byte, and reads only what changed (core/memory.py)."""

import json
import os
import shutil
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), HERE]

from core import attachments, inventory  # noqa: E402
from core.checks import REGISTRY  # noqa: E402
from core.inspection import run  # noqa: E402
from core.memory import Memory  # noqa: E402
from core import memory  # noqa: E402
from core.report_html import render  # noqa: E402
import faults  # noqa: E402
import fontkit as fk  # noqa: E402
import sketch  # noqa: E402
import ufokit as uk  # noqa: E402

DAY = "2026-12-28"


def report(paths, keep=None, **how):
    facts = inventory.facts_for(paths)
    r = run(paths, facts=[dict(f) for f in facts], today=DAY, keep=keep, **how)
    assert not r["errors"]
    views = attachments.views_for(paths, facts, keep)
    return json.dumps(r, ensure_ascii=False, sort_keys=True), render(r, attachments.specimen_section(views), attachments.names(views, True))


def same(paths, keep, **how):
    """The run with the memory against a full one; how many questions were put to the fonts."""
    quick, full = report(paths, keep, **how), report(paths, **how)
    assert quick == full
    return keep.asked


@pytest.fixture(scope="module")
def drawn(tmp_path_factory):
    return sketch.family(tmp_path_factory.mktemp("drawn"))


def test_a_changed_style_is_the_only_one_read(drawn, tmp_path):
    keep = Memory()
    paths = [(p, os.path.basename(p)) for p in drawn]
    first = same(paths, keep)
    assert first > 100 and not keep.known
    assert same(paths, keep) == 0
    bold = faults.plant_many(["dot_lost", "doubled", "kern_lost", "figure_left_out", "x_height", "double_space"], drawn, "Bold", tmp_path)
    assert same(bold, keep) == first / len(drawn)
    assert same(paths, keep) == first / len(drawn)  # the old one is back: only one state of a file is remembered


def test_files_come_and_go(drawn, tmp_path):
    keep = Memory()
    paths = [(p, os.path.basename(p)) for p in drawn]
    first = same(paths, keep)
    assert same(paths[1:], keep) == 0
    assert same(paths, keep) == first / len(drawn)
    renamed = [(p, "Desktop/" + rel) for p, rel in paths]  # the place in the delivery is part of what the checks look at
    assert same(renamed, keep) == first + len(drawn)  # and files in such a folder are asked for their names too


def test_other_settings_ask_only_what_was_not_asked(drawn):
    keep = Memory()
    paths = [(p, os.path.basename(p)) for p in drawn]
    few = same(paths, keep, level="designer")
    every = same(paths, keep, level="engineer")
    assert few and every
    assert same(paths, keep, level="designer") == 0
    assert same(paths, keep, preset="outlines") == 0
    assert same(paths, keep, level="engineer") == 0
    refused = {rel: "ok" for _, rel in paths}
    assert same(paths, keep, ots=refused) == len(paths)  # one more question, whether browsers take the file
    refused[paths[0][1]] = "cmap: failed to parse"
    assert same(paths, keep, ots=refused) == 1
    assert same(paths, keep, ots=refused, charsets={"Mine": {0x41, 0x1F600}}) == 0


def test_copies_of_a_style_and_web_fonts(tmp_path):
    folder = str(tmp_path / "Acme")
    fk.family(folder)
    paths = inventory.collect([folder])
    keep = Memory()
    same(paths, keep)
    changed = next(p for p, rel in paths if rel.endswith("Bold.ttf") and "Desktop" in rel)
    fk.build(changed, style="Bold", widths={0x41: 640})
    assert 0 < same(paths, keep) < 120
    os.remove(changed)
    paths = [x for x in paths if x[0] != changed]
    same(paths, keep)  # the web copy leads its group now


def test_variable_fonts_and_sources(tmp_path):
    keep = Memory()
    folder = str(tmp_path / "vf")
    paths = [(p, os.path.basename(p)) for p in sketch.variable(folder)]
    same(paths, keep)
    assert same(faults.plant_many(["frozen", "axis_range"], [p for p, _ in paths], None, tmp_path), keep)
    source = tmp_path / "Src-Regular.ufo"
    uk.ufo(str(source))
    keep = Memory()
    assert same(inventory.collect([str(source)]), keep)
    assert same(inventory.collect([str(source)]), keep) == 0  # compiled anew, the same bytes


def test_a_font_that_cannot_be_read_and_a_check_that_stops(drawn, tmp_path):
    keep = Memory()
    broken = str(tmp_path / "Broken.ttf")
    with open(drawn[0], "rb") as fh:
        data = fh.read()
    with open(broken, "wb") as fh:
        fh.write(data[:len(data) // 3])
    paths = [(broken, "Broken.ttf")] + [(p, os.path.basename(p)) for p in drawn[1:]]
    same(paths, keep)
    shutil.copy(drawn[0], broken)
    assert 0 < same(paths, keep)
    view = keep.view(broken, inventory.facts_for([(broken, "Broken.ttf")])[0])
    check = next(c for c in REGISTRY if c.id == "source.files")  # not asked of this font so far
    said = [keep.answer(check, view, ask) for ask in (lambda: None, lambda: ["now it works"], lambda: ["not asked"])]
    assert said == [None, ["now it works"], ["now it works"]]


def test_what_is_too_much_is_not_kept(drawn, monkeypatch):
    paths = [(p, os.path.basename(p)) for p in drawn]
    glyphs = inventory.facts_for(paths)[0]["glyphs"]["count"]
    monkeypatch.setattr(memory, "GLYPHS", 2 * glyphs + 1)
    keep = Memory()
    first = same(paths, keep)
    assert same(paths, keep) == first / 2
