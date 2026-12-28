"""Figures of a finding (core/figures.py) as SVG tiles for the report.

A tile shows the whole glyph with the place marked. A deviation of two units cannot be seen at that size, so a
marked point also gets a close-up, scaled to the size of the deviation. A click makes the tile large and lists
the coordinates. The first glyphs of a finding appear small in its row too; the outline is written once and
referenced from both.
"""

import html

MINI = 4  # glyphs shown in the row of a finding


def e(s):
    return html.escape("" if s is None else str(s))


def _n(x):
    return f"{x:.1f}".rstrip("0").rstrip(".") if x != int(x) else str(int(x))


def _view(box, pad):
    """viewBox of a box in font units, y turned down."""
    x0, y0, x1, y1 = box
    return f"{_n(x0 - pad)} {_n(-y1 - pad)} {_n(x1 - x0 + 2 * pad)} {_n(y1 - y0 + 2 * pad)}"


def _extent(fig):
    x0, y0, x1, y1 = fig["box"]
    for m in fig["marks"]:
        if "at" in m:
            x0, x1, y0, y1 = min(x0, m["at"][0]), max(x1, m["at"][0]), min(y0, m["at"][1]), max(y1, m["at"][1])
        elif "y" in m:
            y0, y1 = min(y0, m["y"]), max(y1, m["y"])
        elif "adv" in m:
            x0, x1 = min(x0, 0, m["adv"]), max(x1, 0, m["adv"])
    return [x0, y0, x1, y1]


def minis(issue):
    """The first glyphs of a finding, small, for its row; they carry the outlines the tiles refer to."""
    out = []
    for k, fig in enumerate(issue["figures"][:MINI]):
        if fig["kind"] == "glyph" and fig["d"]:
            box = fig["box"]
            out.append(f'<svg viewBox="{_view(box, 0.04 * max(box[2] - box[0], box[3] - box[1], 1))}" aria-hidden="true">'
                       f'<path id="{_id(issue, k)}" transform="scale(1,-1)" d="{e(fig["d"])}"/></svg>')
    return f'<span class="mini">{"".join(out)}</span>' if out else '<span class="mini"></span>'


def _id(issue, k):
    return f"g-{e(issue['id'])}-{k}"


def tiles(issue):
    figs = issue["figures"]
    if not figs:
        return ""
    draw = {"row": _row, "side": _side}
    body = "".join(draw.get(f["kind"], _glyph)(issue, k, f) for k, f in enumerate(figs))
    rest = f'<p class="muted figrest">{len(figs)} are drawn; the list below has the others.</p>' if issue.get("figures_more") else ""
    return f'<div class="figs">{body}</div>{rest}'


def _glyph(issue, k, fig):
    ref = _id(issue, k)
    shape = f'<use href="#{ref}"/>' if k < MINI and fig["d"] else f'<path id="{ref}" transform="scale(1,-1)" d="{e(fig["d"])}"/>'
    ext = _extent(fig)
    size = max(ext[2] - ext[0], ext[3] - ext[1], 1)
    pad = 0.07 * size
    left, width = ext[0] - pad, ext[2] - ext[0] + 2 * pad
    under, over, facts, lens = [], [], [], ""
    for m in fig["marks"]:
        if "at" in m:
            x, y = m["at"]
            over.append(f'<circle class="dot" cx="{_n(x)}" cy="{_n(-y)}" r="{_n(0.035 * size)}"><title>{_n(x)}, {_n(y)}: {e(m["note"])}</title></circle>')
            facts.append(f"{_n(x)}, {_n(y)}: {m['note']}")
            lens = lens or _lens(ref, m)
        elif "y" in m:
            y = -m["y"]
            if m.get("cut"):
                far = -ext[3] - pad if m["cut"] > 0 else -ext[1] + pad
                over.append(f'<rect class="cut" x="{_n(left)}" width="{_n(width)}" y="{_n(min(y, far))}" height="{_n(abs(far - y))}"/>')
            over.append(f'<path class="rule" d="M{_n(left)} {_n(y)}h{_n(width)}"/>')
            facts.append(m["name"])
        elif "adv" in m:
            top, high = -ext[3] - pad, ext[3] - ext[1] + 2 * pad
            under.append(f'<path class="rule" d="M0 {_n(top)}v{_n(high)}M{_n(m["adv"])} {_n(top)}v{_n(high)}"/>')
            facts.append(f"advance width {_n(m['adv'])}")
        elif "contour" in m:
            over.append(f'<path class="contour" transform="scale(1,-1)" d="{e(m["contour"])}"/>' + (_arrow(m["arrow"], 0.05 * size) if m.get("arrow") else ""))
            facts.append(m["note"])
    if fig.get("twin"):
        over.append(f'<path class="twin" transform="scale(1,-1)" d="{e(fig["twin"]["d"])}"/>')
        facts.append(f"line: {fig['twin']['label']}")
    facts = list(dict.fromkeys(facts))
    note = fig["note"] or (facts[0] if facts and "at" not in (fig["marks"] or [{}])[0] else "")
    if not note and fig["marks"]:
        n = len(fig["marks"]) + fig["more"]
        note = fig["marks"][0]["note"] if n == 1 else f"{n} places"
    if fig["more"]:
        facts.append(f"and {fig['more']} more")
    about = fig["label"] + (f", {fig['style']}" if fig.get("style") else "") + (f": {note}" if note else "")
    style = f'<i>{e(fig["style"])}</i>' if fig.get("style") else ""
    said = f"<span>{e(note)}</span>" if note else ""
    listed = f'<span class="facts">{"<br>".join(e(f) for f in facts)}</span>' if facts else ""
    return (f'<button type="button" class="fig" aria-expanded="false" aria-label="{e(about)}. Enlarge">'
            f'<span class="pic"><svg class="whole" viewBox="{_view(ext, pad)}" aria-hidden="true">{"".join(under)}<g class="gl">{shape}</g>{"".join(over)}</svg>{lens}</span>'
            f'<span class="cap"><b>{e(fig["label"])}</b>{style}{said}{listed}</span></button>')


def _lens(ref, m):
    """A close-up of a marked point: the outline, the line it should not cross, the point."""
    x, y = m["at"]
    r = m["r"]
    edge = ""
    if m.get("edge"):
        axis, v = m["edge"]
        edge = f'<path class="edge" d="M{_n(v)} {_n(-y - r)}v{_n(2 * r)}"/>' if axis == "x" else f'<path class="edge" d="M{_n(x - r)} {_n(-v)}h{_n(2 * r)}"/>'
    return (f'<svg class="lens" viewBox="{_n(x - r)} {_n(-y - r)} {_n(2 * r)} {_n(2 * r)}" aria-hidden="true"><g class="gl"><use href="#{ref}"/></g>{edge}'
            f'<circle class="dot" cx="{_n(x)}" cy="{_n(-y)}" r="{_n(0.09 * r)}"/></svg>')


def _arrow(line, size):
    import math
    x1, y1, x2, y2 = line[0], -line[1], line[2], -line[3]
    length = math.dist((x1, y1), (x2, y2)) or 1
    ux, uy = (x2 - x1) / length, (y2 - y1) / length
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    tip = (mx + ux * size, my + uy * size)
    a, b = ((mx - ux * size + s * uy * size * 0.8, my - uy * size - s * ux * size * 0.8) for s in (1, -1))
    return f'<path class="arrow" d="M{_n(tip[0])} {_n(tip[1])}L{_n(a[0])} {_n(a[1])}L{_n(b[0])} {_n(b[1])}Z"/>'


def _row(issue, k, fig):
    """Glyphs side by side in their widths; the odd ones coloured."""
    low, high = fig["box"][1], fig["box"][3]
    size = max(high - low, 1)
    lines = fig.get("lines")  # heights matter, widths do not
    gap, text = 0.12 * size, 0.1 * size if lines is None else 0
    air = 0.03 * size if lines is None else 0.06 * size
    x, parts = 0, []
    for it in fig["items"]:
        cls = "adv odd" if it["odd"] else "adv"
        said = f'<text class="{cls}" x="{_n(it["adv"] / 2)}" y="{_n(-low + 1.25 * text)}" font-size="{_n(text)}">{_n(it["adv"])}</text>' if text else ""
        parts.append(f'<g transform="translate({_n(x)} 0)"><rect class="{cls}" x="0" width="{_n(it["adv"])}" y="{_n(-high - air)}" height="{_n(size + 2 * air)}"/>'
                     f'<path class="gl" transform="scale(1,-1)" d="{e(it["d"])}"/>{said}</g>')
        x += it["adv"] + gap
    parts += [f'<path class="edge" d="M0 {_n(-y)}h{_n(x - gap)}"/>' for y in lines or ()]
    names = ", ".join(f"{it['label']} {it['adv']}" if text else it["label"] for it in fig["items"])
    style = f'<i>{e(fig["style"])}</i>' if fig.get("style") else ""
    note = f'<span>{e(fig["note"])}</span>' if fig["note"] and not text else ""
    return (f'<div class="fig wide" role="img" aria-label="{e(names)}{e(". " + fig["note"]) if note else ""}"><span class="pic"><svg class="whole" viewBox="{_n(-0.03 * size)} {_n(-high - 0.03 * size - air)} {_n(x - gap + 0.06 * size)} {_n(size + 2 * air + 0.06 * size + 1.4 * text)}">'
            f'{"".join(parts)}</svg></span><span class="cap">{style}<span class="names">{e(names)}</span>{note}</span></div>')


def _side(issue, k, fig):
    """The same glyphs in this style and in its neighbours, at one scale, on one line."""
    low, high = fig["low"], fig["high"]
    pad = 0.04 * max(high - low, 1)
    parts = []
    for c in fig["cells"]:
        shapes = "".join(f'<path class="gl" transform="translate({_n(i["x"])} {_n(-i.get("y", 0))}) scale({c["k"]:g} -{c["k"]:g})" d="{e(i["d"])}"/>' for i in c["items"])
        parts.append(f'<span class="cell{" odd" if c["odd"] else ""}"><svg viewBox="{_n(c["left"] - pad)} {_n(-high - pad)} {_n(c["width"] + 2 * pad)} {_n(high - low + 2 * pad)}" aria-hidden="true">'
                     f'<path class="base" d="M{_n(c["left"])} 0h{_n(c["width"])}"/>{shapes}</svg><i>{e(c["style"])}</i><b>{e(c["note"])}</b></span>')
    said = "; ".join(f"{c['style']}: {c['note']}" for c in fig["cells"])
    note = f'<span>{e(fig["note"])}</span>' if fig["note"] else ""
    return (f'<div class="fig wide side" role="img" aria-label="{e(fig["cells"][0]["label"])}. {e(said)}"><span class="pic">{"".join(parts)}</span>'
            f'<span class="cap"><b>{e(fig["cells"][0]["label"])}</b>{note}</span></div>')


CSS = """
.mini{display:flex;gap:7px;justify-content:flex-end}.mini svg{height:24px;max-width:44px;fill:var(--ink-2)}
.figs{display:flex;flex-wrap:wrap;gap:10px;margin:2px 0 14px}.figrest{font-size:12px;margin:-6px 0 12px}
.fig{display:flex;flex-direction:column;gap:7px;padding:10px;border:1px solid var(--line);border-radius:var(--r);background:var(--surface-2);color:inherit;font:inherit;text-align:left;cursor:zoom-in}
.fig.wide{cursor:default;max-width:100%}.fig:not(.wide):hover{border-color:var(--accent)}
.fig .pic{display:flex;gap:10px;align-items:center;justify-content:center;min-width:120px}
.fig .whole{height:130px;max-width:230px}.fig.wide .whole{max-width:100%}
.fig .lens{width:92px;height:92px;border-radius:50%;border:1px solid var(--line-2);background:var(--surface)}
.fig svg *{vector-effect:non-scaling-stroke}
.fig .gl{fill:var(--ink)}.fig .lens .gl{fill:var(--line-2)}
.fig .dot{fill:none;stroke:var(--bad);stroke-width:2}.fig .lens .dot{fill:var(--bad);stroke:none}
.fig .rule{fill:none;stroke:var(--bad);stroke-width:1.2}.fig .edge{fill:none;stroke:var(--bad);stroke-width:1.2;stroke-dasharray:3 3}
.fig .cut{fill:var(--bad);opacity:.28}.fig .contour{fill:var(--bad);fill-opacity:.25;stroke:var(--bad);stroke-width:1.5}.fig .arrow{fill:var(--bad)}
.fig .twin{fill:none;stroke:var(--bad);stroke-width:1.4}
.fig rect.adv{fill:none;stroke:var(--line-2)}.fig rect.adv.odd{stroke:var(--bad);fill:var(--bad-soft)}
.fig text.adv{fill:var(--muted);text-anchor:middle;font-family:var(--mono)}.fig text.adv.odd{fill:var(--bad)}
.fig .names{display:block}.fig.side .pic{align-items:flex-start;justify-content:flex-start;gap:14px;flex-wrap:wrap}.fig.side .cell{display:flex;flex-direction:column;gap:3px;align-items:flex-start;font-size:11px;line-height:1.3;max-width:100%}
.fig.side .cell svg{height:92px;max-width:220px}.fig.side .cell i{font-style:normal;color:var(--muted)}.fig.side .cell b{font-family:var(--mono);font-weight:500}
.fig.side .cell.odd{padding:6px 8px;margin:-6px 0;border-radius:5px;background:var(--bad-soft)}.fig.side .cell.odd b{color:var(--bad)}.fig .base{fill:none;stroke:var(--line-2)}
.fig .cap{display:block;font-size:12px;line-height:1.4;max-width:240px;overflow-wrap:anywhere}.fig.wide .cap{max-width:none}
.fig .cap b{display:block;font-family:var(--mono);font-size:11.5px;font-weight:500}.fig .cap i{display:block;font-style:normal;color:var(--muted)}
.fig .facts{display:none;font-family:var(--mono);font-size:11px;color:var(--muted);margin-top:6px}
.fig.big{flex:1 1 100%;cursor:zoom-out}.fig.big .pic{gap:28px}.fig.big .whole{height:420px;max-width:62%}.fig.big .lens{width:260px;height:260px;flex:none}
.fig.big .cap{max-width:none}.fig.big .facts{display:block}
@media (max-width:600px){.fig.big .pic{flex-direction:column}.fig.big .whole{max-width:100%;height:300px}}
"""
