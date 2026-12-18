"""ATS route designators on the VFR chart (CAA style)."""

from io import BytesIO
from types import SimpleNamespace

import pymupdf
from reportlab.pdfgen.canvas import Canvas

from bleakrock_charts.cartography.drawing import Labels
from bleakrock_charts.cartography.sectional_airways import draw_route_designators
from bleakrock_charts.cartography.uk_airspace import AIRWAY_LIMITS


def test_each_route_run_gets_one_designator_with_class_and_limits():
    a = {"name": "Alpha", "x": 50, "z": 200}
    b = {"name": "Bravo", "x": 650, "z": 500}
    bend = {"name": "BENDS", "x": 350, "z": 200, "intersection": True}
    step = {"name": "LEVEL", "x": 500, "z": 350, "intersection": True}
    legs = [
        {"family": "VOR", "name": "W11", "a": a, "b": b, "sequence": 1},
        {"family": "VOR", "name": "W16", "a": a, "b": bend, "sequence": 1},
        {
            "family": "VOR",
            "name": "W16",
            "a": bend,
            "b": step,
            "sequence": 2,
            "radial_station": "Bravo",
        },
        {
            "family": "VOR",
            "name": "W16",
            "a": step,
            "b": b,
            "sequence": 3,
            "radial_station": "Bravo",
        },
        {"family": "NDB", "name": "A7", "a": a, "b": b, "sequence": 1},
    ]
    page_size = (720, 600)
    buf = BytesIO()
    c = Canvas(buf, pagesize=page_size)
    labels = Labels((0, 0, *page_size), sectional=True)
    placed = draw_route_designators(
        c, SimpleNamespace(point=lambda x, z: (x, z)), legs, labels
    )
    c.showPage()
    c.save()
    # A collinear level-change point does not split the Bravo radial run.
    assert [name for name, *_ in placed] == ["A7", "W11", "W16", "W16"]
    with pymupdf.open(stream=buf.getvalue(), filetype="pdf") as doc:
        text = doc[0].get_text()
    # Each label is printed twice: its white halo, then the ink.
    assert text.count(AIRWAY_LIMITS) == 8
    # The VFR chart shows no IFR significant points, radials or mileages.
    assert "BENDS" not in text and "LEVEL" not in text and "°" not in text
