"""Rebuild a chart-generator cache from the atlas data committed in this repository.

The full generator reads the Deadstick game files. The atlas data in
``site/map`` (``features.json`` and ``profile-terrain.bin``) is produced from
those files by the upstream project and committed with every edition. This
module turns it back into the cache layout ``bleakrock-charts enroute
--from-cache`` expects, so the UK VFR and ENR 6 charts can be regenerated
without a game install, for example in GitHub Actions.

The result is a faithful *preview*: aerodromes, runways, radio aids, VRPs and
terrain come from the atlas, but the terrain is the atlas's 64 m profile grid,
and settlements, rivers and scenery landmarks are not in the atlas data.
"""

import gzip
import json
from pathlib import Path

import numpy as np
from PIL import Image

from bleakrock_charts.cartography.terrain import TINTS

ROOT = Path(__file__).resolve().parents[1]
ATLAS = ROOT / "site" / "map"
FT = 0.3048
SEA = (164, 196, 222)


def read_profile(path):
    """Decode profile-terrain.bin: a JSON header, then per-row delta-coded uint16."""
    header, body = gzip.decompress(Path(path).read_bytes()).split(b"\n", 1)
    meta = json.loads(header)
    cells = np.frombuffer(body, "<u2").reshape(meta["height"], meta["width"])
    cells = np.cumsum(cells.astype(np.uint32), axis=1) & 0xFFFF
    estimated = (cells & 0x8000) > 0
    feet = (cells & 0x7FFF).astype(np.float32)
    return meta, feet, estimated


def world_point(group, bounds):
    west, south, east, north = bounds
    return west + group["x"] * (east - west), north - group["y"] * (north - south)


def airports(features):
    bounds = features["world_bounds_m"]
    sites = []
    for group in features["groups"]:
        a = group["airport"]
        x, z = world_point(group, bounds)
        navs = {n["type"]: n for n in group.get("navaids", [])}
        vor, ndb = navs.get("VOR/DME"), navs.get("NDB")
        runways = [
            {
                "name": r["ends"],
                "x": r["center_m"][0],
                "z": r["center_m"][1],
                "heading": r["course_deg"],
                "width_m": r["width_ft"] * FT,
                "length_m": r["length_m"],
                "surface": r["surface"],
            }
            for r in a.get("runways", [])
        ]
        paved = any(r["surface"] == "Paved" for r in runways)
        kind = "Major" if vor else ("Minor" if paved else "Strip")
        site = {
            "name": a["name"],
            "ident": a["ident"],
            "scene_name": a["name"],
            "id": group["id"].upper(),
            "x": x,
            "z": z,
            "elevation_m": a["elevation_ft"] * FT,
            "kind": kind,
            "region": "Bleakrock",
            "property": "Airport",
            "chart_role": "airport",
            "fuel_stock": bool(a.get("fuel")),
            "fuel_upgrade": False,
            "runway_lighting": bool(a.get("lighting")),
            "runway_edge_lights_stock": 10 if a.get("lighting") else 0,
            "unicom_mhz": a.get("unicom") or 122.8,
            "vor": vor["frequency"] if vor else None,
            "vor_kind": "VOR/DME" if vor else None,
            "dme_available": bool(vor),
            "ndb": ndb["frequency"] if ndb else None,
            "runways": runways,
        }
        if vor:
            site.update(vor_x=x, vor_z=z, vor_elevation_m=site["elevation_m"])
        if ndb:
            site.update(
                ndb_x=x, ndb_z=z, ndb_elevation_m=site["elevation_m"], ndb_range_nm=40
            )
        sites.append(site)
    return sites


def build(out, atlas=ATLAS):
    """Write terrain.npz, island.png and data.json into ``out``; return the features."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    features = json.loads((Path(atlas) / "features.json").read_text(encoding="utf-8"))
    meta, feet, _ = read_profile(Path(atlas) / "profile-terrain.bin")
    elevation = feet * FT
    elevation[elevation <= 0] = -20
    points = np.pad(elevation, ((0, 1), (0, 1)), mode="edge")
    np.savez_compressed(out / "terrain.npz", elevation=points, max_elevation=points)

    levels = [t[0] for t in TINTS]
    colours = np.array(
        [[int(t[1][i : i + 2], 16) for i in (1, 3, 5)] for t in TINTS],
        np.uint8,
    )
    index = np.clip(np.searchsorted(levels, feet, side="right") - 1, 0, len(levels) - 1)
    image = colours[index]
    image[elevation <= 0] = SEA
    Image.fromarray(image[::-1]).save(out / "island.png")

    data = {
        "build": str(features["game_build"]),
        "scene": "World2",
        "airports": airports(features),
        "towers": [],
        "landmarks": [],
        "rivers": [],
        "lakes": [],
        "terrain": {
            "x0": meta["west"],
            "z0": meta["south"],
            "spacing": float(meta.get("step", 64.0)),
            "basemap_bounds": [-65536, -65536, 65536, 65536],
            "ocean_world_y_m": 0.0,
            "native_spacing_m": float(meta.get("step", 64.0)),
        },
    }
    (out / "data.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    return features


def reporting_points(features):
    """The VRPs at their published atlas positions, for ``reporting.resolve``."""
    west, south, east, north = features["world_bounds_m"]
    return [
        {
            "ident": p["ident"],
            "name": p["name"],
            "kind": p["kind"],
            "x": west + p["x"] * (east - west),
            "z": north - p["y"] * (north - south),
            "airports": [
                dict(a, detailed=True, reason="atlas position") for a in p["airports"]
            ],
        }
        for p in features["reporting_points"]
    ]


def render_charts(cache, out, features, edition=None, effective=None, dpi=150):
    """Run the UK enroute generator (VFR + ENR 6) on the rebuilt cache."""
    import types

    import bleakrock_charts.reporting as reporting
    from bleakrock_charts.enroute import generate

    points = reporting_points(features)
    # Scenery landmarks are not in the atlas data, so reuse the published VRPs.
    reporting.resolve = lambda data, maxima, specs=None: [dict(p) for p in points]
    args = types.SimpleNamespace(
        from_cache=Path(cache),
        game=None,
        cache=None,
        terrain_step=4,
        chart="both",
        source_only=False,
        terminal_procedures=None,
        out=Path(out),
        dpi=dpi,
        edition=edition,
        effective=effective,
        build=str(features["game_build"]),
    )
    generate.run(args)
    return Path(out)
