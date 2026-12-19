"""UK AIP aerodrome chart and aerodrome data sheets, in 396 × 612 PDF points.

The aerodrome chart (AD 2-XX-2-1) is a whole-page plan with its information
boxes laid over it, as on the UK AIP charts. The aerodrome data sheet
(AD 2-XX-2-2) carries the runway characteristics, take-off and alternate
minima and the departure notes; further sheets continue the notes. All
numerics and routing text come from the simulator chart generation inputs.
"""

import re
from collections import defaultdict
from dataclasses import dataclass
from fractions import Fraction

from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth

from bleakrock_charts.terminal.departure import facility_name
from bleakrock_charts.terminal.plates.departure_text import (
    RichBlock,
    climb_text,
    feet_text,
)
from bleakrock_charts.terminal.plates.diagram import _scale_bars, draw_ground
from bleakrock_charts.terminal.plates.type import (
    BOLD,
    BOTTOM,
    REGULAR,
    TOP,
    L,
    R,
    ceiling_vis,
    com,
    feet,
    footer,
    header,
    ink,
    radio_frequency,
    vis_text,
)

WIDTH = R - L
BAND = 13.5
# The second sheet of an airport (10-9A) carries the departure routing and
# obstacle notes. Heading cross-reference, band and bookmark use these words.
CONTINUATION = "TAKE-OFF & OBSTACLE DEPARTURE NOTES"
_vis = vis_text
# Ceiling-visibility pairs quoted from 8260.46 wording ("400-1 3/4") are
# printed in Jeppesen notation ("400-1¾").
CEILING_VIS = re.compile(r"\b(\d{3,5})-(\d+ \d+/\d+|\d+/\d+|\d+(?:\.\d+)?)(?![\d/])")


def _ceiling_vis_text(match):
    vis = match[2]
    if "/" in vis:
        whole, _, frac = vis.rpartition(" ")
        vis = (int(whole) if whole else 0) + Fraction(frac)
    return ceiling_vis(int(match[1]), vis)


def papi_text(papi):
    """Visual glide slope in UK AIP wording: PAPI-L (angle 3.0°).

    A one-sided PAPI takes the L or R suffix; the angle always has one decimal.
    """
    sides = {b["side"] for b in papi.get("banks", [])}
    name = "PAPI" if len(sides) != 1 else f"PAPI-{next(iter(sides))}"
    return f"{name} (angle {papi['nominal_angle_deg']:.1f}°)"


def _units(text):
    """Keep units next to each value on printed IFR instructions."""
    text = CEILING_VIS.sub(_ceiling_vis_text, str(text))
    text = re.sub(r"(\d),(\d{3}) ft\b", r"\1\2 ft", text)
    return text.replace("°G", "°")


def _wrap(text, font, size, width):
    lines = []
    for paragraph in text.split("\n"):
        lines.extend(simpleSplit(paragraph, font, size, width) or [""])
    return lines


def _band(c, x, top, w, title):
    c.setStrokeGray(0.15)
    c.setLineWidth(0.75)
    c.setFillGray(0.94)
    c.rect(x, top - BAND, w, BAND, stroke=1, fill=1)
    ink(c, x + w / 2, top - 9.3, title, 7.4, BOLD, "center")
    return top - BAND


@dataclass
class Table:
    title: str
    widths: tuple
    headings: tuple
    rows: list
    size: float = 7.3

    def row_geometry(self, values, head=False):
        size = 6.2 if head else self.size
        lines = [
            _wrap(str(v), BOLD if head or i == 0 else REGULAR, size, w - 7)
            for i, (v, w) in enumerate(zip(values, self.widths))
        ]
        lead = size + 1.8
        return lines, (max(map(len, lines)) * lead) + 5

    @property
    def height(self):
        return (
            BAND
            + self.row_geometry(self.headings, True)[1]
            + sum(self.row_geometry(r)[1] for r in self.rows)
        )

    def draw(self, c, x, top):
        y = _band(c, x, top, sum(self.widths), self.title)
        for i, row in enumerate([self.headings, *self.rows]):
            head = i == 0
            lines, h = self.row_geometry(row, head)
            size = 6.2 if head else self.size
            left = x
            for col, w in enumerate(self.widths):
                font = BOLD if head or col == 0 else REGULAR
                c.setLineWidth(0.40)
                c.setStrokeGray(0.22)
                c.rect(left, y - h, w, h)
                # Text stays centered vertically, including wrapped column heads.
                block = lines[col]
                for j, line in enumerate(block):
                    py = (
                        y
                        - h / 2
                        + (len(block) - 1) * (size + 1.8) / 2
                        - size * 0.33
                        - j * (size + 1.8)
                    )
                    if stringWidth(line, font, size) > w - 4:
                        raise ValueError(f"Airport table cell overflows: {line!r}")
                    ink(c, left + w / 2, py, line, size, font, "center")
                left += w
            y -= h
        return y


@dataclass
class TextBlock:
    title: str
    body: str

    def lines(self):
        return _wrap(_units(self.body), REGULAR, 7.7, WIDTH - 13)

    @property
    def height(self):
        return 13.2 + 9.6 * len(self.lines()) + 3

    def draw(self, c, y):
        c.setStrokeGray(0.4)
        c.setLineWidth(0.4)
        c.line(L, y, R, y)
        ink(c, L + 4, y - 9.2, self.title, 7.8, BOLD)
        for line in self.lines():
            y -= 9.6
            ink(c, L + 7, y - 8.4, line, 7.7, REGULAR)
        return y - 16.2


def _end_lighting(r, end):
    """Lighting and visual glide slope of one runway end, as one ARI entry."""
    items = []
    if r.get("edge_lights_stock"):
        items.append("RL")
    if end.get("approach_light_fixtures"):
        items.append("ALS")
    p = end.get("papi") or {}
    if p:
        items.append(papi_text(p))
        tch = p.get("pavement_tch_ft", p.get("nominal_tch_ft"))
        if tch is not None:
            items.append("TCH " + feet(tch))
    if items:
        return "  ".join(items)
    # Older cached extracts may have no approach-light inventory.
    return "Unlighted" if "approach_light_fixtures" in end else "—"


def _runway_table(g):
    """UK AIP runway band: designators, lighting, declared distance, surface, width.

    One row per runway: the runway designators, the lighting and visual glide
    slope of each end inline (one line per end when they differ), the declared
    distance in metres, the surface and the width in metres. No runway in the
    game has a displaced threshold, stopway or clearway, so TORA, TODA, ASDA
    and LDA are all the runway length and print once.
    """
    rows = []
    for r in sorted(g["runways"], key=lambda r: r["pair"]):
        ends = sorted(r["ends"], key=lambda e: e["ident"])
        lights = [_end_lighting(r, e) for e in ends]
        if len(set(lights)) == 1:
            idents, lighting = "/".join(e["ident"] for e in ends), lights[0]
        else:
            idents, lighting = "\n".join(e["ident"] for e in ends), "\n".join(lights)
        rows.append(
            (
                idents,
                lighting,
                f"{round(r['length_m'])}",
                r["surface"],
                f"{round(r['width_m'])}",
            )
        )
    return Table(
        "RUNWAY CHARACTERISTICS AND DECLARED DISTANCES",
        (36, 170, 62, 46, 46),
        ("RWY", "Lighting  •  visual glide slope", "TORA/LDA m", "Surface", "WIDTH m"),
        rows,
    )


def _odp_rows(rw, p):
    """One table row per ODP takeoff minimums option (8260.46K §2-1-3).

    The standard 200 ft/NM gradient is never charted as a requirement
    (8260.46K §2-1-5.h(3)(a)); such a runway reads "Standard".
    """
    grad = p["gradient_ft_nm"]
    options = p.get("takeoff_options") or [
        {
            "kind": "standard",
            "gradient_ft_nm": grad if grad > 200 else None,
            "until_ft": p["gradient_until_ft"],
        }
    ]
    rows = []
    for o in options:
        climb = (
            f"\n{climb_text(o['gradient_ft_nm'])}\nto {feet_text(o['until_ft'])}"
            if o["gradient_ft_nm"]
            else ""
        )
        if o["kind"] == "ceiling":
            vis = _vis(o["visibility_sm"])
            rows.append((f"{rw}  DEP{climb}", str(round(o["ceiling_ft"])), vis, vis))
        elif o["kind"] == "der":
            crossing = f"\nCross DER {o['der_crossing_ft']} ft\nabove DER elev"
            rows.append((f"{rw}  DEP{crossing}{climb}", "—", _vis(1), _vis(0.5)))
        else:
            label = f"{rw}  DEP" + (climb or "\nStandard")
            rows.append((label, "—", _vis(1), _vis(0.5)))
    return rows


def _minima(g, apps, deps):
    takeoffs = []
    for p in deps:
        rw = "/".join(sorted(p["runways"]))
        if p["kind"] == "vcoa":
            v = p["vcoa"]
            takeoffs.append(
                (
                    rw + "  VCOA",
                    str(round(v["ceiling_agl_ft"])),
                    _vis(v["visibility_sm"]),
                    _vis(v["visibility_sm"]),
                )
            )
        else:
            takeoffs.extend(_odp_rows(rw, p))
    covered = {r for p in deps for r in p["runways"]}
    missing = "/".join(
        sorted(e["ident"] for e in g["ends"] if e["ident"] not in covered)
    )
    if missing:
        takeoffs.append((missing, "NA", "NA", "NA"))
    takeoff = Table(
        "TAKE-OFF MINIMA",
        (70, 50, 46, 46),
        ("RWY / type", "Ceiling\nft AGL", "1–2 eng\nVIS", ">2 eng\nVIS"),
        takeoffs,
    )
    alternates = []
    for p in apps:
        m = p["minima"]
        # 8260.3G ¶3-4-1.d and 8260.19K ¶8-6-12.b(4): no numeric alternate
        # minimums when neither value exceeds 800-2; the entry is "Standard".
        alternates.append(
            (
                p["title"],
                "Standard"
                if m.get("alternate_standard")
                else ceiling_vis(
                    m["alternate_ceiling_ft"], m["alternate_visibility_sm"]
                ),
            )
        )
    alternate = Table(
        "ALTERNATE PLANNING MINIMA",
        (74, 74),
        ("CAT A\nprocedure", "Ceiling / VIS"),
        alternates,
    )
    return takeoff, alternate


def _nearby_notes(deps):
    """TAKE-OFF OBSTACLE NOTES, one ruled block per runway end.

    8260.46K §2-1-3.a(3): low, close-in and takeoff minimums obstacle notes
    stay separate, each with its bold label (¶2-1-1.l(2)).
    """
    by_end = defaultdict(list)
    for p in deps:
        for s in p.get("obstacle_notes", []):
            match = re.match(r"Rwy (\S+) ", s, re.IGNORECASE)
            ident = match.group(1) if match else ""
            if s not in by_end[ident]:
                by_end[ident].append(s)
    for n, (_, notes) in enumerate(sorted(by_end.items())):
        yield RichBlock("TAKE-OFF OBSTACLE NOTES:" if n == 0 else None, notes, L, R)


def _takeoff_text(deps):
    """Takeoff minimums in the 8260.46K §2-1-3 wording, per runway."""
    rows = {}
    for p in deps:
        rows.update(p.get("takeoff_minimums") or {})
    if rows:
        yield RichBlock(
            "TAKE-OFF MINIMUMS:",
            [f"RWY {rw}: {text}" for rw, text in sorted(rows.items())],
            L,
            R,
        )


def _tuning(nav):
    """The station and frequency that closes a textual departure entry."""
    freq = radio_frequency(nav["frequency"], nav["family"]) + (
        " kHz" if nav["family"] == "NDB" else " MHz"
    )
    return f"{facility_name(nav)} {freq}."


def _routing_notes(a, g, apps, deps):
    """10-9A departure text: take-off minimums, departure procedures, VCOA
    and take-off obstacle notes, the 8260.46K ¶2-1-1.l(2) textual sections.

    A graphic ODP is named in the 8260.46K ¶2-1-2 standard note
    ("RWY 27: USE SMITH DEPARTURE"), with the chart that shows it.
    """
    yield from _takeoff_text(deps)
    procedures, visual = [], []
    for p in deps:
        rw = "/".join(sorted(p["runways"]))
        if p.get("kind") == "vcoa":
            body = " ".join(p["instructions"])
            # Under the VCOA heading the runway label stands alone.
            body = re.sub(r"^VCOA ", "", body)
            visual.append(f"{body} {_tuning(p['join'])}")
        elif p["format"] == "graphic":
            ref = p.get("chart_ref") or p.get("index")
            chart = f" ({ref})" if ref else ""
            procedures.append(f"RWY {rw}: USE {p['title']}{chart}.")
        else:
            body = " ".join(p["instructions"])
            procedures.append(f"RWY {rw}: {body} {_tuning(p['join'])}")
    if procedures:
        yield RichBlock("DEPARTURE PROCEDURE:", procedures, L, R)
    if visual:
        yield RichBlock("VCOA:", visual, L, R)
    yield from _nearby_notes(deps)


def airport_pages(a, g, apps, deps, eligible=None, run_status=None):
    """Return measured page descriptors; the same descriptors drive rendering.

    The first page is the aerodrome chart, a whole-page plan as in the UK AIP.
    The second carries the aerodrome data: runway characteristics, take-off
    and alternate minima, remarks and as many departure notes as fit. Further
    pages continue the notes.
    """
    rw = _runway_table(g)
    takeoff, alt = _minima(g, apps, deps)
    remarks = []
    if apps:
        if g.get("weather_station_stock"):
            remarks.append("Current local QNH required. See airport METAR.")
        if any(p.get("alternate_monitoring") for p in apps):
            remarks.append("Requires facility monitoring and communications.")
        if all(not p.get("minima", {}).get("night", True) for p in apps):
            remarks.insert(0, "Day only.")
    fixed_note = " ".join(remarks)
    footheight = 9 * len(_wrap(fixed_note, REGULAR, 6.9, 140)) + 5 if fixed_note else 0
    available = (
        TOP - BOTTOM - rw.height - max(takeoff.height, alt.height + footheight) - 6
    )
    notes = list(_routing_notes(a, g, apps, deps))
    first = []
    while notes and sum(b.height for b in first) + notes[0].height + BAND <= available:
        first.append(notes.pop(0))
    result = [
        {"kind": "chart"},
        {
            "kind": "data",
            "rw": rw,
            "takeoff": takeoff,
            "alternate": alt,
            "remarks": fixed_note,
            "continuation": bool(notes),
            "blocks": first,
        },
    ]
    while notes:
        room = TOP - BOTTOM - BAND - 6
        blocks = []
        while notes and notes[0].height <= room:
            item = notes.pop(0)
            blocks.append(item)
            room -= item.height
        if not blocks:
            raise ValueError("Airport briefing paragraph exceeds a page")
        result.append({"kind": "notes", "blocks": blocks})
    return result


def _radio_band(c, a, top):
    """The AIP communications table carries the field's usable voice frequency."""
    c.setStrokeGray(0.12)
    c.setLineWidth(0.52)
    c.rect(L, top - 23, WIDTH, 23)
    if not a.get("unicom_mhz"):
        ink(
            c,
            L + WIDTH / 2,
            top - 14,
            "No published communications frequency",
            7.1,
            REGULAR,
            "center",
        )
        return top - 23
    c.setFillGray(0.9)
    c.rect(L, top - 10, WIDTH, 10, fill=1, stroke=1)
    widths = (WIDTH * 0.22, WIDTH * 0.48, WIDTH * 0.30)
    heads = ("SERVICE", "CALLSIGN", "FREQUENCY MHz")
    values = ("A/G", f"{a['name'].upper()} RADIO", com(a["unicom_mhz"]))
    x = L
    for width, head, value in zip(widths, heads, values):
        if x > L:
            c.line(x, top, x, top - 23)
        ink(c, x + width / 2, top - 7.4, head, 6.2, BOLD, "center")
        ink(c, x + width / 2, top - 20, value, 8.4, BOLD, "center")
        x += width
    return top - 23


@dataclass
class Inset:
    """A UK AIP information box on the aerodrome chart: titled rows of cells."""

    widths: tuple
    rows: list  # (cells, style) with style "title", "head" or "body"
    size: float = 6.1
    pitch: float = 9.6

    @property
    def width(self):
        return sum(self.widths)

    @property
    def height(self):
        return self.pitch * len(self.rows)

    def draw(self, c, x, top):
        c.saveState()
        c.setFillGray(1)
        c.setStrokeGray(0)
        c.setLineWidth(0.6)
        c.rect(x, top - self.height, self.width, self.height, fill=1, stroke=1)
        y = top
        for cells, style in self.rows:
            c.setLineWidth(0.35)
            c.line(x, y, x + self.width, y)
            font = BOLD if style in ("title", "head") else REGULAR
            if style == "title":
                ink(c, x + 3, y - self.pitch + 2.9, cells[0], self.size, BOLD)
            else:
                left = x
                for k, (cell, w) in enumerate(zip(cells, self.widths)):
                    if k:
                        c.line(left, y, left, y - self.pitch)
                    cell = str(cell)
                    if style == "head" or k:
                        ink(
                            c,
                            left + w / 2,
                            y - self.pitch + 2.9,
                            cell,
                            self.size,
                            font,
                            "center",
                        )
                    else:
                        ink(c, left + 3, y - self.pitch + 2.9, cell, self.size, font)
                    if stringWidth(cell, font, self.size) > w - 3:
                        raise ValueError(f"Aerodrome chart box overflows: {cell!r}")
                    left += w
            y -= self.pitch
        c.restoreState()


def _obstacles(g):
    ends = g["ends"]
    elevation = min(e["elevation_ft"] for e in ends)
    return elevation, [
        s
        for s in g.get("structures", [])
        if s.get("built_stock")
        and s["kind"] in ("tower", "mast")
        and s["top_ft"] >= elevation + 50
    ]


def _notes_inset(g):
    elevation, obstacles = _obstacles(g)
    rows = [
        (("BEARINGS ARE GRID",), "title"),
        (("ELEVATIONS AND HEIGHTS ARE IN FEET",), "title"),
    ]
    if obstacles:
        top = max(o["top_ft"] for o in obstacles)
        rows += [
            (("ELEVATIONS IN FEET AMSL", feet(top)), "body"),
            (("HEIGHTS IN FEET ABOVE AD", f"({feet(top - elevation)})"), "body"),
        ]
    return Inset((112, 30), rows)


def _surface_inset(g):
    rows = [(("RWY/APRON", "SURFACE", "DIMENSIONS"), "head")]
    for r in sorted(g["runways"], key=lambda r: r["pair"]):
        rows.append(
            (
                (
                    f"RWY {r['pair']}",
                    r["surface"],
                    f"{round(r['length_m'])} x {round(r['width_m'])} m",
                ),
                "body",
            )
        )
    if g.get("surfaces"):
        rows.append((("APRON", "Paved", "-"), "body"))
    return Inset((48, 40, 58), rows)


def _com_inset(a, g):
    rows = [(("COM",), "title")]
    if a.get("unicom_mhz"):
        rows.append(
            (("A/G", com(a["unicom_mhz"]), f"{a['name'].upper()} RADIO"), "body")
        )
    else:
        rows.append((("A/G", "-", "No frequency"), "body"))
    lights = []
    for r in sorted(g["runways"], key=lambda r: r["pair"]):
        for e in sorted(r["ends"], key=lambda e: e["ident"]):
            text = _end_lighting(r, e).replace("  ", ", ")
            text = re.sub(r"\(angle ([\d.]+°)\)", r"\1", text)
            lights.append(((f"RWY {e['ident']}", text, ""), "body"))
    if lights:
        rows.append((("LIGHTING",), "title"))
        rows.extend(lights)
    # Lighting text spans the last two columns.
    return Inset((36, 52, 104), rows)


def _draw_com(c, inset, x, top):
    """COM rows in three columns, lighting rows with a wide second cell."""
    c.saveState()
    c.setFillGray(1)
    c.setStrokeGray(0)
    c.setLineWidth(0.6)
    c.rect(x, top - inset.height, inset.width, inset.height, fill=1, stroke=1)
    y = top
    section = None
    for cells, style in inset.rows:
        c.setLineWidth(0.35)
        c.line(x, y, x + inset.width, y)
        base = y - inset.pitch + 2.9
        if style == "title":
            section = cells[0]
            c.setFillGray(0.9)
            c.rect(x, y - inset.pitch, inset.width, inset.pitch, fill=1, stroke=0)
            ink(c, x + 3, base, cells[0], inset.size, BOLD)
        else:
            w0, w1, w2 = inset.widths
            ink(c, x + 3, base, cells[0], inset.size, REGULAR)
            c.line(x + w0, y, x + w0, y - inset.pitch)
            if section == "COM":
                ink(c, x + w0 + 3, base, cells[1], inset.size, BOLD)
                c.line(x + w0 + w1, y, x + w0 + w1, y - inset.pitch)
                ink(c, x + w0 + w1 + 3, base, cells[2], inset.size, REGULAR)
            else:
                text = cells[1]
                size = inset.size
                while stringWidth(text, REGULAR, size) > w1 + w2 - 5 and size > 4.6:
                    size -= 0.1
                ink(c, x + w0 + 3, base, text, size, REGULAR)
        y -= inset.pitch
    c.restoreState()


def _north_arrow(c, x, y):
    c.saveState()
    c.setFillGray(0)
    c.setStrokeGray(0)
    c.setLineWidth(0.8)
    c.line(x, y, x, y + 22)
    p = c.beginPath()
    p.moveTo(x, y + 30)
    p.lineTo(x - 3.6, y + 18)
    p.lineTo(x, y + 21)
    p.lineTo(x + 3.6, y + 18)
    p.close()
    c.drawPath(p, fill=1, stroke=0)
    ink(c, x, y - 7.5, "N", 7.5, BOLD, "center", color="#000000")
    ink(c, x, y - 14, "GRID", 5.4, REGULAR, "center", color="#000000")
    c.restoreState()


def draw_aerodrome_chart(c, a, g):
    """The whole-page aerodrome plan with its information boxes."""
    notes, surface, comms = _notes_inset(g), _surface_inset(g), _com_inset(a, g)
    gap = 4
    plan = (L, BOTTOM, WIDTH, TOP - BOTTOM)
    boxes = {
        "notes": (L + gap, TOP - gap - notes.height, L + gap + notes.width, TOP - gap),
        "surface": (
            R - gap - surface.width,
            TOP - gap - surface.height,
            R - gap,
            TOP - gap,
        ),
        "com": (
            R - gap - comms.width,
            BOTTOM + gap,
            R - gap,
            BOTTOM + gap + comms.height,
        ),
        "scale": (L + gap, BOTTOM + gap, L + gap + 118, BOTTOM + gap + 24),
        "north": (L + gap, BOTTOM + gap + 28, L + gap + 22, BOTTOM + gap + 72),
    }
    scale = draw_ground(c, plan, a, g, insets=list(boxes.values()))
    notes.draw(c, boxes["notes"][0], boxes["notes"][3])
    surface.draw(c, boxes["surface"][0], boxes["surface"][3])
    _draw_com(c, comms, boxes["com"][0], boxes["com"][3])
    if scale:
        _scale_bars(c, L + gap + 4, BOTTOM + gap + 4, 110, scale)
    _north_arrow(c, L + gap + 11, BOTTOM + gap + 44)
    c.setStrokeGray(0)
    c.setLineWidth(0.75)
    c.rect(*plan)


def draw_airport_page(c, a, g, index, page, chunk):
    c.saveState()
    kind = chunk["kind"]
    if kind == "chart":
        header(c, a, index, "", layout="airport")
        draw_aerodrome_chart(c, a, g)
        footer(c, page)
        c.restoreState()
        return
    header(c, a, index, "AERODROME DATA", layout="data")
    y = TOP
    if kind == "data":
        y = _radio_band(c, a, TOP)
        y = chunk["rw"].draw(c, L, y - 2)
        left = chunk["takeoff"].draw(c, L, y)
        split = sum(chunk["takeoff"].widths)
        right = chunk["alternate"].draw(c, L + split, y)
        if chunk["remarks"]:
            lines = _wrap(chunk["remarks"], REGULAR, 6.9, 140)
            height = 9 * len(lines) + 5
            c.setStrokeGray(0.3)
            c.setLineWidth(0.4)
            c.rect(L + split, right - height, WIDTH - split, height)
            for line in lines:
                ink(c, L + split + 4, right - 8, line, 6.9, REGULAR)
                right -= 9
            right -= 5
        y = min(left, right)
    if chunk["blocks"]:
        y = _band(c, L, y, WIDTH, CONTINUATION)
        for block in chunk["blocks"]:
            y = block.draw(c, y)
    if kind == "data" and chunk["continuation"]:
        ink(c, R - 2, y - 8, f"{CONTINUATION} CONTINUED OVERLEAF", 6.4, BOLD, "right")
        y -= 10
    if y < BOTTOM - 1:
        raise ValueError(f"Airport briefing overflows at {a['name']}, {index}: {y:.1f}")
    footer(c, page)
    c.restoreState()
