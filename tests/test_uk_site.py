"""The UK site tools: upstream sync transform, atlas cache, navdata and AIP pages."""

import json
from pathlib import Path

import pytest

from tools import uk_aip, uk_atlas_cache, uk_site, uk_sync

ROOT = Path(__file__).resolve().parents[1]
FEATURES = json.loads((ROOT / "site/map/features.json").read_text(encoding="utf-8"))


def test_sync_renames_victor_airways_to_uk_designators():
    text = b'{"id": "V11", "via": "V17", "other": "V18 V1 AV11 B9"}'
    assert (
        uk_sync.ukify("x.json", text)
        == b'{"id": "W11", "via": "W17", "other": "V18 V1 AV11 B9"}'
    )
    assert uk_sync.ukify("terrain.bin", b"V11") == b"V11"


def test_committed_data_is_already_in_uk_form():
    for name in uk_sync.FILES:
        path = ROOT / name
        if not name.endswith(".bin"):
            assert uk_sync.ukify(name, path.read_bytes()) == path.read_bytes(), name


def test_profile_terrain_decodes_to_aerodrome_elevations():
    meta, feet, _ = uk_atlas_cache.read_profile(ROOT / "site/map/profile-terrain.bin")
    west, south, east, north = FEATURES["world_bounds_m"]
    for group in FEATURES["groups"][:6]:
        x = west + group["x"] * (east - west)
        z = north - group["y"] * (north - south)
        cell = feet[
            int((z - meta["south"]) / meta["step"]),
            int((x - meta["west"]) / meta["step"]),
        ]
        assert abs(cell - group["airport"]["elevation_ft"]) < 100, group["id"]


def test_cache_airports_carry_runways_and_radio_aids():
    sites = {s["ident"]: s for s in uk_atlas_cache.airports(FEATURES)}
    assert len(sites) == len(FEATURES["groups"])
    morton = sites["MTN"]
    assert morton["vor"] and morton["ndb"] and morton["kind"] == "Major"
    assert morton["runways"] and morton["runways"][0]["length_m"] > 1000


@pytest.fixture(scope="module")
def data():
    centre = [FEATURES["groups"][0]["airport"]["runways"][0]["center_m"][0], 0.0]
    airspace = {
        "routes": [],
        "terminal_areas": [{"name": "Morton", "radius_nm": 6.4, "center": centre}],
        "surface_areas": [{"name": "Morton", "radius_nm": 4.2, "center": centre}],
        "enroute_area": {"floor_agl_ft": 1200, "half_width_nm": 4},
    }
    sites = uk_atlas_cache.airports(FEATURES)
    nav = uk_site.navdata(FEATURES, airspace, sites)
    nav["preview"] = True
    return nav


def test_navdata_uses_uk_formats(data):
    assert {n["type"] for n in data["navaids"]} == {"VOR/DME", "NDB"}
    vor = next(n for n in data["navaids"] if n["type"] == "VOR/DME")
    assert len(vor["freq"].split(".")[1]) == 2 and vor["channel"].startswith("CH")
    assert all(a["ag"] == "122.800" for a in data["aerodromes"])
    kinds = {z["type"] for z in data["airspace"]}
    assert kinds == {"CTA", "CTR", "ATZ"}
    atz = next(z for z in data["airspace"] if z["type"] == "ATZ")
    assert atz["radius_nm"] in (2.0, 2.5) and atz["lower"] == "SFC"
    assert len(data["vrps"]) == len(FEATURES["reporting_points"])


def test_aip_pages_follow_the_uk_layout(tmp_path, data):
    meta = {
        "edition": "PREVIEW",
        "effective": "Not for release",
        "upstream_edition": "v1.6.1",
        "upstream_commit": "abc",
        "repository": "rmagid1010/bleakrock-charts",
        "upstream": "RISCfuture/bleakrock-charts",
        "charts": "Rendered from atlas data",
    }
    uk_aip.generate(tmp_path, data, meta)
    pages = {p.name for p in tmp_path.glob("*.html")}
    for page in (
        "index.html",
        "gen-2-1.html",
        "enr-2-1.html",
        "enr-3-1.html",
        "enr-4-1.html",
        "enr-4-4.html",
        "ad-1-3.html",
        "ad-2-mtn.html",
    ):
        assert page in pages, page
    assert len([p for p in pages if p.startswith("ad-2-")]) == len(FEATURES["groups"])
    morton = (tmp_path / "ad-2-mtn.html").read_text(encoding="utf-8")
    for text in (
        "AD 2.MTN.12 Runway physical characteristics",
        "AD 2.MTN.13 Declared distances",
        "MORTON RADIO",
        "122.800",
        "PREVIEW",
        "<svg",
    ):
        assert text in morton, text
    assert "UNICOM" not in morton and "Victor" not in morton
    gen = (tmp_path / "gen-2-1.html").read_text(encoding="utf-8")
    assert "18000 ft" in gen and "grid" in gen
