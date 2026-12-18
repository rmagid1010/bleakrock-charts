"""Contrast of atlas inks against nominal backdrops, before antialiasing."""

from tools import night_charts as night


def luminance(color):
    def linear(byte):
        c = byte / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = map(linear, bytes.fromhex(color))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def check(inks, backgrounds, minimum=4.5):
    for ink in inks:
        for bg in backgrounds:
            ratio = (luminance(ink) + 0.05) / (luminance(bg) + 0.05)
            assert ratio >= minimum, (ink, bg, ratio)


def test_sectional_inks_against_terrain_water_and_shore():
    backgrounds = list(night.RELIEF.values())
    for day in ("d8e8f6", "78abca"):
        backgrounds.append(
            bytes(map(round, night.sectional(*bytes.fromhex(day)))).hex()
        )
    check(
        [
            night.VFR[key]
            for key in (
                "252421",
                "076390",
                "86395e",
                "1f4e9c",
                "5a6f9c",
                "337ca4",
                "3986a7",
                "55524a",
            )
        ],
        backgrounds,
    )


def test_enroute_inks_against_land_sea_and_coast():
    # ENR 6 leaves Class G unshaded, so only the three coastal inks lie behind.
    backgrounds = list(night.COAST.values())
    check(
        [night.IFR[key] for key in ("1d2d6e", "252421", "5b6aa3", "8e7fb8")],
        backgrounds,
    )
    check([night.IFR[key] for key in ("687eab", "c1bfc0", "a3acd3")], backgrounds, 3)


def test_plate_inks_and_black_label_backing():
    check([night.PLATE["151515"]], night.PLATE_BASE.values())
    check(
        [night.PLATE[key] for key in ("274e90", "a22266", "164b6c")],
        [night.PLATE["ffffff"], night.PLATE_BASE["d4ebf6"]],
    )


def test_pdf_commands_map_fill_and_stroke_but_not_text():
    content = b".113725 .176471 .431373 rg\n.556863 .498039 .721569 RG\n(1 0 0 rg) Tj"
    mapped = night.night_stream(content, "ifr").splitlines()
    for line, key in zip(
        mapped[:2], (night.IFR["1d2d6e"], night.IFR["8e7fb8"]), strict=True
    ):
        assert bytes(round(float(n) * 255) for n in line.split()[:3]).hex() == key
    assert mapped[2] == b"(1 0 0 rg) Tj"
