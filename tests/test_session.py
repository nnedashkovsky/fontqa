"""What the page keeps in the engine between two questions (core/session.py): files that change, decisions, builds."""

import json
import os
import shutil
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, ".."), HERE]

from core import changes, decisions, history, inventory, session, snapshot  # noqa: E402
from core.fontview import FontView  # noqa: E402
from core.inspection import run, settle  # noqa: E402
import faults  # noqa: E402
import sketch  # noqa: E402

plain = lambda x: json.loads(json.dumps(x))


class Page:
    """The worker's part (web/worker.js): writes files where the session looks for them and asks as the page asks."""

    def __init__(self, root):
        self.s, self.files, self.facts = session.Session(str(root)), {}, []

    def bring(self, files, again):
        """`files`: {path: place on the disk}. Only the ones with other bytes are written; says how many those were."""
        body = {p: open(at, "rb").read() for p, at in files.items()}
        fresh = [p for p in body if not again or self.files.get(p) != body[p]]
        self.s.place(list(body), fresh, again)
        for p in fresh:
            at = self.s._at("target", p)
            os.makedirs(os.path.dirname(at), exist_ok=True)
            with open(at, "wb") as fh:
                fh.write(body[p])
        self.files = body
        self.facts = plain(self.s.inventory("target", list(body), {}))["files"]
        return len(fresh)

    def look(self, **how):
        return plain(self.s.inspect("target", sorted(self.files), self.facts, ots=dict.fromkeys(self.files, "ok"), level="engineer", attached=False, **how))

    def paths(self):
        return [(self.s._at("target", p), p) for p in sorted(self.files)]  # as the inventory has them


@pytest.fixture(scope="module")
def exports(tmp_path_factory):
    """{name: {path: file}}: a drawn family with a defect, and the same with another one in its place."""
    sound = sketch.family(str(tmp_path_factory.mktemp("sound")))
    out = {}
    for name, defects in (("one", ("doubled", "figure_left_out")), ("two", ("doubled", "kern_lost"))):
        folder = str(tmp_path_factory.mktemp(name))
        out[name] = {"Exports/" + rel: path for path, rel in faults.plant_many(defects, sound, "Bold", folder)}
    return out


@pytest.fixture()
def page(tmp_path, exports):
    p = Page(tmp_path / "in")
    p.bring(exports["one"], False)
    return p


def test_a_second_export_gives_the_report_of_a_full_run(page, exports):
    first = page.look(when="2026-12-01 10:00")["entry"]
    assert page.bring(exports["two"], True) == 1
    page.s.keep.asked = 0
    now = page.look(before=first)
    fresh = plain(run(page.paths(), ots=dict.fromkeys(page.files, "ok"), before=first))
    assert now["issues"] == fresh and now["issues"]["since"]["new"] and page.s.keep.known > page.s.keep.asked
    assert page.look(before=first, same=now["entry"])["entry"]["ran"] == now["entry"]["ran"]  # looked at twice it is one build


def test_the_set_that_stood_here_can_be_drawn_over_this_one(page, exports):
    page.look()
    old = dict(page.s._facts)
    page.bring(exports["two"], True)
    assert page.s.stood() == history.files_of(old.values()) and sorted(os.listdir(page.s._at("last", "Exports"))) == ["SketchSans-Bold.ttf"]
    page.look()
    got = page.s.changes({"last": True}, list(page.files), page.facts)["result"]
    side = lambda files: changes.Side([FontView(at, inventory.facts_for([(at, p)])[0]) for p, at in files.items()])
    there = changes.compare(side(exports["one"]), side(exports["two"]))
    assert plain(got["styles"]) == plain(there["styles"]) and got["drawings"] and got["findings"]
    # a new set: nothing of the last one is left
    page.bring(exports["one"], False)
    assert page.s.stood() is None and page.s.last is None and not os.path.exists(page.s._at("last", "Exports"))
    with pytest.raises(snapshot.SnapshotError):
        page.s.changes({"last": True}, list(page.files), page.facts)


def test_the_order_of_the_files_does_not_matter(page, exports):
    page.look()
    page.bring(exports["two"], True)
    page.look()
    for at, p in ((at, p) for p, at in exports["one"].items()):
        there = page.s._at("previous", p)
        os.makedirs(os.path.dirname(there), exist_ok=True)
        shutil.copy(at, there)
    facts = page.s.inventory("previous", list(exports["one"]), {})["files"]
    given = {"paths": list(reversed(sorted(exports["one"]))), "facts": facts, "issues": None}
    r = page.s.changes(given, list(reversed(sorted(page.files))), page.facts)["result"]
    assert [s["label"] for s in r["styles"] if s["changed"]] == ["Sketch Sans Bold"]


def test_files_come_and_go(page, exports):
    page.look()
    some = dict(list(exports["one"].items())[1:])
    assert page.bring(some, True) == 0
    assert len(page.look()["issues"]["inputs"]) == len(some) and not os.path.exists(page.s._at("target", next(iter(exports["one"]))))
    assert page.bring(exports["one"], True) == 1
    assert len(page.look()["issues"]["inputs"]) == len(exports["one"])


def test_a_decision_changes_the_report_without_another_run(page):
    page.look()
    key = next(i["key"] for i in page.s.last["result"]["issues"] if i["check"] == "outline.stray")
    asked = page.s.keep.asked
    out = plain(page.s.decide(None, key, "accept", "a shadow", "2026-12-28"))
    assert out["decided"]["decisions"][0]["note"] == "a shadow" and page.s.keep.asked == asked
    issue = next(i for i in out["report"]["issues"]["issues"] if i["key"] == key)
    assert issue["settled"] and "Settled" in out["report"]["html"]
    fresh = plain(run(page.paths(), ots=dict.fromkeys(page.files, "ok"), decided=decisions.check(out["decided"])))
    assert out["report"]["issues"] == fresh
    back = plain(page.s.decide(out["decided"], key, None))
    assert not back["decided"]["decisions"] and back["report"]["issues"]["decided"] is None
    with pytest.raises(decisions.DecisionError):
        page.s.decide(None, "outline.stray|nothing of the kind", "accept")


def test_a_report_of_other_files_is_not_taken_for_the_one_of_these(page, exports):
    page.look()
    page.bring(exports["two"], True)  # and nobody has inspected it
    assert page.s.snapshot("target", list(page.files), page.facts)["findings"] is None
    assert page.s.old["result"] is page.s.last["result"]
    page.bring(exports["one"], True)
    assert page.s.old["result"] is None


def test_a_build_is_measured_font_by_font(page, exports, monkeypatch):
    page.look()
    worth = page.s.worth()
    assert sorted(worth) == sorted(page.files)
    for path in worth:
        page.s.measure(path)
    ready = plain(page.s.snapshot("target", list(page.files), page.facts))
    assert ready["styles"] == plain(snapshot.take([FontView(at, f) for (at, _), f in zip(page.paths(), page.facts)]))["styles"]
    calls = []
    real = snapshot.measure
    monkeypatch.setattr(snapshot, "measure", lambda view, *rest: calls.append(view.rel) or real(view, *rest))
    page.s.snapshot("target", list(page.files), page.facts)
    assert not calls  # measured before
    page.bring(exports["two"], True)
    page.look()
    page.s.snapshot("target", list(page.files), page.facts)
    assert calls == ["Exports/SketchSans-Bold.ttf"]
    monkeypatch.setattr(session, "SMALL", 10)
    assert page.s.worth() == []


def test_builds_kept_by_the_browser(page, exports, tmp_path, monkeypatch):
    names = []
    for n, name in enumerate(("one", "two", "one")):
        page.bring(exports[name], n > 0)
        page.look()
        at = str(tmp_path / f"{n}.z")
        assert page.s.pack(page.s.snapshot("target", list(page.files), page.facts), at) < 60_000
        names.append({"build": f"b{n}", "name": f"day {n}", "file": at})
    got = page.s.track(names, "Tc")
    assert [(x["build"], x["said"]) for x in got["found"]] == [("day 1", "kerning -60 → 0"), ("day 2", "kerning 0 → -60")] and got["known"]
    assert page.s.track(names, "A") == {"found": [], "known": True} and page.s.track(names, "ↀ") == {"found": [], "known": False}
    with pytest.raises(history.HistoryError):
        page.s.track(names, "ABC")
    r = page.s.changes({"build": "b1", "file": names[1]["file"]}, list(page.files), page.facts)["result"]
    assert sum(s["changed"] for s in r["styles"]) == 1 and not r["drawings"]
    monkeypatch.setattr(session, "READ", 1)
    page.s.track(names, "A")
    assert len(page.s._snaps) == 1  # not more in memory than fits


def test_settling_twice_is_settling_once(page):
    page.look()
    r = page.s.last["result"]
    assert plain(settle(r, None)) == plain(settle(r, decisions.empty("Sketch Sans")))
