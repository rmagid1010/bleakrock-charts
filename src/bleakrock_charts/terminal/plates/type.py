"""Shared lettering and marginal furniture for the kneeboard-size plates.

Every plate keeps its lettering and linework at least MARGIN (0.25 in) inside
the trim. The heading follows the UK AIP AD 2 charts: the ICAO chart title
at the top left, the publisher and effective date at the top centre, and the
aerodrome and procedure at the right. The footer carries the AERO INFO DATE
at the left, the full edition line with the game build in the middle and the
AIP page reference (AD 2-BS-8-1) at the bottom right.

Lettering follows the UK AIP: altitudes in feet without commas or primes,
heights in brackets, visibilities in metres and VHF communication
frequencies to three decimals.

Plate bodies sit between BOTTOM (the footer rule) and TOP (the heading rule),
and between L and R.
"""

import re

from reportlab.lib.colors import HexColor, toColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen.canvas import Canvas

from bleakrock_charts.branding import copyright_link, draw_mark, update_link
from bleakrock_charts.edition import ChartEdition
from bleakrock_charts.fonts import register_faces
from bleakrock_charts.uk import com_mhz, nav_mhz, visibility_m
from bleakrock_charts.uk import khz as _khz

# Plates print VHF navigation frequencies to two decimals (114.50).
mhz = nav_mhz

W, H = 396, 612
MARGIN = 18  # 0.25 in from the trim to any lettering or linework
L, R = MARGIN, W - MARGIN
TOP = 568.5  # heading rule; plate bodies start below it
BOTTOM = 33  # two rows of marginal information above the quarter-inch trim
REGULAR, BOLD, ITALIC, BOLD_ITALIC = (
    "BleakrockTerminal-" + face for face in ("Regular", "Bold", "Italic", "BoldItalic")
)
register_faces(REGULAR, BOLD, ITALIC, BOLD_ITALIC)

PREVIEW = ChartEdition(None, None, "unknown")

# UK AIP AD 2 charts are printed in one blue-violet navy. The plates are drawn
# in black and greys; NavyCanvas prints every neutral tone as navy, lightened
# towards white in proportion to its grey level, so 0.94 grey becomes a pale
# blue table screen. Colours (water, magenta speed limits) are unchanged.
NAVY = "#25348a"
_NAVY_RGB = tuple(v / 255 for v in bytes.fromhex(NAVY[1:]))


def navy_tone(gray):
    """The navy equivalent of a grey level: 0 is navy, 1 is white."""
    gray = min(1.0, max(0.0, float(gray)))
    return tuple(n + (1 - n) * gray for n in _NAVY_RGB)


def _neutral(r, g, b):
    return max(r, g, b) - min(r, g, b) < 0.012


class NavyCanvas(Canvas):
    """A canvas that prints black, greys and neutral colours in AIP navy.

    Every ReportLab colour setter (RGB, hex, named) ends in setFillColor or
    setStrokeColor, so these two carry the mapping; the grey setters, which
    bypass them, are routed through them.
    """

    def init_graphics_state(self):
        # Each page's preamble then starts in navy instead of black.
        super().init_graphics_state()
        self._fillColorObj = self._strokeColorObj = _NAVY_RGB

    def setFillColor(self, color, alpha=None):
        super().setFillColor(_navy(color), alpha=alpha)

    def setStrokeColor(self, color, alpha=None):
        super().setStrokeColor(_navy(color), alpha=alpha)

    # ReportLab writes grey levels straight to the page, past setFillColor.
    def setFillGray(self, gray, alpha=None):
        self.setFillColor((gray, gray, gray), alpha=alpha)

    def setStrokeGray(self, gray, alpha=None):
        self.setStrokeColor((gray, gray, gray), alpha=alpha)


def _navy(color):
    rgb = _rgb_of(color)
    if rgb is None or not _neutral(*rgb):
        return color
    return navy_tone(sum(rgb) / 3)


def _rgb_of(color):
    if isinstance(color, (tuple, list)) and len(color) == 3:
        return tuple(float(v) for v in color)
    if isinstance(color, (int, float)):
        return (float(color),) * 3
    try:
        c = toColor(color)
    except (ValueError, TypeError):
        return None
    if type(c).__name__ != "Color":
        return None
    return c.red, c.green, c.blue


def ink(c, x, y, s, size=8, font=REGULAR, align="left", color="#151515"):
    c.setFillColor(HexColor(color) if isinstance(color, str) else color)
    c.setFont(font, size)
    draw = {
        "left": c.drawString,
        "center": c.drawCentredString,
        "right": c.drawRightString,
    }
    draw[align](x, y, str(s))


def radio_frequency(value, family):
    """The tuning figure for a navaid: whole kHz for an NDB, MHz otherwise."""
    return _khz(value) if family == "NDB" else mhz(value)


def com(value):
    """A VHF communication frequency, UK AIP style: 122.800."""
    return com_mhz(value)


def feet(n):
    """An altitude in feet, UK AIP style: 4994 (no comma, no prime)."""
    return f"{round(n)}"


def vis_text(sm):
    """A design visibility in statute miles as the UK metric figure: 1600 m."""
    return visibility_m(sm)


def ceiling_vis(ceiling_ft, vis_sm):
    """Cloud ceiling and visibility: "800 ft / 3200 m", or the visibility alone."""
    if ceiling_ft is None:
        return vis_text(vis_sm)
    return f"{round(ceiling_ft)} ft / {vis_text(vis_sm)}"


def chart_reference(ident, index):
    """The UK AIP page reference for a chart index: AD 2-BS-8-1.

    The book numbers charts internally in series (10-9 aerodrome chart, 10-3
    departure, 13-1 VOR and 16-1 NDB approach). The printed reference follows
    the UK AIP AD 2 chart order: 2 aerodrome chart, 6 SID, 8 instrument
    approach. A continuation letter becomes the next page number.
    """
    if index.startswith(("AD 2-", "AD 2.")):
        return "AD 2-" + index[5:]
    match = re.fullmatch(r"(\d*)(\d)-(\d+|[39])([A-Z]?)", index)
    if not match:
        return f"AD 2-{ident}-{index}"
    _, family, number, letter = match.groups()
    page = ord(letter) - 63 if letter else 1
    if number == "9" and family == "0":
        return f"AD 2-{ident}-2-{page}"
    if number == "3" and family == "0":
        return f"AD 2-{ident}-6-{page}"
    offset = 0 if family == "3" else 5
    return f"AD 2-{ident}-8-{int(number) + offset}"


CHART_TITLES = {
    "airport": "AERODROME CHART - ICAO",
    "data": "AERODROME DATA",
    "approach": "INSTRUMENT APPROACH CHART - ICAO",
    "departure": "STANDARD DEPARTURE CHART - INSTRUMENT (SID) - ICAO",
}


def grid_position(x_m, z_m):
    """The game-grid equivalent of a latitude and longitude: N2.41 W11.07.

    Kilometres north (or south) and east (or west) of the simulator origin,
    to the nearest 10 m, northing first as the AIP prints latitude first.
    """
    ns = ("N" if z_m >= 0 else "S") + f"{abs(z_m) / 1000:.2f}"
    ew = ("E" if x_m >= 0 else "W") + f"{abs(x_m) / 1000:.2f}"
    return f"{ns} {ew}"


def edition_of(c, edition=None, a=None):
    """The edition for a plate: explicit, then the book's, then a preview."""
    return (
        edition
        or getattr(c, "chart_edition", None)
        or (a or {}).get("edition")
        or PREVIEW
    )


def effective_text(edition):
    """The UK AIP effective date: WEF 15 DEC 26."""
    if not edition.effective:
        return "NOT FOR RELEASE"
    day, month, year = edition.date_text().split()
    return f"WEF {int(day):02d} {month.upper()} {year}"


def revision_text(edition):
    return edition.revision_text()


def fit(text, font, size, width):
    """The largest size up to `size` at which `text` fits in `width`."""
    return min(size, width / max(1e-6, pdfmetrics.stringWidth(text, font, 1)))


def aero_info_text(edition):
    """The UK AIP AERO INFO DATE line: AERO INFO DATE 18 DEC 26."""
    if not edition.effective:
        return "AERO INFO DATE  PREVIEW"
    day, month, year = edition.date_text().split()
    return f"AERO INFO DATE {int(day):02d} {month.upper()} {year}"


def header(c, a, index, title, edition=None, layout="approach"):
    """UK AIP AD 2 chart heading.

    Left: the ICAO chart title over the aerodrome elevation. Centre: the
    publisher, revision and effective date. Right: the aerodrome over the
    procedure (or, for an aerodrome chart, its position). The page reference
    goes to the footer, as on the AIP charts.
    """
    edition = edition_of(c, edition, a)
    c.saveState()
    c.setStrokeGray(0.08)
    c.setLineWidth(0.75)
    ident = a["ident"]
    c.plate_reference = chart_reference(ident, index)
    kind = layout if layout in CHART_TITLES else "approach"
    if title and "DEPARTURE" in title.upper() and layout != "airport":
        kind = "departure"
    chart_title = CHART_TITLES[kind]
    ink(c, L, 583, chart_title, fit(chart_title, BOLD, 9, 128), BOLD)
    elev = feet(a["elevation_m"] / 0.3048)
    ink(c, L, 570.5, f"AD ELEV {elev} FT", 5.6, REGULAR)
    location = a["name"].upper()
    ink(c, R, 584.5, location, fit(location, BOLD, 12, 140), BOLD, "right")
    if layout in ("airport", "data"):
        under = f"{ident}   {grid_position(a['x'], a['z'])}"
        size = 7.5
        font = BOLD
    else:
        under = title or ""
        size = fit(under, BOLD, 9.5, 140)
        font = BOLD
    if under:
        ink(c, R, 573, under, size, font, "right")
    cx = W / 2
    ink(c, cx, 586.5, "BLEAKROCK AIP", 6, BOLD, "center")
    ink(c, cx, 579.5, revision_text(edition), 5.6, BOLD, "center")
    eff = effective_text(edition)
    width = pdfmetrics.stringWidth(eff, BOLD, 5.6)
    c.setFillGray(0.08)
    c.rect(cx - width / 2 - 2, 571.3, width + 4, 7.2, stroke=0, fill=1)
    ink(c, cx, 573, eff, 5.6, BOLD, "center", color="#ffffff")
    c.setLineWidth(1.1)
    c.line(L, TOP, R, TOP)
    c.restoreState()


def footer(c, page, edition=None):
    """UK AIP chart foot: AERO INFO DATE, the edition line, the page reference.

    The full line (REV, EFF and BUILD together) is what tools/edition.py reads
    back from every page, so it stays in one run of text. The AIP page
    reference set by the heading prints large at the bottom right, with the
    book page number below it.
    """
    edition = edition_of(c, edition)
    reference = getattr(c, "plate_reference", None)
    c.plate_reference = None
    c.saveState()
    c.setStrokeGray(0.12)
    c.setLineWidth(0.45)
    c.line(L, BOTTOM, R, BOTTOM)
    upper, lower = 27.5, 19.5
    ink(c, L, upper, aero_info_text(edition), 5.8, BOLD)
    ink(c, L, lower, "BLEAKROCK AIP  •  SIMULATION ONLY", 5.2, REGULAR)
    draw_mark(c, L + 96, MARGIN, 11)
    middle = L + 112
    ink(c, middle, upper, edition.line(), 5.6)
    copyright_link(c, middle, lower, REGULAR, 5.6, edition)
    ink(c, middle + 62, lower, "Updates", 5.6, BOLD)
    update_link(c, middle + 84, lower, REGULAR, 5.6)
    if reference:
        ink(c, R, upper - 1, reference, fit(reference, BOLD, 9, 72), BOLD, "right")
        ink(c, R, lower, f"PAGE {page}", 5.2, REGULAR, "right")
    else:
        ink(c, R, 22.5, page, 8, BOLD, "right")
    c.restoreState()
