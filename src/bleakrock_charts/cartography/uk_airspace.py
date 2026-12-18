"""Controlled airspace and ATZs on the VFR chart, in the CAA's ICAO style.

The CAA 1:250 000 and 1:500 000 charts draw the boundary of controlled
airspace (CAS) as a blue line with a tinted band on its inner side, and print
each area's name, class and vertical limits in a box: ``BEGGS CTR`` over
``E SFC-FL195``. The band is broad where the lower limit is the surface (CTR,
ATZ) and narrow where CAS starts above it (CTA, airways). Airspace outside
CAS is Class G and is not lettered. An ATZ that lies wholly inside CAS is not
shown (CAA chart legend).

Bleakrock's authored design maps onto UK classes like this:

* each terminal surface area is a Class E CTR, SFC-FL195;
* each terminal 700 ft area beyond its CTR is a Class E CTA based 700 ft above
  the ground. UK CAS bases are normally altitudes; Bleakrock keeps a terrain-
  following base because its relief exceeds 22,000 ft, so the label says AGL;
* each airway corridor is Class E from 1200 ft AGL to FL195;
* Class C upper airspace begins at FL195, as in the UK;
* every aerodrome with a hard runway outside a CTR has an ATZ: 2 NM radius
  (2.5 NM where the longest runway exceeds 1850 m), SFC to 2000 ft above
  aerodrome level.
"""

from reportlab.pdfbase.pdfmetrics import stringWidth
from shapely.geometry import Point
from shapely.ops import unary_union

from bleakrock_charts.cartography.drawing import Label, fill, stroke, text
from bleakrock_charts.uk import (
    AG,
    UPPER_CLASS_C_FL,
    atz_radius_nm,
    com_mhz,
    vertical_limits,
)

NM = 1852.0
CAS_INK = "#1f4e9c"
CAS_TINT = "#5d86c9"
AIRWAY_INK = "#5a6f9c"
AIRWAY_TINT = "#8e9fc6"
CAS_LINE = 0.9
SURFACE_BAND = 6.0  # points; CTR and ATZ (lower limit SFC)
RAISED_BAND = 3.0  # points; CTA and airway (lower limit above SFC)
BAND_ALPHA = 0.32
ATZ_LINE = 0.7
LABEL_SIZE = 6.2
UPPER = f"FL{UPPER_CLASS_C_FL}"

CTR_LIMITS = vertical_limits("SFC", UPPER)
CTA_LIMITS = vertical_limits("700 AGL", UPPER)
AIRWAY_LIMITS = vertical_limits("1200 AGL", UPPER)
ATZ_LIMITS = vertical_limits("SFC", "2000 AAL")


def _path(c, mp, shape):
    p = c.beginPath()
    parts = shape.geoms if hasattr(shape, "geoms") else [shape]
    for part in parts:
        if part.is_empty or part.geom_type != "Polygon":
            continue
        for ring in [part.exterior, *part.interiors]:
            for i, (x, z) in enumerate(ring.coords):
                (p.lineTo if i else p.moveTo)(*mp.point(x, z))
            p.close()
    return p


def cas_boundary(c, mp, shape, band, ink=CAS_INK, tint=CAS_TINT, width=CAS_LINE):
    """Blue boundary with a tinted band of ``band`` points on its inner side."""
    if shape.is_empty:
        return
    c.saveState()
    c.clipPath(_path(c, mp, shape), stroke=0, fillMode=0)
    stroke(c, tint, 2 * band)
    c.setStrokeAlpha(BAND_ALPHA)
    c.setLineJoin(1)
    c.drawPath(_path(c, mp, shape), stroke=1, fill=0)
    c.restoreState()
    c.saveState()
    stroke(c, ink, width)
    c.setLineJoin(1)
    c.drawPath(_path(c, mp, shape), stroke=1, fill=0)
    c.restoreState()


def band_sample(c, x, y, width, band, ink=CAS_INK, tint=CAS_TINT):
    """Legend sample: the boundary at the top with its band below it."""
    c.saveState()
    fill(c, tint)
    c.setFillAlpha(BAND_ALPHA)
    c.rect(x, y - band, width, band, stroke=0, fill=1)
    c.restoreState()
    stroke(c, ink, CAS_LINE)
    c.line(x, y, x + width, y)


class AirspaceLabel(Label):
    """``NAME TYPE`` over ``CLASS LIMITS`` in a blue box, class letter boxed."""

    def __init__(self, x, y, name, cls, limits, ink=CAS_INK, priority=60):
        self.title, self.cls, self.limits, self.ink = name, cls, limits, ink
        super().__init__(
            x,
            y,
            [(name, LABEL_SIZE, ink, "Helvetica-Bold")],
            priority=priority,
            pad=1.2,
            gap=2,
            nearby_offsets=(0, 6, 14, 24),
            leader=False,
            centered=True,
        )

    def dimensions(self):
        top = stringWidth(self.title, "Helvetica-Bold", LABEL_SIZE)
        bottom = (
            stringWidth(self.cls, "Helvetica-Bold", LABEL_SIZE)
            + 5
            + stringWidth(self.limits, "Helvetica", LABEL_SIZE)
        )
        return max(top, bottom) + 3, 2 * LABEL_SIZE + 4.8

    def paint(self, c, x, y, w, h):
        c.saveState()
        fill(c, "#ffffff")
        c.setFillAlpha(0.78)
        stroke(c, self.ink, 0.6)
        c.rect(x, y, w, h, stroke=1, fill=1)
        c.restoreState()
        text(
            c,
            x + w / 2,
            y + h - LABEL_SIZE - 1.2,
            self.title,
            LABEL_SIZE,
            self.ink,
            "Helvetica-Bold",
            "center",
        )
        cls_w = stringWidth(self.cls, "Helvetica-Bold", LABEL_SIZE) + 2.4
        row_w = cls_w + 2.6 + stringWidth(self.limits, "Helvetica", LABEL_SIZE)
        left = x + (w - row_w) / 2
        stroke(c, self.ink, 0.5)
        c.rect(left, y + 1.3, cls_w, LABEL_SIZE + 1.3, stroke=1, fill=0)
        text(
            c,
            left + cls_w / 2,
            y + 2.3,
            self.cls,
            LABEL_SIZE,
            self.ink,
            "Helvetica-Bold",
            "center",
        )
        text(c, left + cls_w + 2.6, y + 2.3, self.limits, LABEL_SIZE, self.ink)


def _label_point(shape, inner=None):
    """A point inside the ring between ``shape`` and ``inner``, north side."""
    region = shape if inner is None else shape.difference(inner)
    if region.is_empty:
        return None
    x0, z0, x1, z1 = shape.bounds
    cx = (x0 + x1) / 2
    for f in (0.86, 0.8, 0.9, 0.74, 0.14, 0.2):
        p = Point(cx, z0 + f * (z1 - z0))
        if region.contains(p):
            return p.x, p.y
    p = region.representative_point()
    return p.x, p.y


def hard_runway(site):
    return any(
        r["surface"].casefold() in ("paved", "asphalt", "concrete")
        for r in site.get("runways", [])
    )


def atz_sites(airports, surface):
    """Hard-runway aerodromes whose ATZ is not wholly inside a CTR."""
    out = []
    for site in airports:
        if site.get("kind") == "Isolated" or not hard_runway(site):
            continue
        longest = max(r["length_m"] for r in site["runways"])
        radius = atz_radius_nm(longest)
        zone = Point(site["x"], site["z"]).buffer(radius * NM, quad_segs=48)
        if not surface.is_empty and surface.buffer(1.0).contains(zone):
            continue
        out.append((site, radius, zone))
    return out


def draw_vfr_airspace(c, mp, terminals, enroute, airports, labels):
    """Airways, then CTAs, then CTRs and ATZs, each with its label."""
    surface = unary_union([t["surface_shape"] for t in terminals])
    terminal = unary_union([t["shape"] for t in terminals])
    airways = enroute.difference(terminal) if not enroute.is_empty else enroute
    if not airways.is_empty:
        cas_boundary(c, mp, enroute, RAISED_BAND, AIRWAY_INK, AIRWAY_TINT, 0.7)
    for t in terminals:
        cas_boundary(c, mp, t["shape"], RAISED_BAND)
    for t in terminals:
        cas_boundary(c, mp, t["surface_shape"], SURFACE_BAND)
    zones = atz_sites(airports, surface)
    for _, _, zone in zones:
        if zone.difference(surface).is_empty:
            continue
        cas_boundary(c, mp, zone, SURFACE_BAND * 0.6, width=ATZ_LINE)
    for t in terminals:
        name = t["airport"]["name"].upper()
        for shape, inner, kind, limits in (
            (t["surface_shape"], None, "CTR", CTR_LIMITS),
            (t["shape"], t["surface_shape"], "CTA", CTA_LIMITS),
        ):
            point = _label_point(shape, inner)
            if point:
                x, y = mp.point(*point)
                labels.items.append(AirspaceLabel(x, y, f"{name} {kind}", "E", limits))
    for site, radius, _ in zones:
        x, y = mp.point(site["x"], site["z"] + radius * NM * 0.72)
        freq = com_mhz(site.get("unicom_mhz") or 122.8)
        labels.items.append(
            AirspaceLabel(x, y, f"{site['name'].upper()} ATZ", AG, freq, priority=30)
        )
    return zones


def legend_label(c, x, y, name, cls, limits):
    lb = AirspaceLabel(x, y, name, cls, limits)
    w, h = lb.dimensions()
    lb.paint(c, x, y - h / 2, w, h)
    return w
