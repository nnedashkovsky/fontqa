"""The comparison of two builds as a page that stands alone (changes.html), in the look of the inspection report."""

import html

from .changes import LEVELS, _n, _some, char
from .report_html import HEAD, SCRIPT

e = lambda s: html.escape(str(s), quote=True)

CSS = """<style>
.warn-row{display:grid;grid-template-columns:130px 1fr;gap:4px 16px;padding:12px 16px;border-top:1px solid var(--line)}.warn-row:first-child{border-top:0}
.warn-row h3{margin:0;font-size:14.5px;font-weight:600}.warn-row p{margin:2px 0 0;font-size:13px;color:var(--ink-2)}
.warn-row ul{margin:6px 0 0;padding-left:16px;font-size:12.5px}.warn-row li{overflow-wrap:anywhere}
.lv{font-family:var(--mono);font-size:11px;padding-top:3px;color:var(--muted)}.lv.k-breaks{color:var(--bad)}.lv.k-moves{color:var(--warn)}
@media (max-width:640px){.warn-row{grid-template-columns:1fr}}
.matrix td.n{width:auto}.matrix th:not(:first-child){text-align:right}.matrix td.z{color:var(--faint)}.matrix a{color:inherit}
.style>summary{cursor:pointer;font-family:var(--sans);color:var(--ink);font-size:16px;padding:9px 0;border-bottom:1px solid var(--line)}.style>summary span{font-size:12.5px;color:var(--muted);margin-left:10px}
.style h3{font-size:13px;font-weight:600;margin:20px 0 7px}.style h3 span{color:var(--muted);font-weight:400;margin-left:6px}
.draw{display:grid;grid-template-columns:repeat(auto-fill,minmax(118px,1fr));gap:8px}
.draw figure{margin:0;background:var(--surface);border:1px solid var(--line);border-radius:var(--r);padding:6px 6px 7px;min-width:0}
.draw svg{display:block;width:100%;height:112px}.draw .o{fill:var(--bad);fill-opacity:.38}.draw .w{fill:none;stroke:var(--ink);stroke-width:1.3;vector-effect:non-scaling-stroke}
.draw .v{stroke:var(--line-2);stroke-width:1;vector-effect:non-scaling-stroke}
.draw figcaption{font-family:var(--mono);font-size:10.5px;line-height:1.4;text-align:center;overflow-wrap:anywhere;color:var(--ink-2)}.draw figcaption b{display:block;font-weight:500;color:var(--ink)}
.names{font-family:var(--mono);font-size:11.5px;overflow-wrap:anywhere;margin:4px 0;color:var(--ink-2)}
.key{display:flex;gap:16px;font-size:12px;color:var(--muted);margin:0 0 8px;flex-wrap:wrap}.key i{display:inline-block;width:12px;height:12px;vertical-align:-2px;margin-right:5px;border-radius:2px}
.key .ko{background:var(--bad);opacity:.38}.key .kw{border:1.3px solid var(--ink)}
.num{font-family:var(--mono);font-variant-numeric:tabular-nums;white-space:nowrap}
pre.rel{white-space:pre-wrap;overflow-wrap:anywhere;font-family:var(--mono);font-size:12px;background:var(--surface);border:1px solid var(--line);border-radius:var(--r);padding:12px 14px;margin:0 0 8px}
.fd{margin:0;padding-left:18px;font-size:13px}.fd li{margin:3px 0}
</style></head>"""


def render(r):
    side = lambda s: f"{_n(s['styles'], 'style')} in {_n(len(s['files']), 'file')}" + (", from a snapshot" if s["snapshot"] else "")
    count = {lv: sum(w["level"] == lv for w in r["warnings"]) for lv in LEVELS}
    changed = [s for s in r["styles"] if s["changed"]]
    head = ("Nothing changed in the fonts" if not changed and not r["warnings"] and not r["added"] else "Documents set with the old build can break" if count["breaks"] else
            "Text can move in documents set with the old build" if count["moves"] else "The new build can replace the old one")
    parts = [HEAD.replace("{{title}} — inspection", e(r["title"]) + " — changes").replace("</head>", CSS, 1), f"""<div class="wrap">
<header><div><div class="kicker">What changed between two builds</div><h1>{e(r['title'])}</h1>
<div class="sub">{e(r['date'])} · old: {side(r['old'])} · new: {side(r['new'])} · Font QA core {e(r['core'])}</div></div>
<div class="ctl"><button type="button" class="theme" id="theme" aria-label="Colour theme">auto</button></div></header>
<div class="verdict v-{'fix' if count['breaks'] else 'confirm' if count['moves'] else 'clean'}"><p class="vt">{head}</p>
<div class="vc">{''.join(f"<span><b>{n}</b> {_words(lv, n)}</span>" for lv, n in count.items() if n)}<span><b>{len(changed)}</b> of {_n(len(r['styles']), 'style')} changed</span></div></div>"""]
    if r["warnings"]:
        parts.append('<section><h2>For people who use the old build</h2><div class="scroll">' + "".join(map(_warning, r["warnings"])) + "</div></section>")
    parts.append(_matrix(r))
    if changed:
        parts.append("<section><h2>Style by style</h2>" + "".join(_style(s, n, len(changed) == 1) for n, s in enumerate(r["styles"]) if s["changed"]) + "</section>")
    parts.append(_findings(r["findings"]))
    parts.append(f"""<section><h2>For the release notes</h2><pre class="rel">{e(r['notes'])}</pre><button type="button" class="cp" data-text="{e(r['notes'])}">Copy</button></section>""")
    parts.append(_limits(r) + "</div>")
    return "\n".join(parts) + SCRIPT


def _words(level, n):
    return {"breaks": "breaks documents" if n == 1 else "break documents", "moves": "moves text" if n == 1 else "move text", "note": "worth knowing"}[level]


def _warning(w):
    groups = {}
    for s in w["styles"]:
        groups.setdefault(s["detail"], []).append(s["label"])
    rows = [f"<li>{e(detail)}{' — ' if detail else ''}<span class='muted'>{e(_some(labels, 6))}</span></li>" for detail, labels in list(groups.items())[:12]]
    if len(groups) > 12:
        rows.append(f"<li class='muted'>and {len(groups) - 12} more, under each style</li>")
    return f"""<div class="warn-row"><div class="lv k-{w['level']}">{LEVELS[w['level']]}</div><div><h3>{e(w['title'])}</h3><p>{e(w['text'])}</p><ul>{''.join(rows)}</ul></div></div>"""


def _matrix(r):
    def cells(s):
        g, f = s["glyphs"], s["features"]
        rows = sum(sum(x["counts"]) for x in f["rows"].values())
        return [len(g["added"]), len(g["gone"]), len(g["redrawn"]), len(g["widths"]), s["kerning"]["pairs"], rows or len(f["added"]) + len(f["gone"]),
                s["marks"]["count"] + len(s["marks"]["lost"]) + len(s["marks"]["gained"]), len(s["metrics"]), len(s["names"]) + len(s["style"])]
    body = []
    for n, s in enumerate(r["styles"]):
        name = f"<a href='#s{n}'>{e(s['label'])}</a>" if s["changed"] else e(s["label"])
        was = f"<br><span class='muted'>was {e(s['was'])}</span>" if s["was"] else ""
        same = "<br><span class='muted'>the same file</span>" if s["same_file"] else ""
        body.append(f"<tr><td>{name}{was}{same}</td>" + "".join(f"<td class='n{'' if x else ' z'}'>{f'{x:,}' if x else '–'}</td>" for x in cells(s)) + "</tr>")
    for kind, labels in (("new style", r["added"]), ("gone", r["gone"])):
        body += [f"<tr><td>{e(x)}</td><td colspan='9' class='muted'>{kind}</td></tr>" for x in labels]
    heads = ("Glyphs added", "gone", "redrawn", "Widths", "Kerning pairs", "Substitutions", "Marks", "Metrics", "Names, bits")
    return f"<section><h2>Styles</h2><div class='scroll'><table class='matrix'><tr><th>Style</th>{''.join(f'<th>{h}</th>' for h in heads)}</tr>{''.join(body)}</table></div></section>"


def _table(heads, rows):
    return f"<div class='scroll'><table class='data'><tr>{''.join(f'<th>{h}</th>' for h in heads)}</tr>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows) + "</table></div>"


def _value(v):
    return "—" if v is None or v == [] else ", ".join(map(str, v)) if isinstance(v, list) else str(v)


def _glyph_names(pairs):
    return "<p class='names'>" + e(" ".join(f"{n} ({chr(c)})" if c and chr(c).isprintable() and not chr(c).isspace() else n for n, c in pairs[:400])) + (f" … and {len(pairs) - 400} more" if len(pairs) > 400 else "") + "</p>"


def _style(s, n, opened):
    g, out = s["glyphs"], []
    say = lambda title, note, body: out.append(f"<h3>{title}{f'<span>{note}</span>' if note else ''}</h3>{body}")
    files = f"<p class='names'>{e(s['old']['path'])} → {e(s['new']['path'])}</p>"
    for title, key in (("Characters added", "added"), ("Characters gone", "gone")):
        cps = s["characters"][key]
        if cps:
            more = " · ".join(f"{word}: {e(_some(s[kind][key], 12))}" for word, kind in (("languages", "languages"), ("character sets", "sets")) if s[kind][key])
            say(title, len(cps), f"<p class='names'>{e(' '.join(map(char, cps[:600])))}{f' … and {len(cps) - 600} more' if len(cps) > 600 else ''}</p>" + (f"<p class='muted' style='margin:2px 0;font-size:12.5px'>{more}</p>" if more else ""))
    for title, key in (("Glyphs added without a code", "added"), ("Glyphs gone without a code", "gone")):
        bare = [x for x in g[key] if x[1] is None]
        if bare:
            say(title, len(bare), _glyph_names(bare))
    if g["renamed"]:
        say("Glyphs renamed", len(g["renamed"]), "<p class='names'>" + e(_some((f"{a} → {b}" for a, b in g["renamed"]), 60)) + "</p>")
    if g["redrawn"]:
        shown = [d for d in g["redrawn"] if d.get("paths")]
        rest = [d for d in g["redrawn"] if not d.get("paths")]
        body = ""
        if shown:
            body = "<div class='key'><span><i class='ko'></i>old</span><span><i class='kw'></i>new</span><span>the number is the longest way a point moved, in units</span></div><div class='draw'>" + "".join(_figure(d, s["vertical"], s["scale"]) for d in shown) + "</div>"
        if rest:
            body += "<p class='names'>" + e(" ".join(d["glyph"] + (f" ({chr(d['code'])})" if d["code"] and chr(d["code"]).isprintable() and not chr(d["code"]).isspace() else "") for d in rest[:600])) + (f" … and {len(rest) - 600} more" if len(rest) > 600 else "") + "</p>"
        say("Redrawn", len(g["redrawn"]), body)
    if g["rounding"]:
        say("Moved by a unit", len(g["rounding"]), "<p class='muted' style='font-size:12.5px;margin:0'>No point went further than one unit: mostly the rounding of another export.</p><p class='names'>" + e(_some(g["rounding"], 60)) + "</p>")
    if g["widths"]:
        rows = [(e(w[0]) + (f" <span class='muted'>at {e(w[3])}</span>" if len(w) > 3 else ""), f"<span class='num'>{w[1]:g}</span>", f"<span class='num'>{w[2]:g}</span>", f"<span class='num'>{w[2] - w[1]:+g}</span>") for w in g["widths"]]
        say("Advance widths", len(rows), _table(("Glyph", "Old", "New", "Change"), rows[:30]) + _rest([w[0] for w in g["widths"][30:]]))
    if s["texts"]:
        rows = [(e(t["name"]), f"<span class='num'>{t['old']:,}</span>", f"<span class='num'>{t['new']:,}</span>", f"<span class='num'>{t['percent']:+.2f} %</span>") for t in s["texts"]]
        say("Length of a sentence", "widths and kerning, in 1/1000 em", _table(("Language", "Old", "New", "Change"), rows[:10]) + _rest([f"{t['name']} {t['percent']:+.2f} %" for t in s["texts"][10:]]))
    if s["kerning"]["pairs"]:
        rows = [(e(_some(k["left"], 10)), e(_some(k["right"], 10)), f"<span class='num'>{k['old']}</span>", f"<span class='num'>{k['new']}</span>", f"<span class='num'>{k['new'] - k['old']:+d}</span>") for k in s["kerning"]["groups"]]
        note = f"<p class='muted' style='font-size:12.5px'>and {s['kerning']['more']:,} more groups with smaller changes</p>" if s["kerning"]["more"] else ""
        say("Kerning", _n(s["kerning"]["pairs"], "pair"), _table(("Left", "Right", "Old", "New", "Change"), rows) + note)
    f = s["features"]
    if f["added"] or f["gone"] or f["rows"]:
        rows = []
        for tag in sorted(set(f["added"]) | set(f["gone"]) | set(f["rows"])):
            r = f["rows"].get(tag, {"gone": [], "added": [], "counts": [0, 0]})
            show = lambda x, total: "<br>".join(e(f"{a} → {b}") for a, b in x[:12]) + (f"<br><span class='muted'>and {total - 12} more</span>" if total > 12 else "")
            rows.append((f"<code>{e(tag)}</code>" + (" new" if tag in f["added"] else " gone" if tag in f["gone"] else ""), show(r["gone"], r["counts"][0]) or "—", show(r["added"], r["counts"][1]) or "—"))
        say("OpenType features", "", _table(("Feature", "Substitutions gone", "Substitutions added"), rows))
    m = s["marks"]
    if m["count"] or m["lost"] or m["gained"]:
        rows = [(e(x["glyph"]), e(_some(x["marks"], 10)), f"<span class='num'>{x['by'][0]:+d}, {x['by'][1]:+d}</span>") for x in m["moved"]]
        body = _table(("On glyph", "Marks", "Moved by x, y"), rows) if rows else ""
        if m["count"] > len(rows):
            body += f"<p class='muted' style='font-size:12.5px'>and {m['count'] - len(rows)} more</p>"
        body += "".join(f"<p class='names'>{word}: {e(_some(m[k], 60))}</p>" for word, k in (("no longer take marks", "lost"), ("take marks now", "gained")) if m[k])
        say("Combining marks", "", body)
    if s["axes"]:
        show = lambda axes: "<br>".join(e(f"{a['tag']} {a['min']:g}–{a['default']:g}–{a['max']:g}") for a in axes) or "—"
        say("Axes", "minimum, default, maximum", _table(("Old", "New"), [(show(s["axes"][0]), show(s["axes"][1]))]))
    if s["instances"]["added"] or s["instances"]["gone"]:
        say("Named instances", "", "".join(f"<p class='names'>{word}: {e(_some(s['instances'][k], 40))}</p>" for word, k in (("added", "added"), ("gone", "gone")) if s["instances"][k]))
    rows = [(e(t), e(_value(a)), e(_value(b))) for t, a, b in s["metrics"] + s["names"] + s["style"]]
    if rows:
        say("Metrics, names, bits", "", _table(("Field", "Old", "New"), rows))
    short = [f"{len(g['redrawn'])} redrawn" if g["redrawn"] else "", _n(s["kerning"]["pairs"], "kerning pair") if s["kerning"]["pairs"] else "", _n(len(s["characters"]["added"]), "new character") if s["characters"]["added"] else ""]
    return f"<details class='style' id='s{n}'{' open' if opened else ''}><summary>{e(s['label'])}<span>{' · '.join(x for x in short if x)}</span></summary>{files}{''.join(out)}</details>"


def _rest(names):
    return f"<p class='names'>and {len(names)} more: {e(_some(names, 200))}</p>" if names else ""


def _figure(d, vertical, scale):
    x0, x1, y0, y1 = d["span"]
    top, bottom = max(vertical[0], y1, 1), min(vertical[1], y0, -1)
    pad = 0.06 * (top - bottom)
    left, width, height = x0 - pad, x1 - x0 + 2 * pad, top - bottom + 2 * pad
    old, new = d["paths"]
    fit = f" transform='scale({scale:.5g})'" if scale != 1 else ""
    a, b = d["widths"]
    lines = "".join(f"<line class='v' x1='{x}' x2='{x}' y1='{-top}' y2='{-bottom}'/>" for x in sorted({0, b}))
    moved = f"{d['shift']:g}" if d["shift"] is not None else "other points"
    where = f" · {e(d['at'])}" if d["at"] else ""
    return (f"<figure><svg viewBox='{left:.0f} {-top - pad:.0f} {width:.0f} {height:.0f}' role='img' aria-label='{e(d['glyph'])}, old and new'>{lines}"
            f"<g transform='scale(1 -1)'><path class='o' d='{old}'{fit}/><path class='w' d='{new}'/></g></svg><figcaption><b>{e(d['glyph'])}</b>{moved}{where}{f' · {a} → {b}' if a != b else ''}</figcaption></figure>")


def _findings(f):
    if not f:
        return "<section><h2>Findings</h2><p class='muted'>Not compared: one of the builds was not inspected.</p></section>"
    note = "" if f["alike"] else ("<p class='note'>The two inspections did not run the same checks (" + e("; ".join(f"{side}: {x['level']} level, core {x['core']}" + (f", {_value(x['scope'])}" if x["scope"] else "") for side, x in zip(("old", "new"), f["ran"])))
                                  + "): a finding may be new only because it was not looked for before.</p>")
    out = []
    for key, title in (("new", "New"), ("changed", "Changed"), ("fixed", "Fixed"), ("same", "Remaining")):
        if f[key]:
            rows = "".join(f"<li><span class='{i['action'] if key != 'fixed' else 'okc'}'>{e(i['title'])}</span>: {e(i['summary'])}{_was(i)} <span class='muted'>— {e(_some(i['styles'], 4))}</span></li>" for i in f[key])
            out.append(f"<details class='style'{' open' if key in ('new', 'fixed') else ''}><summary>{title}<span>{len(f[key])}</span></summary><ul class='fd' style='margin-top:8px'>{rows}</ul></details>")
    return f"<section><h2>Findings of the inspection</h2>{note}{''.join(out) or '<p class=muted>Neither build has findings.</p>'}</section>"


def _was(i):
    return f" <span class='muted'>was: {e(i['was'])}</span>" if "was" in i else ""


def _limits(r):
    out = ["Kerning is compared as the value each pair gets from the kern feature or table; contextual kerning and vertical kerning are not.",
           "Substitutions are compared as lists of glyphs; the contexts they need are not.",
           "Hinting is not compared: changes on low-resolution screens stay unseen.",
           "The length of a sentence counts widths and kerning, without ligatures."]
    if not r["drawings"]:
        out.append("There are no drawings: a snapshot keeps no outlines. Give the old fonts themselves to see old and new laid over each other.")
    if r["undrawn"]:
        out.append(f"{r['undrawn']:,} redrawn glyphs are named without a drawing, to keep this page small.")
    if any(s["ends_skipped"] for s in r["styles"]):
        out.append("In variable fonts this large only the default master was compared, not the ends of the axes.")
    elif any(s["axes"] or "(variable)" in s["label"] for s in r["styles"]):
        out.append("Variable fonts are compared at the default and at the ends of every axis, not in between.")
    if any(not s["exact"] for s in r["styles"]):
        out.append("Where the two files have curves of another kind or another number of units per em, drawings are compared by box and area: small changes inside the shape stay unseen.")
    return "<section><h2>What was not compared</h2><ul class='vl' style='margin:0'>" + "".join(f"<li>{e(x)}</li>" for x in out) + "</ul></section>"
