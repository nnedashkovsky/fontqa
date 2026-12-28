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
from .decisions import KINDS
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
    parts.append(_verdict(s["verdict"], bool(r.get("not_verified")), _since(r)))

    # ---- findings
    filt = "".join(f'<button type="button" aria-pressed="false" data-f="action:{a}">{ACTION_LABEL[a]}</button>' for a in ("fix", "confirm", "ok"))
    filt += "".join(f'<button type="button" aria-pressed="false" data-f="severity:{x}">{x.title()}</button>' for x in ("high", "medium", "low"))
    found = [c for c in cats if any(i["category"] == c for i in issues)]
    if len(found) > 1:
        filt += ('<select id="cat" aria-label="Category"><option value="">All categories</option>'
                 + "".join(f'<option value="{c}">{e(cats[c])}</option>' for c in found) + "</select>")
    tools = f"""<div class="filters" role="group" aria-label="Show only">{filt}<input id="q" type="search" placeholder="Search findings, files, glyphs" aria-label="Search findings, files, glyphs">
<button type="button" id="openall">Open all</button></div><p class="keys">↑ ↓ move between findings, Enter opens one<span class="inpage" hidden>, A accepts it, F calls it a false alarm, X puts it on the list to fix</span></p>""" if issues else ""
    if r.get("since") and (r["since"]["new"] or r["since"]["more"]):
        filt_new = '<button type="button" aria-pressed="false" data-f="since:1">New</button>'
        tools = tools.replace('<button type="button" aria-pressed="false" data-f="action:fix">', filt_new + '<button type="button" aria-pressed="false" data-f="action:fix">', 1)
    parts.append(f"""<section class="findings"><h2>Findings <span class="count">{s['issues']}</span></h2>{tools}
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
            f"<span class='fl {'done' if x.get('settled') else e(x['action'])}'>{e(x['title'])}</span> "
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
    if r.get("off"):
        extra += "<h3>Switched off for this project</h3><ul class='ext'>" + "".join(
            f"<li><b>{e(d['title'])}</b> <code>{e(d['check'])}</code>{' — ' + e(d['why']) if d['why'] else ''}{' <span class=muted>(' + e(d['on']) + ')</span>' if d['on'] else ''}</li>" for d in r["off"]) + "</ul>"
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


def _some(names, n=4):
    return ", ".join(names[:n]) + (f" and {len(names) - n} more" if len(names) > n else "")


def _items(more, n=30):
    """'Bold: Ж ф' for what is new in each style."""
    alike = {}
    for style, items in more.items():
        alike.setdefault(tuple(items), []).append(style)
    return "; ".join(f"<b>{e(_some(styles, 3))}</b>: {e(_some(list(items), n))}" for items, styles in alike.items())


def _since(r):
    """What the last build brought: the lines under the verdict."""
    out, x, plural = "", r.get("since"), lambda k, word: f"{k} {word}{'' if k == 1 else 's'}"
    if x:
        f = x["files"]
        files = [plural(len(f[k]), "file") + f" {word}" + (f" ({e(_some([p.rsplit('/', 1)[-1] for p in f[k]], 3))})" if k == "changed" else "")
                 for k, word in (("changed", "changed"), ("added", "added"), ("gone", "not here now")) if f[k]]
        found = [f"<b class='fix'>{len(x['new'])}</b> new"] * bool(x["new"]) + [f"<b class='confirm'>{len(x['more'])}</b> grown"] * bool(x["more"])
        gone = [g for g in x["gone"] if not g["settled"]]
        if gone:
            found.append(f"<b class='okc'>{len(gone)}</b> gone")
        out += (f"<p class='sn'>Since the build of {e(x['when'])}: {', '.join(files) or 'the same files'}. "
                + (f"Findings: {', '.join(found)}." if found else "No finding came or went.")
                + " <button type='button' class='chg' hidden>What changed in the fonts</button></p>")
        if gone:
            rows = "".join(f"<li><span class='tag {g['action']}'>{ACTION_LABEL[g['action']]}</span> {e(g['summary'])}</li>" for g in gone)
            out += f"<details class='gone'><summary>What is gone</summary><ul class='ext'>{rows}</ul></details>"
        if x["core"]:
            out += f"<p class='sn muted'>That report was made by Font QA {e(x['core'])}: a finding may be new because the tool has learned to see it.</p>"
        if x["unasked"]:
            out += f"<p class='sn muted'>{plural(x['unasked'], 'finding')} of checks that did not run then {'is' if x['unasked'] == 1 else 'are'} not called new.</p>"
    done = [d for d in (r.get("decided") or {}).get("unused", []) if d["decision"] == "todo"]
    if done:
        out += f"<p class='sn'>From the list to fix, <b class='okc'>{len(done)}</b> {'is' if len(done) == 1 else 'are'} done: {e('; '.join(d['summary'] for d in done[:4]))}{f' and {len(done) - 4} more' if len(done) > 4 else ''}.</p>"
    return out


def _verdict(v, limits, news=""):
    counts = [f"<a href='#track-text'><b class='{a}'>{v[k]}</b> {label}</a>" for a, k, label in
              (("fix", "fix", "to fix"), ("confirm", "confirm", "to confirm"), ("ok", "ok", "harmless")) if v[k]]
    if v["release"]:
        counts.append(f"<a href='#track-release'><b>{v['release']}</b> release detail{'s' if v['release'] != 1 else ''}</a>")
    notes = "".join(f"<li>{e(x)}</li>" for x in v["limits"])
    more = "<a href='#limits'>What this report does not cover</a>" if limits else ""
    return f"""<section class="verdict v-{v['state']}" aria-label="Verdict"><p class="vt">{e(v['title'])}</p>
<div class="vc">{''.join(counts)}</div>{news}{f'<ul class="vl">{notes}</ul>' if notes else ''}{f'<p class="vm">{more}</p>' if more else ''}</section>"""


def _tracks(r):
    """The issues by track, inside a track by cause; the last track is folded: it says nothing about the text."""
    out = []
    first = next((i["id"] for i in r["issues"] if i["track"] != "release" and i["action"] != "ok" and not i["settled"]), None)
    for key, t in r["summary"]["by_track"].items():
        rows = [i for i in r["issues"] if i["track"] == key]
        if not rows:
            continue
        causes, live, settled = [], [i for i in rows if not i["settled"]], [i for i in rows if i["settled"]]
        for i in live:  # causes in the order of their worst finding
            if i["cause"] not in causes:
                causes.append(i["cause"])
        body = "".join(f"<div class='cause'><h4>{e(c)}</h4>" + "".join(_issue(i, r, i["id"] == first) for i in live if i["cause"] == c) + "</div>" for c in causes)
        if settled:
            body += (f"<details class='settled'><summary>Settled <span class='count'>{len(settled)}</span></summary><div class='cause'>"
                     + "".join(_issue(i, r, False) for i in settled) + "</div></details>")
        counts = ", ".join([f"{t[a]} {ACTION_LABEL[a].lower()}" for a in ACTION_LABEL if t[a]] + [f"{len(settled)} settled"] * bool(settled))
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


DECIDE = (("accept", "Accept", "It is meant so. The finding comes back when there is more of it"),
          ("false", "False alarm", "The rule is wrong here. The finding comes back when there is more of it"),
          ("todo", "Will fix", "Stays in the list, marked, until it is gone"),
          ("off", "Switch the rule off", "This check is not run for this project any more"))


def _decision(i):
    """What was decided about the finding, and, inside the page, the buttons to decide."""
    d, said = i["decision"], ""
    if d:
        said = f"<b>{KINDS[d['decision']]}</b>{' on ' + e(d['on']) if d['on'] else ''}{': ' + e(d['note']) if d['note'] else ''}"
        if d["more"]:
            said += f"<span class='mo'>Open again, there is more now. {_items(d['more'])}</span>"
    taken = "<button type='button' data-d=''>Take back</button>" if d else ""
    buttons = "".join(f"<button type='button' data-d='{k}' title='{e(tip)}'{' class=on' if d and d['decision'] == k and not d['more'] else ''}>{e(name)}</button>" for k, name, tip in DECIDE)
    return (f"<div class='dc'>{f'<p>{said}</p>' if said else ''}<div class='db' hidden>"
            f"<input type='text' maxlength='500' placeholder='Reason, if you like' aria-label='Reason' value='{e(d['note']) if d else ''}'>{buttons}{taken}</div></div>")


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
    d, new = i["decision"], i["since"]
    tag = f'<span class="tag {i["action"]}">{ACTION_LABEL[i["action"]]}</span>' if not i["settled"] else f'<span class="tag done">{KINDS[d["decision"]]}</span>'
    marks = "<span class='nw'>new</span>" if new and new["state"] == "new" else f"<span class='nw'>+{sum(map(len, new['more'].values()))}</span>" if new else ""
    marks += f"<span class='nw td'>{'open again' if d['more'] else KINDS[d['decision']].lower()}</span>" if d and not i["settled"] else ""
    grown = f"<p class='grown'>New since the last build: {_items(new['more'])}</p>" if new and new["more"] else ""
    return f"""<details class="issue a-{'done' if i['settled'] else i['action']}" id="{e(i['id'])}" data-key="{e(i['key'])}" data-rule="{e(i['check'])}" data-action="{i['action']}" data-severity="{i['severity']}" data-category="{i['category']}" data-since="{1 if new else 0}" data-search="{e(search)}"{' open' if opened else ''}>
<summary><span class="no">{e(i['id'])}</span>{tag}<span class="st">{e(i['summary'])}{marks}</span>{report_figures.minis(i)}<span class="fs">{e(i['files_summary'])}</span></summary>
<div class="body">{grown}{report_figures.tiles(i)}{_values(i, r)}
<div class="acts">{take}<button type="button" class="cp" data-text="{e(i['tracker'])}" title="{e(i['tracker'])}">Copy for a tracker</button>
{bench}<a class="rl" target="_blank" rel="noopener" href="{RULES_URL}#{e(i['check'])}">About this rule</a></div>
{_decision(i)}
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
<tr><th>Marked</th><td><span class="tag sev-{i['severity']}">{i['severity'].title()}</span> <span class="j">{e(i['judgment'])}</span> <span class="cls l3">{e(i['category'])} · {e(i['classification'])} · <code>{e(i['check'])}</code></span>{f" <span class='muted'>first seen {e(i['first_seen'])}</span>" if i['first_seen'] != r['date'] else ''}</td></tr>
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
.sn{margin:10px 0 0;font-size:13px;color:var(--ink-2)}.sn b{font-family:var(--mono)}.gone{margin-top:4px}.gone ul{margin:4px 0 0}
.chg{font:inherit;font-size:12px;margin-left:6px;padding:1px 9px;border:1px solid var(--line-2);background:var(--surface);color:var(--accent);border-radius:5px;cursor:pointer}.chg:hover{border-color:var(--accent)}
.nw{display:inline-block;margin-left:8px;padding:0 6px;border-radius:9px;background:var(--accent-soft);color:var(--accent);font-family:var(--mono);font-size:10.5px;font-weight:500;line-height:17px;vertical-align:1px}.nw.td{background:var(--warn-soft);color:var(--warn)}
.grown,.dc p{font-size:12.5px;margin:0 0 10px;color:var(--ink-2)}.dc p{margin:0 0 8px}.dc .mo{display:block;color:var(--warn)}
.dc{margin:0 0 12px}.db{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
.db input{flex:0 1 240px;min-width:140px;border:1px solid var(--line-2);background:var(--surface);color:var(--ink);border-radius:5px;padding:3px 9px;font:inherit;font-size:12px}
.db button{font:inherit;font-size:12px;padding:3px 10px;border:1px solid var(--line-2);background:var(--surface);color:inherit;border-radius:5px;cursor:pointer}.db button:hover{border-color:var(--accent);color:var(--accent)}
.db button.on{background:var(--accent);border-color:var(--accent);color:var(--on-accent)}.db button[data-d=off]{margin-left:auto;color:var(--muted)}.db[aria-busy=true]{opacity:.5;pointer-events:none}
.settled{margin-top:14px}.settled>summary{font-family:var(--sans);font-size:13px;color:var(--muted)}.settled .count{font-family:var(--mono)}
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
.issue.a-fix{border-left-color:var(--bad)}.issue.a-confirm{border-left-color:var(--warn)}.issue.a-done>summary .st{color:var(--muted)}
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
.tag.done{background:var(--sunken);color:var(--muted)}.flag-list .fl.done{color:var(--muted);font-weight:400}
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
    // decisions about findings are kept by the page: the frame says what was pressed and gets a new report in its place
    var kept=false,decide=function(d,kind){
      var box=d.querySelector(".db"),head=d.querySelector("summary"),all=lines(),at=all.indexOf(head),leaves=kind&&kind!=="todo"&&!d.closest(".settled");
      if(!kept||!box||box.getAttribute("aria-busy"))return;
      var next=leaves?all[at+1]||all[at-1]:head,s=state();next=next?next.parentElement:null;
      if(leaves&&d.open&&next){s.open=s.open.filter(function(k){return k!==d.dataset.key});s.open.push(next.dataset.key)}
      s.at=next?next.dataset.key:"";s.y=top(d);box.setAttribute("aria-busy","true");
      parent.postMessage({fontqa:"decide",key:d.dataset.key,check:d.dataset.rule,kind:kind,note:box.querySelector("input").value,state:s},"*")};
    addEventListener("message",function(e){if(e.source!==parent||!e.data)return;
      if(e.data.fontqa==="decisions"){kept=true;document.querySelectorAll(".db,.inpage").forEach(function(x){x.hidden=false});
        document.querySelectorAll(".chg").forEach(function(x){x.hidden=!e.data.changes;x.onclick=function(){parent.postMessage({fontqa:"changes"},"*")}})}
      if(e.data.fontqa==="undecided")document.querySelectorAll(".db[aria-busy]").forEach(function(x){x.removeAttribute("aria-busy")});
      if(e.data.fontqa==="state?")parent.postMessage({fontqa:"state",state:state()},"*");
      if(e.data.fontqa==="restore"){var held=restore(e.data.state);send();parent.postMessage({fontqa:"restored",y:held?top(held):null},"*")}});
    document.addEventListener("click",function(e){var b=e.target.closest(".db button");if(b)decide(b.closest(".issue"),b.dataset.d||null)});
    document.addEventListener("keydown",function(e){if(e.ctrlKey||e.metaKey||e.altKey)return;var a=document.activeElement;
      if(e.key==="Enter"&&a.matches(".db input")){var on=a.parentElement.querySelector("button.on");if(on){e.preventDefault();decide(a.closest(".issue"),on.dataset.d)}return}
      if(!a||!a.matches(".issue>summary"))return;
      var kind={KeyA:"accept",KeyF:"false",KeyX:"todo"}[e.code];if(!kind)return;e.preventDefault();
      decide(a.parentElement,a.parentElement.querySelector(".db button.on[data-d="+kind+"]")?null:kind)});
    addEventListener("load",send);if(window.ResizeObserver)new ResizeObserver(send).observe(document.body);
    document.addEventListener("click",function(e){var a=e.target.closest&&e.target.closest("a[href^='#']");if(!a)return;
      var el=document.getElementById(a.getAttribute("href").slice(1));if(!el)return;e.preventDefault();
      parent.postMessage({fontqa:"goto",y:el.getBoundingClientRect().top+window.scrollY},"*")});
  }
  document.getElementById("theme").onclick=function(){t=THEMES[(THEMES.indexOf(t)+1)%3];apply(t);try{localStorage.setItem("fontqa:theme",t)}catch(e){}};
  var on={};
  // what is open and what is filtered: the report that takes the place of this one looks the same
  function top(d){return d.getBoundingClientRect().top+window.scrollY}
  function state(){var a=document.activeElement&&document.activeElement.closest(".issue"),f={},held=a||document.querySelector(".issue[open]");
    Object.keys(on).forEach(function(k){f[k]=[].slice.call(Array.from(on[k]))});
    return {open:[].map.call(document.querySelectorAll(".issue[open]"),function(d){return d.dataset.key}),at:a?a.dataset.key:"",hold:held?held.dataset.key:"",y:held&&held.offsetParent?top(held):null,on:f,q:(document.getElementById("q")||{}).value||"",
      folds:[].map.call(document.querySelectorAll(".track"),function(t){var s=t.querySelector(".settled");return [t.id,"was" in t.dataset?!!t.dataset.was:t.open,!!(s&&s.open)]})}}
  function restore(s){
    s.folds.forEach(function(f){var t=document.getElementById(f[0]);if(!t)return;t.open=f[1];var g=t.querySelector(".settled");if(g)g.open=f[2]});
    document.querySelectorAll(".issue").forEach(function(d){d.open=s.open.indexOf(d.dataset.key)>=0});
    if(document.getElementById("q")){
      document.getElementById("q").value=s.q;
      Object.keys(s.on).forEach(function(k){on[k]=new Set(s.on[k])});
      document.querySelectorAll(".filters [data-f]").forEach(function(b){var p=b.dataset.f.split(":"),is=!!(on[p[0]]&&on[p[0]].has(p[1]));b.classList.toggle("on",is);b.setAttribute("aria-pressed",is)});
      if(document.getElementById("cat")&&s.on.category)document.getElementById("cat").value=s.on.category[0]||"";
      if(s.on.since&&s.on.since.length&&!document.querySelector("[data-f='since:1']"))on.since=new Set();
      run()}
    var find=function(k){return k&&[].filter.call(document.querySelectorAll(".issue"),function(d){return d.dataset.key===k&&d.offsetParent})[0]},at=find(s.at);
    if(at&&s.at)at.querySelector("summary").focus({preventScroll:true});
    return at||find(s.hold)||null}
  function run(){
    var q=(document.getElementById("q").value||"").trim().toLowerCase();
    document.querySelectorAll(".issue").forEach(function(el){
      var ok=true;
      ["action","severity","category","since"].forEach(function(k){var s=on[k];if(s&&s.size&&!s.has(el.dataset[k]))ok=false});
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
