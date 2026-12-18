"""UK AIP presentation of the departure text.

The departure designer stores take-off minima, obstacle notes, route and VCOA
instructions in an upper-case form. The plates print the same content, in the
same order, in the UK AIP's mixed case: "Rwy 27:", RIGHT/LEFT turn words in
capitals, altitudes in feet without commas ("1384 ft"), climb gradients in
per cent with the ft/NM figure ("6.4% (390 ft/NM)") and visibility in metres
("400 ft / 2800 m").

The labels 8260.46K ¶2-1-1.l(2)-(3) prints bold/underlined are set in bold
type by splitting each paragraph into regular and bold runs.
"""

import re
from fractions import Fraction

from reportlab.pdfbase.pdfmetrics import stringWidth

from bleakrock_charts.terminal.plates.type import BOLD, REGULAR, ink
from bleakrock_charts.uk import gradient as gradient_text
from bleakrock_charts.uk import visibility_m

# Template words of departure.py, departure_radial.py and the 8260.46K
# standard notes. Words outside this list (station identifiers, airway
# names, airport and procedure names) keep their capitals, as on Jeppesen
# charts ("Use MORTON 1A", "at or above 6000 ft, then on W11").
_LOWER = set(
    """
    A ABOVE ADVISE ALL AN AND APPROVAL ARE AT BEFORE BEGINNING BELOW BY CHART
    CLEARANCE CLEARS CLIMB CLIMBING CLOSE-IN CONDITIONS COURSE COVERAGE CROSS
    CROSSING DIRECT DO ELEV ELEVATION EXCEED EXPECT EXTENDING FLY FOR FROM HAS
    HEADING HOLD HOLDING IF IN INBOUND INCREASE INTERCEPT IS JOIN LEAST LEAVING
    LEG LEGS LOW MAINTAIN MAXIMUM MINIMUM MINIMUMS MINUTE NOT OBSTACLE OBSTACLES
    OBTAIN OF ON ONLY OR OUTBOUND PASSING PROCEED PROCEEDING REGIONAL REMAIN
    REQUESTING RUNWAY SEE SPEED STANDARD TERRAIN TERRAIN/OBSTACLE
    TERRAIN/OBSTACLES THE THEN TO TOWARD TURN TURNS UNABLE UNTIL UP USE VISUAL
    WHEN WITH WITHIN AIRPORT CENTERLINE TAKE-OFF TAKEOFF
    NORTHBOUND NORTHEASTBOUND EASTBOUND SOUTHEASTBOUND SOUTHBOUND
    SOUTHWESTBOUND WESTBOUND NORTHWESTBOUND
    """.split()
)
_UPPER = set(
    "ATC DER DME IFR KIAS KT MSL AMSL AGL NDB NM SM VCOA VOR VOR/DME RIGHT LEFT".split()
)
_SPECIAL = {"RWY": "Rwy", "RWYS": "Rwys", "TAKEOFF": "take-off"}

_RUNWAYS = r"(?:\d{1,2}[LRC]?(?:(?:, ?|/| AND )\d{1,2}[LRC]?)*)"
# Labels that 8260.46K ¶2-1-1.l(2)-(3) prints bold/underlined.
LABEL = re.compile(
    rf"TAKE-?OFF (?:RWYS?|RUNWAYS?) {_RUNWAYS}:"
    r"|TAKE-?OFF ALL (?:RWYS|RUNWAYS):"
    rf"|VCOA (?:(?:RWYS?|RUNWAYS?) {_RUNWAYS}|ALL (?:RWYS|RUNWAYS)):"
    rf"|RWYS? {_RUNWAYS} LOW, CLOSE-IN OBSTACLES:"
    rf"|RWYS? {_RUNWAYS} TAKE-?OFF MINIMUMS OBSTACLES:"
    rf"|RWYS? {_RUNWAYS}:"
    r"|ALL RWYS:"
    r"|TAKE-?OFF MINIMUMS:|TAKE-?OFF OBSTACLE NOTES:|DEPARTURE PROCEDURE:|VCOA:",
    re.IGNORECASE,
)


def _runway_words(text):
    return re.sub(r"\bRUNWAYS?\b", lambda m: "RWY" + m[0][6:], text, flags=re.I)


def label_text(label):
    """A bold label in the house style: 8260.46K words, Jeppesen spelling."""
    s = _runway_words(label.upper()).replace("TAKEOFF", "TAKE-OFF")
    m = re.fullmatch(rf"(RWYS?) ({_RUNWAYS})(.*):", s)
    if m:
        rest = m[3].strip()
        rest = {
            "LOW, CLOSE-IN OBSTACLES": " Low, Close-in Obstacles",
            "TAKE-OFF MINIMUMS OBSTACLES": " Take-off Minimums Obstacles",
            "": "",
        }[rest]
        return f"{m[1].capitalize()} {m[2]}{rest}:"
    if s == "ALL RWYS:":
        return "All Rwys:"
    return s


def feet_text(value):
    """Feet in UK AIP form, no thousands separator: 1384 -> "1384 ft"."""
    n = float(str(value).replace(",", ""))
    return f"{round(n)} ft" if n >= 100 or n == round(n) else f"{n:g} ft"


def visibility_text(value):
    """A statute-mile design visibility as metres: 1.75 -> "2800 m"."""
    return visibility_m(Fraction(str(value)).limit_denominator(8))


def climb_text(gradient):
    """A climb gradient: "6.4% (390 ft/NM)"."""
    return gradient_text(float(str(gradient).replace(",", "")))


def _vis_match(m):
    whole, frac = m[1], m[2]
    value = Fraction(int(whole or 0)) + (Fraction(frac) if frac else 0)
    return visibility_text(value)


def _word(word):
    key = word.upper()
    if key in _SPECIAL:
        return _SPECIAL[key]
    if key in _UPPER:
        return key
    if key in _LOWER:
        return word.lower()
    return word


def _sentences(text):
    out = []
    capital = True
    for i, ch in enumerate(text):
        if capital and ch.isalpha():
            ch = ch.upper()
            capital = False
        elif capital and not ch.isspace() and ch not in "(\"'":
            capital = False
        out.append(ch)
        if ch in ".:" and (i + 1 == len(text) or text[i + 1] == " "):
            capital = True
    return "".join(out)


def body_text(text):
    """Departure text in UK AIP case and units."""
    s = str(text).replace("°G", "°")
    # Ceiling-visibility pairs before any other number ("400-1 3/4").
    held = []

    def hold(value):
        held.append(value)
        return f"\x00{len(held) - 1}\x00"

    s = re.sub(
        r"\b(\d{3,5})-(?:(\d+) (\d/\d)|(\d/\d)|(\d+(?:\.\d+)?))(?![\d/])",
        lambda m: hold(
            m[1]
            + " ft / "
            + visibility_text(
                Fraction(int(m[2] or 0)) + Fraction(m[3] or m[4] or m[5] or 0)
            )
        ),
        s,
    )
    s = re.sub(
        r"\b(\d[\d,]*) ?(?:FT/NM|ft/NM|′/NM)",
        lambda m: hold(climb_text(m[1].replace(",", ""))),
        s,
    )
    s = re.sub(
        r"\b(\d[\d,]*(?:\.\d+)?) ?(?:FT|ft)\b",
        lambda m: hold(feet_text(m[1])),
        s,
    )
    s = re.sub(r"\b(\d[\d,]*)′", lambda m: hold(feet_text(m[1])), s)
    # Bare altitudes after a climb or crossing word (8260.46K omits units).
    s = re.sub(
        r"(?i)\b(TO|ABOVE|BELOW|AT|LEAVING) (\d[\d,]{2,})\b"
        r"(?![°′\-/\d]|[.,]\d| ?(?:NM|KIAS|KT|DME|SM|MIN|MINUTE))",
        lambda m: m[1] + " " + hold(feet_text(m[2])),
        s,
    )
    s = re.sub(r"\b(?:(\d+) )?(\d/\d)\b", lambda m: hold(_vis_match(m)), s)
    s = re.sub(r"\bMSL\b", "AMSL", s)
    # A route letter after a digit (MORTON 1A) is part of the designator.
    s = re.sub(r"(?<!\d)[A-Za-z][A-Za-z/\-]*", lambda m: _word(m[0]), s)
    s = re.sub(r"\x00(\d+)\x00", lambda m: held[int(m[1])], s)
    # British spelling in the published text.
    return re.sub(r"\bcenterline\b", "centre line", s)


def runs(text):
    """Split departure text into (text, font) runs with the labels in bold."""
    text = str(text)
    out = []
    at = 0
    for m in LABEL.finditer(text):
        # A label starts a paragraph or follows a sentence.
        before = text[: m.start()].rstrip()
        if before and before[-1] not in ".:":
            continue
        if m.start() > at:
            out.append((_sentences(body_text(text[at : m.start()])), REGULAR))
        out.append((label_text(m[0]), BOLD))
        at = m.end()
    if at < len(text):
        out.append((_sentences(body_text(text[at:])), REGULAR))
    return [(s, f) for s, f in out if s.strip()]


def plain(text):
    """The house-style text without the font runs."""
    return " ".join(s.strip() for s, _ in runs(text))


def wrap(paragraphs, size, width):
    """Lines of (word, font) tokens; paragraphs are lists of runs."""
    lines = []
    for paragraph in paragraphs:
        words = [
            (w, font) for chunk, font in paragraph for w in chunk.split() if w.strip()
        ]
        line, used = [], 0.0
        for w, font in words:
            space = stringWidth(" ", line[-1][1], size) if line else 0
            need = stringWidth(w, font, size)
            if line and used + space + need > width:
                lines.append(line)
                line, used, space = [], 0.0, 0
            line.append((w, font))
            used += space + need
        lines.append(line)
    return lines


def line_width(line, size):
    total = 0.0
    for i, (w, font) in enumerate(line):
        if i:
            total += stringWidth(" ", line[i - 1][1], size)
        total += stringWidth(w, font, size)
    return total


def draw_line(c, x, y, line, size, color="#151515"):
    """One wrapped line, each bold or regular run set in a single string."""
    groups = []
    for w, font in line:
        if groups and groups[-1][1] == font:
            groups[-1][0].append(w)
        else:
            groups.append(([w], font))
    for i, (words, font) in enumerate(groups):
        s = " ".join(words) + (" " if i + 1 < len(groups) else "")
        ink(c, x, y, s, size, font, color=color)
        x += stringWidth(s, font, size)
    return x


class RichBlock:
    """A ruled 10-9A text section with a bold heading and bold 8260.46K labels."""

    def __init__(self, title, paragraphs, left, right, size=7.7):
        self.title = title
        self.paragraphs = [runs(p) for p in paragraphs]
        self.left, self.right, self.size = left, right, size

    def lines(self):
        return wrap(self.paragraphs, self.size, self.right - self.left - 13)

    @property
    def height(self):
        return (13.2 if self.title else 4) + 9.6 * len(self.lines()) + 3

    def draw(self, c, y):
        c.setStrokeGray(0.4)
        c.setLineWidth(0.4)
        c.line(self.left, y, self.right, y)
        if self.title:
            ink(c, self.left + 4, y - 9.2, self.title, 7.8, BOLD)
        else:
            y += 9.2
        for line in self.lines():
            y -= 9.6
            draw_line(c, self.left + 7, y - 8.4, line, self.size)
        return y - 16.2
