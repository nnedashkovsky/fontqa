"""What a run found out about every file, kept so that the next run reads only the files that changed.

A designer exports a family ten times a day and changes one style. Nine tenths of a run go into reading single fonts;
the comparisons between them work on what was measured then. A Memory keeps for every file, as it was (its path and
SHA-256), the FontView with its light caches and the answers of the checks that look at one file. The report made from
it is the report of a full run, to the byte: tests/test_memory.py holds it to that.

A Memory belongs to one set of files at a time. What is not in the set any more is dropped when the next run begins, so
it never holds more than a run does. A file is remembered whole or not at all.
"""

from .fontview import FontView

GLYPHS = 1_000_000   # what is kept between runs, counted in glyphs: about 400 MB of a CJK delivery, everything of any other


class Memory:
    def __init__(self):
        self._views, self._answers = {}, {}
        self.asked = self.known = 0   # of the last run: questions put to a font, and answers that were there already

    def view(self, path, facts):
        """The FontView of a file: the one of the last run when the file is the same."""
        view = self._views.get((facts["path"], facts["sha256"])) or FontView(path, facts)
        view.path, view.facts = path, facts
        return view

    def begin(self, paths, facts):
        """The FontViews of a run over (absolute path, relative path); `facts` maps the relative one to the facts of the file."""
        views = [self.view(path, facts[rel]) for path, rel in paths]
        self._views = {(v.rel, v.facts["sha256"]): v for v in views}
        self._answers = {key: self._answers.get(key, {}) for key in self._views}
        self.asked = self.known = 0
        return views

    def answer(self, check, view, ask):
        """What a check says about this file: `ask()` only when it has not been said. None (it stopped with an error) is not kept."""
        said = self._answers[view.rel, view.facts["sha256"]]
        key = (check.id, view.ctx_ots if "ots" in check.requires else None, view.limits.get(check.id))  # all it may know from outside the file
        if key in said:
            self.known += 1
            return said[key]
        self.asked += 1
        got = ask()
        if got is not None:
            said[key] = got
        return got

    def end(self):
        """What is over the limit is forgotten."""
        left = GLYPHS
        for key, view in list(self._views.items()):
            left -= (view.facts.get("glyphs") or {}).get("count", 0)
            if left < 0:
                del self._views[key], self._answers[key]
