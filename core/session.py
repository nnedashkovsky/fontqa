"""What the page keeps in the engine between two questions: the fonts, the last run over them, the build before.

The terminal begins anew every time and needs none of this. On the page the same set is looked at again and again: one
style is exported once more, a finding is accepted, two builds are compared. The worker (web/worker.js) writes files under
ROOT/<role>/<path> and calls the functions here with plain JSON; they return what json.dumps can write.
"""

import json
import os
import shutil
import zlib

from . import attachments, bench, changes, changes_html, decisions, history, inventory, snapshot
from .fontview import FontView
from .inspection import run, settle
from .memory import Memory
from .report_html import render

ROOT = "/in"
SWAP = 100_000_000     # bytes of replaced files that stay, so that the last build can be drawn over this one
SMALL, MANY = 5_000, 60_000   # glyphs of a font, and of a build, that are measured without being asked
READ = 8_000_000       # characters of snapshots kept read; about ten times that in memory


class Session:
    def __init__(self, root=ROOT):
        self.root = root
        self.keep = Memory()
        self.last = None        # {"result", "extra", "names", "files"} of the last run over the target
        self.old = None         # {"facts", "moved", "result"}: the set that stood here before this one
        self._facts = {}        # path -> facts of the target
        self._snaps = {}        # build -> (snapshot, its size), read

    def _at(self, role, path):
        return os.path.join(self.root, role, path)

    def _result(self):
        """The result of the last run, when it was over the files that stand here now."""
        return self.last["result"] if self.last and self.last["files"] == history.files_of(self._facts.values()) else None

    # ---------------------------------------------------------------- files

    def place(self, paths, fresh, again):
        """Makes room for a new set: `paths` is all of it, `fresh` the files about to be written, `again` says that it is
        the set that stands here with some files changed. What is replaced moves aside."""
        shutil.rmtree(os.path.join(self.root, "last"), ignore_errors=True)
        bench.reset()
        result, self.old = self._result(), None
        if not again:
            shutil.rmtree(os.path.join(self.root, "target"), ignore_errors=True)
            self.keep, self.last, self._facts = Memory(), None, {}
            return 0
        fresh, stay = set(fresh), set(paths)
        leave = [p for p in self._facts if p in fresh or p not in stay]
        if sum(os.path.getsize(self._at("target", p)) for p in leave) <= SWAP:
            self.old = {"facts": self._facts, "moved": set(leave), "result": result}
        for p in leave:
            if self.old:
                os.makedirs(os.path.dirname(self._at("last", p)), exist_ok=True)
                os.replace(self._at("target", p), self._at("last", p))
            else:
                os.remove(self._at("target", p))
        return len(leave)

    def inventory(self, role, paths, cached, shas=None, progress=None):
        inv = inventory.build(inventory.facts_for([(self._at(role, p), p) for p in paths], cached, progress, shas), role=role)
        if role == "target":
            self._facts = {f["path"]: dict(f) for f in inv["files"]}
        return inv

    def _fresh(self, role, paths, facts):
        by = {f["path"]: f for f in facts}  # the inventory has an order of its own
        return [FontView(self._at(role, p), dict(by[p])) for p in paths]

    def views(self, role, paths, facts):
        return attachments.views_for([(self._at(role, p), p) for p in paths], [dict(f) for f in facts], self.keep if role == "target" else None)

    # ---------------------------------------------------------------- the inspection

    def inspect(self, role, paths, facts, ots=None, fontbakery=None, font_json=None, level="designer", preset=None, only=None, charsets=None,
                attached=True, decided=None, before=None, same=None, when="", progress=None, stage=None):
        """The issues, the report, the names of its attachments and the entry of the build. `before`: the entry of the build
        before; `same`: the entry of this build, when it has been looked at already."""
        target = role == "target"
        stage = stage or (lambda text: None)
        result = run([(self._at(role, p), p) for p in paths], ots=ots, fontbakery=fontbakery, font_json=font_json, facts=[dict(f) for f in facts],
                     progress=progress, level=level, preset=preset, only=only, stage=stage, charsets=charsets, keep=self.keep if target else None,
                     decided=decisions.check(decided) if decided else None, before=before)
        names, extra = [], ""
        if attached:
            stage("attachments")
            views = self.views(role, paths, facts)
            names, extra = attachments.names(views, bool(result.get("menus"))), attachments.specimen_section(views)
        stage("report")
        if target:
            self.last = {"result": result, "extra": extra, "names": names, "files": history.files_of(facts)}
        entry = history.entry(result, when)
        return {"issues": result, "html": render(result, extra, names), "pages": names, "entry": history.merge(same, entry) if same else entry}

    def settle(self, decided):
        """The last report with these decisions in it; nothing is measured again."""
        if not self.last:
            return None
        result = settle(self.last["result"], decisions.check(decided))
        return {"issues": result, "html": render(result, self.last["extra"], self.last["names"]), "pages": self.last["names"]}

    def decide(self, decided, key, kind, note="", on=""):
        """A decision about a finding of the last report: the decisions with it, and the report that follows."""
        issue = next((i for i in self.last["result"]["issues"] if i["key"] == key), None) if self.last else None
        if issue is None:
            raise decisions.DecisionError("this finding is not in the last report")
        data = decisions.decide(decisions.check(decided) if decided else decisions.empty(self.last["result"]["title"]), issue, kind, note, on)
        return {"decided": data, "report": self.settle(data)}

    # ---------------------------------------------------------------- builds

    def worth(self, facts=None):
        """The files a snapshot measures, one for every style, when the build is small enough to be measured without being asked."""
        facts = facts or list(self._facts.values())
        fonts = [f for s in snapshot.styles(facts) for f in s["facts"].values()]
        sizes = [(f.get("glyphs") or {}).get("count", 0) for f in fonts]
        return [f["path"] for f in fonts] if fonts and max(sizes) <= SMALL and sum(sizes) <= MANY else []

    def measured(self, view):
        """The record of a font of the target; what was measured before and has not changed is not measured again."""
        if (view.facts.get("glyphs") or {}).get("count", 0) > SMALL:
            return snapshot.measure(view)
        return view._memo("snapshot", lambda: snapshot.measure(view))

    def measure(self, path):
        """One font of the target ahead of time: a snapshot taken after this has it ready."""
        view = self.keep.view(self._at("target", path), dict(self._facts[path]))
        self.measured(view)
        view.release()

    def snapshot(self, role, paths, facts, result=None, progress=None):
        """This build measured (core/snapshot.py)."""
        target = role == "target"
        return snapshot.take(self.views(role, paths, facts), result or (self._result() if target else None), progress, self.measured if target else None)

    def pack(self, data, path):
        """A snapshot into a file; returns its size."""
        packed = zlib.compress(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode(), 6)
        with open(path, "wb") as fh:
            fh.write(packed)
        return len(packed)

    def unpack(self, build, path):
        """The snapshot of a build. The last ones stay read, as many as fit."""
        if build not in self._snaps:
            with open(path, "rb") as fh:
                text = zlib.decompress(fh.read())
            self._snaps[build] = snapshot.check(json.loads(text)), len(text)
        data, size = self._snaps[build] = self._snaps.pop(build)  # to the end of the line
        while len(self._snaps) > 1 and sum(n for _, n in self._snaps.values()) > READ:
            del self._snaps[next(iter(self._snaps))]
        return data

    def stood(self):
        """The files of the set that stood here before, as an entry has them; its fonts are at hand for a comparison."""
        return history.files_of(self.old["facts"].values()) if self.old else None

    def changes(self, previous, paths, facts, progress=None):
        """This build against another one: {"saved": a snapshot}, {"build", "file"}: one packed before, {"paths", "facts",
        "issues"}: fonts under ROOT/previous, or {"last": True}: the set that stood here before."""
        if previous.get("last"):
            if not self.old:
                raise snapshot.SnapshotError("the fonts of the last build are not here any more")
            side = changes.Side([FontView(self._at("last" if p in self.old["moved"] else "target", p), dict(f)) for p, f in sorted(self.old["facts"].items())], self.old["result"])
        elif previous.get("saved") is not None:
            side = changes.Side(saved=previous["saved"])
        elif previous.get("build"):
            side = changes.Side(saved=self.unpack(previous["build"], previous["file"]))
        else:
            side = changes.Side(self._fresh("previous", previous["paths"], previous["facts"]), previous["issues"])
        now = changes.Side(self._fresh("target", paths, facts), self._result())
        result = changes.compare(side, now, progress=progress)
        return {"result": result, "html": changes_html.render(result)}

    def track(self, builds, text):
        """In which build a glyph or a kerning pair changed. `builds`: [{"build", "name", "file"}] from the oldest on."""
        for gone in set(self._snaps) - {b["build"] for b in builds}:
            del self._snaps[gone]
        found = history.track(((b["name"], self.unpack(b["build"], b["file"])) for b in builds), text)
        return {"found": found, "known": bool(found or builds and history.has(self.unpack(builds[-1]["build"], builds[-1]["file"]), text))}


here = Session()
