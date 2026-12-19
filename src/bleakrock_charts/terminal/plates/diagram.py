"""Vector airport plan in PDF points from terminal_ground.extract_ground output.

Plan conventions reference Jeppesen's public Introduction to Jeppesen Navigation
Charts, Airport Chart Legend (PDF pp. 71–75) and Lion International (p. 124). Graphics and labeling are drawn here.
"""

import math

from reportlab.pdfbase.pdfmetrics import stringWidth
from shapely import union_all
from shapely.affinity import scale as shapely_scale
from shapely.affinity import translate
from shapely.geometry import LineString, Point, Polygon, box

from bleakrock_charts.terminal.plates.type import BOLD, REGULAR, feet, grid_position

# UK AIP aerodrome-chart colours. The greys carry a faint warm cast so the plate
# canvas, which turns pure greys into navy tints, leaves them grey.
AERODROME_GREEN = "#bfe0cd"
GRASS_RUNWAY = "#5fac73"
GRASS_EDGE = "#3d8a52"
GRAVEL_RUNWAY = "#b9a27a"
GRAVEL_EDGE = "#7f6a48"
RUNWAY_GREY = "#7d7a77"
RUNWAY_EDGE = "#3e3c3a"
APRON_GREY = "#e2dfdc"
TAXIWAY_TAN = "#f1dcb6"
PAVING_EDGE = "#8a8784"
WINDSOCK_ORANGE = "#f08a24"
HALO_WHITE = "#ffffff"
# The ICAO graded strip either side of the runway centreline and beyond each end.
STRIP_SIDE_M = 75
STRIP_END_M = 60
# Paving narrower than twice this is drawn as taxiway.
APRON_HALF_WIDTH_M = 16
# Largest plan scale, points per metre.
MAX_SCALE = 1.2


def runway_colours(surface):
    """Fill and edge of a runway: grey paving, green grass, brown gravel or dirt."""
    kind = str(surface).casefold()
    if kind in ("paved", "asphalt", "concrete"):
        return RUNWAY_GREY, RUNWAY_EDGE
    if kind in ("grass", "turf"):
        return GRASS_RUNWAY, GRASS_EDGE
    return GRAVEL_RUNWAY, GRAVEL_EDGE


def _path(c, xy, shell, holes=()):
    p = c.beginPath()
    for ring in (shell, *holes):
        if len(ring) < 3:
            continue
        p.moveTo(*xy(*ring[0]))
        for point in ring[1:]:
            p.lineTo(*xy(*point))
        p.close()
    return p


class _LabelLayout:
    """Place annotation footprints and route their leaders in page coordinates."""

    def __init__(self, rect):
        self.frame = box(*rect)
        self.fixed = []
        self.anchors = []
        self.labels = []
        self.leaders = []

    def protect_point(self, xy, radius):
        point = Point(xy)
        self.anchors.append(point)
        self.fixed.append(point.buffer(radius))

    def free(self, geom):
        return (
            self.frame.covers(geom)
            and all(geom.distance(g) > 0.75 for g in self.fixed)
            and all(geom.distance(g) > 1.1 for g in self.labels)
            and all(geom.distance(g) > 0.65 for g in self.leaders)
        )

    def place(self, anchor, width, height, offsets, leader=True):
        ax, ay = anchor
        source = Point(ax, ay)
        # A source can legitimately be located on the runway or inside its
        # own point symbol. A straight segment leaving a convex footprint
        # crosses its boundary once and cannot re-enter.
        avoid = [g for g in self.fixed if g.distance(source) > 0.8]
        # Symbols that overlap at print scale still have distinct centers.
        # Keep every other route clear of their centers, including near the source.
        avoid.extend(p.buffer(0.35) for p in self.anchors if source.distance(p) > 0.1)
        left, bottom, right, top = self.frame.bounds
        seen = set()

        def candidates():
            yield from offsets
            # Extend the search in every direction when nearby objects are dense.
            # The last choice is subject to exactly the same tests as the first.
            for distance in (12, 18, 26, 36, 50, 68, 88, 116):
                for i in range(32):
                    angle = math.tau * i / 32
                    dx, dy = math.cos(angle), math.sin(angle)
                    yield (width * 0.5 + distance) * dx, (height * 0.5 + distance) * dy

        hub = source.buffer(1.5)

        def clear(path):
            # Leaders from one anchor (a threshold's badge and elevation) may
            # meet at that anchor, but must part within 1.5 pt of it.
            tail = path.difference(hub)
            return (
                all(path.distance(g) > 0.45 for g in avoid)
                and all(path.distance(g) > 0.65 for g in self.labels)
                and all(
                    tail.is_empty or other.is_empty or tail.distance(other) > 0.55
                    for other in (g.difference(hub) for g in self.leaders)
                )
            )

        options = []
        for dx, dy in candidates():
            cx = min(right - width / 2, max(left + width / 2, ax + dx))
            cy = min(top - height / 2, max(bottom + height / 2, ay + dy))
            key = round(cx, 2), round(cy, 2)
            if key in seen:
                continue
            seen.add(key)
            x0, y0 = cx - width / 2, cy - height / 2
            x1, y1 = cx + width / 2, cy + height / 2
            q = box(x0, y0, x1, y1)
            if not self.free(q):
                continue
            if not leader:
                self.labels.append(q)
                return cx, cy, q.bounds, None
            ex, ey = min(x1, max(x0, ax)), min(y1, max(y0, ay))
            ports = [(ex, ey)]
            if ax < x0 or ax > x1:
                ports.extend((ex, y0 + height * k) for k in (0.5, 0.15, 0.85))
            if ay < y0 or ay > y1:
                ports.extend((x0 + width * k, ey) for k in (0.5, 0.15, 0.85))
            for port in ports:
                direct = LineString([anchor, port])
                if direct.length >= 1 and clear(direct):
                    self.labels.append(q)
                    self.leaders.append(direct)
                    return cx, cy, q.bounds, direct
            options.append((cx, cy, q, ports))
        # Allow one elbow for anchors enclosed by a close apron cluster. Both
        # segments must clear the same symbols, leaders and type as direct lines.
        exits = []
        for radius in (4, 8, 14, 22):
            for i in range(24):
                angle = i * math.tau / 24
                p = (ax + radius * math.cos(angle), ay + radius * math.sin(angle))
                first = LineString([anchor, p])
                if clear(first):
                    exits.append((p, radius, first))
        for cx, cy, q, ports in options:
            for port in ports:
                ranked = sorted(exits, key=lambda t: math.dist(t[0], port) + t[1])
                for bend, _, first in ranked:
                    second = LineString([bend, port])
                    if (
                        first.distance(q) <= 0.5
                        or second.intersection(q.buffer(-0.05)).length > 0
                    ):
                        continue
                    if not clear(second):
                        continue
                    route = LineString([anchor, bend, port])
                    self.labels.append(q)
                    self.leaders.append(route)
                    return cx, cy, q.bounds, route
        return None

    def place_shape(self, anchor, shapes, gap=1.2):
        """First free footprint polygon, with a direct leader when detached.

        Used for rotated runway-number badges. A footprint within `gap` of
        its anchor needs no leader.
        """
        source = Point(anchor)
        avoid = [g for g in self.fixed if g.distance(source) > 0.8]
        avoid.extend(p.buffer(0.35) for p in self.anchors if source.distance(p) > 0.1)
        for shape in shapes:
            if not self.free(shape):
                continue
            if shape.distance(source) <= gap:
                self.labels.append(shape)
                return shape, None
            port = shape.exterior.interpolate(shape.exterior.project(source))
            route = LineString([anchor, (port.x, port.y)])
            if (
                all(route.distance(g) > 0.45 for g in avoid)
                and all(route.distance(g) > 0.65 for g in self.labels)
                and all(route.distance(g) > 0.55 for g in self.leaders)
            ):
                self.labels.append(shape)
                self.leaders.append(route)
                return shape, route
        return None


def _leader(c, route):
    if route is not None:
        # All annotation lines, including runway-number leaders, use this pen.
        c.setStrokeGray(0)
        c.setLineWidth(0.5)
        p = c.beginPath()
        p.moveTo(*route.coords[0])
        for point in list(route.coords)[1:]:
            p.lineTo(*point)
        c.drawPath(p, stroke=1, fill=0)


def _pick_label(
    c, text, anchor, layout, candidates, font=REGULAR, size=6.4, leader=True
):
    w = stringWidth(text, font, size) + 3.8
    h = size + 2.3
    match = layout.place(anchor, w, h, candidates, leader)
    if match is None:
        return False
    cx, cy, r, route = match
    _leader(c, route)
    _halo(c, cx, cy - size * 0.31, text, font, size)
    return True


def _permanent_labels(field, buildings, existing, min_separation):
    """Physical scene names identify building uses independently of service unlocks."""
    import shapely
    from shapely.ops import polylabel

    points = [(s["x"], s["z"]) for _, s in existing]

    def separation(s):
        return min(
            (math.hypot(s["x"] - x, s["z"] - z) for x, z in points), default=1000
        )

    def area(s):
        return shapely.Polygon(s["polygon"]).area

    chosen = []
    for label, select in (
        ("Terminal", lambda s: "terminal" in s["name"].lower()),
        ("Hangar", lambda s: s["kind"] == "hangar"),
        ("Office", lambda s: "office" in s["name"].lower()),
        ("Briefing hut", lambda s: "briefinghut" in s["name"].lower()),
    ):
        candidates = [s for s in buildings if select(s)]
        if not candidates:
            continue
        # Prefer substantial, spatially distinct examples over multiple labels
        # around the same building or over several small office props.
        candidate = max(
            candidates, key=lambda s: min(separation(s), 220) * math.sqrt(area(s))
        )
        if separation(candidate) < min_separation:
            continue
        x, z = candidate["x"], candidate["z"]
        if (
            label == "Hangar"
            and sum(math.hypot(s["x"] - x, s["z"] - z) < 65 for s in candidates) > 1
        ):
            label = "Hangars"
        chosen.append((label, candidate))
        points.append((x, z))
        if len(chosen) >= 3:
            break
    if not buildings or not field.get("surfaces"):
        return chosen
    # Identify broad movement surfaces near buildings independent of aircraft
    # starting positions. Mask the runways before testing clear width.
    surfaces = [shapely.Polygon(p["polygon"], p["holes"]) for p in field["surfaces"]]
    movement = shapely.union_all(surfaces)
    for runway in field["runways"]:
        coords = [(e["x"], e["z"]) for e in runway["ends"]]
        movement = movement.difference(
            shapely.LineString(coords).buffer(runway["width_m"] / 2 + 6, cap_style=2)
        )
    picks = []
    for poly in shapely.get_parts(movement):
        if poly.geom_type != "Polygon" or poly.area < 1000:
            continue
        p = polylabel(poly, tolerance=2.5)
        pt = {"x": p.x, "z": p.y}
        clearance = poly.boundary.distance(p)
        if (
            clearance >= 13
            and separation(pt) >= min_separation
            and any(math.hypot(b["x"] - p.x, b["z"] - p.y) < 155 for b in buildings)
        ):
            picks.append((clearance, pt))
    if picks:
        chosen.append(("Apron", max(picks, key=lambda item: item[0])[1]))
    return chosen


BARRETTE_PT = 2.6  # smallest printed light bar, as Jeppesen exaggerates barrettes


def _approach_lights(c, xy, end, scale):
    """Draw the approach light configuration to scale (Jeppesen legend item 15).

    A centreline runs from the threshold to the farthest light. Lights at the
    same distance from the threshold form one bar, drawn across its measured
    lateral extent, or at least BARRETTE_PT wide, so a crossbar keeps its
    true width and a single barrette remains visible.
    """
    lamps = end.get("approach_light_fixtures") or []
    if not lamps:
        return None
    rad = math.radians(end["course"])
    ux, uy = math.sin(rad), math.cos(rad)  # landing direction
    px, py = math.cos(rad), -math.sin(rad)  # to the right of it
    tx, ty = xy(end["x"], end["z"])

    def along(lamp):
        return (lamp["x"] - end["x"]) * ux + (lamp["z"] - end["z"]) * uy

    def across(lamp):
        return (lamp["x"] - end["x"]) * px + (lamp["z"] - end["z"]) * py

    stations = []
    for lamp in sorted(lamps, key=along):
        if stations and abs(along(lamp) - along(stations[-1][-1])) < 6:
            stations[-1].append(lamp)
        else:
            stations.append([lamp])
    c.saveState()
    c.setStrokeGray(0.07)
    shapes = []
    far = min(along(lamp) for lamp in lamps)
    if far < 0:
        c.setLineWidth(0.45)
        start = (tx, ty)
        end_pt = (tx + ux * far * scale, ty + uy * far * scale)
        c.line(*start, *end_pt)
        shapes.append(LineString([start, end_pt]))
    c.setLineWidth(0.9)
    for group in stations:
        s = sum(map(along, group)) / len(group) * scale
        lo = min(map(across, group)) * scale
        hi = max(map(across, group)) * scale
        mid = (lo + hi) / 2
        half = max((hi - lo) / 2, BARRETTE_PT / 2)
        cx, cy = tx + ux * s + px * mid, ty + uy * s + py * mid
        bar = (
            (cx - px * half, cy - py * half),
            (cx + px * half, cy + py * half),
        )
        c.line(*bar[0], *bar[1])
        shapes.append(LineString(bar))
    c.restoreState()
    return union_all(shapes).convex_hull.buffer(0.45)


# Jeppesen man-made obstacle (legend item 27): an open Λ over a position dot.
OBSTACLE_SHAPE = ((-2.4, -0.4), (0, 5.6), (2.4, -0.4))
OBSTACLE = Polygon(OBSTACLE_SHAPE).buffer(0.9)


def _obstacle(c, sx, sy):
    c.saveState()
    c.setStrokeGray(0.05)
    c.setFillGray(0.05)
    c.setLineWidth(0.6)
    c.setLineJoin(0)
    p = c.beginPath()
    p.moveTo(sx + OBSTACLE_SHAPE[0][0], sy + OBSTACLE_SHAPE[0][1])
    for dx, dy in OBSTACLE_SHAPE[1:]:
        p.lineTo(sx + dx, sy + dy)
    c.drawPath(p, stroke=1, fill=0)
    c.circle(sx, sy + 0.6, 0.55, stroke=0, fill=1)
    c.restoreState()


def _grid_text(coord, positive, negative):
    """Edge grid value in km. The zero line needs no direction: 0 km."""
    if abs(coord) < 1e-6:
        return "0 km"
    return f"{positive if coord > 0 else negative} {abs(coord) / 1000:g} km"


SCALE_STEPS = (50, 100, 200, 250, 500, 1000, 2000, 2500, 5000)


def scale_bar_values(longest_pt, scale_pt_per_m, metres_per_unit, min_gap_pt=17):
    """Round graduations for one scale bar: (step, count) in its own units.

    Chooses the largest total of 2-6 round steps, each at least `min_gap_pt`
    long so the graduation labels stay apart, that fits in `longest_pt`.
    """
    per_unit = scale_pt_per_m * metres_per_unit
    best = None
    for step in SCALE_STEPS:
        if step * per_unit < min_gap_pt:
            continue  # graduation labels would collide
        for count in (6, 5, 4, 3, 2):
            if step * count * per_unit <= longest_pt:
                total = step * count
                if best is None or total > best[0] * best[1]:
                    best = (step, count)
                break
    return best or (SCALE_STEPS[0], 1)


def _scale_bars(c, x0, y0, longest, scale):
    """Separate graduated Feet and Metres bars sharing a zero (legend item 29)."""
    c.saveState()
    label_w = stringWidth("Metres", REGULAR, 5.4) + 3
    zero = x0 + label_w
    extent = []
    for row, (name, unit) in enumerate((("Metres", 1.0), ("Feet", 0.3048))):
        step, count = scale_bar_values(longest - label_w, scale, unit)
        base = y0 + row * 11
        length = step * count * unit * scale
        c.setFillGray(1)
        c.rect(x0 - 3, base - 2.5, label_w + length + 16, 11, fill=1, stroke=0)
        c.setFillGray(0)
        c.setStrokeGray(0)
        c.setLineWidth(0.55)
        c.line(zero, base, zero + length, base)
        c.setFont(REGULAR, 5.4)
        c.drawString(x0, base - 0.5, name)
        c.setFont(REGULAR, 4.9)
        for i in range(count + 1):
            tick = zero + i * step * unit * scale
            c.line(tick, base, tick, base + 2.4)
            c.drawCentredString(tick, base + 3.4, f"{i * step:g}")
        extent.append(zero + length + 8)
    c.restoreState()
    return box(x0 - 4, y0 - 3, max(extent), y0 + 20)


def _halo(c, x, y, text, font=REGULAR, size=6.3, align="center"):
    """Plain AIP lettering: navy type on a thin white halo, no box."""
    width = stringWidth(text, font, size)
    left = {"left": x, "center": x - width / 2, "right": x - width}[align]
    c.saveState()
    c.setStrokeColor(HALO_WHITE)
    c.setLineWidth(1.7)
    c.setLineJoin(1)
    t = c.beginText(left, y)
    t.setFont(font, size)
    t.setTextRenderMode(1)
    t.textOut(text)
    c.drawText(t)
    c.restoreState()
    c.setFont(font, size)
    c.setFillGray(0)
    c.drawString(left, y, text)


def _runs_width(runs):
    return sum(stringWidth(text, font, size) for text, font, size in runs)


def _draw_runs(c, x, y, runs):
    for text, font, size in runs:
        c.setFont(font, size)
        c.drawString(x, y, text)
        x += stringWidth(text, font, size)


def _callout(c, lines, anchor, layout, candidates):
    """A UK AIP information box: white, navy-ruled, with a leader to its point.

    Each line is a list of (text, font, size) runs.
    """
    width = max(_runs_width(line) for line in lines) + 6
    height = 8 * len(lines) + 3
    match = layout.place(anchor, width, height, candidates)
    if match is None:
        return False
    cx, cy, r, route = match
    _leader(c, route)
    c.setFillGray(1)
    c.setStrokeGray(0)
    c.setLineWidth(0.5)
    c.rect(r[0], r[1], width, height, fill=1, stroke=1)
    c.setFillGray(0)
    y = r[3] - 8
    for line in lines:
        _draw_runs(c, cx - _runs_width(line) / 2, y + 0.6, line)
        y -= 8
    return True


def _around(width, height, near=(10, 18, 28, 40, 54, 70)):
    """Footprint centre offsets in rings around an anchor."""
    for d in near:
        for i in range(16):
            angle = math.tau * i / 16
            yield (
                (width / 2 + d) * math.cos(angle),
                (height / 2 + d) * math.sin(angle),
            )


def field_extent(field, nearby):
    """World polygon of the aerodrome: runway strips, paving and buildings."""
    parts = []
    for r in field["runways"]:
        (x1, z1), (x2, z2) = [(e["x"], e["z"]) for e in r["ends"]]
        length = math.hypot(x2 - x1, z2 - z1)
        if length < 0.01:
            continue
        ux, uz = (x2 - x1) / length, (z2 - z1) / length
        # The ICAO graded strip either side of the centreline and beyond each end.
        axis = LineString(
            [
                (x1 - ux * STRIP_END_M, z1 - uz * STRIP_END_M),
                (x2 + ux * STRIP_END_M, z2 + uz * STRIP_END_M),
            ]
        )
        parts.append(axis.buffer(r["width_m"] / 2 + STRIP_SIDE_M, cap_style=2))
    for s in field.get("surfaces", []):
        if len(s["polygon"]) >= 3:
            parts.append(Polygon(s["polygon"]).buffer(0))
    for b in nearby:
        if len(b["polygon"]) >= 3:
            parts.append(Polygon(b["polygon"]).buffer(0))
    return union_all(parts).convex_hull.buffer(18, join_style=1)


def _fit(extent, rect, insets, pad):
    """Largest scale and centre that keep the aerodrome clear of the inset boxes."""
    x, y, w, h = rect
    frame = box(x + pad, y + pad, x + w - pad, y + h - pad)
    blocked = union_all([box(*b).buffer(5) for b in insets]) if insets else None
    west, south, east, north = extent.bounds
    cx, cz = (west + east) / 2, (south + north) / 2
    fw, fh = frame.bounds[2] - frame.bounds[0], frame.bounds[3] - frame.bounds[1]
    high = min(fw / max(east - west, 1), fh / max(north - south, 1), MAX_SCALE)
    mx, my = frame.centroid.x, frame.centroid.y

    def placed(scale, ox, oy):
        return translate(
            shapely_scale(translate(extent, -cx, -cz), scale, scale, origin=(0, 0)),
            mx + ox,
            my + oy,
        )

    def where(scale):
        room_x = max(0.0, (fw - (east - west) * scale) / 2)
        room_y = max(0.0, (fh - (north - south) * scale) / 2)
        offsets = sorted(
            {
                (room_x * i / 6, room_y * j / 6)
                for i in range(-6, 7)
                for j in range(-6, 7)
            },
            key=lambda o: math.hypot(*o),
        )
        for ox, oy in offsets:
            shape = placed(scale, ox, oy)
            if frame.covers(shape) and (
                blocked is None or not shape.intersects(blocked)
            ):
                return ox, oy
        return None

    low = high * 0.2
    best = where(low)
    if best is None:
        # Crowded corners: centre the field at the smallest trial scale.
        return low, cx, cz, mx, my
    top = where(high)
    if top is not None:
        low, best = high, top
    else:
        for _ in range(14):
            mid = (low + high) / 2
            found = where(mid)
            if found is None:
                high = mid
            else:
                low, best = mid, found
    return low, cx, cz, mx + best[0], my + best[1]


def _surface_parts(surfaces):
    """Split paving into aprons (broad) and taxiways (narrow), as world polygons."""
    import shapely

    polys = [
        Polygon(s["polygon"], [h for h in s["holes"] if len(h) >= 3]).buffer(0)
        for s in surfaces
        if len(s["polygon"]) >= 3
    ]
    if not polys:
        return [], []
    paving = union_all(polys)
    r = APRON_HALF_WIDTH_M
    broad = paving.buffer(-r, join_style=2).buffer(r + 0.5, join_style=2)
    broad = broad.intersection(paving)
    taxiways = []
    for part in shapely.get_parts(paving.difference(broad)):
        # Long narrow strips are taxiways; corner slivers stay apron.
        if part.area > (2 * r) ** 2 * 1.5:
            taxiways.append(part)
        elif part.area > 0:
            broad = broad.union(part)
    aprons = [p for p in shapely.get_parts(broad) if p.area > 1]
    return aprons, taxiways


def _shape_path(c, xy, geom):
    import shapely

    p = c.beginPath()
    for poly in shapely.get_parts(geom):
        if poly.geom_type != "Polygon":
            continue
        for ring in (poly.exterior, *poly.interiors):
            coords = list(ring.coords)
            if len(coords) < 3:
                continue
            p.moveTo(*xy(*coords[0]))
            for point in coords[1:]:
                p.lineTo(*xy(*point))
            p.close()
    return p


def _runway_marks(c, r, a, b, width_pt, scale):
    """Threshold bars, painted designators, centreline and edge lights."""
    (ax, ay), (bx, by) = a, b
    d = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / d, (by - ay) / d
    px, py = -uy, ux
    half = width_pt / 2
    paved = r["surface"] == "Paved"
    c.saveState()
    if paved and half > 1.05 and d > 40:
        c.setLineWidth(0.45)
        c.setStrokeGray(1)
        c.setDash(3, 3)
        lead = min(d * 0.2, 4 + width_pt * 2.2)
        c.line(ax + ux * lead, ay + uy * lead, bx - ux * lead, by - uy * lead)
        c.setDash()
    if paved and width_pt >= 4:
        bars = 6 if width_pt >= 7 else 4
        length = min(5.0, max(1.6, 30 * scale))
        c.setStrokeGray(1)
        c.setLineWidth(max(0.35, width_pt / (bars * 3.2)))
        for (sx, sy), (vx, vy), ident in (
            ((ax, ay), (ux, uy), r["ends"][0]["ident"]),
            ((bx, by), (-ux, -uy), r["ends"][1]["ident"]),
        ):
            for k in range(bars):
                off = -half * 0.8 + (k + 0.5) * (1.6 * half / bars)
                ox, oy = sx + px * off + vx * 1.0, sy + py * off + vy * 1.0
                c.line(ox, oy, ox + vx * length, oy + vy * length)
            size = min(7.0, width_pt * 0.78)
            if size >= 3.2:
                tx = sx + vx * (length + 1.6 + size * 0.1)
                ty = sy + vy * (length + 1.6 + size * 0.1)
                c.saveState()
                c.translate(tx, ty)
                # The number reads from the approach, its foot to the threshold.
                c.rotate(math.degrees(math.atan2(vy, vx)) - 90)
                c.setFillGray(1)
                c.setFont(BOLD, size)
                c.drawCentredString(0, 0, ident)
                c.restoreState()
    if r.get("edge_lights_stock") and width_pt >= 2.5:
        step = max(60 * scale, 7.0)
        count = int(d // step)
        c.setStrokeGray(0)
        c.setFillGray(1)
        c.setLineWidth(0.3)
        for k in range(count + 1):
            t = 0 if count == 0 else k * d / count
            for side in (-1, 1):
                c.circle(
                    ax + ux * t + px * side * (half + 1.1),
                    ay + uy * t + py * side * (half + 1.1),
                    0.75,
                    stroke=1,
                    fill=1,
                )
    c.restoreState()


def _along_footprint(cx, cy, ux, uy, tw, th=8):
    return Polygon(
        [
            (cx + ux * a + uy * b, cy + uy * a - ux * b)
            for a, b in (
                (-tw / 2, -th / 2),
                (tw / 2, -th / 2),
                (tw / 2, th / 2),
                (-tw / 2, th / 2),
            )
        ]
    )


def _along_angle(ux, uy):
    angle = math.degrees(math.atan2(uy, ux))
    if angle > 90:
        angle -= 180
    if angle <= -90:
        angle += 180
    return angle


def _bearing_arrow(c, layout, end, anchor, inward, half):
    """The runway bearing beside its threshold: ◄ 030°, arrow in the landing direction."""
    ux, uy = inward
    text = f"{round(end['course']) % 360 or 360:03}°"
    tw = stringWidth(text, BOLD, 6.2) + 9
    for depth in (0.14, 0.22, 0.3, 0.08, 0.38):
        for side in (1, -1):
            for gap in (6, 10, 14):
                off = side * (half + gap)
                cx = anchor[0] + ux * depth * end["_length_pt"] - uy * off
                cy = anchor[1] + uy * depth * end["_length_pt"] + ux * off
                shape = _along_footprint(cx, cy, ux, uy, tw)
                if layout.free(shape):
                    layout.labels.append(shape)
                    angle = _along_angle(ux, uy)
                    c.saveState()
                    c.translate(cx, cy)
                    c.rotate(angle)
                    flip = (
                        1 if abs(math.degrees(math.atan2(uy, ux)) - angle) < 1 else -1
                    )
                    c.setFillGray(0)
                    c.setFont(BOLD, 6.2)
                    c.drawCentredString(-flip * 2.5, -2.2, text)
                    tip = flip * tw / 2
                    head = c.beginPath()
                    head.moveTo(tip, 0)
                    head.lineTo(tip - flip * 4.2, 1.9)
                    head.lineTo(tip - flip * 4.2, -1.9)
                    head.close()
                    c.drawPath(head, fill=1, stroke=0)
                    c.restoreState()
                    return True
    return False


def draw_ground(c, rect, airport, ground, insets=()):
    """Draw the aerodrome plan north-up, to scale, in a bottom-left (x, y, w, h) rect.

    The plan follows the UK AIP aerodrome chart: green aerodrome grass, grey
    runways with their markings, grey aprons, tan taxiways and navy
    buildings, plain halo labels and boxed threshold callouts. `insets` are
    page rectangles (x0, y0, x1, y1) for the caller's information boxes; the
    aerodrome is scaled and placed clear of them. Returns the scale in
    points per metre.
    """
    name = airport["name"] if isinstance(airport, dict) else str(airport)
    field = ground.get("airports", ground).get(name, ground)
    runways = field["runways"]
    ends = field["ends"]
    x, y, w, h = rect
    if not runways or w <= 0 or h <= 0:
        return None
    c.saveState()
    frame = c.beginPath()
    frame.rect(x, y, w, h)
    c.clipPath(frame, stroke=0)
    c.setFillGray(1)
    c.rect(x, y, w, h, fill=1, stroke=0)
    allpoints = [(e["x"], e["z"]) for e in ends]
    surfaces = field.get("surfaces", [])
    for s in surfaces:
        allpoints.extend(s["polygon"])
    real_bounds = (
        min(p[0] for p in allpoints),
        min(p[1] for p in allpoints),
        max(p[0] for p in allpoints),
        max(p[1] for p in allpoints),
    )
    buildings = [
        s
        for s in field.get("structures", [])
        if s["built_stock"] and s["kind"] not in ("tree", "rock", "light", "windsock")
    ]
    # Limit the plan to the airfield; an associated remote tower may be many miles away.
    nearby = [
        s
        for s in buildings
        if real_bounds[0] - 240 < s["x"] < real_bounds[2] + 240
        and real_bounds[1] - 240 < s["z"] < real_bounds[3] + 240
    ]
    extent = field_extent(field, nearby)
    pad = min(30, w * 0.08, h * 0.08)
    scale, cx, cz, px0, py0 = _fit(extent, rect, insets, pad)

    def xy(wx, wz):
        return (px0 + (wx - cx) * scale, py0 + (wz - cz) * scale)

    # Aerodrome grass, then paving, buildings and runways.
    c.setFillColor(AERODROME_GREEN)
    c.drawPath(_shape_path(c, xy, extent), fill=1, stroke=0)
    aprons, taxiways = _surface_parts(surfaces)
    for geom, fill in ((aprons, APRON_GREY), (taxiways, TAXIWAY_TAN)):
        if not geom:
            continue
        c.setFillColor(fill)
        c.setStrokeColor(PAVING_EDGE)
        c.setLineWidth(0.3)
        c.drawPath(_shape_path(c, xy, union_all(geom)), fill=1, stroke=1, fillMode=0)
    for s in nearby:
        c.setFillGray(0.0 if s["kind"] == "hangar" else 0.18)
        c.setStrokeGray(0.0)
        c.setLineWidth(0.3)
        c.drawPath(_path(c, xy, s["polygon"]), fill=1, stroke=1)
    for obj in field.get("structures", []):
        if obj["kind"] != "windsock" or not obj["built_stock"]:
            continue
        sx, sy = xy(obj["x"], obj["z"])
        c.setStrokeGray(0)
        c.setFillColor(WINDSOCK_ORANGE)
        c.setLineWidth(0.48)
        c.line(sx, sy - 2.5, sx, sy + 2)
        cone = c.beginPath()
        cone.moveTo(sx, sy + 2.7)
        cone.lineTo(sx + 4.5, sy + 1.0)
        cone.lineTo(sx, sy + 0.3)
        cone.close()
        c.drawPath(cone, stroke=1, fill=1)
    layout = _LabelLayout((x + 3, y + 3, x + w - 3, y + h - 3))
    for b in insets:
        layout.fixed.append(box(*b).buffer(1.5))
    for r in runways:
        e1, e2 = r["ends"]
        ax, ay = xy(e1["x"], e1["z"])
        bx, by = xy(e2["x"], e2["z"])
        dx, dy = (bx - ax), (by - ay)
        d = math.hypot(dx, dy)
        if d < 0.01:
            continue
        ux, uy = dx / d, dy / d
        half = max(0.6, r["width_m"] * scale / 2)
        crossx, crossy = -uy * half, ux * half
        p = c.beginPath()
        p.moveTo(ax + crossx, ay + crossy)
        p.lineTo(bx + crossx, by + crossy)
        p.lineTo(bx - crossx, by - crossy)
        p.lineTo(ax - crossx, ay - crossy)
        p.close()
        fill, edge = runway_colours(r["surface"])
        c.setFillColor(fill)
        c.setStrokeColor(edge)
        c.setLineWidth(0.35)
        c.drawPath(p, fill=1, stroke=1)
        _runway_marks(c, r, (ax, ay), (bx, by), half * 2, scale)
    layout.fixed.extend(
        g for e in ends if (g := _approach_lights(c, xy, e, scale)) is not None
    )
    if isinstance(airport, dict) and "x" in airport:
        layout.protect_point(xy(airport["x"], airport["z"]), 3.3)
    labels = []
    for f in field.get("facilities", []):
        if f["enabled_stock"] and f.get("points"):
            labels.append((f["kind"], f["points"][0]))
    labels.extend(
        _permanent_labels(field, nearby, labels, min(95, max(18, 5.5 / scale)))
    )
    for _, p in labels:
        layout.protect_point(xy(p["x"], p["z"]), 1.5)
    for e in ends:
        layout.protect_point(xy(e["x"], e["z"]), 0.5)
    elevation = min(e["elevation_ft"] for e in ends)
    for obj in nearby:
        if obj["kind"] in ("tower", "mast") and obj["top_ft"] >= elevation + 50:
            ox, oy = xy(obj["x"], obj["z"])
            layout.protect_point((ox, oy), 1.5)
            # Labels and leaders keep clear of the whole symbol, not only its base.
            layout.fixed.append(translate(OBSTACLE, ox, oy))
    for r in runways:
        axis = LineString([xy(e["x"], e["z"]) for e in r["ends"]])
        layout.fixed.append(
            axis.buffer(max(0.60, r["width_m"] * scale / 2) + 1.2, cap_style=2)
        )
    callouts = []
    for r in runways:
        a, b = r["ends"]
        p, q = xy(a["x"], a["z"]), xy(b["x"], b["z"])
        dx, dy = q[0] - p[0], q[1] - p[1]
        d = math.hypot(dx, dy)
        ux, uy = dx / d, dy / d
        half = max(0.6, r["width_m"] * scale / 2)
        # UK AIP aerodrome charts give runway dimensions in metres along the runway.
        label = f"{round(r['length_m'])}m x {round(r['width_m'])}m"
        tw = stringWidth(label, REGULAR, 6.4) + 2
        for fraction, gap in (
            (f, g) for g in (6, 9, 13, 18) for f in (0.5, 0.42, 0.58, 0.34, 0.66)
        ):
            for side in (1, -1):
                lx = p[0] + dx * fraction + uy * side * (half + gap)
                ly = p[1] + dy * fraction - ux * side * (half + gap)
                footprint = _along_footprint(lx, ly, ux, uy, tw)
                if layout.free(footprint):
                    break
            else:
                continue
            break
        else:
            raise ValueError(
                f"Unable to place runway dimensions for {name} {r['pair']}"
            )
        c.saveState()
        c.translate(lx, ly)
        c.rotate(_along_angle(ux, uy))
        c.setFont(REGULAR, 6.4)
        c.setFillGray(0)
        c.drawCentredString(0, -2.2, label)
        c.restoreState()
        layout.labels.append(footprint)
        for e, anchor, inward in ((a, p, (ux, uy)), (b, q, (-ux, -uy))):
            e["_length_pt"] = d
            _bearing_arrow(c, layout, e, anchor, inward, half)
            del e["_length_pt"]
            ee = e.get("pavement_threshold_ft")
            if ee is None:
                ee = e["elevation_ft"]
            lines = [
                [
                    ("Rwy ", REGULAR, 6.2),
                    (e["ident"], BOLD, 6.2),
                    (" Thr Elev ", REGULAR, 6.2),
                    (feet(ee), BOLD, 6.2),
                ],
                [(grid_position(e["x"], e["z"]), REGULAR, 5.8)],
            ]
            # Outside the runway end first, then to either side of it.
            ox, oy = -inward[0], -inward[1]
            spots = [
                (ox * dist + inward[1] * lat, oy * dist - inward[0] * lat)
                for dist in (30, 44, 18, 60)
                for lat in (0, 34, -34, 52, -52)
            ]
            callouts.append((lines, anchor, spots))
    for lines, anchor, spots in callouts:
        width = max(_runs_width(line) for line in lines) + 6
        _callout(c, lines, anchor, layout, spots + list(_around(width, 19)))
    obstructions = []
    for obj in nearby:
        if obj["kind"] not in ("tower", "mast") or obj["top_ft"] < elevation + 50:
            continue
        sx, sy = xy(obj["x"], obj["z"])
        _obstacle(c, sx, sy)
        obstructions.append(
            (f"{feet(obj['top_ft'])} ({feet(obj['top_ft'] - elevation)})", sx, sy)
        )
    if isinstance(airport, dict) and "x" in airport:
        sx, sy = xy(airport["x"], airport["z"])
        c.setFillGray(1)
        c.setStrokeGray(0)
        c.setLineWidth(0.48)
        c.circle(sx, sy, 3.0, stroke=1, fill=1)
        for off in (-1.35, 1.35):
            c.line(sx - 2.3, sy + off, sx + 2.3, sy + off)
            c.line(sx + off, sy - 2.3, sx + off, sy + 2.3)
        radio = field.get("radios", [])
        families = [
            r["kind"]
            for r in radio
            if math.hypot(r["x"] - airport["x"], r["z"] - airport["z"]) < 5
        ]
        msg = "ARP" + (" / " + " / ".join(families) if families else "")
        _pick_label(
            c,
            msg,
            (sx, sy),
            layout,
            [
                (dx, dy)
                for dx in (-32, 33, -53, 54, -78, 79, -98, 98)
                for dy in (15, -16, -28, 29, 42, -43)
            ],
            size=6.4,
            font=BOLD,
        )

    # On each side of the field, fan dense apron labels in geographic order.
    # Matching the order of the labels and their source points keeps short,
    # direct sightlines between adjacent hangars, ramps and services.
    groups = {}
    for text, p in labels:
        ax, ay = xy(p["x"], p["z"])
        side = 1 if ax >= px0 else -1
        groups.setdefault(side, []).append((text, ax, ay))
    for direction, group in groups.items():
        ordered = sorted(group, key=lambda t: (t[2], t[1]))
        centers = []
        for _, _, ay in ordered:
            centers.append(max(ay, centers[-1] + 13) if centers else ay)
        drift = sum(cy - entry[2] for cy, entry in zip(centers, ordered)) / len(centers)
        for (text, ax, ay), cy in zip(ordered, centers):
            shift = cy - drift - ay
            spots = [
                (direction * d, shift + dy)
                for dy in (0, -4, 4, -9, 9, -15, 15, -23, 23)
                for d in (36, 50, 68, 86)
            ]
            _pick_label(c, text, (ax, ay), layout, spots, size=6.6, font=BOLD)
    for text, sx, sy in obstructions:
        _pick_label(
            c,
            text,
            (sx, sy),
            layout,
            [(14, 5), (-14, 5), (18, -5), (-18, -5), (26, 8), (-26, 8)],
            size=6,
        )
    c.restoreState()
    return scale
