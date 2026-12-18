"""Printed marginal panels, legends, coordinate keys and facility indexes."""

from reportlab.pdfbase.pdfmetrics import stringWidth

from bleakrock_charts.branding import ATLAS, copyright_link, draw_mark, update_link
from bleakrock_charts.cartography.drawing import (
    BLUE,
    BROWN,
    GRAY,
    INK,
    MAGENTA,
    WHITE,
    airport_symbol,
    fill,
    landmark_symbol,
    line,
    ndb_symbol,
    stroke,
    text,
    vor_symbol,
)
from bleakrock_charts.cartography.ifr_symbols import (
    FIX_SIZE,
    MEDIUM,
    NDB_NORTH_ARROW,
    airway_sample,
    fix_triangle,
    flag_sample,
    leader_sample,
    makeup_arrow,
    mileage_sample,
    oroca_sample,
    screen_sample,
    tbar_sample,
)
from bleakrock_charts.cartography.sectional_airways import legend_sample
from bleakrock_charts.cartography.terrain import TINTS
from bleakrock_charts.edition import ChartEdition
from bleakrock_charts.enroute.network import FT, NM
from bleakrock_charts.uk import nav_mhz


def chart_edition(data):
    """The sheet's edition; a preview edition of the data's build without one."""
    edition = data.get("edition")
    if edition is None:
        edition = ChartEdition.create(None, None, data.get("build", "UNKNOWN"))
    return edition


# Legend samples draw with the map's own symbol functions and constants.
LEGEND_OBSTRUCTION = {
    "top_elevation_m": 1432 * 0.3048,
    "height_above_base_m": 232 * 0.3048,
}
LEGEND_MEF = 13500


def _hard(site):
    from bleakrock_charts.cartography.aviation_symbols import _runway_shape

    return bool(_runway_shape(site)[0])


def legend_airports(airports):
    """One real field for each airport symbol class the map uses."""
    classes = (
        ("Civil aerodrome, hard runway", True),
        ("Civil aerodrome, unpaved runway", False),
    )
    fields = [a for a in airports if a.get("kind") != "Isolated" and a.get("runways")]
    out = []
    for description, hard in classes:
        site = next(
            (
                a
                for a in sorted(fields, key=lambda a: a["name"])
                if _hard(a) == hard and not a.get("vor")
            ),
            None,
        ) or next((a for a in fields if _hard(a) == hard), None)
        if site:
            out.append((description, site))
    return out


def legend_radio_site(airports):
    """A typical aerodrome with a co-located VOR/DME and NDB."""
    radio = [a for a in airports if a.get("vor") and a.get("ndb") and a.get("runways")]
    if not radio:
        return None
    return sorted(radio, key=lambda a: a["name"])[0]


def legend_rose(c, x, y, r=7.5):
    """Miniature of the sectional rose: ring, 30-degree ticks, zero spoke."""
    import math

    c.saveState()
    stroke(c, BLUE, 0.6)
    c.circle(x, y, r, stroke=1, fill=0)
    for deg in range(0, 360, 30):
        u, v = math.sin(math.radians(deg)), math.cos(math.radians(deg))
        line(c, x + (r - 2) * u, y + (r - 2) * v, x + r * u, y + r * v, BLUE, 0.6)
    line(c, x, y, x, y + r, BLUE, 0.6)
    c.restoreState()


def margin(c, mp, data, kind, fiction, features, scale, high_spot=None):
    from bleakrock_charts.cartography.aviation_symbols import (
        draw_vfr_airport,
        draw_vfr_field_and_radios,
        lighting_code,
        obstruction_rows,
        obstruction_symbol,
    )
    from bleakrock_charts.cartography.sheets import locator, longest_runway
    from bleakrock_charts.cartography.topographic_labels import (
        cultural_symbol,
        draw_mef,
        mef_size,
        mine_symbol,
        spot_symbol,
        village_symbol,
    )
    from bleakrock_charts.cartography.uk_airspace import (
        CTA_LIMITS,
        CTR_LIMITS,
        RAISED_BAND,
        atz_sample,
        band_sample,
        legend_label,
        line_sample,
        surface_sample,
    )

    vfr = kind == "vfr"
    theme = BLUE if vfr else "#254763"
    L, R = 16, mp.left - 18
    y = mp.top + 14

    def caption(s):
        nonlocal y
        y -= 12
        line(c, L, y + 9, R, y + 9, theme, 1)
        text(c, L, y - 4, s.upper(), 9.6, theme, "Helvetica-Bold")
        y -= 16

    def para(s, size=8.25, ink=INK):
        nonlocal y
        words = s.split()
        row = ""
        for w in words:
            cand = (row + " " + w).strip()
            if row and stringWidth(cand, "Helvetica", size) > R - L - 3:
                text(c, L, y, row, size, ink)
                y -= size + 2.1
                row = w
            else:
                row = cand
        if row:
            text(c, L, y, row, size, ink)
            y -= size + 3.5

    def sym(name, draw):
        nonlocal y
        draw(L + 14, y + 2)
        text(c, L + 33, y - 1, name, 8.6)
        y -= 17

    fill(c, theme)
    c.rect(L, y - 3, R - L, 4, fill=1, stroke=0)
    y -= 20
    text(c, L, y, "DEADSTICK   /   BUSH PILOT SIMULATOR", 8.8, theme, "Helvetica-Bold")
    y -= 41
    draw_mark(c, L, y - 4, 32)
    text(c, L + 38, y, "BLEAKROCK", 33, INK, "Helvetica-Bold")
    y -= 20
    text(
        c,
        L,
        y,
        "Aeronautical Chart ICAO" if vfr else "ENR 6  Lower ATS Routes",
        17,
        theme,
        "Helvetica",
    )
    y -= 17
    # Edition identity, one string so PDF text extraction reads it whole.
    text(c, L, y, chart_edition(data).line(), 9, INK, "Helvetica-Bold")
    y -= 10
    caption("Scale and orientation")
    y -= 7
    text(c, L, y, "1 : {:,}".format(scale).replace(",", " "), 18, INK, "Helvetica-Bold")
    text(c, R, y + 3, "AT FULL PRINT SIZE", 7, GRAY, align="right")
    y -= 26
    unit = NM * mp.scale
    for i in range(10):
        fill(c, INK if i % 2 == 0 else WHITE)
        stroke(c, INK, 0.55)
        c.rect(L + i * unit, y, unit, 3.2, fill=1, stroke=1)
    for i in (0, 2, 4, 6, 8, 10):
        text(c, L + i * unit, y + 6, str(i), 7, INK, align="center" if i else "left")
    text(c, L + 10 * unit + 6, y, "NM", 7.5, INK, "Helvetica-Bold")
    y -= 16
    para("Grid north • Edge ticks 1 NM • Elevations and altitudes in feet AMSL")
    para(
        "Transition altitude 18000 ft. Levels at or above it are flight levels.",
        8,
        INK,
    )
    if vfr:
        para(
            "1:250 000, the scale of the CAA large-scale VFR charts. Symbols follow "
            "ICAO Annex 4 and the UK AIP GEN 2.3 legend.",
            8,
            GRAY,
        )
    caption("Aerodromes")
    if vfr:
        for description, site in legend_airports(data["airports"]):
            sym(description, lambda x, y, site=site: draw_vfr_airport(c, x, y, site))
        radio = legend_radio_site(data["airports"])
        if radio:
            sym(
                "Aerodrome with co-located VOR/DME and NDB",
                lambda x, y: draw_vfr_field_and_radios(c, x, y, radio, mp.scale),
            )
    else:
        sample = {"kind": "Major", "runways": [{"heading": 42, "surface": "Paved"}]}
        if any(a.get("published_approach") for a in data["airports"]):
            sym(
                "Aerodrome with an instrument approach",
                lambda x, y: airport_symbol(
                    c, x, y, {**sample, "published_approach": True}, kind
                ),
            )
        sym(
            "Aerodrome without an instrument approach",
            lambda x, y: airport_symbol(c, x, y, sample, kind),
        )

        def data_block(x, y):
            text(c, x, y + 1.5, "NAME", FIX_SIZE, BROWN, MEDIUM, "center")
            text(c, x, y - 5.5, "280 1310G", FIX_SIZE, BROWN, MEDIUM, "center")

        sym("Name  •  elevation, runway", data_block)
        para("Elevation in feet AMSL. Longest runway in metres; G: unpaved surface.")
        sym("Leader to the symbol it labels", lambda x, y: leader_sample(c, x, y))
        caption("Radio navigation aids")
    has_dme = any(s.get("dme_available") for s in data["airports"])
    vor_type = "VOR/DME"
    sym(
        (vor_type if has_dme else "VOR")
        + "   •   MHz"
        + ("   •   DME channel" if vfr and has_dme else ""),
        lambda x, y: vor_symbol(
            c, x, y, BLUE if vfr else INK, 3.8 if vfr else 3.3, dme=has_dme, dot=vfr
        ),
    )
    sym(
        "NDB   •   kHz",
        lambda x, y: ndb_symbol(
            c,
            x,
            y - (0 if vfr else 3),
            BLUE if vfr else BROWN,
            north_arrow=0 if vfr else NDB_NORTH_ARROW * 0.75,
        ),
    )
    if vfr and any(s.get("vor") for s in data["airports"]):
        sym("Compass rose  •  grid north", lambda x, y: legend_rose(c, x, y))
    if vfr:

        def tower(x, y):
            obstruction_symbol(c, x - 4, y - 3)
            for (s, size, ink, font), dy in zip(
                obstruction_rows(LEGEND_OBSTRUCTION), (2.2, -4.6)
            ):
                text(c, x - 1, y + dy, s, size - 1.5, ink, font)

        sym("Obstacle 300 ft AGL or more  •  AMSL (AGL)", tower)
        sym(
            "Marine light (lighthouse)",
            lambda x, y: landmark_symbol(c, x, y, "Lighthouse"),
        )
        sym(
            "Lookout tower  •  base elevation",
            lambda x, y: landmark_symbol(c, x, y, "Fire tower"),
        )

        def mef(x, y):
            w, _ = mef_size(LEGEND_MEF)
            draw_mef(c, x - w / 2, y - 7, LEGEND_MEF)

        y -= 6
        sym(f"Maximum Elevation Figure (MEF)  •  {LEGEND_MEF} ft", mef)
        para(
            "MEF in thousands and hundreds of feet AMSL, one per 10 NM grid square: "
            "highest terrain + 300 ft, or obstacle + 100 ft, rounded up to 100 ft. "
            "None where terrain is unmeasured.",
            8,
        )
        y -= 3
        para(
            "Aerodrome labels: name (identifier), elevation in feet AMSL and the "
            "Air/Ground (A/G) frequency. Runways, lighting and fuel are in the index."
        )
    else:
        para(
            "Navaid boxes: name, frequency, identifier and DME channel (CH92X). "
            "North arrows point to grid north."
        )
    if vfr:
        caption("Elevation tints  /  feet AMSL")
        w = (R - L) / len(TINTS)
        for i, (level, color) in enumerate(TINTS):
            fill(c, color)
            c.rect(L + i * w, y - 2, w, 11, stroke=0, fill=1)
            text(c, L + i * w + 1, y - 13, f"{level}", 6.8, INK)
        y -= 30
        para("Contour interval 500 ft where surveyed.")
        if data.get("checkpoints"):
            from bleakrock_charts.cartography.checkpoints import caption as vp_caption
            from bleakrock_charts.cartography.checkpoints import vrp_mark

            y -= 8
            vrp_mark(c, L + 6, y + 1)
            line(c, L + 8.4, y + 1, L + 13, y + 1, BLUE, 0.5)
            vp_caption(c, L + 27, y - 5, "VILLAGE", "VPXYZ")
            text(c, L + 48, y - 1, "Visual reference point (VRP)", 8.2)
            y -= 16
        for name, draw in (
            ("Spot elevation", lambda x, y: spot_symbol(c, x, y)),
            ("Highest measured terrain", lambda x, y: spot_symbol(c, x, y, True)),
            ("Village or town", lambda x, y: village_symbol(c, x, y)),
            ("Mine", lambda x, y: mine_symbol(c, x, y)),
            ("Other cultural site", lambda x, y: cultural_symbol(c, x, y)),
        ):
            draw(L + 14, y + 2.5)
            text(c, L + 33, y, name, 8.2)
            y -= 13
        y -= 3
        if high_spot:
            height = high_spot["elevation_ft"]
            x, z = high_spot["x"] / NM, high_spot["z"] / NM
            text(c, L, y, "HIGHEST MEASURED TERRAIN", 8, INK, "Helvetica-Bold")
            text(
                c,
                R,
                y,
                f"{height} FT AMSL",
                8.5,
                INK,
                "Helvetica-BoldOblique",
                "right",
            )
            y -= 12
            para(
                f"Grid {abs(x):.2f} NM {'E' if x >= 0 else 'W'}, {abs(z):.2f} NM {'N' if z >= 0 else 'S'}.",
                8.1,
            )
    if fiction and vfr:
        caption("Airspace")
        band_sample(c, L + 2, y + 5, 27, RAISED_BAND)
        text(c, L + 33, y, "Class E  •  band marks the limit of CAS", 8.6)
        y -= 17
        line_sample(c, L + 2, y + 3, 27)
        text(c, L + 33, y, "Level change within CAS (no band)", 8.6)
        y -= 17
        surface_sample(c, L + 2, y + 5, 27)
        text(c, L + 33, y, "CAS or ATZ with SFC lower limit", 8.6)
        y -= 17
        atz_sample(c, L + 2, y + 3, 27)
        text(c, L + 33, y, "Aerodrome traffic zone (ATZ)", 8.6, MAGENTA)
        y -= 18
        y -= 2
        legend_label(c, L + 2, y + 2, "BEGGS CTR", "E", CTR_LIMITS)
        text(c, L + 84, y, "Name, class, vertical limits", 8.2)
        y -= 21
        legend_label(c, L + 2, y + 2, "BEGGS CTA", "E", CTA_LIMITS)
        y -= 21
        legend_sample(c, L + 36, y + 2)
        text(c, L + 84, y, "ATS route designator", 8.2)
        y -= 21
        para(
            "Class G outside controlled airspace, not lettered. Class C from FL195. "
            "ATZ: 2 NM radius (2.5 NM if the runway exceeds 1850 m), SFC-2000 ft "
            "above aerodrome level; not shown when wholly within CAS. AGL bases follow the "
            "terrain, which rises above 22000 ft.",
            8,
        )
    if fiction and not vfr:
        caption("ATS routes and significant points")
        sym(
            "VOR route (W)  •  outbound radial",
            lambda x, y: airway_sample(c, x, y, True, "W12"),
        )
        sym(
            "NDB route (A, B, G, R)  •  track to NDB",
            lambda x, y: airway_sample(c, x, y, False, "A7"),
        )
        sym("Total NM between navaids", lambda x, y: mileage_sample(c, x, y))
        sym("Significant point  •  on request", lambda x, y: fix_triangle(c, x, y))
        sym(
            "First DME fix from station",
            lambda x, y: makeup_arrow(c, x + 5, y, 1, 0, {"dme": True}, False),
        )
        sym(
            "Subsequent fix  •  DME from station",
            lambda x, y: makeup_arrow(
                c, x + 10, y + 4, 1, 0, {"dme": True, "nm": 39}, True
            ),
        )
        sym("Change of minimum level", lambda x, y: tbar_sample(c, x, y))
        sym("MCA or MTA at a point or navaid", lambda x, y: flag_sample(c, x, y))
        para(
            "MEA and *MOCA appear above the designator: altitude in feet AMSL below "
            "18000 ft, otherwise a flight level. Boxed NM span navaids; plain NM "
            "span significant points."
        )
        para(
            "MCA: route, level, direction of flight (W11 8700N). MTA: inbound "
            "route and direction to outbound route and direction, level "
            "(W11 S to W15 NE 9600). Directions are grid. Restricted transfers "
            "are listed in the airway register."
        )
        caption("Airspace")
        sym(
            "CTA (solid) and CTR (dashed), Class E",
            lambda x, y: screen_sample(c, x, y, False),
        )
        para(
            "ATS routes are Class E airways from 1200 ft AGL to FL195; CTAs from "
            "700 ft AGL. Class G elsewhere below FL195, not shaded. Class C from "
            "FL195. Transition altitude 18000 ft."
        )
        y -= 4
        sym(
            "Area minimum altitude (AMA)",
            lambda x, y: oroca_sample(c, x, y),
        )
        para(
            "AMA 12500 ft: highest terrain + 300 ft or obstacle within 4 NM "
            "of the 10 NM grid square, + 2000 ft (mountainous area), rounded up to "
            "100 ft. Not assessed for radio reception. None where terrain is "
            "unmeasured.",
            8,
        )
    facilities = sorted(
        (a for a in data["airports"] if a["kind"] != "Isolated"),
        key=lambda a: a["name"],
    )
    caption("Aerodrome index" if vfr else "Navaid index")
    headings = (
        ["AERODROME", "ELEV FT", "RWY M", "LGT", "FUEL", "GRID"]
        if vfr
        else ["STATION", "ID", "VOR MHz", "NDB kHz", "GRID"]
    )
    xs = (
        [L, L + 118, L + 156, L + 182, L + 211, R]
        if vfr
        else [L, L + 102, L + 160, L + 207, R]
    )
    for i, (x, s) in enumerate(zip(xs, headings)):
        text(c, x, y, s, 7, theme, "Helvetica-Bold", "left" if i == 0 else "right")
    y -= 5
    line(c, L, y, R, y, "#98a5a6", 0.55)
    row_step = 11.7 if vfr else 10.2
    for j, a in enumerate(facilities):
        y -= row_step
        rw = longest_runway(a)
        cols = (
            [
                a["name"],
                f"{a['elevation_m'] * FT:.0f}",
                f"{rw['length_m']:.0f}" if rw else "—",
                lighting_code(a),
                "AVGAS" if a.get("fuel_stock") else "—",
            ]
            if vfr
            else [
                a["name"],
                a["ident"],
                nav_mhz(a["vor"]) if a["vor"] else "—",
                str(a["ndb"] or "—"),
            ]
        )
        cols.append(locator(mp, a["x"], a["z"]))
        if j % 2 == 1:
            fill(c, "#f3f4ef")
            c.rect(L, y - 2, R - L, row_step - 0.1, stroke=0, fill=1)
        for i, (x, s) in enumerate(zip(xs, cols)):
            text(
                c,
                x,
                y,
                s,
                8.4 if i < 3 or not vfr else 7.2,
                INK,
                "Helvetica-Bold" if i == 0 and a["kind"] == "Major" else "Helvetica",
                "left" if i == 0 else "right",
            )
    y -= 12
    if vfr and features:
        caption("Geographic name index")
        col_w = (R - L) / 2
        shown = sorted(features, key=lambda f: f["name"])
        count = (len(shown) + 1) // 2
        for j, f in enumerate(shown):
            xx = L + (j // count) * col_w
            yy = y - (j % count) * 12
            s = f["name"]
            size = min(
                8.25, 8.25 * (col_w - 23) / max(1, stringWidth(s, "Helvetica", 8.25))
            )
            text(c, xx, yy, s, size)
            text(
                c,
                xx + col_w - 6,
                yy,
                locator(mp, f["x"], f["z"]),
                7.4,
                GRAY,
                align="right",
            )
        y -= count * 12 + 4
    if fiction:
        y -= 5
        para(
            "Controlled airspace, ATZs and ATS routes are fictional."
            if vfr
            else "Airways and minimum altitudes are fictional.",
            8,
            GRAY,
        )
    line(c, L, mp.bottom + 9, R, mp.bottom + 9, theme, 1)
    text(
        c,
        L,
        mp.bottom - 4,
        "BLEAKROCK     /     " + ("ICAO 1:250 000" if vfr else "ENR 6 LOWER"),
        8,
        theme,
        "Helvetica-Bold",
    )
    text(c, R, mp.bottom - 4, "SIMULATION ONLY", 8, theme, align="right")
    credit_y = mp.bottom - 16
    copyright_link(c, L, credit_y, "Helvetica", 8, chart_edition(data))
    url_x = R - stringWidth(ATLAS, "Helvetica", 7.5)
    text(c, url_x - 4, credit_y, "Updates", 7.5, INK, "Helvetica-Bold", "right")
    update_link(c, url_x, credit_y, "Helvetica", 7.5)
    if y < mp.bottom + 15:
        raise ValueError(
            f"Marginal content exceeds the {kind.upper()} sheet height by {mp.bottom + 15 - y:.0f} points."
        )
