"""Build the UK-style GitHub Pages site: landing page, flight planner and AIP.

    python tools/uk_site.py --output _site

Everything is regenerated from the data committed in this repository
(``site/map/features.json`` and ``site/map/profile-terrain.bin``, which
``tools/uk_sync.py`` refreshes from the upstream project). The UK VFR chart and
ENR 6 chart are re-rendered from that data with the UK generator. Pass
``--charts DIR`` to publish chart PDFs generated from a game install instead
(the full-detail release charts); pass ``--terminal`` for a UK AD 2 terminal
book, which needs a game install to generate.
"""

import argparse
import json
import shutil
import sys
import tempfile
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
if __package__:
    from . import uk_aip, uk_atlas_cache
else:
    sys.path.insert(0, str(ROOT))
    from tools import uk_aip, uk_atlas_cache

STATIC = ROOT / "uk-site"
LEAFLET = ROOT / "site" / "map" / "vendor"
VFR = "Bleakrock-VFR-Sectional.pdf"
IFR = "Bleakrock-IFR-Enroute.pdf"
TERMINAL = "Bleakrock-Terminal-Charts.pdf"
REGISTER = "Bleakrock-airway-register.md"
NM = 1852.0
DEFAULT_REPOSITORY = "rmagid1010/bleakrock-charts"
UPSTREAM = "RISCfuture/bleakrock-charts"


def chart_frame(path):
    """The map frame of a chart sheet: the bounding box of its terrain image."""
    import pymupdf

    with pymupdf.open(path) as document:
        page = document[0]
        return list(
            max((pymupdf.Rect(i["bbox"]) for i in page.get_image_info()), key=abs)
        )


def render_tiles(path, target, max_zoom):
    import pymupdf

    from tools import map_assets

    map_assets.MAX_ZOOM = max_zoom
    with pymupdf.open(path) as document:
        page = document[0]
        frame = pymupdf.Rect(chart_frame(path))
        return map_assets.render_layer(page, frame, Path(target))


def normalise(bounds):
    west, south, east, north = bounds

    def point(x, z):
        return [
            round((x - west) / (east - west), 7),
            round((north - z) / (north - south), 7),
        ]

    return point


def aerodrome_for(name, groups):
    for g in groups:
        if g["airport"]["name"] == name:
            return g["airport"]["ident"]
    return None


def navdata(features, airspace, sites):
    """Everything the planner and AIP need, in normalised chart coordinates."""
    from shapely.geometry import Point
    from shapely.ops import unary_union

    from bleakrock_charts.cartography.uk_airspace import atz_sites
    from bleakrock_charts.uk import channel, com_mhz, nav_mhz

    bounds = features["world_bounds_m"]
    west, south, east, north = bounds
    point = normalise(bounds)
    groups = features["groups"]
    aerodromes, navaids = [], []
    for g in groups:
        a = g["airport"]
        aerodromes.append(
            {
                "id": g["id"],
                "ident": a["ident"],
                "name": a["name"],
                "x": g["x"],
                "y": g["y"],
                "elev_ft": a["elevation_ft"],
                "runways": [
                    {
                        "ends": r["ends"],
                        "course": r["course_deg"],
                        "length_m": round(r["length_m"]),
                        "width_m": round(r["width_ft"] * 0.3048),
                        "surface": r["surface"],
                        "centre": point(*r["center_m"]),
                    }
                    for r in a.get("runways", [])
                ],
                "ag": com_mhz(a.get("unicom") or 122.8),
                "fuel": bool(a.get("fuel")),
                "lighting": bool(a.get("lighting")),
                "fee": (a.get("economy") or {}).get("landing"),
                "remarks": a.get("remarks", []),
                "msas": a.get("reference_msas", []),
                "plates": a.get("plates", []),
            }
        )
        for n in g.get("navaids", []):
            navaids.append(
                {
                    "ident": n["ident"],
                    "name": n["name"],
                    "type": n["type"],
                    "freq": nav_mhz(n["frequency"])
                    if n["type"] != "NDB"
                    else str(int(n["frequency"])),
                    "channel": channel(n["frequency"])
                    if n["type"] == "VOR/DME"
                    else "",
                    "x": g["x"],
                    "y": g["y"],
                    "aerodrome": a["ident"],
                }
            )
    fixes = [
        {
            "ident": f["ident"],
            "name": f["name"],
            "x": f["x"],
            "y": f["y"],
            "radials": f.get("radials", []),
        }
        for f in features["fixes"]
    ]
    vrps = [
        {
            "ident": p["ident"],
            "name": p["name"],
            "kind": p["kind"],
            "x": p["x"],
            "y": p["y"],
            "airports": p["airports"],
        }
        for p in features["reporting_points"]
    ]
    routes = []
    for r in airspace["routes"]:
        coords = r["geometry"]["coordinates"]
        routes.append(
            {
                "id": r["id"],
                "title": r.get("route_title"),
                "family": r["family"],
                "sequence": r["sequence"],
                "from": r["from_ident"],
                "to": r["to_ident"],
                "track": round(r["grid_course_deg"]) % 360,
                "nm": round(r["nm"], 1),
                "mea_ft": r.get("mea_ft"),
                "moca_ft": r.get("moca_ft"),
                "points": [point(x, z) for x, z in coords],
            }
        )
    width_m, height_m = east - west, north - south
    areas = []
    surface = []
    for kind, key, floor in (
        ("CTA", "terminal_areas", "700 ft AGL"),
        ("CTR", "surface_areas", "SFC"),
    ):
        for t in airspace.get(key, []):
            cx, cz = t["center"][:2]
            areas.append(
                {
                    "name": f"{t['name'].upper()} {kind}",
                    "type": kind,
                    "class": "E",
                    "lower": floor,
                    "upper": "FL195",
                    "aerodrome": aerodrome_for(t["name"], groups),
                    "centre": point(cx, cz),
                    "radius_nm": t["radius_nm"],
                }
            )
            if kind == "CTR":
                surface.append(Point(cx, cz).buffer(t["radius_nm"] * NM, quad_segs=48))
    shapes = unary_union(surface) if surface else Point(0, 0).buffer(0)
    for site, radius, _ in atz_sites(sites, shapes):
        areas.append(
            {
                "name": f"{site['name'].upper()} ATZ",
                "type": "ATZ",
                "class": "G",
                "lower": "SFC",
                "upper": f"2000 ft AAL ({site['elevation_m'] / 0.3048 + 2000:.0f} ft AMSL)",
                "aerodrome": site["ident"],
                "centre": point(site["x"], site["z"]),
                "radius_nm": radius,
            }
        )
    enroute = airspace.get("enroute_area") or {}
    return {
        "edition": features.get("edition"),
        "effective": features.get("effective"),
        "game_build": str(features["game_build"]),
        "world_bounds_m": bounds,
        "world_size_nm": [width_m / NM, height_m / NM],
        "transition_altitude_ft": 18000,
        "aerodromes": aerodromes,
        "navaids": navaids,
        "fixes": fixes,
        "vrps": vrps,
        "routes": routes,
        "airspace": areas,
        "airway_half_width_nm": enroute.get("half_width_nm", 4),
        "airway_floor": f"{enroute.get('floor_agl_ft', 1200)} ft AGL",
        "crossing_limits": features.get("crossing_limits", []),
        "unavailable_turns": features.get("unavailable_turns", []),
        "ama": features.get("oroca", []),
        # Maximum Elevation Figures of the VFR chart, world metres.
        "mef": airspace.get("mef", []),
    }


def terminal_index(path):
    """Map each aerodrome bookmark of a terminal book to its charts and pages.

    A chart runs from its bookmark to the page before the next bookmark, so
    a chart with continuation sheets keeps them all.
    """
    import pymupdf

    index, current = {}, None
    with pymupdf.open(path) as document:
        toc = document.get_toc()
        last = document.page_count
    for n, (level, title, page) in enumerate(toc):
        if level == 1 and title != "Aerodrome index":
            current = title.split("  ")[-1].strip()
            index[current] = []
        elif level == 2 and current:
            following = [p for _, _, p in toc[n + 1 :] if p > page]
            chart = {
                "title": title,
                "page": page,
                "last": min(following, default=last + 1) - 1,
            }
            index[current].append(chart)
    return index


def chart_slug(title):
    """``AD 2-BS-8-1 VOR/DME-A`` -> ``ad-2-bs-8-1-vor-dme-a``."""
    import re

    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def split_terminal(path, index, target, dpi=130):
    """Write each terminal chart as its own PDF, with a JPEG of every page.

    Adds ``file`` (relative to ``target``'s parent) and ``images`` to each
    chart of ``index``.
    """
    import pymupdf

    target = Path(target)
    with pymupdf.open(path) as book:
        for ident, charts in index.items():
            folder = target / ident.lower()
            folder.mkdir(parents=True, exist_ok=True)
            for chart in charts:
                slug = chart_slug(chart["title"])
                single = pymupdf.open()
                single.insert_pdf(
                    book, from_page=chart["page"] - 1, to_page=chart["last"] - 1
                )
                single.set_metadata(
                    dict(book.metadata or {}, title=f"{ident} {chart['title']}")
                )
                single.save(folder / f"{slug}.pdf", garbage=3, deflate=True)
                single.close()
                chart["file"] = f"{target.name}/{ident.lower()}/{slug}.pdf"
                chart["images"] = []
                for n in range(chart["page"] - 1, chart["last"]):
                    name = f"{slug}-{n - chart['page'] + 2}.jpg"
                    book[n].get_pixmap(dpi=dpi).save(folder / name, jpg_quality=82)
                    chart["images"].append(f"{target.name}/{ident.lower()}/{name}")
    return index


def hero(chart, target):
    """A wide crop of the VFR chart for the landing page."""
    import pymupdf

    with pymupdf.open(chart) as document:
        page = document[0]
        frame = pymupdf.Rect(chart_frame(chart))
        clip = pymupdf.Rect(
            frame.x0 + frame.width * 0.30,
            frame.y0 + frame.height * 0.52,
            frame.x0 + frame.width * 0.78,
            frame.y0 + frame.height * 0.80,
        )
        pix = page.get_pixmap(clip=clip, dpi=110)
        pix.save(target, jpg_quality=72)


def landing(out, meta):
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    for key, value in meta.items():
        html = html.replace("{{" + key + "}}", escape(str(value)))
    (out / "index.html").write_text(html, encoding="utf-8")


def build(
    output,
    charts=None,
    terminal=None,
    edition=None,
    effective=None,
    repository=DEFAULT_REPOSITORY,
    max_zoom=5,
):
    out = Path(output)
    if out.exists():
        shutil.rmtree(out)
    # The top-level index.html is a template, filled in by landing().
    shutil.copytree(
        STATIC,
        out,
        ignore=lambda folder, names: ["index.html"] if Path(folder) == STATIC else [],
    )
    shutil.copytree(LEAFLET, out / "plan" / "vendor")
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        features = uk_atlas_cache.build(work / "cache")
        rendered = uk_atlas_cache.render_charts(
            work / "cache", work / "charts", features, edition, effective
        )
        source = Path(charts) if charts else rendered
        preview = charts is None
        airspace = json.loads(
            (rendered / "Bleakrock-airspace.json").read_text(encoding="utf-8")
        )
        sites = json.loads((work / "cache" / "data.json").read_text())["airports"]
        data = navdata(features, airspace, sites)

        pdfs = out / "aip" / "charts"
        pdfs.mkdir(parents=True, exist_ok=True)
        for name in (VFR, IFR):
            shutil.copy2(source / name, pdfs / name)
        register = (
            source / REGISTER if (source / REGISTER).exists() else rendered / REGISTER
        )
        shutil.copy2(register, pdfs / REGISTER)
        book = None
        if not terminal and charts and (source / TERMINAL).exists():
            terminal = source / TERMINAL
        if terminal:
            shutil.copy2(terminal, pdfs / TERMINAL)
            book = split_terminal(terminal, terminal_index(terminal), pdfs / "ad2")
        data["charts"] = book or {}

        layers = {}
        for layer, name in (("vfr", VFR), ("ifr", IFR)):
            width, height = render_tiles(
                source / name, out / "plan" / "tiles" / layer, max_zoom
            )
            layers[layer] = {"width": width, "height": height, "max_zoom": max_zoom}
        data["layers"] = layers
        data["preview"] = preview
        shutil.copy2(
            ROOT / "site" / "map" / "profile-terrain.bin", out / "plan" / "terrain.bin"
        )
        (out / "plan" / "navdata.json").write_text(
            json.dumps(data, separators=(",", ":")), encoding="utf-8"
        )
        stamp = ROOT / "src" / "bleakrock_charts" / "data" / "upstream.json"
        upstream = (
            json.loads(stamp.read_text(encoding="utf-8")) if stamp.exists() else {}
        )
        meta = {
            "upstream_commit": (upstream.get("commit") or "")[:12],
            "edition": edition or "PREVIEW",
            "effective": effective or "Not for release",
            "game_build": data["game_build"],
            "upstream_edition": features.get("edition", ""),
            "repository": repository,
            "upstream": UPSTREAM,
            "charts": "Rendered from atlas data"
            if preview
            else "Generated from the game",
        }
        uk_aip.generate(
            out / "aip", data, meta, book, register.read_text(encoding="utf-8")
        )
        hero(source / VFR, out / "hero.jpg")
        shutil.copy2(ROOT / "src/bleakrock_charts/data/app-icon.svg", out / "icon.svg")
        landing(out, meta)
        (out / ".nojekyll").write_text("")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--output", type=Path, default=ROOT / "_site")
    parser.add_argument(
        "--charts", type=Path, help="UK VFR and ENR 6 PDFs from a game run"
    )
    parser.add_argument("--terminal", type=Path, help="UK AD 2 terminal book PDF")
    parser.add_argument("--edition")
    parser.add_argument("--effective")
    parser.add_argument("--repository", default=DEFAULT_REPOSITORY)
    parser.add_argument("--max-zoom", type=int, default=5)
    args = parser.parse_args()
    build(
        args.output,
        args.charts,
        args.terminal,
        args.edition,
        args.effective,
        args.repository,
        args.max_zoom,
    )
    print(f"Built {args.output}")


if __name__ == "__main__":
    main()
