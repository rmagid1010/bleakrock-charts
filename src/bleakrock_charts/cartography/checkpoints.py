"""Visual reference points (VRPs) in the CAA style.

The CAA depicts a VRP on its 1:250 000 and 1:500 000 VFR charts "by a blue
box surrounding the name which is linked to the location identified by a
cross within a circle" (CAA, VRP policy). As on the charts, a small ``VRP``
heads the box above the name in capitals. The five-letter designator (VPxxx)
is kept for the planner and the AIP but is not printed. A VRP at an aerodrome
uses the aerodrome symbol itself: its name is boxed.
"""

import math

from reportlab.pdfbase.pdfmetrics import stringWidth

from bleakrock_charts.cartography.drawing import (
    BLUE,
    CAA_BOLD,
    CAA_FONT,
    Label,
    fill,
    line,
    stroke,
    text,
)

VRP_INK = BLUE
SIZE = 7.0
FACE = CAA_BOLD
SQUEEZE = 1.0
CODE_FACE = CAA_FONT
CODE_SIZE = 5.2
HEADER = "VRP"
LEADING = 7.2
MARK_RADIUS = 2.4
BOX_PAD = 1.3
BOX_RULE = 0.6


def vrp_mark(c, x, y, r=MARK_RADIUS, ink=VRP_INK):
    """Cross within a circle on the reference point itself."""
    c.saveState()
    fill(c, "#ffffff")
    stroke(c, ink, 0.6)
    c.circle(x, y, r, stroke=1, fill=1)
    line(c, x - r, y, x + r, y, ink, 0.5)
    line(c, x, y - r, x, y + r, ink, 0.5)
    c.restoreState()


def caption_size(name):
    words = name.split("\n")
    width = max(stringWidth(w, FACE, SIZE) * SQUEEZE for w in words)
    width = max(width, stringWidth(HEADER, CODE_FACE, CODE_SIZE)) + 2 * BOX_PAD
    return width, LEADING * len(words) + CODE_SIZE + 2 * BOX_PAD + 0.6


def caption(c, x, y, name, ident=None):
    """A small VRP over the boxed name, centred on x (ident is not printed)."""
    words = name.split("\n")
    width, height = caption_size(name)
    c.saveState()
    fill(c, "#ffffff")
    c.setFillAlpha(0.88)
    stroke(c, VRP_INK, BOX_RULE)
    c.rect(x - width / 2, y, width, height, stroke=1, fill=1)
    c.restoreState()
    text(
        c,
        x,
        y + height - BOX_PAD - CODE_SIZE * 0.74,
        HEADER,
        CODE_SIZE,
        VRP_INK,
        CODE_FACE,
        "center",
    )
    for i, word in enumerate(reversed(words)):
        text(c, x, y + BOX_PAD + 1.3 + LEADING * i, word, SIZE, VRP_INK, FACE, "center")
    return width, height


def hit(point, mp, x0, y0, x1, y1):
    point.setdefault("hits", []).append(
        [
            round(v, 9)
            for v in (
                (x0 - mp.left) / mp.width,
                (mp.top - y1) / mp.height,
                (x1 - mp.left) / mp.width,
                (mp.top - y0) / mp.height,
            )
        ]
    )


class CheckpointLabel(Label):
    def __init__(self, mp, point, x, y):
        self.point = point
        self.mp = mp
        self.name = point["name"].upper()
        if point["ident"] in {"VPGMF", "VPTCR", "VPFLK"}:
            self.name = self.name.replace(" ", "\n")
        self.anchor = (x, y)
        super().__init__(
            x,
            y,
            [(self.name, SIZE, VRP_INK, FACE)],
            priority=70,
            required=True,
            nearby_offsets=(0, 3, 6, 10, 14, 19, 25),
            gap=5,
            pad=0,
            leader=False,
        )

    def dimensions(self):
        width, height = caption_size(self.name)
        return width + 1, height + 1

    def paint(self, c, x, y, w, h):
        bw, bh = caption(c, x + w / 2, y + 0.5, self.name, self.point["ident"])
        # The link runs from the nearest box edge to the circle's rim.
        ax, ay = c.absolutePosition(0, 0)
        px, py = self.anchor[0] - ax, self.anchor[1] - ay
        left, bottom = x + w / 2 - bw / 2, y + 0.5
        qx = min(max(px, left), left + bw)
        qy = min(max(py, bottom), bottom + bh)
        dist = math.hypot(qx - px, qy - py)
        if dist > MARK_RADIUS + 0.8:
            ux, uy = (qx - px) / dist, (qy - py) / dist
            line(
                c,
                px + ux * MARK_RADIUS,
                py + uy * MARK_RADIUS,
                qx,
                qy,
                VRP_INK,
                0.5,
            )
        hit(
            self.point,
            self.mp,
            *c.absolutePosition(x, y),
            *c.absolutePosition(x + w, y + h),
        )


def checkpoints(c, mp, points, labels):
    """Mark each VRP, then queue its boxed name for placement nearby.

    A VRP at an aerodrome is identified by the aerodrome symbol; the airport
    label boxes its name instead (see aviation_symbols).
    """
    for point in points:
        x, y = mp.point(point["x"], point["z"])
        if point["kind"] == "Airport":
            continue
        vrp_mark(c, x, y)
        box = (x - MARK_RADIUS - 0.6, y - MARK_RADIUS - 0.6)
        box += (x + MARK_RADIUS + 0.6, y + MARK_RADIUS + 0.6)
        labels.used.append(box)
        hit(point, mp, *box)
        labels.items.append(CheckpointLabel(mp, point, x, y))
