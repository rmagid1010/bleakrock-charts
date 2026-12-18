# Bleakrock pilot chart pack

For *Deadstick – Bush Pilot Simulator Demo*, Steam build **27120041**. Use the VFR chart to find a pass or recognise an aerodrome, the ENR 6 lower ATS routes chart to plan a radio route, and the terminal book to brief a departure or approach. These independent, simulation-only charts follow UK CAA and NATS conventions: an ICAO 1:250 000 VFR chart, an ENR 6 en-route chart and UK AIP AD 2 aerodrome, SID and instrument approach charts. Each sheet and plate prints its revision, effective date and game build, `REV 1.6.1  EFF 15 DEC 26  BUILD 27120041`. The effective date is the UTC date of publication.

© 2026 [Tim Morgan](https://tim.codes/) · [Chart updates, flight planner and AIP](https://rmagid1010.github.io/bleakrock-charts/)

| Open | What to look for |
|---|---|
| [VFR chart](Bleakrock-VFR-Sectional.pdf) | Terrain, water, landmarks, visual reference points (VRPs), aerodromes, ATZs, radio aids and controlled airspace. The left margin indexes aerodromes and named geographic features by grid square. |
| [ENR 6 lower ATS routes chart](Bleakrock-IFR-Enroute.pdf) | ATS routes, navaid frequencies, radials and bearings, distances, minimum levels and crossing restrictions. Navy aerodrome symbols identify the four aerodromes with published approaches. Lighter blue identifies the others. |
| [Terminal chart book](Bleakrock-Terminal-Charts.pdf) | Open the PDF bookmarks or select an aerodrome on page 1. Each aerodrome section starts with its aerodrome chart (AD 2-2) and runway information, followed by any SID (AD 2-6) and the instrument approach charts (AD 2-8). |

**North and units.** Use the simulator compass. All charted courses use grid north, with X east and Z north. Distances are nautical miles (NM), altitude and elevation are feet above the game’s sea level (AMSL), airspace limits marked AGL are above local ground, and visibility is in metres. The transition altitude is 18000 ft; levels above it are flight levels (FL190). Navaid frequencies are printed to two decimals (114.50) and communications frequencies to three (122.800). Print the two en-route sheets at actual size for 1:250 000, or use their graphic scales at any zoom.

**Aerodrome remarks.** Open a runway aerodrome's entry in the [AIP](https://rmagid1010.github.io/bleakrock-charts/aip/ad-1-3.html) and read AD 2.20 for its remarks. Airports with nothing to report show none. The remarks combine in-game descriptions with surveyed facilities, windsocks and hazards. Wildlife reports come from the game text. Their occurrence in the simulation is unconfirmed. “Thld” means runway threshold.

## Reading the enroute sheets

**VFR chart.** Small open black circles mark all 15 settlements and the village of Penance. Three Corners lies 3 NM north of Morton on the way to Boyce. An aerodrome label gives the name and identifier, the elevation and the Air/Ground (A/G) frequency. Runway length in metres, lighting (`LIT`) and AVGAS are in the margin index. Blue maximum elevation figures include terrain and surveyed obstructions in each measured grid square. In surveyed areas the contours are 500 ft apart vertically, with heavier lines every 2500 ft.

The VFR chart follows the CAA 1:250 000 legend. Civil aerodromes, navaids and controlled airspace are blue. Class E airspace has a pecked blue boundary, with a lavender band inside the outer limit of controlled airspace; a line without a band is a level change inside it. Airspace from the surface has a pale pink fill. Each CTR and CTA is lettered inside its boundary with its name, its class in a filled square, its vertical limits and the aerodrome frequency, for example `MORTON CTA` `E`, `700' AGL+`; the plus means up to FL195. An aerodrome traffic zone (ATZ) is a ring of maroon beads, 2 NM in radius (2.5 NM for runways over 1850 m), from the surface to 2000 ft above the aerodrome; the aerodrome label gives its A/G frequency. A navaid box reads identifier, frequency and type, for example `MTN`, `114.5`, `DME`. Class G, outside controlled airspace, is not lettered.

The paler blue bands carry the airways, which are Class E from 1200 ft AGL to FL195. Read the boxed designator, such as `W11`. Use the ENR 6 chart for radials, distances, minimum levels and crossing restrictions.

**ENR 6 lower ATS routes.** W routes use VOR/DME. The former Victor airways V11–V17 are now W11–W17. The number beside a VOR course is a radial **from** the station. A, B, G and R routes use NDBs. Their arrowed bearings point **toward** the beacon. Tune VORs in MHz and NDBs in kHz. All five island VORs provide cockpit DME, which measures slant range.

VOR route terrain checks use 2 NM primary and 3 NM total half-widths, widened with the tracking distance. Turns use full-size protection. Read the minimum en-route altitude (MEA) above each route designator; above 18000 ft it is a flight level. An asterisk identifies a lower minimum obstruction clearance altitude (MOCA) when applicable. Boxed mileages span successive stations, and plain mileages break the route at fixes. An X flag calls for a crossing or turning altitude check. When changing airways, look up the incoming and outgoing legs in the directional table. `N/E` means that transfer is unavailable. For example, W17 from Beggs toward Sparks has an 11300 ft MEA to KELVO, a 16100 ft minimum turning altitude at KELVO, and a 16000 ft MEA onward to Sparks. In the reverse direction the KELVO turn requires 13600 ft. [Airway register and directional restrictions](References/Bleakrock-airway-register.md)

## Visual reference points (VRPs)

A **blue cross in a circle** marks a visual reference point (VRP), as on CAA charts. A line links it to a blue box headed `VRP`, with the name you would say over the radio. In the planner, search for the VRP by name. At an aerodrome VRP, the box surrounds the aerodrome name. Crowe keeps its aerodrome code, `APT:CW`.

For example, flying north from Morton toward Boyce, look for the village of [Three Corners](https://rmagid1010.github.io/bleakrock-charts/aip/enr-4-4.html) 3 NM ahead. From there, Boyce is another 5.1 NM on a grid course of 020°. The same flag serves traffic at both fields.

**Bearings below are from the airport to the point**, clockwise from grid north. Distances are in NM. A point can serve several airports. Each assignment lies within 10 NM. The table covers all 12 fields with assignments.

| Airport | Reporting points in clockwise order |
|---|---|
| Ball (BL) | 176° · 3.4 NM · Skylark Hill `VPSKH`<br>234° · 7.4 NM · Godswood Light `VPGDL` |
| Beggs (BS) | 029° · 6.8 NM · Crowe `APT:CW`<br>079° · 5.4 NM · Spelter Skerries `VPSPS`<br>355° · 4.3 NM · Beggs Light `VPBGL` |
| Boyce (BC) | 008° · 4.2 NM · Godswood Village `VPGDV`<br>200° · 5.1 NM · Three Corners `VPTCR`<br>301° · 4.8 NM · Littleneck Fishery `VPLNF` |
| Crowe (CW) | 245° · 4.1 NM · Beggs Light `VPBGL` |
| Eastell (ESL) | 019° · 2.5 NM · Guttermouth Fork `VPGMF`<br>338° · 5.3 NM · Whiles Manor `VPWHM` |
| Jones (JS) | 062° · 5.0 NM · Westerly Farm `VPWSF`<br>347° · 2.5 NM · Jones Light `VPJLT` |
| Lawless (LLS) | 007° · 7.5 NM · Skylark Hill `VPSKH`<br>085° · 4.2 NM · Greyhound Light `VPGHL`<br>312° · 7.1 NM · Godswood Village `VPGDV` |
| Morton (MTN) | 000° · 3.0 NM · Three Corners `VPTCR`<br>105° · 4.2 NM · Westerly Farm `VPWSF` |
| Oakden (OKN) | 160° · 6.9 NM · Westwater Supplies `VPWWS`<br>205° · 3.2 NM · Flint Lookout `VPFLK`<br>293° · 2.9 NM · Vigil `VPVGL` |
| Rickman (RKM) | 122° · 6.9 NM · Sharktooth Light `VPSTL` |
| Sparks (SPK) | 326° · 3.7 NM · Sparks Bend `VPSBD` |
| Tinman (TM) | 119° · 4.7 NM · Beggs Light `VPBGL`<br>351° · 3.2 NM · Shoulder Ranch `VPSHR` |

**Planning a flight.** In the [flight planner](https://rmagid1010.github.io/bleakrock-charts/plan/), search for a VRP, aerodrome or navaid by name or code, or click its symbol on the chart and choose **Add to route**. [Open the 12.9 NM example Morton – Three Corners – Boyce – Littleneck Fishery](https://rmagid1010.github.io/bleakrock-charts/plan/#r=APT%3AMTN%3BVRP%3AVPTCR%3BAPT%3ABC%3BVRP%3AVPLNF) to see the PLOG with leg tracks, headings, times and fuel. The VRPs appear on the VFR chart; the route works on either chart.

**Using the landmarks.** You can report abeam a feature. For Skylark Hill, use the lower ground west of the 2823 ft summit. At Sharktooth Light, identify the light from the seaward side. Sharktooth Light and Sparks Bend rely on the water outlines in the coarse game map. Check terrain and visibility yourself. A direct line in the planner joins the coordinates and gives no assurance of terrain clearance. The PLOG safety altitude covers 5 NM either side of each leg, and the AMA on the ENR 6 chart covers whole grid squares. Either can be much higher than the terrain directly under your line.

The chart team selected permanent landmarks, assigned the VP codes and named the lights, lookout, hill and river bend. The other names come from the game. We considered paved fields and those with at least 800 m of runway. Quick had no clear candidate within the available terrain coverage. Shorter unpaved strips remain available as airports in the planner.

## Using the terminal book

Each chart carries its UK AIP reference: AD 2-2 is the aerodrome chart, AD 2-6 a SID and AD 2-8 an instrument approach chart. The aerodrome sections are alphabetical in the PDF. The interactive atlas still uses the plate numbers in the last column for its links.

| Aerodrome | First PDF page | Aerodrome chart | SID | Instrument approach charts | Atlas plate numbers |
|---|---:|---|---|---|---|
| Oakden (OKN) | 11 | AD 2.OKN-2-1, 2-2 | AD 2.OKN-6-1 | 8-1 VOR/DME-A, 8-6 NDB-B | 10-9, 10-3, 13-1, 16-1 |
| Morton (MTN) | 7 | AD 2.MTN-2-1, 2-2 | — | 8-1 VOR/DME-A, 8-6 NDB-B | 20-9, 23-1, 26-1 |
| Beggs (BS) | 2 | AD 2.BS-2-1 | AD 2.BS-6-1 | 8-1 VOR/DME-A | 30-9, 30-3, 33-1 |
| Jones (JS) | 5 | AD 2.JS-2-1 | — | 8-1 VOR/DME-A | 40-9, 43-1 |

**Before departure**, find your runway on the aerodrome chart, then read its take-off minima, departure routing and climb gradient (percentage and ft/NM). Textual departure procedures and visual-climb instructions are on the aerodrome chart. Oakden’s and Morton’s departure notes continue on AD 2-2 page 2. A visual climb over the airport requires the printed ceiling, visibility and radius until the stated altitude. Check which runway ends have an assessed instrument departure. [Runway-by-runway terminal register](References/Bleakrock-terminal-register.md)

**Before the approach**, get current local QNH from the airport weather report in the game and set the altimeter. All six approaches have **daytime Category A circling minima**. Read the obstacle clearance altitude, OCA (OCH), and the visibility in metres from the circling row. The height in brackets is above the aerodrome. Brief the missed approach and tune or preset the receiver it requires. Morton NDB-B uses Morton 421 kHz on the procedure turn and on the 150° inbound course to station passage. For the missed approach, use Morton VOR/DME 114.50 MHz to reach the hold on R-150 at 14 DME. Use the segment and holding altitudes to fly the published procedure. The W11 feeder entry on Beggs VOR/DME-A is 8100 ft at BS. The Jones and Morton VOR/DME-A feeder entries are 7600 ft at MTN.

**Emergency sector altitudes.** On all approaches and graphical departures the MSA applies within **12.5 NM** of the station printed on the plate. This local radius is a Deadstick convention. Beyond 12.5 NM, use the **25 NM** column below for emergency terrain clearance within that distance. Both radii use 1000 ft of vertical clearance. The Beggs and Morton VOR/DME-A initial fixes and missed holds extend outside the local circle. Jones uses MTN. Bearings run clockwise **from** the station, referenced to game-grid north.

| Station | Sector | Within 12.5 NM (ft AMSL) | Within 25 NM (ft AMSL) |
|---|---|---:|---:|
| BS | 110°–230° | 2500 | 2500 |
| BS | 230°–320° | 7100 | 7600 |
| BS | 320°–110° | 11000 | 18600 |
| MTN | 040°–130° | 7100 | 18600 |
| MTN | 130°–310° | 3400 | 5700 |
| MTN | 310°–040° | 5000 | 10000 |
| OKN | 040°–140° | 21800 | 21800 |
| OKN | 140°–040° | 9000 | 18600 |

## Sources and survey

| Source | What it contributes |
|---|---|
| **Installed game assets** | Airport and beacon identifiers, tuning frequencies, runway objects, stock services and lights, terrain tiles, world-map imagery, waterways and a Class A volume from 18000 to 60000 ft AMSL. The charts show the airspace above FL195 as Class C, as in UK airspace. Geographic names such as Skylark Plains and Caraway River come from localized search areas and airport descriptions. A search-area name can identify a landform without pinpointing its summit. |
| **Measured from the scenery** | The survey examined 37 runways at 33 fields (74 ends), using runway surfaces, threshold geometry and visual-aid placements. It measured the footprints and tops of scenery objects such as towers, tanks and hangars. Generated vegetation, moving objects and player upgrades have incomplete coverage. Fuel and facility symbols describe a fresh game. |
| **Terrain coverage** | Of 64 world tiles, 36 have detailed terrain with a vertex every 4 m. These supplied measured spot heights, contours and cell maxima. Elsewhere the VFR chart uses the game’s map imagery. Procedure assessment uses coarser maximum-height data with allowances for uncertainty. Diagonal hatching on a terminal plan marks coarse coverage. The VFR chart’s 22706 ft high point is the highest vertex measured in the detailed tiles. |
| **Designed for this pack** | The controlled airspace and ATZs, named routes and significant points, route and procedure altitudes, approaches, holds, missed approaches, departures, minima and chart references. Class E CTRs surround Beggs, Eastell, Morton, Oakden and Sparks. The routes and procedures were screened against game terrain and modelled radio reception using FAA TERPS procedure-design criteria as a reference; only the presentation follows UK practice. They have no flight inspection or operational approval. |

## Chart-reading references

- **VFR chart symbols.** The CAA VFR chart legend and the CAA guidance on visual reporting points. [UK 1:500 000 chart legend](https://www.dhpc.org.uk/assets/files/competitions/UK_HALF_LEGEND_A4_Dec_08.pdf) · [CAA visual reference points](https://caa.co.uk/publication/download/17400)
- **ENR 6 and AD 2 charts.** The UK AIP en-route charts and aerodrome charts are published by NATS. [UK AIP](https://nats-uk.ead-it.com/)
- **Flying the procedures.** Chapters 1, 2 and 4 cover departures, enroute operations and approaches, respectively. [FAA Instrument Procedures Handbook](https://www.faa.gov/regulations_policies/handbooks_manuals/aviation/instrument_procedures_handbook)
