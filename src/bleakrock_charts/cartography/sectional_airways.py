"""ATS route identification on the VFR chart, in the CAA's ICAO style.

The CAA VFR charts show an airway by its controlled-airspace boundary (see
uk_airspace) and letter its designator, class and vertical limits in a box on
the centreline. They do not print VOR radials, route mileages or IFR fixes,
which belong to the en-route chart. The centreline itself is not drawn.
"""

import math
from itertools import groupby

from reportlab.pdfbase.pdfmetrics import stringWidth

from bleakrock_charts.cartography.drawing import intersects
from bleakrock_charts.cartography.ifr_symbols import readable_angle
from bleakrock_charts.cartography.uk_airspace import (
    AIRWAY_INK,
    AIRWAY_LIMITS,
    LABEL_SIZE,
    AirspaceLabel,
)


def route_box(c, x, y, name, angle=0):
    """The designator over ``E 1200 AGL-FL195``, rotated along the route."""
    label = AirspaceLabel(0, 0, name, "E", AIRWAY_LIMITS, AIRWAY_INK)
    w, h = label.dimensions()
    c.saveState()
    c.translate(x, y)
    c.rotate(angle)
    label.paint(c, -w / 2, -h / 2, w, h)
    c.restoreState()
    return w, h


def legend_sample(c, x, y):
    route_box(c, x, y, "W11")


def _footprint(x, y, w, h, angle):
    a = math.radians(angle)
    co, si = abs(math.cos(a)), abs(math.sin(a))
    hw, hh = (w * co + h * si) / 2, (w * si + h * co) / 2
    return (x - hw - 1, y - hh - 1, x + hw + 1, y + hh + 1)


def draw_route_designators(c, mp, legs, labels):
    """One boxed designator near the middle of each station-to-station run."""
    placed = []
    ordered = sorted(legs, key=lambda leg: (leg["name"], leg["sequence"]))
    for name, route in groupby(ordered, key=lambda leg: leg["name"]):
        route = list(route)
        for _, run in groupby(
            route, key=lambda leg: leg.get("radial_station") or leg["sequence"]
        ):
            run = list(run)
            a, b = run[0]["a"], run[-1]["b"]
            ax, ay = mp.point(a["x"], a["z"])
            bx, by = mp.point(b["x"], b["z"])
            length = math.hypot(bx - ax, by - ay)
            if length < 30:
                continue
            ux, uy = (bx - ax) / length, (by - ay) / length
            angle = readable_angle(ux, uy)
            w = stringWidth(name, "Helvetica-Bold", LABEL_SIZE)
            w = max(w, stringWidth("E " + AIRWAY_LIMITS, "Helvetica", LABEL_SIZE)) + 8
            h = 2 * LABEL_SIZE + 4.8
            best = None
            for f in (0.5, 0.42, 0.58, 0.34, 0.66, 0.26, 0.74):
                x, y = ax + f * length * ux, ay + f * length * uy
                rect = _footprint(x, y, w, h, angle)
                overlap = sum(
                    (min(rect[2], o[2]) - max(rect[0], o[0]))
                    * (min(rect[3], o[3]) - max(rect[1], o[1]))
                    for o in labels.used
                    if intersects(rect, o)
                )
                if best is None or overlap < best[0]:
                    best = overlap, x, y, rect
                if not overlap:
                    break
            _, x, y, rect = best
            route_box(c, x, y, name, angle)
            labels.used.append(rect)
            placed.append((name, x, y))
    return placed
