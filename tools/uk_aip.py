"""Generate a UK-style AIP (GEN, ENR and AD parts) as static HTML pages.

The layout follows the UK Integrated Aeronautical Information Package: a
contents tree, numbered sections (GEN 2.1, ENR 3.1, AD 2.12 ...) and the
standard AD 2 aerodrome subsections. All content is generated from the
planner's navigation data, so it always matches the charts it is built with.
"""

import math
from html import escape
from pathlib import Path

NM = 1852.0
FT = 0.3048

GEN = [
    ("gen-0-1", "GEN 0.1", "Preface"),
    ("gen-0-6", "GEN 0.6", "Table of contents to Part 1"),
    ("gen-2-1", "GEN 2.1", "Measuring system, aircraft markings, holidays"),
    ("gen-2-2", "GEN 2.2", "Abbreviations used in AIS publications"),
    ("gen-3-2", "GEN 3.2", "Aeronautical charts"),
    ("gen-3-4", "GEN 3.4", "Communication services"),
]
ENR = [
    ("enr-0-1", "ENR 0.1", "Table of contents to Part 2"),
    ("enr-1-7", "ENR 1.7", "Altimeter setting procedures"),
    ("enr-2-1", "ENR 2.1", "FIR, CTA and CTR"),
    ("enr-3-1", "ENR 3.1", "Lower ATS routes"),
    ("enr-4-1", "ENR 4.1", "Radio navigation aids – en-route"),
    ("enr-4-4", "ENR 4.4", "Name-code designators for significant points"),
    ("enr-6", "ENR 6", "En-route charts"),
]
# The eAIP contents tree: chapters, each a list of the sections above.
CHAPTERS = {
    "GEN": [
        ("GEN 0", "", ["gen-0-1", "gen-0-6"]),
        ("GEN 2", "TABLES AND CODES", ["gen-2-1", "gen-2-2"]),
        ("GEN 3", "SERVICES", ["gen-3-2", "gen-3-4"]),
    ],
    "ENR": [
        ("ENR 0", "", ["enr-0-1"]),
        ("ENR 1", "GENERAL RULES AND PROCEDURES", ["enr-1-7"]),
        ("ENR 2", "AIR TRAFFIC SERVICES AIRSPACE", ["enr-2-1"]),
        ("ENR 3", "ATS ROUTES", ["enr-3-1"]),
        ("ENR 4", "RADIO NAVIGATION AIDS/SYSTEMS", ["enr-4-1", "enr-4-4"]),
        ("ENR 6", "EN-ROUTE CHARTS", None),
    ],
}
# Each part's heading opens its table of contents.
PARTS = {
    "GEN": ("gen-0-6", "PART 1 - GENERAL (GEN)", "GEN 0.6", 1),
    "ENR": ("enr-0-1", "PART 2 - EN-ROUTE (ENR)", "ENR 0.1", 2),
    "AD": ("ad-0-1", "PART 3 - AERODROMES (AD)", "AD 0.1", 3),
}
# AD 2 subsections published for every aerodrome.
AD2_SECTIONS = [
    (1, "Aerodrome location indicator and name"),
    (2, "Aerodrome geographical and administrative data"),
    (3, "Operational hours"),
    (4, "Handling services and facilities"),
    (12, "Runway physical characteristics"),
    (13, "Declared distances"),
    (14, "Approach and runway lighting"),
    (17, "Air traffic services airspace"),
    (18, "ATS communication facilities"),
    (19, "Radio navigation and landing aids"),
    (20, "Local aerodrome regulations"),
    (22, "Flight procedures"),
    (24, "Charts related to an aerodrome"),
]
# Pages reached from the tabs and links of the contents frame.
EXTRA = {
    "amdt": ("AMDT", "Amendments"),
    "sups": ("SUP", "AIP Supplements"),
    "aics": ("AIC", "Aeronautical Information Circulars"),
    "history": ("HISTORY", "Issue history"),
    "help": ("HELP", "Using this eAIP"),
}
HERE, ON = ' class="here"', ' class="on"'
TABS = [("index", "AIP"), ("amdt", "AMDT"), ("sups", "SUPs"), ("aics", "AICs")]

ABBREVIATIONS = [
    ("AAL", "Above aerodrome level"),
    ("A/G", "Air/Ground communication service"),
    ("AGL", "Above ground level"),
    ("AMA", "Area minimum altitude"),
    ("AMSL", "Above mean sea level"),
    ("ARP", "Aerodrome reference point"),
    ("ATZ", "Aerodrome traffic zone"),
    ("AVGAS", "Aviation gasoline"),
    ("CH", "Channel (DME)"),
    ("CTA", "Control area"),
    ("CTR", "Control zone"),
    ("DME", "Distance measuring equipment"),
    ("ELEV", "Elevation"),
    ("FIR", "Flight information region"),
    ("FL", "Flight level"),
    ("GRID", "Grid north (the simulator compass)"),
    ("LDA", "Landing distance available"),
    ("MCA", "Minimum crossing altitude"),
    ("MEA", "Minimum en-route altitude"),
    ("MEF", "Maximum elevation figure"),
    ("MOCA", "Minimum obstacle clearance altitude"),
    ("MSA", "Minimum sector altitude"),
    ("MTA", "Minimum turning altitude"),
    ("NDB", "Non-directional radio beacon"),
    ("OCA (OCH)", "Obstacle clearance altitude (height)"),
    ("QNH", "Altimeter sub-scale setting to obtain elevation when on the ground"),
    ("SFC", "Surface"),
    ("SID", "Standard instrument departure"),
    ("TORA", "Take-off run available"),
    ("VOR", "VHF omnidirectional radio range"),
    ("VRP", "Visual reference point"),
]


def grid(x, y, bounds):
    """Normalised chart position to the grid reference used on the charts."""
    west, south, east, north = bounds
    wx = west + x * (east - west)
    wz = north - y * (north - south)
    return f"{'N' if wz >= 0 else 'S'}{abs(wz) / 1000:.2f} {'E' if wx >= 0 else 'W'}{abs(wx) / 1000:.2f}"


def world(x, y, bounds):
    west, south, east, north = bounds
    return west + x * (east - west), north - y * (north - south)


def table(headings, rows, cls=""):
    head = "".join(f"<th>{escape(str(h))}</th>" for h in headings)
    body = "".join(
        "<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows
    )
    return f'<table class="aip {cls}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>'


def e(value):
    return escape("" if value is None else str(value))


def level(ft):
    if ft is None:
        return "—"
    return f"FL{math.ceil(ft / 1000) * 10:03d}" if ft >= 18000 else f"{ft}"


class Site:
    def __init__(self, out, data, meta):
        self.out = Path(out)
        self.data = data
        self.meta = meta
        self.bounds = data["world_bounds_m"]
        self.aerodromes = sorted(data["aerodromes"], key=lambda a: a["name"])

    def nav(self, current):
        """The left-hand contents frame of the eAIP."""
        sections = {slug: (code, title) for slug, code, title in GEN + ENR}

        def leaf(href, text, here=False):
            return f'<li class="leaf"><a href="{href}"{HERE if here else ""}>{text}</a></li>'

        def branch(label, children, open_=False):
            return (
                f"<li><details{' open' if open_ else ''}><summary>{label}</summary>"
                f"<ul>{''.join(children)}</ul></details></li>"
            )

        def chapters(part):
            out = []
            for code, title, slugs in CHAPTERS[part]:
                label = e(f"{code} {title}".strip())
                if slugs is None:
                    slug = code.lower().replace(" ", "-")
                    out.append(leaf(f"{slug}.html", label, slug == current))
                    continue
                kids = [
                    leaf(
                        f"{slug}.html",
                        e(f"{sections[slug][0]} {sections[slug][1].upper()}"),
                        slug == current,
                    )
                    for slug in slugs
                ]
                out.append(branch(label, kids, current in slugs))
            return out

        aerodromes = []
        for a in self.aerodromes:
            slug = f"ad-2-{a['ident'].lower()}"
            kids = [
                leaf(
                    f"{slug}.html#ad2-{n}",
                    e(f"{a['ident']} AD 2.{n} {title.upper()}"),
                )
                for n, title in AD2_SECTIONS
            ]
            aerodromes.append(
                branch(
                    f'<a href="{slug}.html"{HERE if slug == current else ""}>{e(a["ident"])} {e(a["name"].upper())}</a>',
                    kids,
                    slug == current,
                )
            )
        ad = [
            branch(
                "AD 0",
                [
                    leaf(
                        "ad-0-1.html",
                        "AD 0.1 TABLE OF CONTENTS TO PART 3",
                        current == "ad-0-1",
                    )
                ],
                current == "ad-0-1",
            ),
            branch(
                "AD 1 AERODROMES/HELIPORTS - INTRODUCTION",
                [
                    leaf(
                        "ad-1-3.html", "AD 1.3 INDEX TO AERODROMES", current == "ad-1-3"
                    )
                ],
                current == "ad-1-3",
            ),
            branch("AD 2 AERODROMES", aerodromes, current.startswith("ad-2-")),
        ]

        def part(key, items, open_=True):
            slug, title = PARTS[key][:2]
            return (
                f'<details class="part"{" open" if open_ else ""}><summary>'
                f'<a href="{slug}.html"{HERE if slug == current else ""}>{title}</a></summary>'
                f'<ul class="chapters">{"".join(items)}</ul></details>'
            )

        m = self.meta
        tabs = "".join(
            f'<a href="{slug}.html"{ON if slug == current or (slug == "index" and current not in dict(TABS)) else ""}>{label}</a>'
            for slug, label in TABS
        )
        effective = (
            "PREVIEW – NOT FOR RELEASE"
            if self.data.get("preview")
            else f"Effective {e(m.get('effective_text') or m['effective'])}"
        )
        return f"""<aside class="frame" aria-label="AIP contents">
<div class="frame-head">
  <a class="wordmark" href="index.html"><img src="../icon.svg" alt=""> BLEAKROCK</a>
  <div class="package"><b>eAIS Package Bleakrock</b><span>See <a href="index.html">cover page</a> for details.</span></div>
</div>
<div class="frame-links">
  <a href="history.html">History</a><a href="help.html">Help</a><a href="../plan/">Flight planner</a>
  <a href="gen-3-2.html">PDF</a><a href="gen-0-1.html">About</a><a href="../index.html">Bleakrock site</a>
</div>
<nav class="frame-tabs">{tabs}</nav>
<p class="effective">{effective}</p>
<div class="tree">
{part("GEN", chapters("GEN"))}
{part("ENR", chapters("ENR"))}
{part("AD", ad)}
</div>
</aside>"""

    def page(self, slug, code, title, body, cover=False):
        m = self.meta
        amdt = "PREVIEW" if self.data.get("preview") else f"AMDT {e(m['edition'])}"
        effective = e(m.get("effective_text") or m["effective"])
        heading = e(title.upper()) if slug in EXTRA else f"{e(code)} {e(title.upper())}"
        if cover:
            content = body
        else:
            content = f"""<div class="sheet-head">
  <div><b>AIP</b><br>{e(code)}</div>
  <div class="centre"><b>BLEAKROCK</b><br>{e(title.upper())}</div>
  <div class="right">{effective}<br>{amdt}</div>
</div>
<h1>{heading}</h1>
{body}
<div class="sheet-foot">
  <div>Bleakrock AIS · simulation use only in <i>Deadstick – Bush Pilot Simulator</i>. Not for real-world navigation. Game build {e(self.data["game_build"])}.</div>
  <div class="right">{amdt}</div>
</div>"""
        html = f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(code)} {e(title)} – Bleakrock eAIP</title>
<link rel="stylesheet" href="../theme.css">
<link rel="stylesheet" href="aip.css">
<link rel="icon" href="../icon.svg">
</head>
<body class="eaip">
{self.nav(slug)}
<main class="sheet{" cover" if cover else ""}">
{content}
</main>
</body>
</html>
"""
        (self.out / f"{slug}.html").write_text(html, encoding="utf-8")

    # ---- GEN ---------------------------------------------------------------

    def gen(self):
        m = self.meta
        self.page(
            "gen-0-1",
            "GEN 0.1",
            "Preface",
            f"""
<h2>1 Name of the publishing authority</h2>
<p>The Bleakrock AIP is an unofficial, simulation-only publication for the island of Bleakrock in <i>Deadstick – Bush Pilot Simulator</i>. It is laid out after the UK Integrated Aeronautical Information Package and uses UK CAA and NATS chart conventions.</p>
<h2>2 Applicable ICAO documents</h2>
<p>The AIP follows the structure of ICAO Annex 15 and the chart specifications of ICAO Annex 4. Instrument procedures were designed against FAA TERPS criteria and are presented in UK AIP form.</p>
<h2>3 Source of the information</h2>
<p>Aerodromes, runways, radio aids, terrain and visual reference points (VRPs) come from the game data published by the <a href="https://github.com/{e(m["upstream"])}">upstream Bleakrock charts project</a> (edition {e(m["upstream_edition"])}, commit <code>{e(m.get("upstream_commit", ""))}</code>), regenerated here in UK style. Charts: {e(m["charts"])}.</p>
<h2>4 Publication</h2>
<p>This AIP is rebuilt automatically whenever the upstream data changes. The source is at <a href="https://github.com/{e(m["repository"])}">github.com/{e(m["repository"])}</a>.</p>
""",
        )
        self.page(
            "gen-2-1",
            "GEN 2.1",
            "Measuring system, aircraft markings, holidays",
            table(
                ["Measurement of", "Units used"],
                [
                    (
                        "Distance used in navigation, position reporting",
                        "Nautical miles (NM) and tenths",
                    ),
                    ("Relatively short distances such as runways", "Metres (m)"),
                    ("Altitudes, elevations and heights", "Feet (ft)"),
                    ("Horizontal speed including wind speed", "Knots (kt)"),
                    ("Vertical speed", "Feet per minute (ft/min)"),
                    ("Wind direction for landing and take-off", "Degrees grid"),
                    ("Visibility, including RVR", "Metres or kilometres"),
                    ("Altimeter setting", "Hectopascals (hPa)"),
                    ("Time", "Game clock, 24-hour"),
                ],
            )
            + """
<h2>Bearings and the grid</h2>
<p>All bearings, tracks and radials are given in degrees <b>grid</b>, which is the simulator compass. Magnetic variation is 0°, so a grid track is also the magnetic track. Positions are given as a grid reference in kilometres north and east of the island's origin, for example <code>S6.79 E12.35</code>.</p>
<h2>Transition altitude</h2>
<p>The transition altitude is <b>18000 ft</b> throughout the Bleakrock FIR. Vertical position at or below it is an altitude on QNH; above it, a flight level.</p>
""",
        )
        self.page(
            "gen-2-2",
            "GEN 2.2",
            "Abbreviations used in AIS publications",
            table(
                ["Abbreviation", "Meaning"],
                [(f"<b>{e(a)}</b>", e(b)) for a, b in ABBREVIATIONS],
            ),
        )
        charts = [
            (
                "ICAO Aeronautical Chart 1:250 000 (VFR)",
                "Bleakrock-VFR-Sectional.pdf",
                "Topography, controlled airspace, ATZs, aerodromes, radio aids and VRPs.",
            ),
            (
                "ENR 6 En-route Chart – Lower ATS Routes",
                "Bleakrock-IFR-Enroute.pdf",
                "ATS routes, significant points, minimum levels and AMAs.",
            ),
        ]
        if self.meta.get("terminal"):
            charts.append(
                (
                    "AD 2 Aerodrome and instrument procedure charts (complete book)",
                    "Bleakrock-Terminal-Charts.pdf",
                    "Every aerodrome in one file. Each chart is also published on its own in its aerodrome's AD 2.24.",
                )
            )
        rows = [
            (
                f"<b>{e(t)}</b>",
                e(d),
                f'<a class="button small" href="charts/{f}">PDF</a>',
            )
            for t, f, d in charts
        ]
        rows.append(
            (
                "<b>Airway register</b>",
                "Directional transfer restrictions and minimum altitudes, as generated.",
                '<a class="button small" href="charts/Bleakrock-airway-register.md">Text</a>',
            )
        )
        self.page(
            "gen-3-2",
            "GEN 3.2",
            "Aeronautical charts",
            table(["Chart", "Content", ""], rows)
            + "<p>Print the 1:250 000 sheets at actual size, or use their graphic scales. Each chart margin carries its own legend. Symbols follow ICAO Annex 4 and the UK AIP GEN 2.3 legend.</p>",
        )
        self.page(
            "gen-3-4",
            "GEN 3.4",
            "Communication services",
            "<p>No aerodrome in Bleakrock has an air traffic control unit. Each aerodrome provides an Air/Ground (A/G) service. Use the callsign <i>&lt;Aerodrome&gt; Radio</i>.</p>"
            + table(
                ["Aerodrome", "Service", "Callsign", "Frequency (MHz)"],
                [
                    (e(a["name"]), "A/G", f"{e(a['name'].upper())} RADIO", e(a["ag"]))
                    for a in self.aerodromes
                ],
            ),
        )

    # ---- ENR ---------------------------------------------------------------

    def enr(self):
        d = self.data
        self.page(
            "enr-1-7",
            "ENR 1.7",
            "Altimeter setting procedures",
            """
<h2>1 Introduction</h2>
<p>The transition altitude is <b>18000 ft</b>. The transition level is the lowest flight level available above it, normally FL190 or above depending on QNH.</p>
<h2>2 Basic altimeter setting procedures</h2>
<p>Below the transition altitude, set the local aerodrome QNH from the game's aerodrome weather report. Above it, set 1013 hPa and report flight levels. Minimum en-route altitudes at or above 18000 ft are published as flight levels.</p>
<h2>3 Area minimum altitude</h2>
<p>The AMA printed in each 10 NM grid square of the ENR 6 chart gives the highest terrain (plus 300 ft) or obstacle within 4 NM of the square, plus 2000 ft for mountainous terrain, rounded up to the next 100 ft.</p>
""",
        )
        rows = []
        for a in d["airspace"]:
            if a["type"] == "ATZ":
                continue
            x, y = a["centre"]
            rows.append(
                (
                    f"<b>{e(a['name'])}</b>",
                    f"A circle, radius {a['radius_nm']:.1f} NM, centred on {grid(x, y, self.bounds)}",
                    f"{e(a['upper'])}<br>{e(a['lower'])}",
                    e(a["class"]),
                    f"{e(a['name'].split()[0])} RADIO A/G",
                )
            )
        self.page(
            "enr-2-1",
            "ENR 2.1",
            "FIR, CTA and CTR",
            "<p>The Bleakrock FIR covers the whole island from the surface to FL660. Airspace above FL195 is Class C. Airways are Class E from "
            + e(d["airway_floor"])
            + f" to FL195, {d['airway_half_width_nm']:g} NM either side of the route centre line. Class G applies elsewhere.</p>"
            + table(
                ["Name and lateral limits", "", "Vertical limits", "Class", "Unit"],
                rows,
            ),
        )

        by_id = {}
        for r in d["routes"]:
            by_id.setdefault(r["id"], []).append(r)
        names = {n["ident"]: n for n in d["navaids"]}
        names.update({f["ident"]: f for f in d["fixes"]})
        sections = []
        for rid in sorted(
            by_id, key=lambda s: (s[0], int("".join(c for c in s if c.isdigit()) or 0))
        ):
            legs = sorted(by_id[rid], key=lambda r: r["sequence"])
            title = legs[0].get("title") or ""
            rows = []
            for leg in legs:
                rows.append(
                    (
                        f"<b>{e(leg['from'])}</b> {e(names.get(leg['from'], {}).get('name', ''))}",
                        f"{leg['track']:03d}° / {(leg['track'] + 180) % 360:03d}°",
                        f"{leg['nm']:.1f}",
                        f"{level(leg['mea_ft'])}<br><small>MOCA {level(leg['moca_ft'])}</small>",
                        "FL195<br>" + e(d["airway_floor"]),
                        "E",
                    )
                )
            rows.append(
                (
                    f"<b>{e(legs[-1]['to'])}</b> {e(names.get(legs[-1]['to'], {}).get('name', ''))}",
                    "",
                    "",
                    "",
                    "",
                    "",
                )
            )
            notes = (
                [
                    f"MCA at {e(c['at'])}: {level(c['mca_ft'])} from {e(c['from'])} via {e(c['via'])}."
                    for c in d["crossing_limits"]
                    if c.get("via") == rid and c.get("mca_ft")
                ]
                + [
                    f"MTA at {e(c['at'])}: {level(c['mta_ft'])} from {e(c['via'])} onto {e(c['onto'])}."
                    for c in d["crossing_limits"]
                    if c.get("via") == rid and c.get("mta_ft")
                ]
                + [
                    f"Transfer at {e(t['at'])} from {e(t['via'])} onto {e(t['onto'])} towards {e(t['to'])} not available."
                    for t in d["unavailable_turns"]
                    if t.get("via") == rid
                ]
            )
            remark = (
                (
                    "<ul class='notes'>"
                    + "".join(f"<li>{n}</li>" for n in notes)
                    + "</ul>"
                )
                if notes
                else ""
            )
            sections.append(
                f'<h2 id="{e(rid)}">{e(rid)} <small>{e(title)} – {"VOR" if legs[0]["family"] == "VOR" else "NDB"} route</small></h2>'
                + table(
                    [
                        "Significant point",
                        "Track (°G)",
                        "Dist (NM)",
                        "MEA",
                        "Upper / lower limits",
                        "Class",
                    ],
                    rows,
                    "route",
                )
                + remark
            )
        self.page(
            "enr-3-1",
            "ENR 3.1",
            "Lower ATS routes",
            "<p>Tracks are degrees grid. MEAs are feet AMSL below the transition altitude and flight levels above it. The former Victor airways V11–V17 are designated W11–W17.</p>"
            + "".join(sections),
        )
        self.page(
            "enr-4-1",
            "ENR 4.1",
            "Radio navigation aids – en-route",
            table(
                [
                    "Name of station",
                    "ID",
                    "Type",
                    "Frequency",
                    "CH",
                    "Hours",
                    "Position (grid)",
                    "Remarks",
                ],
                [
                    (
                        f"<b>{e(n['name'].upper())}</b>",
                        e(n["ident"]),
                        e(n["type"]),
                        f"{e(n['freq'])} {'kHz' if n['type'] == 'NDB' else 'MHz'}",
                        e(n["channel"]),
                        "H24",
                        grid(n["x"], n["y"], self.bounds),
                        f"At {e(n['aerodrome'])} aerodrome",
                    )
                    for n in sorted(d["navaids"], key=lambda n: (n["name"], n["type"]))
                ],
            ),
        )
        fixes = [
            (
                f"<b>{e(f['ident'])}</b>",
                grid(f["x"], f["y"], self.bounds),
                "<br>".join(
                    f"{e(r['ident'])} R{r['radial']:03d} / {r['nm']:.1f} NM"
                    for r in f["radials"]
                ),
                ", ".join(
                    sorted(
                        {
                            r["id"]
                            for r in d["routes"]
                            if f["ident"] in (r["from"], r["to"])
                        }
                    )
                ),
            )
            for f in sorted(d["fixes"], key=lambda f: f["ident"])
        ]
        vrps = [
            (
                f"<b>VRP {e(p['name'].upper())}</b>",
                grid(p["x"], p["y"], self.bounds),
                "<br>".join(
                    f"{e(a['ident'])} {a['bearing']:03d}°G {a['nm']:.1f} NM"
                    for a in p["airports"]
                ),
            )
            for p in sorted(d["vrps"], key=lambda p: p["name"])
        ]
        self.page(
            "enr-4-4",
            "ENR 4.4",
            "Name-code designators for significant points",
            "<h2>Significant points</h2>"
            + table(["Name-code", "Position (grid)", "Defined by", "ATS routes"], fixes)
            + "<h2>Visual reference points (VRP)</h2><p>VRPs are charted on the 1:250 000 chart as a cross within a circle, linked to a blue box headed VRP with the name. Search for the name in the flight planner.</p>"
            + table(["VRP", "Position (grid)", "From aerodrome"], vrps),
        )
        self.page(
            "enr-6",
            "ENR 6",
            "En-route charts",
            '<table class="aip listing"><tbody>'
            "<tr><td>EN-ROUTE CHART – LOWER ATS ROUTES (ENR 6) – SFC-FL195</td></tr>"
            '<tr><td><a href="charts/Bleakrock-IFR-Enroute.pdf">ENR 6-1</a></td></tr>'
            "<tr><td>ICAO AERONAUTICAL CHART 1:250 000 (VFR) – BLEAKROCK</td></tr>"
            '<tr><td><a href="charts/Bleakrock-VFR-Sectional.pdf">ENR 6-2</a></td></tr>'
            "</tbody></table>"
            '<p>Open either chart in the <a href="../plan/">flight planner</a> to plan a route over it.</p>',
        )

    # ---- AD ----------------------------------------------------------------

    def sketch(self, a):
        """An aerodrome sketch to scale, grid north up, as inline SVG."""
        ax, az = world(a["x"], a["y"], self.bounds)
        shapes, extent = [], 300.0
        for r in a["runways"]:
            cx, cz = world(*r["centre"], self.bounds)
            dx, dz = cx - ax, cz - az
            rad = math.radians(r["course"])
            ux, uz = math.sin(rad), math.cos(rad)
            half = r["length_m"] / 2
            extent = max(extent, abs(dx) + half, abs(dz) + half)
            shapes.append((dx, dz, ux, uz, half, max(r["width_m"], 15), r))
        s = 180 / (extent * 1.25)
        parts = []
        for dx, dz, ux, uz, half, width, r in shapes:
            x0, y0 = 200 + (dx - ux * half) * s, 200 - (dz - uz * half) * s
            x1, y1 = 200 + (dx + ux * half) * s, 200 - (dz + uz * half) * s
            paved = r["surface"] == "Paved"
            dash = "" if paved else 'stroke-dasharray="6 3"'
            parts.append(
                f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" '
                f'stroke="{"#1d2d6e" if paved else "#8a7f5a"}" stroke-width="{max(width * s, 4):.1f}" '
                f"{dash}/>"
            )
            ends = r["ends"].split("/")
            for (px, py), label in zip(((x0, y0), (x1, y1)), ends, strict=False):
                ox, oy = (px - 200), (py - 200)
                norm = math.hypot(ox, oy) or 1
                parts.append(
                    f'<text x="{px + ox / norm * 14:.1f}" y="{py + oy / norm * 14 + 4:.1f}" text-anchor="middle">{e(label)}</text>'
                )
        bar = 500 * s
        return (
            '<svg class="sketch" viewBox="0 0 400 400" role="img" aria-label="Aerodrome sketch">'
            '<rect width="400" height="400" fill="#fff"/>'
            + "".join(parts)
            + '<circle cx="200" cy="200" r="5" fill="none" stroke="#c0187a" stroke-width="2"/>'
            '<text x="210" y="196" class="arp">ARP</text>'
            '<path d="M372 46 L380 22 L388 46 L380 40 Z" fill="#1d2d6e"/><text x="380" y="60" text-anchor="middle">GRID N</text>'
            f'<line x1="20" y1="380" x2="{20 + bar:.1f}" y2="380" stroke="#1d2d6e" stroke-width="3"/>'
            f'<text x="20" y="372">0</text><text x="{20 + bar:.1f}" y="372" text-anchor="middle">500 m</text>'
            "</svg>"
        )

    def aerodrome(self, a, book):
        d = self.data
        ident = a["ident"]
        code = f"AD 2.{ident}"
        navs = [n for n in d["navaids"] if n["aerodrome"] == ident]
        zones = [z for z in d["airspace"] if z["aerodrome"] == ident]
        vrps = [
            (p, next(x for x in p["airports"] if x["ident"] == ident))
            for p in d["vrps"]
            if any(x["ident"] == ident for x in p["airports"])
        ]

        def rows(pairs):
            return table(
                ["", "", ""],
                [(n, e(k), v) for n, (k, v) in enumerate(pairs, 1)],
                "kv numbered",
            )

        runway_rows, declared, lighting = [], [], []
        for r in a["runways"]:
            ends = r["ends"].split("/")
            course = round(r["course"]) % 360
            for i, end in enumerate(ends):
                bearing = (course + 180 * i) % 360
                runway_rows.append(
                    (
                        f"<b>{e(end)}</b>",
                        f"{bearing:03d}°G",
                        f"{r['length_m']} × {r['width_m']}",
                        e(
                            "PAVED (HARD)"
                            if r["surface"] == "Paved"
                            else r["surface"].upper()
                        ),
                    )
                )
                declared.append(
                    (
                        f"<b>{e(end)}</b>",
                        r["length_m"],
                        r["length_m"],
                        r["length_m"],
                        r["length_m"],
                    )
                )
                lighting.append(
                    (
                        f"<b>{e(end)}</b>",
                        "Runway edge lights, automatic dusk to dawn and in fog"
                        if a["lighting"]
                        else "NIL",
                    )
                )
        if zones:
            airspace = "".join(
                rows(
                    [
                        (
                            "Designation and lateral limits",
                            f"{e(z['name'])}: a circle, radius {z['radius_nm']:.1f} NM, centred on {grid(*z['centre'], self.bounds)}",
                        ),
                        ("Vertical limits", f"{e(z['lower'])} – {e(z['upper'])}"),
                        ("Airspace classification", e(z["class"])),
                        ("ATS unit callsign", f"{e(a['name'].upper())} RADIO (A/G)"),
                    ]
                )
                for z in zones
            )
        else:
            airspace = "<p>Class G. No ATZ is established (unpaved runways only).</p>"
        msa = (
            "".join(
                f"<p><b>MSA {e(m['facility'])}, {m['radius_nm']} NM:</b> "
                + ", ".join(
                    f"{s['start_deg']:03d}°–{s['end_deg']:03d}° {s['altitude_ft']} ft"
                    for s in m["sectors"]
                )
                + "</p>"
                for m in a["msas"]
            )
            or "<p>NIL</p>"
        )
        vrp_table = (
            table(
                ["VRP", "Bearing / distance from ARP", "Position (grid)"],
                [
                    (
                        f"<b>VRP {e(p['name'].upper())}</b>",
                        f"{x['bearing']:03d}°G / {x['nm']:.1f} NM",
                        grid(p["x"], p["y"], self.bounds),
                    )
                    for p, x in vrps
                ],
            )
            if vrps
            else "<p>NIL</p>"
        )
        charts = book.get(ident, []) if book else []
        chart_rows = [
            (
                e(c["title"]),
                f'<a class="button small" href="charts/{e(c["file"])}">PDF</a>'
                if c.get("file")
                else f'<a class="button small" href="charts/Bleakrock-Terminal-Charts.pdf#page={c["page"]}">Page {c["page"]}</a>',
            )
            for c in charts
        ]
        chart_rows.append(("Aerodrome sketch (below), grid north up", "AD 2.24"))
        chart_rows.append(
            (
                "ICAO Aeronautical Chart 1:250 000",
                '<a class="button small" href="charts/Bleakrock-VFR-Sectional.pdf">PDF</a>',
            )
        )
        if not book and a["plates"]:
            chart_rows.append(
                (
                    "Instrument charts",
                    "Published in the AD 2 terminal book when generated from the game.",
                )
            )
        body = f"""
<p class="lede"><a class="button small" href="../plan/#add=APT:{e(ident)}">Add to flight plan</a> · <a class="button small" href="../plan/">Open the flight planner</a></p>
<h2 id="ad2-1">{e(ident)} AD 2.1 AERODROME LOCATION INDICATOR AND NAME</h2>
<p><b>{e(ident)} – {e(a["name"].upper())}</b></p>
<h2 id="ad2-2">{e(ident)} AD 2.2 AERODROME GEOGRAPHICAL AND ADMINISTRATIVE DATA</h2>
{rows([("ARP position (grid)", grid(a["x"], a["y"], self.bounds)), ("Elevation", f"{a['elev_ft']} ft AMSL"), ("Magnetic variation", "0° (grid)"), ("Types of traffic permitted", "VFR" + ("/IFR" if a["plates"] else "")), ("Remarks", "Simulation only")])}
<h2 id="ad2-3">{e(ident)} AD 2.3 OPERATIONAL HOURS</h2>
{rows([("Aerodrome operator", "H24"), ("A/G", "H24")])}
<h2 id="ad2-4">{e(ident)} AD 2.4 HANDLING SERVICES AND FACILITIES</h2>
{rows([("Fuel types", "AVGAS" if a["fuel"] else "NIL"), ("Landing fee (in-game currency)", f"{a['fee']}" if a.get("fee") is not None else "—")])}
<h2 id="ad2-12">{e(ident)} AD 2.12 RUNWAY PHYSICAL CHARACTERISTICS</h2>
{table(["Designation", "Bearing", "Dimensions (m)", "Surface"], runway_rows)}
<h2 id="ad2-13">{e(ident)} AD 2.13 DECLARED DISTANCES</h2>
{table(["RWY", "TORA (m)", "TODA (m)", "ASDA (m)", "LDA (m)"], declared)}
<h2 id="ad2-14">{e(ident)} AD 2.14 APPROACH AND RUNWAY LIGHTING</h2>
{table(["RWY", "Lighting"], lighting)}
<h2 id="ad2-17">{e(ident)} AD 2.17 AIR TRAFFIC SERVICES AIRSPACE</h2>
{airspace}
<h2 id="ad2-18">{e(ident)} AD 2.18 ATS COMMUNICATION FACILITIES</h2>
{table(["Service", "Callsign", "Frequency (MHz)", "Hours"], [("A/G", f"{e(a['name'].upper())} RADIO", e(a["ag"]), "H24")])}
<h2 id="ad2-19">{e(ident)} AD 2.19 RADIO NAVIGATION AND LANDING AIDS</h2>
{table(["Type", "ID", "Frequency", "CH", "Position (grid)"], [(e(n["type"]), e(n["ident"]), f"{e(n['freq'])} {'kHz' if n['type'] == 'NDB' else 'MHz'}", e(n["channel"]), grid(n["x"], n["y"], self.bounds)) for n in navs]) if navs else "<p>NIL</p>"}
<h2 id="ad2-20">{e(ident)} AD 2.20 LOCAL AERODROME REGULATIONS</h2>
{"<ul>" + "".join(f"<li>{e(r)}</li>" for r in a["remarks"]) + "</ul>" if a["remarks"] else "<p>NIL</p>"}
<h2 id="ad2-22">{e(ident)} AD 2.22 FLIGHT PROCEDURES</h2>
<h3>Visual reference points (VRP)</h3>
{vrp_table}
<h3>Minimum sector altitudes</h3>
{msa}
<h2 id="ad2-24">{e(ident)} AD 2.24 CHARTS RELATED TO AN AERODROME</h2>
{table(["Chart", ""], chart_rows)}
<figure class="sketch-wrap">{self.sketch(a)}<figcaption>{e(a["name"].upper())} – aerodrome sketch, not for navigation. Runways to scale.</figcaption></figure>
"""
        self.page(f"ad-2-{ident.lower()}", code, a["name"].upper(), body)

    def ad(self, book):
        self.page(
            "ad-1-3",
            "AD 1.3",
            "Index to aerodromes",
            table(
                [
                    "Aerodrome",
                    "Indicator",
                    "Elevation (ft)",
                    "Longest RWY (m)",
                    "Surface",
                    "Fuel",
                    "IFR",
                    "A/G",
                ],
                [
                    (
                        f'<a href="ad-2-{a["ident"].lower()}.html"><b>{e(a["name"].upper())}</b></a>',
                        e(a["ident"]),
                        a["elev_ft"],
                        max((r["length_m"] for r in a["runways"]), default="—"),
                        "Hard"
                        if any(r["surface"] == "Paved" for r in a["runways"])
                        else "Unpaved",
                        "AVGAS" if a["fuel"] else "—",
                        "Yes" if a["plates"] else "—",
                        e(a["ag"]),
                    )
                    for a in self.aerodromes
                ],
            ),
        )
        for a in self.aerodromes:
            self.aerodrome(a, book)

    def index(self):
        m, d = self.meta, self.data
        preview = d.get("preview")
        effective = e(m.get("effective_text") or m["effective"])

        def size(name):
            path = self.out / "charts" / name
            if not path.exists():
                return ""
            return f" (Size {path.stat().st_size / 1e6:.1f} MB)"

        def box(inner=""):
            return f'<div class="box">{inner}</div>'

        amdt = "PREVIEW" if preview else f"AIP AMDT {e(m['edition'])}"
        files = [
            ("Bleakrock-Terminal-Charts.pdf", "Complete AD 2 terminal book in PDF"),
            ("Bleakrock-VFR-Sectional.pdf", "ICAO 1:250 000 VFR chart in PDF"),
            ("Bleakrock-IFR-Enroute.pdf", "ENR 6 chart in PDF"),
        ]
        description = "<br>".join(
            f'{amdt} (<a href="charts/{name}">{text}</a>){size(name)}'
            for name, text in files
            if (self.out / "charts" / name).exists() or name != files[0][0]
        )
        terminal = bool(m.get("terminal"))
        changes = [
            (
                "GEN 0.1",
                f"Source data: upstream edition {e(m.get('upstream_edition', ''))}, game build {e(d['game_build'])}.",
            ),
            ("GEN 3.2", f"Charts: {e(m.get('charts', ''))}."),
            ("ENR 3.1", f"{len({r['id'] for r in d['routes']})} lower ATS routes."),
            (
                "AD 2",
                f"{len(self.aerodromes)} aerodromes."
                + (
                    " AD 2 charts published individually in AD 2.24."
                    if terminal
                    else " AD 2 charts not included in this issue."
                ),
            ),
        ]
        body = f"""<div class="banner">
  <div class="banner-mark"><img src="../icon.svg" alt=""> BLEAKROCK</div>
  <p>Consult NOTAM for Latest Information</p>
  <p>eAIS Package Bleakrock</p>
</div>
<div class="cover-body">
<h2>Information on this eAIP</h2>
{box(f"Effective date: {effective}<br>Publication date: {effective}" if not preview else "PREVIEW – rendered from atlas data – NOT FOR RELEASE")}
<h2>Description</h2>
{box(description)}
<h2>NOTAM incorporated in this Amendment</h2>
{box()}
<h2>New/cancelled/replaced AIP SUP</h2>
{box()}
<h2>New/cancelled/replaced AIC</h2>
{box()}
<h2>Changes in this issue</h2>
{box('<table class="changes">' + "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in changes) + "</table>")}
<p class="small">Bleakrock AIS publishes this eAIP for simulation use only in <i>Deadstick – Bush Pilot Simulator</i>. It is not an official publication and must not be used for real-world navigation.</p>
</div>"""
        self.page("index", "AIP", "Cover page", body, cover=True)

    def contents(self):
        """GEN 0.6, ENR 0.1 and AD 0.1: the table of contents to each part."""
        sections = {slug: (code, title) for slug, code, title in GEN + ENR}

        def item(href, code, text, cls=""):
            return f'<li class="{cls}"><a href="{href}">{e(code)}</a> {text}</li>'

        for key in ("GEN", "ENR", "AD"):
            slug, title, code, n = PARTS[key]
            items = []
            if key == "AD":
                items.append(
                    item("ad-0-1.html", "AD 0.1", "AD 0.1 TABLE OF CONTENTS TO PART 3")
                )
                items.append(
                    item(
                        "ad-1-3.html",
                        "AD 1",
                        "<b>AERODROMES/HELIPORTS - INTRODUCTION</b>",
                        "chap",
                    )
                )
                items.append(
                    item("ad-1-3.html", "AD 1.3", "AD 1.3 INDEX TO AERODROMES")
                )
                items.append(item("ad-1-3.html", "AD 2", "<b>AERODROMES</b>", "chap"))
                for a in self.aerodromes:
                    page = f"ad-2-{a['ident'].lower()}.html"
                    items.append(
                        f'<li class="aerodrome"><a href="{page}">{e(a["ident"])}&nbsp; {e(a["name"].upper())}</a></li>'
                    )
                    items += [
                        item(f"{page}#ad2-{k}", f"AD 2.{k}", e(t.upper()), "sub")
                        for k, t in AD2_SECTIONS
                    ]
            else:
                for chapter, heading, slugs in CHAPTERS[key]:
                    if slugs is None:
                        target = chapter.lower().replace(" ", "-")
                        items.append(
                            item(
                                f"{target}.html",
                                chapter,
                                f"<b>{e(heading)}</b>",
                                "chap",
                            )
                        )
                        continue
                    if heading:
                        items.append(
                            item(
                                f"{slugs[0]}.html",
                                chapter,
                                f"<b>{e(heading)}</b>",
                                "chap",
                            )
                        )
                    for s_ in slugs:
                        c, t = sections[s_]
                        items.append(item(f"{s_}.html", c, f"{e(c)} {e(t.upper())}"))
            body = f"""<div class="part-banner">{e(title)}</div>
<h2 class="toc-chapter">{e(code.split(".")[0])}</h2>
<h2 class="toc-title">{e(code)} TABLE OF CONTENTS TO PART {n}</h2>
<ul class="toc">{"".join(items)}</ul>"""
            self.page(slug, code, f"Table of contents to Part {n}", body, cover=True)

    def extras(self):
        m, d = self.meta, self.data
        preview = d.get("preview")
        effective = e(m.get("effective_text") or m["effective"])
        edition = "PREVIEW" if preview else e(m["edition"])
        repo = e(m.get("repository", ""))
        self.page(
            "amdt",
            *EXTRA["amdt"],
            table(
                ["AIRAC AMDT", "Publication date", "Effective date", "Content"],
                [
                    (
                        f"<b>{edition}</b>",
                        effective,
                        effective,
                        f"Whole AIP regenerated for game build {e(d['game_build'])}.",
                    )
                ],
            ),
        )
        for slug in ("sups", "aics"):
            heading = "AIP SUP" if slug == "sups" else "AIC"
            self.page(
                slug,
                *EXTRA[slug],
                table(
                    [heading, "Subject", "Effective", "Cancelled"], [("", "", "", "")]
                ),
            )
        self.page(
            "history",
            *EXTRA["history"],
            table(
                ["Issue", "Effective date", "Status"],
                [(f"<b>{edition}</b>", effective, "Current")],
            )
            + f'<p>Earlier issues are kept as chart releases at <a href="https://github.com/{repo}/releases">github.com/{repo}/releases</a>.</p>',
        )
        self.page(
            "help",
            *EXTRA["help"],
            """<p>The contents frame on the left lists the three parts of the AIP. Click <b>+</b> to open a chapter, then a section to show it here. Under AD 2, open an aerodrome to jump straight to one of its subsections.</p>
<p>The <b>AMDT</b>, <b>SUPs</b> and <b>AICs</b> tabs show the amendment in force, AIP Supplements and Aeronautical Information Circulars. Bleakrock has no Supplements or Circulars.</p>
<p>Each aerodrome's AD 2.24 links to its charts, one PDF per chart. Use <b>Add to flight plan</b> on an aerodrome page to send it to the flight planner.</p>""",
        )


def effective_text(meta):
    """``2026-12-19`` -> ``19 DEC 2026``; anything else unchanged."""
    from datetime import date

    try:
        return (
            date.fromisoformat(meta.get("effective", "")).strftime("%d %b %Y").upper()
        )
    except (TypeError, ValueError):
        return meta.get("effective", "")


def thumbnails(out):
    import pymupdf

    for name, thumb in (
        ("Bleakrock-IFR-Enroute.pdf", "enr6-thumb.png"),
        ("Bleakrock-VFR-Sectional.pdf", "vfr-thumb.png"),
    ):
        if not (out / "charts" / name).exists():
            continue
        with pymupdf.open(out / "charts" / name) as document:
            document[0].get_pixmap(dpi=40).save(out / "charts" / thumb)


def generate(out, data, meta, book=None, register=None):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    meta = dict(meta, terminal=bool(book), effective_text=effective_text(meta))
    site = Site(out, data, meta)
    site.index()
    site.extras()
    site.contents()
    site.gen()
    site.enr()
    site.ad(book)
    thumbnails(out)
    return out
