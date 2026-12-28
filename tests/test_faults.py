"""Planted defects are noticed: the drawn family of sketch.py is damaged in one place at a time (faults.py).

Each defect names the check that finds it. The ones nothing finds yet say why, and the test holds them to it: when a new
rule notices one, it fails until the note is taken away. So the list of what the tool misses is always true.
"""

import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), HERE]

import faults  # noqa: E402
import sketch  # noqa: E402

NOTICED = [f for f in faults.FAULTS if not f.missed]
MISSED = [f for f in faults.FAULTS if f.missed]
ASKED_OF_A_SOUND_FAMILY = {"layout.legacy_kern"}  # the family has no legacy kern table: a choice the tool asks about


@pytest.fixture(scope="module")
def sound(tmp_path_factory):
    """{is it for variable fonts: (files, style to damage, findings of the sound family)}"""
    folder = tmp_path_factory.mktemp("sound")
    out = {}
    for variable, files, style in ((False, sketch.family(folder / "family"), "Bold"), (True, sketch.variable(folder / "variable"), None)):
        out[variable] = files, style, faults.findings([(p, os.path.basename(p)) for p in files])
    return out


def after(item, sound, folder, only=None):
    files, style, before = sound[item.group == faults.VARIABLE]
    return faults.asked(before, faults.findings(faults.plant(item, files, style, folder), only))


def test_the_sound_family_asks_for_nothing(sound):
    for files, _, before in sound.values():
        loud = {f"{i['check']}: {i['summary']}" for i in before.values() if i["action"] != "ok" and i["check"] not in ASKED_OF_A_SOUND_FAMILY}
        assert not loud, loud


@pytest.mark.parametrize("item", NOTICED, ids=lambda f: f.id)
def test_defect_is_noticed(item, sound, tmp_path):
    assert item.notices, f"{item.id}: name the check that finds it, or say why none does"
    assert after(item, sound, str(tmp_path), only=[item.notices]) == [item.notices], item.title


@pytest.mark.parametrize("item", MISSED, ids=lambda f: f.id)
def test_defect_is_still_missed(item, sound, tmp_path):
    found = after(item, sound, str(tmp_path))
    assert not found, f"{item.title}: {', '.join(found)} notices it now. Name the check in faults.py and take the note away."
