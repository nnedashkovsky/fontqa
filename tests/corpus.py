#!/usr/bin/env python3
"""How noisy the rules are on fonts known to be good: a table "rule × family", and what changed since the last run.

    python tests/corpus.py work/corpus.txt [--json now.json] [--against before.json] [--fix]

The list is a local file (fonts are other people's work and stay on this machine), one family a line, globs separated by |:

    Arial: /System/Library/Fonts/Supplemental/Arial.ttf | /System/Library/Fonts/Supplemental/Arial Bold.ttf

Every family is inspected on its own, as loose files (not a delivery). A rule that calls half of a good corpus broken is
wrong, or speaks too loudly; a rule that suddenly fires twice as often is broken.
"""

import argparse
import glob
import json
import os
import statistics
import sys
import time
from collections import defaultdict
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def read_list(path):
    out = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            name, _, globs = line.strip().partition(":")
            if globs and not name.startswith("#"):
                out[name] = sorted({f for g in globs.split("|") for f in glob.glob(os.path.expanduser(g.strip())) if f.lower().endswith((".ttf", ".otf"))})
    return out


def inspect(item):
    name, files = item
    if not files:
        return name, None
    from core.inspection import run
    paths, start = [(f, os.path.basename(f)) for f in files], time.time()
    r = run(paths, ots={rel: "ok" for _, rel in paths})
    return name, {"files": len(files), "seconds": round(time.time() - start, 1), "errors": [f"{e['check']}: {e['error']}" for e in r["errors"]],
                  "issues": [{k: i[k] for k in ("check", "track", "action", "severity", "summary", "measured")} | {"glyphs": i["glyphs"][:6]} for i in r["issues"]]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("list")
    ap.add_argument("--json")
    ap.add_argument("--against")
    ap.add_argument("--fix", action="store_true", help="print every Fix")
    args = ap.parse_args()
    with Pool(max(1, (os.cpu_count() or 4) // 2)) as pool:
        result = {n: r for n, r in pool.imap_unordered(inspect, read_list(args.list).items()) if r}
    count = lambda r, *actions: sum(1 for i in r["issues"] if i["action"] in actions and i["track"] != "release")
    for name, r in sorted(result.items()):
        folded = sum(1 for i in r["issues"] if i["track"] == "release")
        print(f"{name:16} {r['files']:3} files {r['seconds']:6}s  fix {count(r, 'fix'):2}  confirm {count(r, 'confirm'):2}  harmless {count(r, 'ok'):2}  release {folded:2}"
              + (f"  ERRORS {r['errors']}" if r["errors"] else ""))
        if args.fix:
            for i in r["issues"]:
                if i["action"] == "fix":
                    print(f"      {i['severity']:6} {i['check']:26} {i['summary'][:110]}  {i['glyphs'][:3] or i['measured'][:80]}")
    print(f"\nmedian fix {statistics.median(count(r, 'fix') for r in result.values())}, confirm {statistics.median(count(r, 'confirm') for r in result.values())}"
          f", families without a fix {sum(1 for r in result.values() if not count(r, 'fix'))} of {len(result)}")
    fired = defaultdict(set)
    for name, r in result.items():
        for i in r["issues"]:
            fired[(i["check"], i["action"])].add(name)
    for (check, action), names in sorted(fired.items(), key=lambda kv: -len(kv[1])):
        if action != "ok":
            print(f"  {len(names):3}/{len(result)}  {action:8}{check}")
    if args.against:
        with open(args.against, encoding="utf-8") as fh:
            before = json.load(fh)
        key = lambda i: (i["check"], i["action"], i["summary"])
        for name in sorted(result):
            old, new = ({key(i) for i in d.get(name, {}).get("issues", [])} for d in (before, result))
            for sign, items in (("-", old - new), ("+", new - old)):
                for i in sorted(items):
                    print(f"  {sign} {name}: {i[1]} {i[0]} · {i[2][:100]}")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
