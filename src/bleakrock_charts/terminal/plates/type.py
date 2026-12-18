"""Shared lettering and marginal furniture for the kneeboard-size plates.

Every plate keeps its lettering and linework at least MARGIN (0.25 in) inside
the trim. The heading follows the UK AIP AD 2 charts: the AIP page reference
(AD 2.BS-8-1) at the top left, the publisher and effective date at the top
centre, the ICAO chart title below the reference, and the aerodrome and
procedure at the right. The footer repeats the full edition line with the
game build.

Lettering follows the UK AIP: altitudes in feet without commas or primes,
heights in brackets, visibilities in metres and VHF communication
frequencies to three decimals.

Plate bodies sit between BOTTOM (the footer rule) and TOP (the heading rule),
and between L and R.
"""

import re

from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics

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
    """The UK AIP page reference for a chart index: AD 2.BS-8-1.

    The book numbers charts internally in series (10-9 aerodrome chart, 10-3
    departure, 13-1 VOR and 16-1 NDB approach). The printed reference follows
    the UK AIP AD 2 chart order: 2 aerodrome chart, 6 SID, 8 instrument
    approach. A continuation letter becomes the next page number.
    """
    if index.startswith("AD 2."):
        return index
    match = re.fullmatch(r"(\d*)(\d)-(\d+|[39])([A-Z]?)", index)
    if not match:
        return f"AD 2.{ident}-{index}"
    _, family, number, letter = match.groups()
    page = ord(letter) - 63 if letter else 1
    if number == "9" and family == "0":
        return f"AD 2.{ident}-2-{page}"
    if number == "3" and family == "0":
        return f"AD 2.{ident}-6-{page}"
    offset = 0 if family == "3" else 5
    return f"AD 2.{ident}-8-{int(number) + offset}"


CHART_TITLES = {
    "airport": "AERODROME CHART - ICAO",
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


def header(c, a, index, title, edition=None, layout="approach"):
    """UK AIP AD 2 chart heading.

    Left: the AIP page reference over the ICAO chart title and the aerodrome
    elevation. Centre: the publisher, revision and effective date. Right: the
    aerodrome over the procedure (or, for an aerodrome chart, its position).
    """
    edition = edition_of(c, edition, a)
    c.saveState()
    c.setStrokeGray(0.08)
    c.setLineWidth(0.75)
    ident = a["ident"]
    reference = chart_reference(ident, index)
    ink(c, L, 584.5, reference, fit(reference, BOLD, 9.5, 112), BOLD)
    kind = layout if layout in CHART_TITLES else "approach"
    if title and "DEPARTURE" in title.upper() and layout != "airport":
        kind = "departure"
    chart_title = CHART_TITLES[kind]
    ink(c, L, 576.8, chart_title, fit(chart_title, BOLD, 5.6, 150), BOLD)
    elev = feet(a["elevation_m"] / 0.3048)
    ink(c, L, 570.5, f"AD ELEV {elev} FT", 5.6, REGULAR)
    location = a["name"].upper() + f" ({ident})"
    ink(c, R, 584.5, location, fit(location, BOLD, 10, 150), BOLD, "right")
    if layout == "airport":
        under = grid_position(a["x"], a["z"])
        size = 7
        font = REGULAR
    else:
        under = title or ""
        size = fit(under, BOLD, 10.5, 150)
        font = BOLD
    if under:
        ink(c, R, 572, under, size, font, "right")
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
    """Boundary line: disclaimer, the full edition line and the page number.

    The full line (REV, EFF and BUILD together) is what tools/edition.py reads
    back from every page, so it stays in one run of text here even though the
    heading repeats the revision and effective date around the index oval.
    """
    edition = edition_of(c, edition)
    c.saveState()
    c.setStrokeGray(0.12)
    c.setLineWidth(0.45)
    c.line(L, BOTTOM, R, BOTTOM)
    upper, lower = 27.5, 19.5
    draw_mark(c, L, MARGIN, 13)
    ink(c, L + 18, upper, "BLEAKROCK AIP  •  SIMULATION ONLY", 5.6, BOLD)
    copyright_link(c, L + 18, lower, REGULAR, 6, edition)
    middle = L + 128
    ink(c, middle, upper, edition.line(), 5.8)
    ink(c, middle, lower, "Updates", 5.8, BOLD)
    update_link(c, middle + 26, lower, REGULAR, 6)
    ink(c, R - 18, upper, "BEARINGS °GRID", 5.6, REGULAR, "right")
    ink(c, R - 18, lower, "ALT FT AMSL (HGT)", 5.6, REGULAR, "right")
    ink(c, R, 22.5, page, 8, BOLD, "right")
    c.restoreState()
