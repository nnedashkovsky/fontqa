# Changelog

## 0.18.1 — 2026-12-28

- A finding about a long family name read "Name ID 1 ha 31 characters". It has its s again, and more findings about a single thing are in the singular ("1 non-default instance uses name ID 2 or 17").

## 0.18.0 — 2026-12-28

One is not like the others: slips that a family gives away, because one style has them and the rest have not.

**Two numbers.** Of 84 defects planted into a drawn family 76 are noticed, 67 before. In copies of families that are in use 131 of 148, 117 before. The price, on twenty families that are fine and in daily use: 17.5 lines in the median report instead of 16, and 2 Fix instead of 1.5. Every new Fix was looked at, and each is a real one: a ° with the drawing of Ï in one italic, a ǯ that has only its caron, an acute accent thirteen ems wide.

- **Family**, a new view of the Test page. A glyph or a pair in all styles side by side, with widths, side bearings and kerning. After an inspection it lists what stands out in one style: a glyph in every row, a style in every column, the odd one marked. A click on a style leaves its rows only, the arrows walk the list, and every row leads to its finding and to the glyph. Sources and the instances of a variable font can be compared as well.
- **Eight new checks**, each with its card and with pictures of the neighbours:
  - `glyphs.same_sign`: another sign in the place of a character in one style;
  - `glyphs.accents`: an accent out of its place, or with a dot or a stroke missing;
  - `layout.anchors`: an anchor that puts the accent away from where the ready letter and the other styles have it, a letter without anchors among those that have them;
  - `glyphs.brackets`: ( ), « », ≤ ≥ and the other pairs, one lower or wider than the other;
  - `glyphs.sign_widths`: × wider than + − = ÷;
  - `glyphs.script_twins`: Cyrillic а, о, і that have drifted away from Latin a, o, i in drawing, width or side bearings;
  - `outline.zones`: a letter that ends above or below the line of its kind;
  - `outline.near_straight`: a long line one to three units off the vertical or the horizontal.
- `glyphs.zero_width` also finds the opposite: a width that ran off, with more than two ems of nothing beside the drawing.
- 110 checks in all, 59 at the Designer level. The preset *Differences between styles* has sixteen.
- `issues.json` has the table of the Family view as `odd`.
- Pictures of a finding show italics and combining marks whole; they were cut at the advance width.
- Tests: `tests/test_odd.py`; both sides of every new threshold in `tests/test_noise.py`; `tests/page_walk.py` goes through the new view.

## 0.17.0 — 2026-12-28

Every day: from one export to the next. The page stays open beside the editor and tells what the last export brought.

- **The folder is watched** (Chrome, Edge and other Chromium browsers). After an export the page waits until the files are whole and checks again; the report, the open finding and the place on the page stay where they were. The name of the tab says how many findings are new. The folder opened last is one click away the next day. In Safari and Firefox drop the folder again: a set that shares most of its files with the present one is taken for the same project.
- **Only what changed is read.** A family of six styles takes 8.7 s the first time and 0.7 s when one style was exported again; a decision takes no check at all. The report is the same as after a full run, to the byte.
- **Decisions.** *Accept*, *False alarm* and *Will fix* in every finding, with a reason; A, F and X on the keyboard; *Undo*. What is settled does not count and stands at the end of its track. A decision holds for the glyphs and the styles it was made about; when a later build has more, the finding is open again and names what is new.
- **A rule off, a limit of your own** for one project: the bulge past a node, widths a unit or two apart, a lost kerning pair. The report says what was not asked and which limits were used.
- **`fontqa-decisions.json`**: all of this as a file, a line for each decision, so that it can lie in a repository beside the fonts. The page and the terminal read it with them.
- **New since the last build.** Findings that are new are marked, those that are gone are listed, the others carry the day they were first seen. A check that did not run is not taken for a finding that is gone.
- **Builds**, in the tab Changes: the last 30 and one for every day before them, kept in this browser (what was found and measurements, no fonts, no outlines). Compare with any of them; ask for a glyph or a pair and see in which build it changed. *Forget them all* does.
- **Add or replace files**, **Take out of the set**: one style can be dropped into the set that is open.
- **Copy a link with these settings**: level, checks, limits and a character set, no names.
- Terminal: `inspect` reads the decisions, `--history` and `--fail-on new` make it a gate for a build script; `decide` and `history` are new.
- Tests: `tests/test_memory.py`, `test_decisions.py`, `test_history.py`, `test_session.py`; `browser_parity.py` compares two days of work, `page_walk.py` goes through them with a watched and with a dropped folder. No check has changed.

## 0.16.0 — 2026-12-28

Accuracy: more broken places are noticed, and it is measured how many.

**Two numbers.** 84 defects are planted into a family, one at a time, and each has to be asked about in the report. In a family drawn for the test 0.15.0 noticed 27 of 84, this version 67. In copies of families that are in use 58 of 148 became 117. The price, on twenty families that are fine and in daily use: 16 lines in the median report instead of 14.5, and 1.5 Fix instead of 0.5; every new Fix was looked at and is a real one. What is still missed is listed in `tests/faults.py` with the reason.

- **A family is its own measure.** A style is held against its neighbours, with pictures of both:
  - `layout.kern_family`: a pair every other style kerns is left at zero, kerned the other way or several times more in one style; a style without any kerning. Kerning that fades step by step with the weight is left alone.
  - `layout.features_family`: a feature one style lacks.
  - `outline.other_style`: a glyph with the very outline it has in another weight, or in the upright.
  - `tables.family_same`: hinting, a layout table or units per em that differ in one style.
- **Contours**, in one walk over the font (`core/shapes.py`): `outline.filled` (a black counter, a white gap where contours cross), `outline.stray` (a contour there twice, hidden in the letter, a speck), `outline.overlaps` (static fonts only).
- **The wrong letter:** `glyphs.mixed_up` (è with the accent of é, an accent left out, ь and ъ in each other's place), `glyphs.zero_width`, `glyphs.bearings` (hmtx against the outline), `charset.case_pairs` (Ё without ё).
- **Features:** `layout.alternates` (a figure left out of `onum`, 3 that turns into 8, small caps without a letter), `layout.ligatures` (ffi behind ff never applies; f + i that gives fl).
- **Names and tables:** `names.spaces` (a double, trailing or invisible space; one family spelled in two ways), `os2.decoration`, `post.fixed_pitch`, `os2.average_width`.
- **Variable fonts:** `vf.axes` (a weight axis that ends at 1500), `vf.frozen` (a letter that stands still while the others get bolder).
- 102 checks in all, 51 at the Designer level, each with its card.
- **Rules that looked away** now look:
  - `layout.marks`: vowels without anchors while the others have them, common marks that attach to nothing;
  - `glyphs.tabular`: figures a few units apart in a font without `tnum`;
  - `glyphs.spaces`: a word space wider than an n, or a hair;
  - `vf.var_tables`: widths in HVAR that are not those of the outlines;
  - `vf.instance_names`: an instance called Bold that stands at 600;
  - `os2.unicode_ranges`: a script the font was drawn for and does not declare; `post.italic`: a slanted cursor in an upright font.
- `outline.direction` asks (Confirm) instead of demanding: the letter looks right. A counter that turns black is a Fix of `outline.filled`.
- A family check that has nothing to compare (one style, two styles) is now "not applicable" instead of "passed".
- A stray space in the family name no longer takes a style out of the comparison with its family.
- Two weights of a monospaced family in WOFF2 are no longer taken for copies of one style.
- Findings begin with a capital and count properly ("1 glyph has"); characters and names keep their case.
- The preset *Differences between styles* has the four family checks. **Show on the test page** on a kerning finding opens its pairs in the Kerning view.
- Tests: `tests/faults.py` counts planted defects, in the drawn family of `tests/sketch.py` or in copies of your own fonts; `tests/test_faults.py` holds every defect to the check that finds it, and says when a missed one is found. `tests/browser_parity.py` compares a family with 26 defects at once.

## 0.15.0 — 2026-12-28

Font sources, and what changed since the last build.

- **Sources.** Drop a UFO, the masters of a designspace, or a .zip or .ufoz with them. A source is compiled in memory into a scratch font (outlines, character map, metrics, feature code, kerning, marks from the anchors), so the checks of the drawing, the Test page and the glyph view work on it as they do on a built font. Names, tables and installation are the compiler's work and are not asked of a source. The files are only read.
- Twelve new checks for sources (83 in all, 39 at the Designer level), preset `sources`: files of the glyphs, font info, feature code that does not compile, components without a base, one character on two glyphs, kerning with glyphs that are not there, anchors that do not fit together, open contours, values off the grid, the designspace itself, masters that do not match or do not interpolate cleanly.
- An archive is unpacked, whether it holds fonts or sources.
- **Changes**, a new tab: this build against the previous one, given as fonts, as sources or as a snapshot.
  - It begins with what the change does to documents set with the old fonts, in three levels (*Breaks documents*, *Moves text*, *Worth knowing*): a character, style, axis or feature that is gone, another PostScript or family name, other widths, kerning or line height, a version number that stayed the same.
  - Style by style: glyphs added, gone, renamed, redrawn (both drawings laid over each other) and of another width; kerning by the value a pair really gets, so the same kerning in other classes is no change; substitutions, marks, names, metrics, character sets, languages, axes; the length of a sentence per language.
  - Findings of the inspection: new, changed, left, fixed. Release notes to start from.
- **Snapshot** (`*.fontqa.json`): a build measured and saved without its outlines. The next build can be compared with it when the old fonts are not at hand.
- Glyphs whose bytes are the same in both TrueType builds are not drawn again: two builds of a font with 28,000 glyphs compare in 2 to 6 s instead of a minute, on the page in about 8 s.
- Terminal: `check.sh inspect` takes sources and archives; `check.sh snapshot` and `check.sh changes` are new.
- Not compared yet: contextual and vertical kerning, the contexts of substitutions, hinting. A variable font is compared at its default and at the ends of its axes, a very large one only at its default. Large fonts with CFF outlines are slow.
- Tests: `tests/test_sources.py`, `tests/test_changes.py`; `tests/browser_parity.py` and `tests/page_walk.py` cover both.

## 0.14.0 — 2026-12-28

A bench. The Test page no longer only draws a text; it says what the font did with it, and why.

- **Kerning.** Every pair of a text with the value that is applied, the rule it comes from (this pair or two classes, with their members; lookup and subtable), the values for the same pair that never apply, and the same pair in the other styles of the family or in the instances of a variable font.
- **Features.** A text with a feature off and on, each replacement glyph by glyph, everything the feature holds, and a text it works on when yours does not show it.
- **Glyphs.** Every glyph, encoded or not; search by name, character, code, range or glyph number. One glyph large with nodes and handles, metric lines, sidebearings, anchors, what it is built from, what it becomes and what makes it.
- **Variable.** Sliders and instances for every view; a place on the axes laid over the static font of the same name, with the difference in advances.
- **Text.** Sentences in the languages the font supports, alphabets, HOH and non strings, kerning and figure strings, a waterfall of sizes.
- **From a finding to the glyph and back.** "Show on the test page" opens the glyphs, the pairs or the feature a finding is about; a glyph lists the findings about it.
- The Test page works before an inspection is run. Characters missing in the font are named, since a browser quietly draws them with another one.
- `core/bench.py` answers these questions, `core/samples.py` holds the texts. The sentences are checked against the CLDR alphabet of each language.
- The page asks the engine one question at a time, in order, so a new set of files never replaces the old one in the middle of an answer.
- Tests: `tests/test_bench.py`; `tests/browser_parity.py` compares the answers of the bench too, `tests/page_walk.py` walks through all its views. No check has changed.

## 0.13.0 — 2026-12-28

A report that shows. The answer comes first, and a finding is drawn on the glyph.

- **Verdict.** The report opens with one line ("Not ready: 1 thing to fix", "Nothing broken, 6 questions for you", "Nothing to fix"), the counts, and what the answer rests on: unread files, checks that stopped, a partial run, the Designer level. The terminal prints it first; `issues.json`: `summary.verdict`. Coverage, fonts, scope and the legend moved below the findings.
- **Findings are rows** with small pictures of the glyphs. A click opens one in place; ↑ ↓ move between them; printing opens all.
- **Drawings** (`core/figures.py`): the extreme with a close-up, the reversed contour with its direction, leftovers, doubled points, a twin over its equivalent, a static font over the instance of the variable one, the clipping line on the letters it cuts, tabular figures and spaces in their widths. Names, OS/2 and line metrics show their values in a small table, the questioned one marked. `issues.json`: `figures` per finding, at most 12 each and 300 KB a report; the xlsx has a column "Places on the glyphs".
- **Copy for Glyphs**: the glyphs of a finding as text for an Edit tab, characters where there is one and `/name` for the rest. Names are those of the built font, which can differ from the source.
- **The page**: after a run the setup shrinks to a line each, and the verdict and the first finding are on the first screen. Everything works by keyboard and is named for screen readers. `web/index.html` is split into `web/page.css` and modules in `web/app/`; the published addresses carry a version, so an old module never meets a new page.
- `metrics.win_clipping` no longer calls a TrueType letter cut because of a curve handle above the line: it measured the glyph header, which counts handles.
- Tests: `tests/test_report.py`, `tests/page_walk.py` (a visitor's way through the page, with pictures kept by the build), speed limits in `tests/perf.py`. On the 20 families of the corpus the findings are those of 0.12.0.

## 0.12.0 — 2026-12-27

Less noise. Measured with `tests/corpus.py` on 20 families that are in use every day: the median family had 4.5 Fix, now 0.5; Arial went from 7 to 0, Georgia from 6 to 1. What an outside inspection found in a large Traditional Chinese family is still found, and more of it.

- **Tracks.** Every finding belongs to *Text and drawing*, *Menus and installation* or *Release details* (`core/tracks.py`), and inside a track to a cause (vertical metrics, accents, style linking…). The report starts with a table of the three, groups the issues by cause and keeps the release details folded; a search, a filter or a link opens them. `issues.json`: `track` and `cause` per issue, `summary.by_track`; the xlsx has both columns. Issue numbers follow the tracks.
- **Fix means the text, a menu or the installation breaks.** Rules now measure the effect instead of comparing numbers:
  - `metrics.win_clipping` looks at letters: Fix for a common one cut by more than 2 % of the em, Confirm for rare ones (Ǻ), Harmless for brackets and symbols.
  - `metrics.family_vertical` compares the line macOS and Windows build. Values nobody reads, or a unit or two, are Harmless.
  - `metrics.use_typo` is Harmless when the line spacing agrees without the bit, and says when turning it on would make it agree.
  - `layout.unreachable` tells a forgotten feature (Fix) from a single stray glyph (Confirm) and a leftover without a suffix (Harmless). `.tab` counts as tnum.
  - `layout.scripts` compares features: a script that DFLT serves fully is one Harmless line; Confirm when features are lost.
  - `glyphs.mark_widths`: Fix only for marks living languages type. Measured: macOS leaves the gap, Chromium closes it.
  - `os2.weight_class`: Fix from 150 units; 250 for the thinnest styles passes. `outline.extrema`: tolerance 0.2 % of the em instead of half a unit; nodes on slanted extremes are not listed.
  - `layout.marks`, `outline.zero_length`, `outline.fractional`, `widths.near_equal`, `names.version`, `names.wws`, `names.family_consistent`, `charset.store_minimum`, `tables.meta` are Confirm; `os2.unicode_ranges` and most of `os2.codepage_ranges` are Harmless.
- **Rules look at what they were given.** `release.formats` and `release.file_names` run on a delivery (App/Desktop/Web folders, or desktop and web formats together), not on a loose font. `charset.store_minimum` asks only fonts with both Latin alphabets that are not East Asian.
- New check `charset.nearly_complete` (71 in all, 27 at the Designer level): a named set lacking 1 % or less. On a large Traditional Chinese font it names the 14 characters of Big5 and the one of HKSCS that an outside inspection had listed.
- Tests: `tests/test_noise.py` holds a case just past and just before each changed threshold, and runs the inspection on randomly damaged fonts. The page is also compared in WebKit and Firefox on every push (reported, not required yet).

## 0.11.2 — 2026-12-27

Rules that were wrong, found by running 20 installed families and the fonts RT inspected.

- `outline.direction` reported a correct zero (a large Traditional Chinese font): the fast path measured the control points, which lie outside the curve. It now uses points on the curve. On ten TrueType fonts it gives the answer of the exact path for every glyph compared, and on that font it names exactly the two glyphs an outside inspection had listed, U+3001 and U+FF64.
- `layout.kern_shadowed` reported 12 pairs of a large Traditional Chinese variable font that Chrome and macOS do kern. It ignored the pair list at the start of the lookup, which answers before the class subtables. A pair that already gets the same value earlier is no longer reported; the rest stands (measured in Chromium 159 and CoreText; only the old HarfBuzz 8.3 applies hidden pairs).
- New check `file.readable` (70 in all, 26 at the Designer level): a file that does not open is named at both levels, and the finding says when it is an empty file, a web page, a ZIP or a PDF. In 0.9.0 this was fixed only for the Engineer level.
- `glyphs.empty_mapped` no longer reports characters that are blank by definition: U+034F, U+2800, Hangul fillers, variation selectors.
- Publishing: six deployments failed in November and the site stayed at 0.9.0 until 27 December. The deployment is a job of its own with a second attempt, and `tests/live_version.py` compares the live site with the checkout afterwards.

## 0.11.1 — 2026-11-30

- Coverage: **Hong Kong: HKSCS (current, 5 033)** from the official CCLI list (Digital Policy Office, data.gov.hk; it contains 㗩 U+35E9, which RT's P-02 flagged) and **Big5 as browsers read it (WHATWG)** from the Encoding Standard's index. Only code points are stored. `scripts/add_cjk_charsets.py <folder>` rebuilds them from `HKSCS2016.json` and `index-big5.txt`.

## 0.11.0 — 2026-11-30

From an outside inspection of a large Traditional Chinese family (see CHECKER/PLAN-BLOCKS-2-5.md, block 9).

- New checks (69 in all, 25 at the Designer level): `outline.direction` (outer TrueType contours run clockwise; RT's P-03), `outline.overlap_leftovers` (two-point contours, thin triangles and spikes after overlap removal; P-04, P-22), `glyphs.canonical_twins` (Ohm, Angstrom, Kelvin, compatibility ideographs drawn like what they normalize to; P-09, P-10), `charset.required` (the project's own character sets). Both outline checks read TrueType glyphs from their coordinates (a 17 000-glyph font takes 4 s, not 15 s); a rule that fires in over 40 % of the glyphs becomes one Harmless finding.
- Own character sets (4.1): text, `U+` codes and ranges, glyph names or a FontLab `.nam` file give the same set (`core/charset_input.py`); a mistake is an error, never a gap. On the page (Own character set, kept in the browser) and with `--charset`. Listed first in Coverage under "Yours".
- Coverage: Big5 (cp950), Big5-HKSCS (2004), GBK, Shift JIS and KS X 1001 from Python's codecs (`scripts/add_cjk_charsets.py`, no download); shown only for a font that has 2 % of one. The current HKSCS (2025) and the WHATWG Big5 table are newer: load them as your own set.
- Report: every finding has "For a tracker" — one line `[P-01 / Fix / Medium] … Fix direction: …` to paste into a client's tracker, with a Copy button, and a column in the xlsx. Passed checks say what they measured ("18 608 glyphs per font; maxp, hmtx, loca and post agree"; xlsx column Measured). A "Known behaviour of systems and applications" list (E-01…: Office for Mac listing a default instance twice, Regular left out through STAT, synthetic bold) keeps behaviour no font can change from being read as a fault. "What this report does not cover" lists what no check can see. xlsx sheet "Not covered".
- `issues.json`: `tracker` per issue, `measured` per check, `summary.by_category[*].passed_detail`, `external`, `not_verified`, `charsets` with the project's sets.

## 0.10.1 — 2026-11-24

- Confirmed by installing: a font with `head.magicNumber` = 0 installs on both macOS and Windows. `docs/install-matrix.md` and the `head.sane` card say so; the check stays Harmless.

## 0.10.0 — 2026-11-24

- New check `names.full_name_matches` (65 checks): name ID 4 is ID 16 + ID 17, or ID 1 + ID 2 when the font has no typographic names (the spec's own fallback). The word "Regular" may be left out, and the case or spacing may differ (Harmless); other words, another order or a missing family name need confirmation. ID 1 + ID 2 are not compared when ID 16/17 exist: the spec's examples differ there on purpose. Verdict function `full_name_verdict` with 15 cases in `tests/test_full_name.py`.
- `docs/install-matrix.md`: which fault stops a font from installing on macOS and Windows, what CoreText and Chrome (OTS) accept, and which Font QA check reports it. `scripts/make_install_tests.py` writes the nine test fonts.
- Rule cards of `sfnt.header`, `sfnt.required_tables`, `sfnt.outline_match` and `maxp.counts` say which faults were tested and refused by macOS and Windows. `head.sane` states only what was verified (CoreText registers a zeroed magic number).
- `names.full_name`: the source note says the 63-character limit is not in the spec.

## 0.9.2 — 2026-11-24

- Tested on macOS and Windows: a font with a wrong table checksum, and one with a zeroed `head.magicNumber`, both install. `sfnt.checksums` is now **Harmless** (low), and a wrong magic number in `head.sane` is reported as Harmless; `head.sane` no longer predicts "does not install". Cards updated. Units per em and the loca format stay faults.

## 0.9.1 — 2026-11-24

- `head.sane` rule card: a wrong magic number is a trace of a hand edit, not a common fault; it is refused by OTS but registered by macOS CoreText (tested), so the card no longer says that systems refuse it. Example with a checksum written at the wrong offset.

## 0.9.0 — 2026-11-24

- New preset **Installs in the operating system** (Engineer level): only what decides whether a file is accepted and named — the container, required tables, outline type, glyph counts, cmap, checksums, embedding bits, OTS and the name records. Not menu order, rendering or conflicts with installed fonts.
- 8 new checks (category A, 64 in all): `sfnt.header` (version tag, sorted directory, tables inside the file, alignment, overlaps), `sfnt.required_tables`, `sfnt.outline_match` (version tag, maxp and outline table agree; CFF matrix), `head.sane`, `maxp.counts` (hmtx, loca, CharStrings and post agree with numGlyphs), `cmap.usable` (a Windows Unicode subtable, existing glyphs, a space), `sfnt.checksums`, `os2.fstype`.
- A file the font library cannot open used to disappear from the report (every check was "not applicable"). Checks that read only the file's bytes (`raw`) now run on it: `sfnt.header`, `sfnt.required_tables`, `sfnt.checksums`.
- A damaged `hmtx` no longer stops the run while outline keys are computed.

## 0.8.1 — 2026-11-24

- Fixed `glyphs.mark_widths`: spacing accents (breve, caron, circumflex, grave, macron, tilde, ring… U+02D8, U+02C7, U+0060…) were reported as combining marks only because GDEF lists them as marks. A GDEF mark that an ordinary character maps to is no longer reported. A glyph shared by a spacing and a combining character is still reported, now with the combining code point (e.g. `grave (U+0300) 216`).

## 0.8.0 — 2026-11-18

Speed. Measured with `tests/perf.py` in headless Chromium (CDNs are the real ones).

- One file instead of 68: the engine (`core/`, rules, data) is served as `core.bundle.json`, hashed; own requests at start went from 94 to 4. `./serve.sh` builds it on the fly.
- Nothing is installed from PyPI at check time: openpyxl and munkres are wheels on the site (`wheels.json`), installed with `micropip` without dependency lookup; PyPI requests during checks went from 9 to 0. The workbook is built when you ask for `report.xlsx`, not at every check.
- Offline: a service worker keeps the site and the Pyodide/HarfBuzz files (CDN cache-first, own files network-first). After the first visit the page starts without a network. Not registered on localhost (set `localStorage.fontqa:sw = "1"` to try it).
- Progress: the engine reports its stage (reading, inspecting, attachments, report) and the page shows an estimate of the time left and the percentage in the tab title.
- Attachment pages (glyph grids, GSUB, proofs, menus) are built when you open them, not at every check: a check of two fonts with attachments went from about 20 s to 0.4 s.
- Cold start 6.6 → 4.6 s, first Designer check 4.4 → 1.7 s, 60 small files 2.0 → 1.2 s.

## 0.7.0 — 2026-11-18

- Coverage section: tabs **Character sets** and **Languages**, the same list of bars with filters, what to add and copy buttons.
- Character sets: 29 instead of 7 — ASCII, ISO 8859-1, Windows code pages 1250–1258, Adobe Latin 1–5 and the Google Fonts glyphsets (Latin Kernel / Core / Plus / African / Vietnamese, Cyrillic Core / Plus / Pro, Greek Core / Plus / Pro, Arabic Core / Plus). Filters: complete / with missing / under 10 % short; script; source; sort by coverage, size or name. The copy buttons above the list give the union for the sets shown.
- Data: `core/data/charsets.json` is now a compact range format with metadata, built by `scripts/build_charsets.py`; the Google Fonts sets are Apache-2.0 (`LICENSE-GLYPHSETS.txt`). `core/charsets.py` reads it and computes coverage.
- `issues.json`: `charsets` (groups of styles, `have` per set, `missing` as ranges) replaces `coverage`. The xlsx Coverage sheet is one row per style group and set, with the share and the code points to add.
- The detail tables are written compactly (40 rows each, the buttons copy all): a Squishy Blob report went from 512 to 326 KB.
- Row data carries only the characters and the AGL names; code points and `uniXXXX` names are derived in the page.

## 0.6.0 — 2026-11-17

- Languages in the report are a list of bars: every language the font supports, and every language of which it has at least 40 % of the letters, each with its share and count (e.g. Hungarian 80,6 % — 29/36), after Font Analyzer's Languages tab.
- Filters: supported / with missing letters / under 10 % short; script; where the language is spoken (continent, from CLDR: a territory with 100 000 speakers or more); sort by coverage, speakers or name.
- A language with missing letters opens a table of what to add — code point, Unicode name, glyph name (AGL, else uniXXXX) — with buttons to copy the glyph names (for Glyphs' Add Glyphs), the Unicode values or the characters. The same buttons above the list copy the union for the languages the filters leave visible: the letters that open the most languages.
- `issues.json`: `languages.groups[*].partial` (with `need`, `have`, `total`) replaces `almost`; names carry `regions` and `letters`. The xlsx Languages sheet has the share and the code points to add.
- The report frame may write to the clipboard (`allow="clipboard-write"`); where it cannot, the copy falls back to a selection copy.

## 0.5.0 — 2026-11-17

- Languages: the report has a Languages section (and an xlsx sheet) listing the languages each style supports — all everyday letters, upper and lower case — and those one to three letters short, with the letters to add. Data: Unicode CLDR 49 exemplar characters and territory population, 248 languages and scripts, built by `scripts/build_languages.py` into `core/data/languages.json` (104 KB). `issues.json` has `languages`.
- New check `charset.languages_almost` (Designer, Harmless): languages with a million speakers or more that are one to three letters short. 56 checks, 21 at the Designer level.
- A letter without its own glyph counts when its base and combining accent are there and the font has a `mark` feature.
- Fixed: a check with only a harmless finding was listed under Passed and Flagged at once.

## 0.4.0 — 2026-11-16

- Summary table: **Flagged** (checks that gave findings, with links to them) and **Passed** next to each other; checks not performed or not applicable are listed under the table. `summary.by_category[*].passed` and `.flagged` are new; `confirmed` stays one version as an alias of `passed`.
- Presets: `--preset differences|names|tables|metrics|glyphs|outlines|layout|variable|lineage|release|validators`, `./check.sh rules --presets`, and a selector with a list of individual checks on the page. A partial run is marked in the report header, a note, the xlsx and the file name (`…-partial-…`); `issues.json` has `scope`.
- Page: the level and the checks are chosen before the fonts; Probes and Compare with terminal moved under Developer; reference fonts are optional and said so; the run is automatic for up to 40 files once a level has been chosen (never Font Bakery).
- The report is a tab as tall as its content (no inner scroll), with Inventory and Test page as the other tabs, "Open in new tab", the page's theme, and links inside it that scroll the page.
- Fixed: a partial run reported menu symptoms of checks that did not run.
- Fixed: the order of checks depended on which module was imported first, so the terminal and the browser listed them differently; checks are sorted by category and id.

## 0.3.0 — 2026-11-16

- Tests: every check has a font broken for it and must fire on it; a clean set (TrueType, CFF, features, a variable font) must stay silent. Fonts are generated by code, none are stored.
- Fixed: a variable font whose default master had the same outlines as a static font was skipped by the outline checks for variable fonts (master compatibility).
- The browser cache of font facts is keyed by a fingerprint of the code that reads fonts, so it can no longer go stale after an update.
- Weight and width words written apart are recognised (Extra Light, Semi Condensed).
- Two levels decide what is checked: Designer (20 drawing checks) and Engineer (all 55).
- A rule card for every check; the Rules page; reports quote the cards.

## 0.2.0 — 2026-10-28

- Inspection with HTML, xlsx and JSON reports; variable-font and lineage checks; menu simulation and checklist.
