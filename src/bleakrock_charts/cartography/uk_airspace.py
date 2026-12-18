"""Controlled airspace and ATZs on the VFR chart, in the CAA's ICAO style.

Drawn to the CAA ICAO 1:500 000 legend (Version 2, 2008), which the
1:250 000 sheets share:

* Class E airspace has a pecked blue boundary. Tint banding marks only the
  extremity of controlled airspace (CAS); lines without banding inside it
  are level changes, such as a CTR boundary within its CTA.
* CAS or an ATZ whose lower limit is the surface has a pale pink fill.
* An ATZ is a maroon beaded circle; its label is maroon. ATZs wholly inside
  CAS are not shown.
* Limits whose upper level is FL195 are written with a plus after the base:
  ``SFC+``, ``700 AGL+``. Class G is not lettered.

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

from bleakrock_charts.cartography.drawing import (
    BLUE,
    CAA_BOLD,
    MAGENTA,
    Label,
    fill,
    stroke,
    text,
)
from bleakrock_charts.uk import AG, UPPER_CLASS_C_FL, atz_radius_nm, com_mhz

NM = 1852.0
CAS_INK = BLUE
CAS_TINT = "#8c90cc"  # Class E band: pale lavender once screened
AIRWAY_INK = CAS_INK
AIRWAY_TINT = CAS_TINT
ATZ_INK = MAGENTA  # CAA maroon
SURFACE_TINT = "#d79cc4"  # CAS or ATZ from the surface: pale pink
SURFACE_ALPHA = 0.22
CAS_LINE = 1.4
CLASS_E_DASH = (6.5, 2.6)
EXTREMITY_BAND = 5.5  # points of tint inside the outer limit of CAS
RAISED_BAND = EXTREMITY_BAND  # legend sample
SURFACE_BAND = EXTREMITY_BAND
BAND_ALPHA = 0.55
ATZ_LINE = 0.7
ATZ_BEAD = 0.75  # bead radius
ATZ_PITCH = 2.9  # bead spacing along the circle
LABEL_SIZE = 8.0
ROW_SIZE = 7.4
ROW_LEADING = 8.0
HALO = 1.6
UPPER = f"FL{UPPER_CLASS_C_FL}"


def limits_text(lower, upper=UPPER):
    """CAA chart annotation: a base with an FL195 ceiling is shown as ``base+``."""
    return f"{lower}+" if upper == UPPER else f"{lower}-{upper}"


CTR_LIMITS = limits_text("SFC")
CTA_LIMITS = limits_text("700' AGL")
AIRWAY_LIMITS = limits_text("1200' AGL")
ATZ_LIMITS = limits_text("SFC", "2000' AAL")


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


def _polygons(shape):
    parts = shape.geoms if hasattr(shape, "geoms") else [shape]
    return [p for p in parts if not p.is_empty and p.geom_type == "Polygon"]


def cas_band(c, mp, shape, band=EXTREMITY_BAND, tint=CAS_TINT):
    """Tint band of ``band`` points inside the outer limit of ``shape``."""
    if shape.is_empty:
        return
    c.saveState()
    c.clipPath(_path(c, mp, shape), stroke=0, fillMode=0)
    stroke(c, tint, 2 * band)
    c.setStrokeAlpha(BAND_ALPHA)
    c.setLineJoin(1)
    c.drawPath(_path(c, mp, shape), stroke=1, fill=0)
    c.restoreState()


def cas_line(c, mp, shape, ink=CAS_INK, width=CAS_LINE, dash=CLASS_E_DASH):
    """The boundary itself; Class E is pecked."""
    if shape.is_empty:
        return
    c.saveState()
    stroke(c, ink, width)
    c.setLineJoin(1)
    if dash:
        c.setDash(*dash)
    c.drawPath(_path(c, mp, shape), stroke=1, fill=0)
    c.restoreState()


def surface_fill(c, mp, shape):
    """Pale pink fill for airspace whose lower limit is the surface."""
    if shape.is_empty:
        return
    c.saveState()
    fill(c, SURFACE_TINT)
    c.setFillAlpha(SURFACE_ALPHA)
    c.drawPath(_path(c, mp, shape), stroke=0, fill=1, fillMode=0)
    c.restoreState()


def cas_boundary(c, mp, shape, band, ink=CAS_INK, tint=CAS_TINT, width=CAS_LINE):
    """Banded pecked boundary of a standalone area of Class E airspace."""
    cas_band(c, mp, shape, band, tint)
    cas_line(c, mp, shape, ink, width)


def atz_beads(c, mp, zone, ink=ATZ_INK):
    """The ATZ circle as a string of maroon beads, outside CAS only."""
    path = c.beginPath()
    for poly in _polygons(zone):
        ring = poly.exterior
        n = max(12, round(_ring_length(mp, ring) / ATZ_PITCH))
        for i in range(n):
            p = ring.interpolate(i / n, normalized=True)
            path.circle(*mp.point(p.x, p.y), ATZ_BEAD)
    c.saveState()
    fill(c, ink)
    c.drawPath(path, stroke=0, fill=1)
    c.restoreState()


def _ring_length(mp, ring):
    pts = [mp.point(x, z) for x, z in ring.coords]
    return sum(
        ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
        for (x0, y0), (x1, y1) in zip(pts, pts[1:], strict=False)
    )


def band_sample(c, x, y, width, band, ink=CAS_INK, tint=CAS_TINT):
    """Legend sample: the pecked boundary at the top with its band below it."""
    c.saveState()
    fill(c, tint)
    c.setFillAlpha(BAND_ALPHA)
    c.rect(x, y - band, width, band, stroke=0, fill=1)
    c.restoreState()
    c.saveState()
    stroke(c, ink, CAS_LINE)
    c.setDash(*CLASS_E_DASH)
    c.line(x, y, x + width, y)
    c.restoreState()


def surface_sample(c, x, y, width, height=8):
    """Legend sample: pink surface fill under a pecked boundary."""
    c.saveState()
    fill(c, SURFACE_TINT)
    c.setFillAlpha(SURFACE_ALPHA)
    c.rect(x, y - height, width, height, stroke=0, fill=1)
    c.restoreState()
    c.saveState()
    stroke(c, CAS_INK, CAS_LINE)
    c.setDash(*CLASS_E_DASH)
    c.line(x, y, x + width, y)
    c.restoreState()


def atz_sample(c, x, y, width, height=8):
    """Legend sample: a row of maroon beads over the pink surface fill."""
    c.saveState()
    fill(c, SURFACE_TINT)
    c.setFillAlpha(SURFACE_ALPHA)
    c.rect(x, y - height, width, height, stroke=0, fill=1)
    fill(c, ATZ_INK)
    n = int(width // ATZ_PITCH)
    for i in range(n + 1):
        c.circle(x + i * width / n, y, ATZ_BEAD, stroke=0, fill=1)
    c.restoreState()


def line_sample(c, x, y, width):
    """Legend sample: a pecked boundary with no band (a level change)."""
    c.saveState()
    stroke(c, CAS_INK, CAS_LINE)
    c.setDash(*CLASS_E_DASH)
    c.line(x, y, x + width, y)
    c.restoreState()


class AirspaceLabel(Label):
    """CAA lettering inside an area, unboxed on a white halo.

    ``BEGGS CTR`` and the class letter reversed out of a filled square, over
    the vertical limits (``SFC+``) and, where given, the frequency.
    """

    def __init__(self, x, y, name, cls, limits, ink=CAS_INK, priority=60, freq=None):
        self.title, self.cls, self.limits, self.ink = name, cls, limits, ink
        self.freq = freq
        self.text_rows = [limits] + ([freq] if freq else [])
        super().__init__(
            x,
            y,
            [(name, LABEL_SIZE, ink, CAA_BOLD)],
            priority=priority,
            pad=1.0,
            gap=2,
            nearby_offsets=(0, 6, 14, 24),
            leader=False,
            centered=True,
        )

    def _square(self):
        return stringWidth(self.cls, CAA_BOLD, LABEL_SIZE) + 3.0

    def dimensions(self):
        top = stringWidth(self.title, CAA_BOLD, LABEL_SIZE) + 2.4 + self._square()
        rows = max(stringWidth(r, CAA_BOLD, ROW_SIZE) for r in self.text_rows)
        return max(top, rows) + 2, LABEL_SIZE + 2.2 + ROW_LEADING * len(self.text_rows)

    def paint(self, c, x, y, w, h):
        sq = self._square()
        tw = stringWidth(self.title, CAA_BOLD, LABEL_SIZE)
        left = x + (w - tw - 2.4 - sq) / 2
        base = y + h - LABEL_SIZE * 0.82
        text(c, left, base, self.title, LABEL_SIZE, self.ink, CAA_BOLD, halo=HALO)
        sx = left + tw + 2.4
        c.saveState()
        stroke(c, "#ffffff", 0.9)
        fill(c, self.ink)
        c.rect(sx, base - 1.4, sq, LABEL_SIZE + 0.6, stroke=1, fill=1)
        c.restoreState()
        text(c, sx + sq / 2, base, self.cls, LABEL_SIZE, "#ffffff", CAA_BOLD, "center")
        for i, row in enumerate(self.text_rows):
            text(
                c,
                x + w / 2,
                base - (i + 1) * ROW_LEADING - 0.6,
                row,
                ROW_SIZE,
                self.ink,
                CAA_BOLD,
                "center",
                halo=HALO,
            )


NORTH = (0.86, 0.8, 0.9, 0.74)
SOUTH = (0.14, 0.2, 0.1, 0.26)


def _label_point(shape, inner=None, side=NORTH + SOUTH):
    """A point inside the ring between ``shape`` and ``inner`` on one side."""
    region = shape if inner is None else shape.difference(inner)
    if region.is_empty:
        return None
    x0, z0, x1, z1 = shape.bounds
    cx = (x0 + x1) / 2
    for f in side:
        p = Point(cx, z0 + f * (z1 - z0))
        if region.contains(p):
            return p.x, p.y
    if side is SOUTH:
        return None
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
    """Fills, the extremity band, boundaries, then ATZs, each with its label."""
    surface = unary_union([t["surface_shape"] for t in terminals])
    terminal = unary_union([t["shape"] for t in terminals])
    cas = unary_union([terminal, enroute]) if not enroute.is_empty else terminal
    zones = atz_sites(airports, surface)
    outside = [zone.difference(cas) for _, _, zone in zones]

    surface_fill(c, mp, unary_union([surface, *outside]))
    cas_band(c, mp, cas)
    if not enroute.is_empty:
        cas_line(c, mp, enroute, AIRWAY_INK, 1.1)
    for t in terminals:
        cas_line(c, mp, t["shape"])
        cas_line(c, mp, t["surface_shape"])
    for zone, free in zip((z for _, _, z in zones), outside, strict=True):
        if free.is_empty:
            continue
        # Beads only where the circle lies in Class G.
        c.saveState()
        clip = cas.buffer(0.5) if not cas.is_empty else None
        if clip is not None:
            outer = zone.buffer(400).difference(clip)
            c.clipPath(_path(c, mp, outer), stroke=0, fillMode=0)
        atz_beads(c, mp, zone)
        c.restoreState()
    for t in terminals:
        name = t["airport"]["name"].upper()
        freq = t["airport"].get("unicom_mhz")
        freq = f"{AG} {com_mhz(freq)}" if freq else None
        for shape, inner, kind, limits, sides in (
            (t["surface_shape"], None, "CTR", CTR_LIMITS, (NORTH,)),
            (t["shape"], t["surface_shape"], "CTA", CTA_LIMITS, (NORTH, SOUTH)),
        ):
            for side in sides:
                point = _label_point(shape, inner, side)
                if point:
                    x, y = mp.point(*point)
                    labels.items.append(
                        AirspaceLabel(x, y, f"{name} {kind}", "E", limits, freq=freq)
                    )
    # ATZs are not lettered on the CAA charts: the aerodrome label carries
    # the A/G frequency.
    return zones


def legend_label(c, x, y, name, cls, limits):
    lb = AirspaceLabel(x, y, name, cls, limits)
    w, h = lb.dimensions()
    lb.paint(c, x, y - h / 2, w, h)
    return w
