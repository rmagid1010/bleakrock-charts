# UK CAA and NATS chart conventions

The Bleakrock charts follow the presentation of UK Civil Aviation Authority (CAA) and NATS aeronautical information. The VFR chart is styled on the CAA ICAO 1:250 000 and 1:500 000 VFR charts. The IFR chart is styled on the UK AIP ENR 6 *Lower ATS Routes* charts. The terminal book is styled on the UK AIP AD 2 aerodrome, SID and instrument approach charts. The airspace, routes and procedures are fictional and were designed for the simulator. The charts are for simulation only.

The earlier design notes in this folder record the FAA and Jeppesen references the series was first built from. Where they disagree with this page, this page describes what the generator now prints.

## Units and number formats

These apply on every sheet and plate. The helpers are in `src/bleakrock_charts/uk.py`.

| Item | Format | Example |
|---|---|---|
| VOR and DME frequencies | MHz to two decimals | `114.50` |
| Communications frequencies | MHz to three decimals | `A/G 122.800` |
| NDB frequencies | whole kHz | `421` |
| DME channel | `CH`, the number and X or Y | `CH92X`, `CH74Y` |
| Altitudes | feet AMSL, no thousands separator and no prime mark | `7600` |
| Flight levels | at or above the transition altitude | `FL190` |
| Heights | in brackets after the altitude | `1500 (516)` |
| Visibility | metres; kilometres from 5 km | `1600 m`, `8 km` |
| Climb gradients | percentage, then feet per NM | `3.8% (230 ft/NM)` |
| Runway lengths and widths | metres | `1200 × 30 m` |

The transition altitude is 18000 ft throughout Bleakrock. Statute-mile visibilities from the procedure design are converted at 1600 m per statute mile, then rounded to 50 m below 800 m and to 100 m below 5 km.

## VFR chart (ICAO 1:250 000)

- **Colours.** The chart follows the CAA ICAO 1:500 000 legend (Version 2, 2008), which the 1:250 000 sheets share. Civil aeronautical information is printed in one blue (`#2b3a8f`): aerodromes, navaids, VRPs, obstacles, MEFs and controlled airspace. ATZs are maroon (`#a3195b`), the colour the CAA uses for government aerodromes and airspace restrictions.
- **Lettering.** Aeronautical lettering is a condensed bold sans, as on the CAA sheets; PT Sans Narrow (SIL Open Font Licence) stands in for it. Labels sit on a white halo rather than in boxes, except VRP and navaid boxes.
- **Terrain.** The lowland is left almost white. Pale stone and tan tints follow through the hills to warm browns on the summits, under warm brown hill shading, with brown contours every 500 ft and brown contour values. Spot heights are upright. The sea and lakes are pale blue with a blue coastline. The FAA sectional tints and heavy relief shading are no longer used.
- **Controlled airspace.** Class E has a heavy pecked blue boundary. A lavender tint band runs inside the outer limit of controlled airspace (CAS) only. Lines without a band are level changes within CAS, such as a CTR inside its CTA or an airway joining a CTA. Airspace whose lower limit is the surface (a CTR or ATZ) has a pale pink fill. Each area is lettered inside its boundary, unboxed: the name and type with the class letter reversed out of a filled square, then the vertical limits and the aerodrome frequency, for example `MORTON CTA` `E`, `700' AGL+`, `A/G 122.800`. A CTA is lettered on its north and south sides. As on the CAA charts, altitudes carry a prime and limits with an FL195 ceiling are written with a plus after the base (`SFC+`).
- **Airways.** Each ATS route is Class E from 1200 ft AGL to FL195 and is drawn like the other Class E airspace. Its designator and class are lettered along the route over its limits, for example `W11` `E`, `1200' AGL+`. The VFR chart prints no radials, mileages or intersection names. Use the IFR chart for those.
- **Class G and Class C.** Class G is the airspace outside controlled airspace and is not lettered. Class C begins at FL195.
- **Aerodrome traffic zones.** An ATZ is a circle of 2 NM radius, or 2.5 NM where the longest runway exceeds 1850 m, from the surface to 2000 ft above aerodrome level. It is drawn as a ring of maroon beads over the pink surface fill and is not lettered: the aerodrome label carries the A/G frequency. An ATZ wholly within CAS is not charted.
- **Aerodromes.** A civil aerodrome with a hard runway is a blue ring with four ticks at north, east, south and west, and its runway bars inside. An unpaved strip, with limited facilities, is a plain blue ring. A runway of 8070 ft or more is drawn to scale. The label reads the name in bold capitals and the elevation, over the identifier and the A/G frequency: `MORTON 1376`, `MTN A/G 122.800`. Runway length, lighting (`LIT`) and AVGAS are in the margin index.
- **Radio navigation aids.** VORs, DMEs and NDBs are blue. A VOR has a compass rose, which is aligned to grid north because Bleakrock has no magnetic variation. The navaid box stacks the identifier, the frequency and the facility, as on the CAA charts: `MTN`, `114.5`, `DME`. A co-located NDB adds `NDB 421`; an NDB alone reads `NDB`, `BC`, `506`. VHF frequencies drop a trailing zero (`114.5`, `113.75`). The DME channel is in ENR 4.1 of the AIP.
- **Visual reference points (VRPs).** A VRP is a blue cross within a circle, linked to a blue box headed `VRP` with the name in capitals. The five-letter designator (VPxxx) is kept only for links and the route format; the planner and the AIP name VRPs by name.
- **Obstacles and MEFs.** Obstacles of 300 ft AGL or more are charted in blue with their elevation AMSL and their height AGL in brackets. Each 10 NM grid square has a large violet-blue maximum elevation figure (MEF) in thousands of feet, with the hundreds as a raised superscript, for example 3².

## IFR chart (ENR 6 Lower ATS Routes)

- **Palette.** Navy ink (`#1d2d6e`) on white land, with a pale blue sea and blue coastline. Every route uses the same line weight and ink.
- **Route designators.** The former Victor airways V11–V17 are now W11–W17. The ICAO non-RNAV designator letters W, A, B, G and R are used. Each designator is in a white box.
- **Minimum levels.** The MEA and MOCA are printed above the designator, in feet below 18000 ft and as a flight level above it. MCAs and MTAs keep their route and grid direction, for example `W11 S to W15 NE 9600`.
- **Navaids.** The box gives the name, then the frequency, identifier and DME channel, for example `114.50  BS  CH92X`. An NDB at the same site is shown as `NDB 232`. Morse code is not printed.
- **Aerodromes.** The label gives the name in capitals, the elevation and the longest runway in metres. `G` marks an unpaved runway.
- **Terminal airspace.** CTAs are drawn as solid violet lines and CTRs as dashed violet lines. Class G is not shaded.
- **Area minimum altitude.** The former OROCA figures are labelled AMA. Each figure is the highest terrain (plus 300 ft) or obstacle within 4 NM of the 10 NM grid square, plus the 2000 ft mountainous-area margin, rounded up to 100 ft.

## Terminal book (AD 2)

- **Page references.** The charts are numbered in UK AIP order. `AD 2-BS-2-1` is the aerodrome chart, `-6-n` a SID and `-8-n` an instrument approach chart. VOR approaches are numbered from 8-1 and NDB approaches from 8-6. A continuation sheet takes the next page number. The book still numbers charts in series internally (10-9, 13-1) for the atlas links.
- **Ink and layout.** The plates are printed in AIP navy (`#25348a`) with navy tints in place of greys, in the layout of the UK AIP AD 2 charts. The chart title and `AD ELEV` are at the top left. The aerodrome name and the procedure title are at the top right.
- **Foot of the page.** Each chart has `AERO INFO DATE` and the edition at the bottom left. The AIP page reference, for example `AD 2-BS-8-1`, is printed large at the bottom right with the book page number below it.
- **Aerodrome chart.** The plan fills the page, as on the UK AIP charts. The aerodrome is pale green. Paved runways are grey, with threshold bars, painted designators, a dashed centreline and edge lights. Grass runways are darker green and gravel runways brown. Aprons are light grey, taxiways tan and buildings navy. Labels are plain navy type with leaders, and there is no grid. Each threshold has a boxed callout (`Rwy 03 Thr Elev 1200` over its grid position) and a bearing arrow (`030°`) beside the runway. The runway dimensions read along the runway (`1218m x 25m`). Obstacles show elevation and, in brackets, height above the aerodrome (`1431 (231)`). Boxes over the plan give the bearing and elevation notes (top left), the runway and apron surfaces (top right) and the COM and lighting table (bottom right). The scale bars and grid north arrow are at the bottom left.
- **Aerodrome data.** The second sheet (`AD 2-BS-2-2`) gives the COM table and the runway table, headed *Runway characteristics and declared distances*, with TORA/LDA and width in metres. It also gives the take-off minima and the alternate planning minima, with the ceiling in feet and the visibility in metres, followed by the departure notes.
- **SIDs.** Departures are named in the UK form, for example `MORTON 1A` (coded `MTN 1A`). The banner reads *Standard Instrument Departure*. Climb gradients show both the percentage and ft/NM.
- **Instrument approach charts.** The header has an MSA rose, a COM table and a table of the AD elevation, threshold elevation, transition altitude and `BEARINGS ARE GRID`. The missed approach and numbered notes follow. The minima are a horizontal OCA (OCH) table, with aircraft categories A to D across the page and the visibility below. Circling minima are headed VM(C)OCA (OCH) and give each category's speed.
- **Procedure design.** The protected areas, gradients and circling radii are still designed to the FAA TERPS criteria described in the [approach method](terminal-approach-method.md). For this reason the circling categories keep the TERPS speeds of 90, 120, 140 and 165 kt. The UK presentation does not change the obstacle assessment.

## References

- CAA, *VFR Reporting Points*: the blue box and cross-in-circle symbol. [caa.co.uk/publication/download/17400](https://caa.co.uk/publication/download/17400)
- CAA, *Aeronautical Chart ICAO 1:500 000, Reference to Air Information* (Version 2, 2008): colours, airspace banding, ATZ beads, surface fill, aerodrome and navaid symbols, MEFs. [UK half-mil legend, December 2008](https://www.dhpc.org.uk/assets/files/competitions/UK_HALF_LEGEND_A4_Dec_08.pdf)
- NATS, *UK AIP ENR 6 – En-route charts* and *AD 2 – Aerodromes*. [nats-uk.ead-it.com](https://nats-uk.ead-it.com/)
- ICAO Annex 4, *Aeronautical Charts*: chart titles and symbology.
