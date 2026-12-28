"""issues.json -> one self-contained HTML report (English).

The first screen answers the first question, whether the fonts can go out, and
says what the answer rests on. Then the findings, one line each, by track and
cause; a line opens in place to the place on the glyph, measured vs expected,
why it matters and what to do. In place, not in a side panel: inside the tool
the report is a frame as tall as its content, where a panel at the top would be
out of sight. What passed, coverage and the tables follow; scope and legend come
last. Nothing here is retyped: every word comes from issues.json, so another
language later is another template over the same data.

The page uses IBM Plex, Instrument Serif, a green accent,
light and dark themes, filters issues in place, and prints to PDF.
"""

import html

from . import VERSION, levels, report_coverage, report_figures
from .rules import RULES_URL, markdown

ACTION_LABEL = {"fix": "Fix", "confirm": "Confirm", "ok": "Harmless"}
LEGEND = {
    "Action": [
        ("Fix", "Fixing the font data removes the problem for users or the difference from the specification."),
        ("Confirm", "Possibly intentional. Confirm the intent; if it is deliberate, nothing needs to change."),
        ("Harmless", "Differs from the expected value but does no harm in use or compatibility. No fix needed."),
    ],
    "Severity": [
        ("High", "A style cannot be selected, or glyphs do not render as intended, in major environments."),
        ("Medium", "Affects display or selection in some environments or uses, or values disagree between styles, lineages or formats."),
        ("Low", "Values or descriptions differ without an expected effect on display or typesetting."),
    ],
    "Judgment": [
        ("×", "Does not match the expected value (specification, studio rule, or store requirement)."),
        ("△", "Needs confirmation: the expected value is ambiguous or depends on intent."),
        ("○", "Matches."),
        ("—", "Not applicable or not performed."),
    ],
}


def e(s):
    return html.escape("" if s is None else str(s))


def scope_text(r):
    """'Partial run: 6 of 20 checks — preset Differences between styles', or '' for a full run."""
    sc = r.get("scope") or {}
    if not sc.get("partial"):
        return ""
    from .checks import PRESETS
    how = (f"preset {PRESETS[sc['preset']]['title']}" if sc.get("preset") in PRESETS
           else "custom selection: " + ", ".join(sc.get("selection") or []))
    return f"Partial run: {sc['run']} of {sc['available']} checks — {how}"


def render(r, specimen="", attachments=()):
    """`specimen`: HTML sections inserted before Scope; `attachments`: file names to link."""
    s = r["summary"]
    issues = r["issues"]
    cats = r["categories"]
    level = r.get("level") or "engineer"
    parts = [levels.head(HEAD.replace("{{title}}", e(r["title"] or "Inspection")), level)]
    parts.append(f"""<div class="wrap">
<header>
  <div><div class="kicker">Inspection report</div><h1>{e(r['title'] or 'Fonts')}</h1>
  <div class="sub">{e(r['date'])} · {e(levels.name(level))} level{(" · " + e(scope_text(r))) if scope_text(r) else ""} · {r['inventory']['files']} file{'s' if r['inventory']['files'] != 1 else ''} · Font QA core {e(r['environment']['core'])}</div></div>
  <div class="ctl"><button type="button" class="theme" id="theme" aria-label="Colour theme">auto</button></div>
</header>""")
    parts.append(_verdict(s["verdict"], bool(r.get("not_verified"))))

    # ---- findings
    filt = "".join(f'<button type="button" aria-pressed="false" data-f="action:{a}">{ACTION_LABEL[a]}</button>' for a in ("fix", "confirm", "ok"))
    filt += "".join(f'<button type="button" aria-pressed="false" data-f="severity:{x}">{x.title()}</button>' for x in ("high", "medium", "low"))
    found = [c for c in cats if any(i["category"] == c for i in issues)]
    if len(found) > 1:
        filt += ('<select id="cat" aria-label="Category"><option value="">All categories</option>'
                 + "".join(f'<option value="{c}">{e(cats[c])}</option>' for c in found) + "</select>")
    tools = f"""<div class="filters" role="group" aria-label="Show only">{filt}<input id="q" type="search" placeholder="Search findings, files, glyphs" aria-label="Search findings, files, glyphs">
<button type="button" id="openall">Open all</button></div><p class="keys">↑ ↓ move between findings, Enter opens one</p>""" if issues else ""
    parts.append(f"""<section class="findings"><h2>Findings <span class="count">{len(issues)}</span></h2>{tools}
<div id="issues">{_tracks(r) or '<p class="muted">No findings.</p>'}</div><p class="muted" id="none" hidden>Nothing matches.</p></section>""")

    # ---- summary matrix
    rows = []
    for cat, name in cats.items():
        b = s["by_category"][cat]
        if not b["checks"]:
            continue
        passed = b.get("passed", b.get("confirmed", []))
        detail = b.get("passed_detail")
        passed_html = ("<br>".join(f"{e(x['title'])}" + (f" <span class='meas'>— {e(x['measured'])}</span>" if x.get("measured") else "")
                                   for x in detail) if detail else e("; ".join(passed)))
        flagged = "<br>".join(
            f"<span class='fl {e(x['action'])}'>{e(x['title'])}</span> "
            + " ".join(f"<a href='#{e(i)}'>{e(i)}</a>" for i in x["issues"]) for x in b.get("flagged", []))
        rows.append(f"""<tr><td><b>{e(cat)}</b> {e(name)}</td><td class="n fix">{b['fix'] or ''}</td><td class="n confirm">{b['confirm'] or ''}</td>
<td class="n">{b['ok'] or ''}</td><td class="n">{b['symptoms'] or ''}</td><td class="n muted">{b['checks']}</td>
<td class="flag-list">{flagged or '<span class="muted">—</span>'}</td>
<td class="ok-list">{passed_html or '<span class="muted">—</span>'}</td></tr>""")
    skipped = ""
    if s["not_performed"]:
        skipped += f"<p class='muted'><b>Not performed</b> (input not given): {e('; '.join(s['not_performed']))}.</p>"
    if s.get("not_applicable"):
        skipped += f"<p class='muted'><b>Not applicable</b> to these files: {e('; '.join(s['not_applicable']))}.</p>"
    extra = ""
    if r.get("external"):
        extra += "<h3>Known behaviour of systems and applications (not font faults)</h3><ul class='ext'>" + "".join(
            f"<li><b>{e(x['id'])} {e(x['title'])}</b> <span class='muted'>({e(x['environment'])}, {x['file_count']} file{'s' if x['file_count'] != 1 else ''})</span><br>{e(x['text'])}</li>"
            for x in r["external"]) + "</ul>"
    if r.get("not_verified"):
        extra += "<h3 id='limits'>What this report does not cover</h3><ul class='ext'>" + "".join(f"<li>{e(x)}</li>" for x in r["not_verified"]) + "</ul>"
    parts.append(f"""<section><h2>What was checked</h2>
<div class="scroll"><table class="matrix"><tr><th>Category</th><th>Fix</th><th>Confirm</th><th>Harmless</th><th>Symptoms</th><th>Checks</th><th>Flagged</th><th>Passed</th></tr>
{''.join(rows)}</table></div>{skipped}{extra}</section>""")

    # ---- symptoms
    if r["symptoms"]:
        parts.append("""<section><h2>Predicted symptoms</h2><p class="muted">What users would see, derived from the parent issue.
Status "predicted" means not yet observed in the environment; confirm with screenshots.</p><div class="scroll"><table class="data">
<tr><th>No.</th><th>Environment</th><th>Symptom</th><th>Parent</th><th>Status</th></tr>""" + "".join(
            f"<tr><td>{e(x['id'])}</td><td>{e(x['environment'])}</td><td>{e(x['symptom'])}</td>"
            f"<td><a href='#{e(x['parent'])}'>{e(x['parent'])}</a></td><td>{e(x['status'])}</td></tr>" for x in r["symptoms"])
            + "</table></div></section>")

    # ---- coverage: character sets and languages
    parts.append(report_coverage.section(r))

    # ---- fonts table
    fields = r["fonts"]["fields"]
    trs = ""
    for row in r["fonts"]["rows"]:
        tds = "".join(f"<td class='{'out' if k in row['outliers'] else ''}'>{e(row['values'][k])}</td>" for k in fields)
        trs += f"<tr><td class='path'>{e(row['path'])}</td><td>{e(row['lineage'])} {e(row['format'])}</td>{tds}</tr>"
    parts.append(f"""<section class="l3"><h2>Fonts</h2><p class="muted">Key values per file. Highlighted cells differ from the rest of their family and lineage.</p>
<div class="scroll"><table class="data fonts"><tr><th>File</th><th>Lineage</th>{''.join(f'<th>{e(k)}</th>' for k in fields)}</tr>{trs}</table></div></section>""")

    # ---- checks performed
    trs = "".join(f"""<tr><td>{e(c['category'])}</td><td><b>{e(c['title'])}</b><div class="muted">{e(c['what'])}</div></td>
<td class="n">{c['files_passed']}</td><td class="n {'fix' if c['files_flagged'] else ''}">{c['files_flagged'] or ''}</td><td class="n muted">{c['files_na'] or ''}</td></tr>""" for c in r["checks"])
    parts.append(f"""<section class="l3"><h2>Checks performed</h2><div class="scroll"><table class="data"><tr><th></th><th>Check</th><th>Passed</th><th>Flagged</th><th>N/A</th></tr>{trs}</table></div></section>""")

    # ---- inputs
    trs = "".join(f"<tr><td class='path'>{e(x['path'])}</td><td>{e(x['lineage'] or '—')} {e(x['format'])}</td><td class='n'>{x['size']:,}</td><td><code>{e(x['sha256'][:16])}…</code></td></tr>" for x in r["inputs"])
    if attachments:
        parts.append("<section><h2>Attachments</h2><p>" + " · ".join(
            f"<a href='{e(a)}'>{e(a)}</a>" for a in attachments) + "</p><p class='muted'>Material without judgements, "
            "glyph comparison with the references, the GSUB listing, proofs. Each prints to PDF.</p></section>")
    parts.append(specimen)
    # ---- scope
    inv = r["inventory"]
    kv = lambda d: " · ".join(f"{k} {v}" for k, v in d.items())
    opts = r["options"]
    performed = [
        ("Machine inspection", f"{len(r['checks'])} checks over {inv['fonts']} readable files"
         + (f", {inv['errors']} unreadable" if inv["errors"] else "")),
        ("OTS (browser acceptance)", "browser font loader" if r["environment"]["env"] == "browser" and opts.get("ots")
         else ("ots module" if opts.get("ots") else "not performed")),
        ("Font Bakery", "universal profile" if opts.get("fontbakery") else "not performed"),
        ("Promo facts", "design/font.json compared" if opts.get("font_json") else "no font.json given"),
    ]
    if level == "designer":  # Font Bakery and font.json feed engineer checks only
        performed = performed[:2]
    parts.append(f"""<section id="scope"><h2>Scope</h2>
<div class="grid2">
<table class="kv"><tr><th>Files</th><td>{e(kv(inv['formats']))}<br>{e(_lineages(inv['lineages']))}</td></tr>
<tr><th>Families</th><td>{inv['families']} · {inv['variable']} variable</td></tr>
<tr class="l3"><th>Environment</th><td>{e(r['environment']['env'])} · Python {e(r['environment']['python'])} · fontTools {e(r['environment']['fontTools'])}</td></tr></table>
<table class="kv">{''.join(f'<tr><th>{e(a)}</th><td>{e(b)}</td></tr>' for a, b in performed)}</table>
</div>
{f'<p class="note">Not performed (input not given): {e(", ".join(s["not_performed"]))}.</p>' if s['not_performed'] else ''}
{f'<p class="muted">Not applicable to these files: {e(", ".join(s["not_applicable"]))}.</p>' if s.get('not_applicable') else ''}
{''.join(f'<p class="note">Check error — {e(x["check"])}: {e(x["error"])}</p>' for x in r['errors'])}
<p class="muted">Each issue lists expected and measured values, the basis for comparison, the files and glyphs concerned, and a suggested fix direction. The report states facts about the received files; it does not judge design intent.</p>
</section>""")

    # ---- legend
    parts.append('<section><h2>Legend</h2><div class="grid3">' + "".join(
        f'<table class="legend"><tr><th colspan="2">{e(axis)}</th></tr>' +
        "".join(f"<tr><td class='lv'>{e(k)}</td><td>{e(v)}</td></tr>" for k, v in rows) + "</table>"
        for axis, rows in LEGEND.items()) + "</div></section>")

    parts.append(f"""<section><h2 class="l3">Inputs</h2><details class="l3"><summary>{len(r['inputs'])} files with SHA-256</summary><div class="scroll"><table class="data">
<tr><th>File</th><th>Lineage</th><th>Bytes</th><th>SHA-256</th></tr>{trs}</table></div></details>
<p class="muted foot">Generated by Font QA core {e(VERSION)} on {e(r['date'])} · issues.json is the source of this page and of report.xlsx.</p></section></div>""")
    parts.append(SCRIPT)
    return "".join(parts)


def _lineages(d):
    """'App 50 · Desktop 50 · Web 98'; files outside such folders are 'not in App/Desktop/Web folders'."""
    parts = [f"{k} {v}" for k, v in d.items() if k != "—"]
    if "—" in d:
        parts.append(f"{d['—']} not in App/Desktop/Web folders")
    return " · ".join(parts)


def _verdict(v, limits):
    counts = [f"<a href='#track-text'><b class='{a}'>{v[k]}</b> {label}</a>" for a, k, label in
              (("fix", "fix", "to fix"), ("confirm", "confirm", "to confirm"), ("ok", "ok", "harmless")) if v[k]]
    if v["release"]:
        counts.append(f"<a href='#track-release'><b>{v['release']}</b> release detail{'s' if v['release'] != 1 else ''}</a>")
    notes = "".join(f"<li>{e(x)}</li>" for x in v["limits"])
    more = "<a href='#limits'>What this report does not cover</a>" if limits else ""
    return f"""<section class="verdict v-{v['state']}" aria-label="Verdict"><p class="vt">{e(v['title'])}</p>
<div class="vc">{''.join(counts)}</div>{f'<ul class="vl">{notes}</ul>' if notes else ''}{f'<p class="vm">{more}</p>' if more else ''}</section>"""


def _tracks(r):
    """The issues by track, inside a track by cause; the last track is folded: it says nothing about the text."""
    out = []
    first = next((i["id"] for i in r["issues"] if i["track"] != "release" and i["action"] != "ok"), None)
    for key, t in r["summary"]["by_track"].items():
        rows = [i for i in r["issues"] if i["track"] == key]
        if not rows:
            continue
        causes = []
        for i in rows:  # causes in the order of their worst finding
            if i["cause"] not in causes:
                causes.append(i["cause"])
        body = "".join(f"<div class='cause'><h4>{e(c)}</h4>" + "".join(_issue(i, r, i["id"] == first) for i in rows if i["cause"] == c) + "</div>" for c in causes)
        counts = ", ".join(f"{t[a]} {ACTION_LABEL[a].lower()}" for a in ACTION_LABEL if t[a])
        head = f"<b>{e(t['title'])}</b> <span class='count'>{counts}</span><span class='muted'>{e(t['about'])}</span>"
        out.append(f"<details class='track' id='track-{key}'{'' if key == 'release' else ' open'}><summary>{head}</summary>{body}</details>")
    return "".join(out)


# The stored values a finding is about, first the ones it questions: shown as a small table, the columns of "Fonts"
VALUES = {
    "names.gdi_length": (1, "ID 1", "ID 4", "ID 16"), "names.ribbi": (1, "ID 2", "fsSelection", "ID 1", "ID 16", "ID 17"),
    "names.wws": (1, "ID 17", "ID 16", "fsSelection"), "names.required": (1, "ID 1", "ID 2", "ID 4", "ID 6"),
    "names.postscript": (1, "ID 6", "ID 4"), "names.full_name_matches": (1, "ID 4", "ID 16", "ID 17", "ID 1", "ID 2"),
    "names.full_name": (1, "ID 4"), "names.version": (1, "Version"), "names.family_consistent": (0, "ID 16", "ID 1", "Version", "Vendor"),
    "names.unique": (1, "ID 6", "ID 4"), "os2.weight_class": (1, "Weight", "ID 17", "ID 2"), "os2.width_class": (1, "Width", "ID 17", "ID 2"),
    "metrics.family_vertical": (0, "hhea", "typo", "win", "fsSelection", "UPM"), "metrics.line_spacing": (0, "hhea", "typo", "win", "fsSelection"),
    "metrics.use_typo": (1, "fsSelection", "hhea", "typo", "win"), "metrics.x_cap_height": (0, "x-height", "Cap height"),
}
VALUE_ROWS = 8
ON_BENCH = {"vf.vs_static", "layout.kern_shadowed"}  # findings the test page shows even without a list of glyphs


def _values(i, r):
    """The table values behind a finding, file by file (names, OS/2 and line metrics cannot be drawn on a glyph)."""
    spec = VALUES.get(i["check"])
    rows = {x["path"]: x["values"] for x in r["fonts"]["rows"]}
    files = [f for f in i["files"] if f in rows]
    if not spec or not files:
        return ""
    if i["check"] in ("metrics.family_vertical", "names.family_consistent"):  # the odd files next to the rest of the family
        # fsSelection differs in every family (Bold, Italic): only the line spacing bit counts here
        seen = lambda f, v: "USE_TYPO_METRICS" in str(v.get(f)) if f == "fsSelection" else str(v.get(f))
        spec = (spec[0], *(f for f in spec[1:] if len({seen(f, v) for v in rows.values()}) > 1))
        if len(spec) == 1:
            return ""
        files = files[:VALUE_ROWS - 2] + [p for p in rows if p not in files][:2] if len(files) < len(rows) else files
    asked, fields = spec[0], [f for f in spec[1:] if any(rows[p].get(f) not in (None, "") for p in files) or f == spec[1]]
    head = "".join(f"<th>{e(f)}</th>" for f in fields)
    body = "".join("<tr><td class='path'>" + e(p) + "</td>" + "".join(
        f"<td class='{'asked' if n < asked else ''}'>{e(rows[p].get(f)) or '—'}</td>" for n, f in enumerate(fields)) + "</tr>" for p in files[:VALUE_ROWS])
    more = "<p class='muted figrest2 l3'>The Fonts table below has every file.</p>" if len(rows) > min(len(files), VALUE_ROWS) else ""
    return f"<div class='scroll vals'><table class='data'><tr><th>File</th>{head}</tr>{body}</table></div>{more}"


def _issue(i, r, opened):
    files = i["files"]
    by_file = i["measured_by_file"]
    glyphs = i["glyphs"]
    gl = ""
    if glyphs:
        shown = "".join(f"<span class='g'>{e(g)}</span>" for g in glyphs[:40])
        more = "".join(f"<span class='g'>{e(g)}</span>" for g in glyphs[40:])
        gl = f"<tr><th>{'Glyphs' if i['copy'] else 'Listed'}</th><td><div class='gs'>{shown}</div>" + (
            f"<details><summary>{i['glyph_count'] - 40} more</summary><div class='gs'>{more}</div></details>" if more else "") + "</td></tr>"
    measured = e(i["measured"])
    if by_file:
        measured += "<details><summary>per file</summary><table class='mini-t'>" + "".join(
            f"<tr><td class='path'>{e(f)}</td><td>{e(m)}</td></tr>" for f, m in by_file.items()) + "</table></details>"
    syms = [s for s in r["symptoms"] if s["parent"] == i["id"]]
    sym = ("<tr><th>Symptoms</th><td>" + "<br>".join(f"{e(s['id'])} · {e(s['environment'])}{': ' if s['environment'] else ''}{e(s['symptom'])} <span class='muted'>(predicted)</span>" for s in syms) + "</td></tr>") if syms else ""
    rule = i.get("rule") or {}
    why = (f"<tr><th>Why it matters</th><td><div class='md'>{markdown(rule['why'])}</div></td></tr>" if rule.get("why")
           else f"<tr><th>Why it matters</th><td>{e(i['basis'])}</td></tr>")
    how = f"<tr class='l3'><th>How it is checked</th><td><div class='md'>{markdown(rule['how'])}</div></td></tr>" if rule.get("how") else ""
    basis = f"<tr><th>Basis</th><td>{e(i['basis'])}</td></tr>" if rule.get("why") else ""
    search = " ".join([i["id"], i["summary"], i["check"], i["classification"], " ".join(files), " ".join(glyphs[:200])]).lower()
    copy, take = i["copy"], ""
    if copy:
        label = f"{copy['count']} {copy.get('of', 'glyph')}{'s' if copy['count'] != 1 else ''}" + (f" of {copy['total']}" if copy["total"] > copy["count"] else "")
        take = (f"<button type='button' class='cp' data-text='{e(copy['text'])}' title='Text for an Edit tab: characters, and /names for glyphs without a code. "
                f"FontLab and RoboFont read it too'>Copy for Glyphs</button><span class='muted'>{label}</span>")
    # seen only inside the page: it opens these glyphs on the Test page
    bench = (f"<button type='button' class='bn' hidden data-check='{e(i['check'])}' data-file='{e(files[0])}'>Show on the test page</button>"
             if files and (copy or i["check"] in ON_BENCH) else "")
    return f"""<details class="issue a-{i['action']}" id="{e(i['id'])}" data-action="{i['action']}" data-severity="{i['severity']}" data-category="{i['category']}" data-search="{e(search)}"{' open' if opened else ''}>
<summary><span class="no">{e(i['id'])}</span><span class="tag {i['action']}">{ACTION_LABEL[i['action']]}</span><span class="st">{e(i['summary'])}</span>{report_figures.minis(i)}<span class="fs">{e(i['files_summary'])}</span></summary>
<div class="body">{report_figures.tiles(i)}{_values(i, r)}
<div class="acts">{take}<button type="button" class="cp" data-text="{e(i['tracker'])}" title="{e(i['tracker'])}">Copy for a tracker</button>
{bench}<a class="rl" target="_blank" rel="noopener" href="{RULES_URL}#{e(i['check'])}">About this rule</a></div>
<table class="kv">
<tr><th>Measured</th><td>{measured}</td></tr>
<tr><th>Expected</th><td>{e(i['expected'])}</td></tr>
{why}
<tr><th>What to do</th><td>{e(i['fix'])}</td></tr>
{gl}
{sym}
</table><details class="more"><summary>Files, basis and how it is checked</summary><table class="kv">
<tr><th>Files</th><td><div class="paths">{'<br>'.join(e(f) for f in files)}</div></td></tr>
{basis}
{how}
<tr><th>Marked</th><td><span class="tag sev-{i['severity']}">{i['severity'].title()}</span> <span class="j">{e(i['judgment'])}</span> <span class="cls l3">{e(i['category'])} · {e(i['classification'])} · <code>{e(i['check'])}</code></span></td></tr>
</table></details></div></details>"""


HEAD = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{title}} — inspection</title>
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=IBM+Plex+Sans:wght@400;500;600;700&family=Instrument+Serif&display=swap">
<style>
:root{--bg:#F3F5F4;--surface:#FFF;--surface-2:#F8FAF9;--sunken:#E8ECEA;--ink:#15191A;--ink-2:#3B4446;--muted:#5E696B;--faint:#66716F;
--line:#DCE2E0;--line-2:#C7CFCD;--accent:#1F6F5C;--accent-soft:#E0EFE9;--on-accent:#fff;--warn:#A85B14;--warn-soft:#FAEEE0;--bad:#B23A2E;--bad-soft:#F8E4E1;
--sans:"IBM Plex Sans",system-ui,sans-serif;--mono:"IBM Plex Mono",ui-monospace,monospace;--serif:"Instrument Serif",Georgia,serif;--r:7px}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#0D100F;--surface:#161A19;--surface-2:#1B201F;--sunken:#0A0D0C;--ink:#E5EAE8;--ink-2:#BCC5C3;
--muted:#8C9795;--faint:#87928F;--line:#252B2A;--line-2:#333B39;--accent:#4FBF9F;--accent-soft:#0F2A24;--on-accent:#05211A;--warn:#D69049;--warn-soft:#2E2211;--bad:#E07A6E;--bad-soft:#2F1714}}
:root[data-theme="dark"]{--bg:#0D100F;--surface:#161A19;--surface-2:#1B201F;--sunken:#0A0D0C;--ink:#E5EAE8;--ink-2:#BCC5C3;--muted:#8C9795;--faint:#87928F;
--line:#252B2A;--line-2:#333B39;--accent:#4FBF9F;--accent-soft:#0F2A24;--on-accent:#05211A;--warn:#D69049;--warn-soft:#2E2211;--bad:#E07A6E;--bad-soft:#2F1714}
*{box-sizing:border-box}[hidden]{display:none!important}
html{background:var(--bg)}body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--sans);font-size:14px;line-height:1.5;-webkit-font-smoothing:antialiased}
.wrap{max-width:1180px;margin:0 auto;padding:26px 24px 70px}
header{display:flex;align-items:flex-end;justify-content:space-between;gap:20px;flex-wrap:wrap;padding-bottom:16px;border-bottom:1px solid var(--line);margin-bottom:8px}
.kicker{font-size:10.5px;font-weight:600;letter-spacing:.11em;text-transform:uppercase;color:var(--faint)}
h1{font-family:var(--serif);font-size:38px;font-weight:400;line-height:1.05;margin:2px 0 0}
.sub{font-family:var(--mono);font-size:11.5px;color:var(--muted);margin-top:6px}
.n.fix,.fix{color:var(--bad)}.n.confirm,.confirm{color:var(--warn)}
.verdict{margin-top:18px;padding:16px 20px;background:var(--surface);border:1px solid var(--line);border-radius:var(--r)}
.verdict.v-fix{border-color:var(--bad)}.verdict.v-confirm{border-color:var(--warn)}.verdict.v-clean{border-color:var(--accent)}
.vt{font-family:var(--serif);font-size:30px;line-height:1.1;margin:0;text-wrap:balance}
.vc{display:flex;gap:6px 20px;flex-wrap:wrap;margin-top:8px;font-size:13px}.vc a{color:var(--ink-2);text-decoration:none}.vc a:hover{color:var(--accent);text-decoration:underline}
.vc b{font-family:var(--mono);font-size:15px;font-weight:600}
.vl{margin:10px 0 0;padding-left:18px;font-size:12.5px;color:var(--ink-2)}.vm{margin:8px 0 0;font-size:12.5px}
.keys{font-size:12px;color:var(--muted);margin:0}
.theme{border:1px solid var(--line-2);background:transparent;border-radius:var(--r);padding:3px 8px;font-family:var(--mono);font-size:11px;color:var(--muted);cursor:pointer}
section{margin-top:30px}
h2{font-size:10.5px;font-weight:600;letter-spacing:.11em;text-transform:uppercase;color:var(--faint);margin:0 0 10px}
h2 .count{color:var(--ink-2);margin-left:6px}
.muted{color:var(--muted)}.note{font-size:12.5px;color:var(--warn);background:var(--warn-soft);border-radius:var(--r);padding:7px 11px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:14px}.grid3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:14px}
@media (max-width:860px){.grid2,.grid3{grid-template-columns:1fr}}
table{border-collapse:collapse;width:100%}
.kv th{text-align:left;vertical-align:top;font-weight:500;color:var(--muted);font-size:12px;padding:5px 12px 5px 0;width:36%}
.issue .kv th{width:120px;white-space:nowrap}.kv td{overflow-wrap:anywhere}
.kv td{padding:5px 0;vertical-align:top}
.grid2>.kv,.legend,.scroll{background:var(--surface);border:1px solid var(--line);border-radius:var(--r)}
.grid2>.kv{padding:8px 14px}
.legend th{text-align:left;padding:9px 12px;font-size:12px;border-bottom:1px solid var(--line)}
.legend td{padding:6px 12px;border-top:1px solid var(--line);font-size:12.5px;vertical-align:top}.legend .lv{font-weight:600;white-space:nowrap;font-family:var(--mono)}
.scroll{overflow-x:auto}
.matrix th,.data th{text-align:left;font-size:11px;font-weight:600;color:var(--muted);padding:8px 10px;border-bottom:1px solid var(--line);white-space:nowrap}
.matrix td,.data td{padding:7px 10px;border-top:1px solid var(--line);vertical-align:top;font-size:12.5px}
td.n{font-family:var(--mono);text-align:right;font-variant-numeric:tabular-nums;width:70px}
.ext{margin:6px 0 14px;padding-left:20px;font-size:13px}.ext li{margin:4px 0}.ok-list{font-size:11.5px;color:var(--muted)}.ok-list .meas{opacity:.85}
.track{margin:14px 0 0}.more>summary{margin-top:8px;padding:4px 0}.track>summary{cursor:pointer;font-family:var(--sans);color:var(--ink);font-size:16px;padding:8px 0;border-bottom:1px solid var(--line)}.track>summary .count{margin:0 10px;font-size:13px}.track>summary .muted{font-size:12.5px;font-weight:400}
.cause h4{font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);font-weight:600;margin:14px 0 5px}
.acts{display:flex;gap:8px 10px;flex-wrap:wrap;align-items:center;margin:0 0 10px;font-size:12px}.acts .rl{margin-left:auto}
.cp{font:inherit;font-size:12px;padding:3px 10px;border:1px solid var(--line-2);background:var(--surface);color:inherit;border-radius:5px;cursor:pointer}.cp:hover{border-color:var(--accent);color:var(--accent)}
.flag-list{font-size:12px;min-width:220px}.flag-list .fl{font-weight:600}.flag-list .fl.fix{color:var(--bad)}.flag-list .fl.confirm{color:var(--warn)}.flag-list .fl.ok{color:var(--accent)}
.flag-list a{font-family:var(--mono);font-size:11px}

.okc{color:var(--accent)}
.filters{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:12px}
.filters button{border:1px solid var(--line-2);background:var(--surface);border-radius:var(--r);padding:4px 10px;font-family:var(--mono);font-size:11.5px;color:var(--ink-2);cursor:pointer}
.filters select{border:1px solid var(--line-2);background:var(--surface);color:var(--ink-2);border-radius:var(--r);padding:4px 8px;font-family:var(--mono);font-size:11.5px}
.filters button.on{background:var(--accent);border-color:var(--accent);color:var(--on-accent)}
.filters input{flex:1;min-width:200px;border:1px solid var(--line-2);background:var(--surface);color:var(--ink);border-radius:var(--r);padding:4px 10px;font:inherit;font-size:12.5px}
.issue{background:var(--surface);border:1px solid var(--line);border-left:4px solid var(--line-2);margin-top:-1px}
.issue:first-of-type{border-radius:var(--r) var(--r) 0 0}.issue:last-child{border-radius:0 0 var(--r) var(--r)}.issue:first-of-type:last-child{border-radius:var(--r)}
.issue.a-fix{border-left-color:var(--bad)}.issue.a-confirm{border-left-color:var(--warn)}
.issue>summary{display:grid;grid-template-columns:44px 74px minmax(0,1fr) auto auto;gap:4px 12px;align-items:center;padding:8px 14px 8px 12px;min-height:42px;margin:0;font-family:var(--sans);font-size:14px;color:var(--ink);list-style:none}
.issue>summary::-webkit-details-marker{display:none}.issue>summary:hover{background:var(--surface-2)}
.issue[open]>summary{border-bottom:1px solid var(--line)}.issue[open]>summary .st{font-weight:600}.issue[open]>summary .mini{visibility:hidden}
.issue .no{font-family:var(--mono);font-size:11.5px;color:var(--muted)}.issue .fs{font-family:var(--mono);font-size:11px;color:var(--muted);text-align:right;min-width:86px}
.issue .tag{justify-self:start;font-family:var(--mono);font-size:11px}.issue .st{overflow-wrap:anywhere}.issue .j{font-family:var(--mono)}.issue .cls{font-family:var(--mono);font-size:11px;color:var(--muted)}
.issue .body{padding:14px 16px 12px}
.vals{margin:0 0 14px}.vals td{font-family:var(--mono);font-size:11.5px}.vals td.asked{background:var(--warn-soft);color:var(--warn);font-weight:600}.figrest2{font-size:12px;margin:-8px 0 12px}
summary:focus-visible,button:focus-visible,a:focus-visible,input:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.ih{display:flex;gap:8px;align-items:center;flex-wrap:wrap;font-family:var(--mono);font-size:11px}
.ih .cls{color:var(--muted)}
.tag{border-radius:4px;padding:1px 7px;font-weight:500}
.tag.fix{background:var(--bad-soft);color:var(--bad)}.tag.confirm{background:var(--warn-soft);color:var(--warn)}.tag.ok{background:var(--accent-soft);color:var(--accent)}
.tag.sev-high{border:1px solid var(--bad);color:var(--bad)}.tag.sev-medium{border:1px solid var(--warn);color:var(--warn)}.tag.sev-low{border:1px solid var(--line-2);color:var(--muted)}
.gs{display:flex;flex-wrap:wrap;gap:4px}.g{font-family:var(--mono);font-size:11px;background:var(--sunken);border-radius:4px;padding:1px 6px}
details summary{cursor:pointer;font-family:var(--mono);font-size:11px;color:var(--faint);margin-top:3px}
.paths,.path{font-family:var(--mono);font-size:11px;word-break:break-all}
table.mini-t td{padding:2px 8px 2px 0;font-size:11.5px;border-top:1px solid var(--line)}
.fonts td{white-space:nowrap;font-family:var(--mono);font-size:11px}.fonts td.out{background:var(--warn-soft);color:var(--warn);font-weight:600}
code{font-family:var(--mono);font-size:11px;word-break:break-all}
a{color:var(--accent)}
.ctl{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.fb{display:contents}
.issue .md p{margin:0 0 6px}.issue .md ul,.issue .md ol{margin:0 0 6px;padding-left:18px}.issue .md li{margin:2px 0}.issue .md .tw{margin:4px 0}
.issue .md table th,.issue .md table td{font-size:12px;padding:3px 10px 3px 0;border-top:1px solid var(--line);text-align:left}
.foot{margin-top:24px;font-size:11.5px}
@media (max-width:600px){.wrap{padding:18px 16px 60px}.issue>summary{grid-template-columns:40px 70px minmax(0,1fr)}.issue .mini,.keys{display:none}.issue .fs{grid-column:3;text-align:left}.kv tr{display:block;padding:3px 0}.kv th,.kv td,.issue .kv th{display:block;width:auto;padding:1px 0;white-space:normal}}
@media print{.filters,.keys,.theme,.acts,.issue .mini{display:none}body{background:#fff}.fig,.issue>summary{break-inside:avoid}}
""" + report_figures.CSS + """</style></head><body>"""

SCRIPT = """<script>
(function(){
  var THEMES=["auto","light","dark"],t="auto";
  try{t=localStorage.getItem("fontqa:theme")||"auto"}catch(e){}
  function apply(x){if(x==="auto")delete document.documentElement.dataset.theme;else document.documentElement.dataset.theme=x;document.getElementById("theme").textContent=x}
  apply(t);
  // a link to an issue opens the folded track it is in, before anything scrolls to it
  function reveal(id){var el=document.getElementById(id);for(var p=el;p;p=p.parentElement)if(p.tagName==="DETAILS")p.open=true}
  document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest("a[href^='#']");if(a)reveal(a.getAttribute("href").slice(1))},true);
  if(location.hash)reveal(location.hash.slice(1));
  // inside the page's frame: the page owns the theme and the scrolling; the frame reports its height
  if(parent!==window){
    document.getElementById("theme").style.display="none";
    addEventListener("message",function(e){if(e.source===parent&&e.data&&e.data.fontqa==="theme")apply(e.data.t)});
    var send=function(){parent.postMessage({fontqa:"height",h:document.body.offsetHeight},"*")};
    addEventListener("message",function(e){if(e.source!==parent||!e.data||e.data.fontqa!=="open")return;
      var d=document.getElementById(e.data.id);if(!d||!d.matches(".issue"))return;
      document.querySelectorAll(".issue[open]").forEach(function(x){x.open=false});d.hidden=false;reveal(e.data.id);
      parent.postMessage({fontqa:"goto",y:d.getBoundingClientRect().top+window.scrollY},"*");d.querySelector("summary").focus({preventScroll:true})});
    document.querySelectorAll(".bn").forEach(function(b){b.hidden=false;b.onclick=function(){var d=b.closest(".issue"),c=d.querySelector(".cp[title^='Text for']");
      parent.postMessage({fontqa:"bench",id:d.id,check:b.dataset.check,file:b.dataset.file,text:c?c.dataset.text:""},"*")}});
    addEventListener("load",send);if(window.ResizeObserver)new ResizeObserver(send).observe(document.body);
    document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest("a[href^='#']");if(!a)return;
      var el=document.getElementById(a.getAttribute("href").slice(1));if(!el)return;e.preventDefault();
      parent.postMessage({fontqa:"goto",y:el.getBoundingClientRect().top+window.scrollY},"*")});
  }
  document.getElementById("theme").onclick=function(){t=THEMES[(THEMES.indexOf(t)+1)%3];apply(t);try{localStorage.setItem("fontqa:theme",t)}catch(e){}};
  var on={};
  function run(){
    var q=(document.getElementById("q").value||"").trim().toLowerCase();
    document.querySelectorAll(".issue").forEach(function(el){
      var ok=true;
      ["action","severity","category"].forEach(function(k){var s=on[k];if(s&&s.size&&!s.has(el.dataset[k]))ok=false});
      if(q&&el.dataset.search.indexOf(q)<0)ok=false;
      el.hidden=!ok;
    });
    var asked=q||Object.keys(on).some(function(k){return on[k].size});
    var any=false;
    document.querySelectorAll(".issue").forEach(function(el){if(!el.hidden)any=true});
    var none=document.getElementById("none");if(none)none.hidden=any||!document.querySelector(".issue");
    document.querySelectorAll(".cause,.track").forEach(function(g){g.hidden=!g.querySelector(".issue:not([hidden])");
      if(g.classList.contains("track")){if(asked){if(!("was" in g.dataset))g.dataset.was=g.open?"1":"";g.open=true}
        else if("was" in g.dataset){g.open=!!g.dataset.was;delete g.dataset.was}}});
  }
  document.querySelectorAll(".filters [data-f]").forEach(function(b){
    b.onclick=function(){var p=b.dataset.f.split(":"),k=p[0],v=p[1];on[k]=on[k]||new Set();
      if(on[k].has(v))on[k].delete(v);else on[k].add(v);b.classList.toggle("on",on[k].has(v));b.setAttribute("aria-pressed",on[k].has(v));run()};
  });
  var cat=document.getElementById("cat");
  if(cat)cat.onchange=function(){on.category=new Set(cat.value?[cat.value]:[]);run()};
  if(document.getElementById("q"))document.getElementById("q").oninput=run;
  // the keyboard: arrows go from line to line; with a finding open, the next one opens in its place
  function lines(){return [].filter.call(document.querySelectorAll(".issue>summary"),function(s){return s.offsetParent!==null})}
  document.addEventListener("keydown",function(ev){
    if(ev.key!=="ArrowDown"&&ev.key!=="ArrowUp"||ev.altKey||ev.ctrlKey||ev.metaKey)return;
    var cur=document.activeElement;if(!cur||!cur.matches(".issue>summary"))return;
    var all=lines(),next=all[all.indexOf(cur)+(ev.key==="ArrowDown"?1:-1)];ev.preventDefault();if(!next)return;
    if(cur.parentElement.open){cur.parentElement.open=false;next.parentElement.open=true}
    next.focus({preventScroll:true});show(next);
  });
  // keep a line in view: the page scrolls when the report is in its frame
  function show(el){var b=el.getBoundingClientRect();
    if(parent!==window)parent.postMessage({fontqa:"show",top:b.top+scrollY,bottom:b.bottom+scrollY},"*");
    else el.scrollIntoView({block:"nearest"})}
  var all=document.getElementById("openall");
  if(all)all.onclick=function(){var open=all.textContent==="Open all";
    document.querySelectorAll(".issue").forEach(function(d){if(!d.hidden)d.open=open});all.textContent=open?"Close all":"Open all"};
  // on paper everything is open
  var closed=[];
  addEventListener("beforeprint",function(){closed=[].filter.call(document.querySelectorAll("details"),function(d){return !d.open});closed.forEach(function(d){d.open=true})});
  addEventListener("afterprint",function(){closed.forEach(function(d){d.open=false});closed=[]});
  document.addEventListener("click",function(ev){var f=ev.target.closest("button.fig");if(!f)return;
    f.setAttribute("aria-expanded",f.classList.toggle("big"))});
  document.addEventListener("click",function(ev){var b=ev.target.closest(".cp");if(!b)return;var text=b.dataset.text,old=b.textContent;
    function done(ok){b.textContent=ok?"Copied":"Copy failed";setTimeout(function(){b.textContent=old},1400)}
    function fallback(){var t=document.createElement("textarea");t.value=text;t.style.cssText="position:fixed;opacity:0";document.body.appendChild(t);t.select();var ok=false;try{ok=document.execCommand("copy")}catch(e){}document.body.removeChild(t);done(ok)}
    if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(text).then(function(){done(true)},fallback)}else fallback()});
})();
</script></body></html>"""
