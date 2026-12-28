# Font QA

Inspection of fonts and font sources in the browser. Drop fonts, UFO sources or a whole delivery folder on the page: it lists what you got, checks it and writes a report in HTML, xlsx and JSON. Drop the previous build too, and it tells what changed. There are 110 checks: 98 for built fonts, 12 for sources only.

**Fonts never leave your machine.** The checks are Python (fontTools) running inside the browser through Pyodide; nothing is uploaded. What the page remembers (your decisions, the builds, the folder) stays in this browser.

## Use it

Open the page, drop OTF / TTF / WOFF / WOFF2 files, UFO sources, a folder or a .zip, press **Run inspection**, download the report.

The first visit takes 10–40 s while the browser loads Python, fontTools and HarfBuzz from a CDN; after that they come from the cache.

A dropped folder keeps its structure, so App / Desktop / Web lines of the same family are recognised by folder names.

### From one export to the next

- **The folder is watched.** Choose or drop the folder you export to. After an export the page checks again by itself, and only the styles that changed: a family of six takes 9 s the first time and less than a second the next. Chrome, Edge and the other Chromium browsers can do this; in Safari and Firefox drop the folder again, with the same result.
- **What is new.** From the second build on, the report says which findings are new, which are gone, and since when the others have been there.
- **Decisions.** In an open finding press *Accept*, *False alarm* or *Will fix* (A, F, X on the keyboard) and give a reason if you like. A settled finding no longer counts and moves to the end of its track. It holds for the glyphs and styles you saw: when a later build brings another one, the finding is back and names it.
- **Rules of the project.** *Switch the rule off* when it does not fit the project. Three limits can be set: how far a curve may pass its end nodes, which difference of widths is taken for a slip, and how much kerning counts when a pair is lost. The report names both.
- **`fontqa-decisions.json`** is all of this as a file (*What to check → Decisions of this project*). Next to the fonts it is read by the page and by the terminal, so that colleagues work with the same answers.
- **Builds**, in the tab *Changes*: every build checked here, with what was found and its measurements, no fonts and no outlines. Compare with any of them, or type a glyph or a pair and see in which build it changed.
- **Copy a link with these settings** gives a colleague your level, checks, limits and character set. No file names and no findings are in it.

## What you get

- `report.html` — the verdict, then the findings as rows; an open one shows the place on the glyph. Filters, search, ↑ ↓, light and dark themes, prints to PDF.
- `report.xlsx` — the same findings as a worksheet; Status and Comment columns are for your notes.
- `issues.json` — the source of both reports; two runs can be compared.
- Attachments, without judgements:
  - `glyphs-<style>.html` — every glyph next to your reference fonts; glyphs that differ in weight or width more than usual are marked;
  - `gsub.html` — every GSUB substitution, before and after, plus a GPOS summary;
  - `proofs.html` — waterfall, spacing and kerning strings;
  - `menus.html` — how the fonts will appear in Windows (GDI, WWS) and macOS / Font Book menus, predicted from the tables, and a checklist for checking it on a real system.

### Test page

Works as soon as the fonts are read, before any inspection:

- **Text** — every style in one text, with features, axes, sentences in the font's languages, spacing and kerning strings, a waterfall;
- **Glyphs** — find a glyph by name, character, code or number; nodes, metrics, anchors, alternates, and the findings about it;
- **Features** — a text with a feature off and on, and what was replaced by what;
- **Kerning** — the value of every pair, the rule it comes from, values that never apply, the same pair in the other styles;
- **Family** — a glyph or a pair in all styles side by side, with widths, side bearings and kerning. After an inspection it lists the glyphs that stand out in one style: a glyph in every row, a style in every column, the odd one marked;
- **Variable** — a place on the axes over the static font of the same name.

**Show on the test page** in a finding opens the glyphs it is about.

### Font sources

A UFO, the masters of a designspace, or an archive (.zip, .ufoz) with them can be dropped like a font. A source is compiled in memory into a scratch font: outlines, character map, metrics, `features.fea`, kerning, and marks from the anchors. The checks of the drawing, the character set, spacing, kerning and features then work on it, and so do the Test page and the glyph view. What only a source can tell has checks of its own (`source.*`): font info, feature code, components, anchors, kerning groups, open contours, values off the grid, and whether the masters fit together.

Names, tables, hinting and installation come from your font compiler and are checked on the built font. Not supported yet: `.glyphs` files, and sliding along the axes of a designspace.

### What changed

The tab **Changes** compares this build with the previous one, given as fonts, as sources or as a snapshot. First comes what the change does to documents set with the old fonts: what breaks them, what moves text, what is worth knowing. Then every style in detail: glyphs with both drawings laid over each other, widths, kerning by the value a pair really gets, features, marks, names, metrics, languages; which findings are new and which are fixed; and release notes to start from.

**Save snapshot of this build** writes the build as a file (`*.fontqa.json`) without its outlines, so the next one can be compared with it when these fonts are not at hand.

Not compared: contextual and vertical kerning, the contexts of substitutions, hinting. Variable fonts are compared at the default and at the ends of the axes.

### Levels

Choose a level before the run:

- **Designer** — what concerns the drawing: character set and languages, outlines, metrics and kerning, OpenType features, family tests, everything about sources (59 checks).
- **Engineer** — everything, including what concerns the file: font tables and names, validators (OTS, Font Bakery), lineages, variable-font tables, release readiness and the menu simulation (all 110 checks). The report also shows how each check measures.

In the terminal: `./check.sh inspect … --level designer` (the default is `engineer`). The Rules page switches between the two levels.

### Rules

Every check is explained in a card in `rules/<check id>.md`: what it checks, why it matters, how it is checked, when it does not apply, how to fix it, an example and sources. The Rules page (`/rules/`) is built from these cards, and the report quotes them. `./check.sh rules` checks that the cards agree with the code.

### How to read a finding

The report starts with a verdict: what to fix, what only you can confirm, and what the answer does not cover. **Copy for Glyphs** gives the glyphs of a finding as text for an Edit tab; names are those of the built font and can differ from the source.

Findings stand in three **tracks**: *Text and drawing* (what a reader sees), *Menus and installation*, and *Release details* (fields, extra tables, packaging; folded in the report, because the text does not depend on them). Inside a track they are grouped by cause.

Every finding has three marks:
- **action** — Fix, Confirm (is this intended?) or Harmless;
- **severity** — High, Medium or Low, by the harm to the user;
- **result** — × does not match, △ needs confirmation, ○ matches, — not applicable.

The same finding in ten files is one row with the file list. Each row says what was measured and what was expected, the basis, the glyphs, the direction of the fix and, where known, the symptom a user will see.

**Categories:** A environment and installation · C character set and glyphs · D OpenType layout · E external validators · F table values, names and consistency between lines · G variable fonts · R release readiness · S font sources.

## What is checked

- **Names:** the GDI name length (31), RIBBI and style bits, WWS names, localized records, unique names (ID 25 and PostScript names of instances too), required records, version, Mac records, stray spaces, family consistency, the `meta` table.
- **Table values:** weight and width classes against style names, vertical metrics across the family, clipping by win metrics, line spacing on Mac and Windows, USE_TYPO_METRICS, x-height and cap height against the drawn glyphs, Unicode and code page bits, slant and caret, underline and strikeout, the monospaced flag, the average width, hinting, tables one style lacks.
- **Character set:** the same set in every style, both cases of every letter, the Western European store minimum, `.notdef`, empty mapped glyphs, letters with the accent or the code of another one, another sign in the place of a character in one style, accents out of place or with a part missing, brackets that do not match, `×` wider than `+`, Cyrillic `а` that has drifted away from Latin `a`, space widths, letters without a width and widths that ran off, zero-width marks, tabular figures, widths that differ by 1–2 units between styles, stored side bearings.
- **Outlines:** filled counters and gaps, overlaps, doubled and hidden contours, specks, zero-length segments, nodes on extremes, fractional coordinates in CFF, a letter off the line its kind ends on, lines a hair off the vertical, a glyph with the drawing of another style.
- **OpenType:** kerning and features of a style against the rest of the family, scripts registered in GSUB/GPOS, figures and small caps left out of a feature, ligatures that never apply, unreachable glyphs, kerning pairs hidden behind an earlier subtable, a legacy `kern` table for Word, `aalt` coverage, `mark`, letters without anchors and anchors that put the accent out of its place.
- **Validators:** OTS (the browser itself) and, optionally, Font Bakery (universal profile).
- **Release:** formats, file name = PostScript name, copyright and license, version.
- **Variable fonts:** the axes and their limits, the default instance name, unique instance names and the weights they stand at, STAT, HVAR against the outlines, letters that do not change, master compatibility, and every named instance against the static font of the same style (widths, bounds, kerning shaped by HarfBuzz).
- **Font lines:** copies of one style in App / Desktop / Web, TTF / WOFF / WOFF2 share the glyph set, cmap, widths, outlines, metrics and layout behaviour.

- **Sources:** glyph files, font info, feature code, components, codes, kerning pairs and groups, anchors, open contours, fractional values, the designspace, compatibility and interpolation of the masters.

Each check lives in `core/checks/` with its category, basis and fix next to the code.

### How well it finds things

`tests/faults.py` plants 84 defects into a family, one at a time (a black counter, a lost kerning pair, ь in the place of ъ, a space at the end of the family name), and counts the ones a report asks about: `python tests/faults.py Acme-*.ttf --style Bold` does it with copies of your own fonts. `tests/corpus.py` is the other half: how much the rules say about fonts that are fine. The CHANGELOG gives both numbers when the rules change. What is known to be missed is written next to each defect.

## Run locally

Needs Python 3.11+.

```bash
pip install -r requirements.txt
./serve.sh                # page on http://127.0.0.1:8765/web/
```

Optional:

```bash
./serve.sh --mount name=~/Downloads/Delivery   # then open /web/?load=mnt/name
FONTQA_REFS=~/RefFonts ./serve.sh                # built-in reference fonts for the glyph grid
```

The same inspection in the terminal:

```bash
./check.sh inspect <folder or files…> --out reports/<name>
```

Flags: `--fontbakery`, `--ref <font>` (repeatable), `--checks vf.,lineage.` (only these prefixes), `--no-attachments`, `--json-only`.

Decisions, and what is new since the last build. `fontqa-decisions.json` in the inspected folder is read by itself (`--decisions <file>` for another place, `--no-decisions` to see everything):

```bash
./check.sh inspect <folder> --out reports/<name> --history reports/<name>/history.json --fail-on new   # exit code 1 when a new finding asks for something
./check.sh decide reports/<name>/issues.json P-03 accept --note "a shadow of the logo"                 # also: false, todo, none
./check.sh decide reports/<name>/issues.json outline.extrema limit --note 10                           # or a rule: off, on
./check.sh history <build 1> <build 2> <build 3> --find "AV"                                           # in which build the pair changed
```

What changed between two builds; each side is a font, a folder, a source or a snapshot:

```bash
./check.sh changes <old build> <new build> --out reports/<name>    # changes.html, changes.json, release-notes.txt
./check.sh snapshot <build> -o build.fontqa.json                   # measure a build, to compare the next one with it
```

Compare the findings of two runs (or the browser against the terminal):

```bash
./check.sh compare old/issues.json new/issues.json
```

## Own character sets

A character set the studio or a client requires can be given in the page (Setup → Own character set) or on the command line: `./check.sh inspect <folder> --charset "House Latin.txt"` (repeat for several). Write it as characters, `U+0041 U+0410-044F` codes and ranges (the `U+` or `0x` is required), glyph names (`uni20AC`, `u1F600`, Adobe Glyph List names) or a FontLab `.nam` file; every form gives the same set, and a mistake stops the run. The check `charset.required` lists what each style lacks, and the set is listed first in the Coverage section. The East Asian code pages (Big5 as Windows and as browsers read it, HKSCS 2004 and the current HKSCS, GBK, Shift JIS, KS X 1001) are in the list of sets and appear only for a font that has a share of them.

## Install check

The preset **Installs in the operating system** runs the checks that decide whether Windows and macOS accept a file and name it: `sfnt.*` (container, required tables, outline type, checksums), `head.sane`, `maxp.counts`, `cmap.usable`, `os2.fstype`, OTS and the name records. `./check.sh inspect <folder> --preset install`. It does not cover menu order, rendering or conflicts with fonts that are already installed. `docs/install-matrix.md` records which faults stopped a font from installing on macOS and Windows.

## Speed and offline

`python3 build_site.py` writes `core.bundle.json` (the engine in one hashed file), downloads the openpyxl and munkres wheels into `wheels/` (cached in `.wheels/`) and stamps the service worker `sw.js` with the bundle hash. `python3 tests/perf.py [--sw]` measures cold/warm/offline start, first and second checks and a big delivery; baselines go to `work/perf/`.

## Presets

Run only a part of the checks: `./check.sh inspect … --preset differences` (list them with `./check.sh rules --presets`), or pick a preset or single checks on the page. The most useful one is `differences`: the checks that compare fonts with each other (character set, widths, vertical metrics, family-wide names, copies in App/Desktop/Web, variable against static). A partial report says so everywhere, because its counts cannot be compared with a full run.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest tests            # every check fires on a font broken for it; the clean set stays silent
python tests/browser_parity.py    # headless Chromium reports what the terminal reports
python tests/page_walk.py         # a visitor's way through the page: keyboard, copy, search, phone; --shots keeps pictures
python tests/corpus.py list.txt   # how loud the rules are on good fonts of your own; run before changing a threshold
```

Test fonts are generated by code (`tests/fontkit.py`); no font files are stored. A new check needs a case in `tests/test_checks.py`, a place in `core/tracks.py` and a card in `rules/`, or the build fails; a threshold needs a case on both sides of it in `tests/test_noise.py`. Both run on every push before the site is deployed.

## Layout

- `core/` — the Python core, the same for terminal and browser: font facts, checks, inspection, reports, menu simulation.
- `core/sources.py`, `core/checks/source.py` — reading a UFO or a designspace, the scratch font made of it, and what only a source can tell.
- `core/snapshot.py`, `core/changes.py`, `core/changes_html.py` — a build measured, two builds compared, the page about it.
- `core/decisions.py`, `core/limits.py`, `core/history.py` — what a project has decided, the limits it may set, its builds one after another.
- `core/memory.py`, `core/session.py` — what the page keeps between two checks, so that a font that did not change is not read again. The result is the same as that of a full run, to the byte (`tests/test_memory.py`).
- `core/family.py`, `core/kin.py` — the styles of a family in a row, and the letters and signs that belong together, measured: what a style is held against.
- `core/odd.py` — one is not like the others: the findings of a family as a table of glyphs and styles, in `issues.json` and on the Test page.
- `core/figures.py`, `core/report_figures.py` — places on the glyph and how they are drawn. A check only names the place (`Hit.places`).
- `web/` — the page (`index.html`, `page.css`, modules in `app/`) and the worker that runs Pyodide and HarfBuzz off the main thread.
- `serve.py` — local server; `check.sh` — terminal entry; `build_site.py` — static build for GitHub Pages.

`core/data/charsets.json` holds 29 named character sets: ASCII, ISO 8859-1 and the Windows code pages 1250–1258 (from Python's codecs), Adobe Latin 1–5 (adobe-type-tools, MIT) and Google Fonts glyphsets (googlefonts/glyphsets, Apache-2.0, `core/data/LICENSE-GLYPHSETS.txt`). Rebuild with `scripts/build_charsets.py`. The report's Coverage section shows how much of each a font has and what to add.

`core/data/languages.json` holds, for 248 languages and scripts, the letters their everyday writing needs and an estimate of their speakers, taken from Unicode CLDR 49 (Unicode License v3, `core/data/LICENSE-CLDR.txt`). The report's Languages section and the check `charset.languages_almost` use it. To rebuild it from a newer CLDR, follow the header of `scripts/build_languages.py`.

The tool only reads fonts and never writes to them.
