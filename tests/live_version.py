#!/usr/bin/env python3
"""Does the published site serve the version in this checkout?

    python tests/live_version.py https://nnedashkovsky.github.io/fontqa/ [seconds to wait, default 240]

A green build proves the code, not the site: run after every deployment (the workflow does).
"""

import json
import os
import re
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSION = re.compile(r'^VERSION = "([^"]+)"', re.M)


def expected():
    with open(os.path.join(ROOT, "core", "__init__.py"), encoding="utf-8") as fh:
        return VERSION.search(fh.read()).group(1)


def live(url):
    request = urllib.request.Request(f"{url.rstrip('/')}/core.bundle.json?t={int(time.time())}", headers={"Cache-Control": "no-cache"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return VERSION.search(json.load(response)["core"]["__init__.py"]).group(1)


def main(url, patience=240):
    want, got, end = expected(), None, time.time() + patience
    while True:
        try:
            got = live(url)
        except Exception as err:  # the site may be between two versions
            got = f"unreadable ({err})"
        if got == want:
            print(f"live: {got}")
            return 0
        if time.time() > end:
            print(f"the site serves {got}, this checkout is {want}", file=sys.stderr)
            return 1
        time.sleep(10)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 240))
