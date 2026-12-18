"""UK CAA / NATS lettering conventions shared by every chart and plate.

The charts follow the presentation of the UK AIP and the CAA's ICAO VFR
charts (ICAO Annex 4, CAP 1032 and the UK AIP GEN 2.3 chart symbols):

* VHF navigation frequencies have two decimals (114.50) and VHF
  communication frequencies three (122.800), as the UK AIP prints them for
  8.33 kHz channelling. NDB frequencies are whole kHz.
* A DME channel prints with its mode letter: CH92X, CH74Y.
* Vertical positions are altitudes in feet below the transition altitude and
  flight levels at or above it. Bleakrock adopts the 18,000 ft transition
  altitude of the UK Airspace Modernisation Strategy, which clears the
  island's highest terrain (22,700 ft) only above the summit areas, so every
  published level above it is a flight level.
* Thousands are never separated by a comma or a prime: 4000, (516).
* Bleakrock aerodromes have no ATS unit. Their common frequency is published
  as an Air/Ground Communication Service (A/G), the UK service that gives
  traffic and aerodrome information without ATC instructions.
"""

import math

from bleakrock_charts.frequencies import dme_channel

TRANSITION_ALTITUDE_FT = 18000
UPPER_CLASS_C_FL = 195  # UK upper airspace (Class C) begins at FL195.
METRES_PER_SM = 1609.344
AG = "A/G"


def nav_mhz(value):
    """VOR, DME-paired and ILS frequencies: 114.50, 109.55."""
    return f"{float(value):.2f}"


def com_mhz(value):
    """VHF voice frequencies, 8.33 kHz style: 122.800."""
    return f"{float(value):.3f}"


def khz(value):
    """NDB frequencies in whole kHz: 393."""
    return f"{float(value):g}"


def radio(value, family):
    """The tuning figure for a navaid family (NDB in kHz, otherwise MHz)."""
    return khz(value) if family == "NDB" else nav_mhz(value)


def channel(value):
    """The paired DME channel with its mode: CH92X, CH74Y."""
    ch = dme_channel(value)
    return f"CH{ch}" if ch.endswith("Y") else f"CH{ch}X"


def flight_level(ft, up=True):
    """A flight level number rounded to whole hundreds of feet."""
    hundreds = ft / 100
    return math.ceil(hundreds - 1e-9) if up else math.floor(hundreds + 1e-9)


def level(ft, up=True):
    """An altitude below the transition altitude, otherwise a flight level.

    Minimum levels round up (``up=True``) so a flight level never falls below
    the altitude it replaces. 7600 → "7600", 18600 → "FL190".
    """
    ft = round(ft)
    if ft < TRANSITION_ALTITUDE_FT:
        return str(ft)
    number = flight_level(ft, up)
    if up:
        number = math.ceil(number / 10) * 10
    return f"FL{number}"


def level_ft(ft, up=True):
    """``level`` with a unit for running text: "7600 ft" or "FL190"."""
    text = level(ft, up)
    return text if text.startswith("FL") else f"{text} ft"


def height(ft):
    """A height in brackets, as the UK AIP prints OCH and QFE heights: (516)."""
    return f"({round(ft)})"


def vertical_limits(lower, upper):
    """UK airspace limits, lower then upper: "SFC-FL195", "700 AGL-FL195"."""
    return f"{lower}-{upper}"


def visibility_m(sm):
    """A statute-mile visibility as the UK metric minimum, to 100 m below 5 km.

    1 SM → 1600 m, ½ SM → 800 m, 3 SM → 4800 m (ICAO Annex 3 reporting
    steps: 50 m below 800 m, 100 m to 5 km, then whole km), to the nearest
    step, as the conventional 1 SM = 1600 m equivalence does.
    """
    metres = float(sm) * METRES_PER_SM
    if metres < 790:
        return f"{round(metres / 50) * 50} m"
    if metres < 4950:
        return f"{round(metres / 100) * 100} m"
    return f"{round(metres / 1000)} km"


def gradient(ft_per_nm):
    """A climb gradient as the UK AIP prints it: 3.8% (230 ft/NM)."""
    percent = ft_per_nm / 6076.12 * 100
    return f"{percent:.1f}% ({round(ft_per_nm)} ft/NM)"


def atz_radius_nm(longest_runway_m):
    """UK ATZ: 2 NM radius, 2.5 NM where the longest runway exceeds 1850 m."""
    return 2.5 if longest_runway_m > 1850 else 2.0
