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


META = {
    "edition": "PREVIEW",
    "effective": "Not for release",
    "upstream_edition": "v1.6.1",
    "upstream_commit": "abc",
    "repository": "rmagid1010/bleakrock-charts",
    "upstream": "RISCfuture/bleakrock-charts",
    "charts": "Rendered from atlas data",
}


def test_aip_pages_follow_the_uk_layout(tmp_path, data):
    uk_aip.generate(tmp_path, data, META)
    pages = {p.name for p in tmp_path.glob("*.html")}
    for page in (
        "index.html",
        "amdt.html",
        "sups.html",
        "aics.html",
        "gen-0-6.html",
        "enr-0-1.html",
        "ad-0-1.html",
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
        "MTN AD 2.12 RUNWAY PHYSICAL CHARACTERISTICS",
        "MTN AD 2.13 DECLARED DISTANCES",
        'href="ad-2-mtn.html#ad2-24"',
        "MORTON RADIO",
        "122.800",
        "PREVIEW",
        "<svg",
    ):
        assert text in morton, text
    assert "UNICOM" not in morton and "Victor" not in morton
    cover = (tmp_path / "index.html").read_text(encoding="utf-8")
    for text in (
        "Information on this eAIP",
        "NOTAM incorporated in this Amendment",
        "New/cancelled/replaced AIP SUP",
        "New/cancelled/replaced AIC",
        "Changes in this issue",
        "PART 3 - AERODROMES (AD)",
    ):
        assert text in cover, text
    gen = (tmp_path / "gen-2-1.html").read_text(encoding="utf-8")
    assert "18000 ft" in gen and "grid" in gen


def test_navdata_carries_the_vfr_chart_mefs():
    sites = uk_atlas_cache.airports(FEATURES)
    cell = {"bounds_m": [0, 0, 18520, 18520], "ft": 2700}
    airspace = {"routes": [], "mef": [cell]}
    assert uk_site.navdata(FEATURES, airspace, sites)["mef"] == [cell]


def book(path):
    """A terminal book: an index, then Morton with a two-page chart, then Oakden."""
    import pymupdf

    document = pymupdf.open()
    for n in range(6):
        document.new_page(width=396, height=612).insert_text((40, 60), f"page {n + 1}")
    document.set_toc(
        [
            [1, "Aerodrome index", 1],
            [1, "Morton  MTN", 2],
            [2, "AD 2-MTN-2-1 Aerodrome chart", 2],
            [2, "AD 2-MTN-2-2 Aerodrome data", 3],
            [2, "AD 2-MTN-8-1 VOR/DME-A", 5],
            [1, "Oakden  OKN", 6],
            [2, "AD 2-OKN-2-1 Aerodrome chart", 6],
        ]
    )
    document.save(path)


def test_terminal_book_is_split_into_one_pdf_per_chart(tmp_path, data):
    import pymupdf

    book(tmp_path / "book.pdf")
    index = uk_site.terminal_index(tmp_path / "book.pdf")
    assert [(c["page"], c["last"]) for c in index["MTN"]] == [(2, 2), (3, 4), (5, 5)]
    assert [(c["page"], c["last"]) for c in index["OKN"]] == [(6, 6)]
    uk_site.split_terminal(tmp_path / "book.pdf", index, tmp_path / "charts" / "ad2")
    data_sheet = index["MTN"][1]
    assert data_sheet["file"] == "ad2/mtn/ad-2-mtn-2-2-aerodrome-data.pdf"
    with pymupdf.open(tmp_path / "charts" / data_sheet["file"]) as single:
        assert [p.get_text().strip() for p in single] == ["page 3", "page 4"]
    assert len(data_sheet["images"]) == 2
    for chart in index["MTN"] + index["OKN"]:
        assert (tmp_path / "charts" / chart["file"]).exists()
        assert all((tmp_path / "charts" / i).exists() for i in chart["images"])

    uk_aip.generate(tmp_path / "aip", data, META, index)
    morton = (tmp_path / "aip" / "ad-2-mtn.html").read_text(encoding="utf-8")
    assert 'href="charts/ad2/mtn/ad-2-mtn-8-1-vor-dme-a.pdf"' in morton
    assert "Terminal-Charts.pdf#page" not in morton
