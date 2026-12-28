"""What a project has decided stays decided, comes back when there is more of it, and is never hidden silently (core/decisions.py)."""

import json
import os
import shutil
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), HERE]

from core import decisions as d, inventory  # noqa: E402
from core.inspection import run, settle  # noqa: E402
from core.memory import Memory  # noqa: E402
from core.report_html import render  # noqa: E402
from core.report_xlsx import render as workbook  # noqa: E402
import faults  # noqa: E402
import sketch  # noqa: E402

ROOT = os.path.dirname(HERE)
DAY, LATER = "2026-12-28", "2026-12-29"


@pytest.fixture(scope="module")
def sound(tmp_path_factory):
    return sketch.family(str(tmp_path_factory.mktemp("sound")))


def build(sound, folder, *what, style="Bold"):
    """The family with these defects in one style, all four files."""
    folder.mkdir(exist_ok=True)
    for path, rel in faults.plant_many(what, sound, style, str(folder)):
        if not os.path.samefile(os.path.dirname(path), folder):  # the ones without a defect are where they were
            shutil.copy(path, folder / rel)
    return [(str(folder / os.path.basename(p)), os.path.basename(p)) for p in sorted(sound)]


def found(result, check):
    return next(i for i in result["issues"] if i["check"] == check)


def test_what_is_settled_leaves_the_counts_and_stays_in_the_report(sound, tmp_path):
    paths = build(sound, tmp_path / "a", "doubled", "figure_left_out")
    first = run(paths, today=DAY)
    data = d.decide(d.empty(first["title"]), found(first, "outline.stray"), "accept", "a shadow", DAY)
    r = run(paths, today=DAY, decided=data)
    issue = found(r, "outline.stray")
    assert issue["settled"] and issue["decision"] == {"decision": "accept", "note": "a shadow", "on": DAY, "more": {}}
    assert [i["id"] for i in r["issues"]] == [i["id"] for i in first["issues"]]  # the numbers people quote do not move
    was, now = first["summary"], r["summary"]
    assert now["issues"] == was["issues"] - 1 and now["settled"] == 1
    assert now["verdict"]["fix"] == was["verdict"]["fix"] - 1
    assert now["verdict"]["limits"][-1] == "1 finding is settled and not counted here (1 accepted)."
    assert now["by_track"]["text"]["settled"] == 1 and now["by_category"][issue["category"]]["settled"] == 1
    html = render(r)
    assert "Settled <span class='count'>1</span>" in html and "a shadow" in html and issue["summary"] in html
    from openpyxl import load_workbook
    import io
    rows = list(load_workbook(io.BytesIO(workbook(r)))["Issues"].iter_rows(values_only=True))
    line = next(x for x in rows if x[0] == issue["id"])
    assert line[rows[0].index("Status")] == "Accepted" and line[rows[0].index("Comment")] == "a shadow"


def test_more_of_it_opens_the_finding_again_and_says_what_is_new(sound, tmp_path):
    first = run(build(sound, tmp_path / "a", "kern_lost"), today=DAY)
    issue = found(first, "layout.kern_family")
    seen = {style: items[:-2] for style, items in issue["about"].items()}
    data = d.decide(d.empty(), {**issue, "about": seen}, "false", "", DAY)
    r = run(build(sound, tmp_path / "a", "kern_lost"), today=DAY, decided=data)
    again = found(r, "layout.kern_family")
    assert not again["settled"] and again["status"] == "Open again"
    assert again["decision"]["more"] == {"Bold": issue["about"]["Bold"][-2:]}
    assert r["summary"]["issues"] == first["summary"]["issues"] and "settled" not in " ".join(r["summary"]["verdict"]["limits"])
    assert "Open again, there is more now" in render(r)


def test_less_of_it_stays_settled(sound, tmp_path):
    first = run(build(sound, tmp_path / "a", "kern_lost"), today=DAY)
    issue = found(first, "layout.kern_family")
    data = d.decide(d.empty(), {**issue, "about": {"Bold": issue["about"]["Bold"] + ["Щ + Щ"], "Black": ["Ю + Ю"]}}, "accept", "", DAY)
    assert found(run(build(sound, tmp_path / "a", "kern_lost"), today=DAY, decided=data), "layout.kern_family")["settled"]


def test_the_same_in_another_style_is_new(sound, tmp_path):
    first = run(build(sound, tmp_path / "a", "doubled"), today=DAY)
    data = d.decide(d.empty(), found(first, "outline.stray"), "accept", "", DAY)
    other = found(run(build(sound, tmp_path / "b", "doubled", style="Light"), today=DAY, decided=data), "outline.stray")
    assert not other["settled"] and other["decision"]["more"] == {"Light": ["H"]}


def test_what_is_to_fix_stays_open_and_is_done_when_it_is_gone(sound, tmp_path):
    first = run(build(sound, tmp_path / "a", "doubled"), today=DAY)
    data = d.decide(d.empty(), found(first, "outline.stray"), "todo", "Monday", DAY)
    r = run(build(sound, tmp_path / "a", "doubled"), today=DAY, decided=data)
    issue = found(r, "outline.stray")
    assert not issue["settled"] and issue["status"] == "To fix" and r["summary"] == {**first["summary"], "verdict": r["summary"]["verdict"]}
    fixed = run([(p, os.path.basename(p)) for p in sound], today=DAY, decided=data)
    assert [x["summary"] for x in fixed["decided"]["unused"]] == [issue["summary"]]
    assert "From the list to fix, <b class='okc'>1</b> is done" in render(fixed)
    # a run that did not ask the question, or without that style, says nothing about it
    assert not run([(p, os.path.basename(p)) for p in sound], today=DAY, decided=data, only=["layout."])["decided"]["unused"]
    assert not run([(p, os.path.basename(p)) for p in sound if "Bold" not in p], today=DAY, decided=data)["decided"]["unused"]


def test_a_rule_switched_off_is_not_run_and_is_named(sound, tmp_path):
    paths = [(p, os.path.basename(p)) for p in sound]
    full = run(paths, today=DAY)
    data = d.switch(d.empty(), "layout.legacy_kern", True, "no Word users", DAY)
    r = run(paths, today=DAY, decided=data)
    assert found(full, "layout.legacy_kern") and "layout.legacy_kern" not in {c["id"] for c in r["checks"]}
    assert not any(i["check"] == "layout.legacy_kern" for i in r["issues"]) and not r["scope"]["partial"]
    assert r["summary"]["verdict"]["limits"][-1] == "1 rule is switched off for this project: Legacy kern table for Word."
    assert "no Word users" in render(r)
    assert "layout.legacy_kern" in {c["id"] for c in run(paths, today=DAY, decided=data, only=["layout.legacy_kern"])["checks"]}  # asked for by name
    assert not d.switch(data, "layout.legacy_kern", False)["off"]


def test_a_limit_of_the_project_is_used_and_named(sound, tmp_path):
    paths = build(sound, tmp_path / "a", "tilted_extreme", "kern_lost")
    ids = lambda r: {i["check"] for i in r["issues"]}
    keep, facts = Memory(), inventory.facts_for(paths)
    look = lambda data=None, keep=None: run(paths, today=DAY, decided=data, keep=keep, facts=[dict(f) for f in facts])
    usual = look(keep=keep)
    assert {"outline.extrema", "layout.kern_family"} <= ids(usual) and not usual["limits"]
    data = d.limit(d.limit(d.empty(), "outline.extrema", 50), "layout.kern_family", 70)
    own = look(data)
    assert ids(own) == ids(usual) - {"outline.extrema", "layout.kern_family"}
    assert own["summary"]["verdict"]["limits"][-1] == ("The project has limits of its own: Kerning agrees across the family, 70 instead of 25 thousandths of the em; "
                                                       "Nodes on extremes, 50 instead of 2 thousandths of the em.")
    assert json.dumps(look(data, keep), sort_keys=True) == json.dumps(own, sort_keys=True) and 0 < keep.asked < 20  # what was answered under the other limit is asked again
    assert d.limit(data, "outline.extrema", None)["limits"] == d.limit(data, "outline.extrema", 2)["limits"] == {"layout.kern_family": 70}
    assert d.limit(d.empty(), "outline.extrema", 5000)["limits"] == {"outline.extrema": 50}
    assert d.check(json.loads(d.dump(data)))["limits"] == data["limits"]
    with pytest.raises(d.DecisionError):
        d.limit(data, "names.required", 3)


def test_deciding_after_the_run_is_the_same_as_running_with_the_decision(sound, tmp_path):
    paths = build(sound, tmp_path / "a", "doubled", "kern_lost", "case_pair")
    data = d.empty()
    done = run(paths, today=DAY, decided=data)
    for check, kind in (("outline.stray", "accept"), ("layout.kern_family", "false"), ("charset.case_pairs", "todo")):
        data = d.decide(data, found(done, check), kind, "why " + check, DAY)
        settle(done, data)
        assert json.dumps(done, sort_keys=True) == json.dumps(run(paths, today=DAY, decided=data), sort_keys=True)
    data = d.decide(data, found(done, "outline.stray"), None)
    settle(done, data)
    assert not found(done, "outline.stray")["settled"] and len(data["decisions"]) == 2


def test_with_a_memory_decisions_come_out_the_same(sound, tmp_path):
    paths = build(sound, tmp_path / "a", "doubled", "kern_lost")
    keep, facts = Memory(), inventory.facts_for(paths)
    first = run(paths, today=DAY, keep=keep, facts=[dict(f) for f in facts])
    data = d.switch(d.decide(d.empty(), found(first, "outline.stray"), "accept", "", DAY), "layout.kern_family", True)
    quick = run(paths, today=DAY, keep=keep, facts=[dict(f) for f in facts], decided=data)
    assert keep.asked == 0
    assert json.dumps(quick, sort_keys=True) == json.dumps(run(paths, today=DAY, decided=data), sort_keys=True)


def test_two_findings_of_one_kind_are_told_apart():
    """'5 codepoints missing' of one group of styles and '7 codepoints missing' of another have one key but for the number."""
    issue = lambda key, about: {"check": "charset.family_same", "key": "charset.family_same|" + key, "about": about, "title": "t", "summary": key}
    one, two = issue("5 codepoints missing", {"Bold": ["Ж", "ж"]}), issue("7 codepoints missing", {"Light": ["Ю", "ю"]})
    data = d.decide(d.empty(), one, "accept", "", DAY)
    d.settle([one, two], data)
    assert one["settled"] and not two["settled"] and two["decision"] is None
    later = issue("6 codepoints missing", {"Bold": ["Ж", "ж", "Щ"]})  # the number moved, the question is the same
    d.settle([later], data)
    assert not later["settled"] and later["decision"]["more"] == {"Bold": ["Щ"]}


def test_a_very_long_list_is_held_as_a_digest():
    class View:
        ok, variable, rel = True, False, "a.otf"
        label = staticmethod(lambda: "Acme Sans Bold")
        char_of = staticmethod(lambda n: None)

    class Found:
        glyphs, measured = [], ""
        names = [f"g{n}" for n in range(d.MANY + 1)]
    about = d.about([(Found, ["a.otf"])], {"a.otf": View}, "Acme Sans")
    assert list(about) == ["Bold"] and len(about["Bold"]) == 1 and about["Bold"][0].startswith(f"{d.MANY + 1} glyphs, ")
    Found.names = Found.names[:-1] + ["other"]
    assert d.more(d.about([(Found, ["a.otf"])], {"a.otf": View}, "Acme Sans"), about)


def test_the_file_goes_there_and_back(sound, tmp_path):
    r = run(build(sound, tmp_path / "a", "doubled", "kern_lost"), today=DAY)
    data = d.empty("Sketch Sans")
    assert json.loads(d.dump(data)) == data
    for issue in r["issues"]:
        data = d.decide(data, issue, "accept", 'quotes "«»", a line\nbreak', DAY)
    data = d.switch(data, "layout.aalt", True, "why", DAY)
    text = d.dump(data)
    assert d.dump(d.check(json.loads(text))) == text and len(d.check(json.loads(text))["decisions"]) == len(r["issues"])
    assert all(len(line) < 4000 for line in text.splitlines())


@pytest.mark.parametrize("wrong", [
    [], "text", {}, {"schema": "fontqa/build 1"}, {"schema": "fontqa/decisions 2"},
    {"schema": d.SCHEMA, "decisions": [{"check": "outline.stray"}]}, {"schema": d.SCHEMA, "decisions": [{"decision": "accept"}]},
    {"schema": d.SCHEMA, "decisions": ["accept"]},
])
def test_another_file_is_refused(wrong):
    with pytest.raises(d.DecisionError):
        d.check(wrong)


def test_of_two_files_the_later_decision_stands():
    issue = {"check": "outline.stray", "key": "outline.stray|x", "about": {"Bold": ["H"]}, "title": "t", "summary": "s"}
    other = {**issue, "key": "outline.stray|y"}
    mine = d.decide(d.empty(), issue, "accept", "mine", DAY)
    theirs = d.switch(d.decide(d.decide(d.empty(), issue, "todo", "theirs", LATER), other, "false", "", DAY), "layout.aalt", True, "", DAY)
    both = d.merge(mine, theirs)
    assert sorted((x["decision"], x["note"]) for x in both["decisions"]) == [("false", ""), ("todo", "theirs")] and len(both["off"]) == 1
    assert d.merge(theirs, mine)["decisions"][0]["note"] == "theirs"  # whichever way round


def shell(*args, cwd):
    return subprocess.run([sys.executable, "-W", "ignore", "-m", "core", *map(str, args)], cwd=cwd, env={**os.environ, "PYTHONPATH": ROOT}, capture_output=True, text=True)


def test_the_terminal_decides_and_reads_the_file_in_the_folder(sound, tmp_path):
    build(sound, tmp_path / "fonts", "doubled")
    look = lambda out, *more: shell("inspect", "fonts", "--out", out, "--no-attachments", "--no-ots", *more, cwd=tmp_path)
    assert look("one", "--fail-on", "fix").returncode == 1
    issue = next(i for i in json.loads((tmp_path / "one/issues.json").read_text())["issues"] if i["check"] == "outline.stray")
    for what, how in ((issue["id"], "accept"), ("layout.legacy_kern", "off")):
        r = shell("decide", "one/issues.json", what, how, "--note", "meant so", "--file", "fonts/fontqa-decisions.json", cwd=tmp_path)
        assert r.returncode == 0, r.stderr
    assert shell("decide", "one/issues.json", "outline.extrema", "limit", "--note", "8", "--file", "own.json", cwd=tmp_path).returncode == 0
    assert json.loads((tmp_path / "own.json").read_text())["limits"] == {"outline.extrema": 8}
    for wrong in (("P-99", "accept"), ("no.check", "off"), ("no.check", "limit"), ("outline.extrema", "limit", "--note", "much")):
        assert shell("decide", "one/issues.json", *wrong, cwd=tmp_path).returncode == 2
    r = look("two", "--fail-on", "fix")
    assert r.returncode == 0 and "1 finding is settled" in r.stdout and "1 rule is switched off" in r.stdout
    assert look("three", "--no-decisions", "--fail-on", "fix").returncode == 1
    (tmp_path / "fonts/fontqa-decisions.json").write_text("{")
    assert look("four").returncode == 2
