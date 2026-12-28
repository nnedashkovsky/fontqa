"""How far is too far: the few limits a project may set for itself, kept with its decisions.

Most limits of the checks were measured on sound families and stay as they are. The ones here depend on the design or on
the custom of a studio: a brush script is drawn with looser curves than a text face.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Limit:
    says: str        # "Curves may pass their end points by …"
    unit: str
    usual: float
    low: float
    high: float


LIMITS = {
    "outline.extrema": Limit("A curve may pass its end points by", "thousandths of the em", 2, 0.5, 50),
    "widths.near_equal": Limit("Widths are taken for equal ones gone wrong when they differ by at most", "units", 2, 1, 10),
    "layout.kern_family": Limit("A pair is missed when the other styles kern it by at least", "thousandths of the em", 25, 10, 100),
}


def of(view, check_id):
    """The limit in force for a font: the project's own, or the usual one."""
    return view.limits.get(check_id, LIMITS[check_id].usual)


def read(data):
    """{check: value} of a file, only what there is and within its bounds."""
    out = {}
    for check, value in (data if isinstance(data, dict) else {}).items():
        if check in LIMITS and isinstance(value, (int, float)) and not isinstance(value, bool):
            value = min(max(value, LIMITS[check].low), LIMITS[check].high)
            value = int(value) if value == int(value) else value
            if value != LIMITS[check].usual:
                out[check] = value
    return out


def catalog():
    """For the page: what can be set."""
    return {check: {"says": x.says, "unit": x.unit, "usual": x.usual, "low": x.low, "high": x.high} for check, x in LIMITS.items()}
