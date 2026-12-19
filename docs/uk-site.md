# The UK Bleakrock site

The GitHub Pages site at [rmagid1010.github.io/bleakrock-charts](https://rmagid1010.github.io/bleakrock-charts/) is generated from this repository by `tools/uk_site.py`. It has three parts:

| Path | What it is | Built by |
|---|---|---|
| `/` | Landing page with the two entry buttons and the user guide | `uk-site/index.html` (template) |
| `/plan/` | Flight planner: route on the chart, PLOG, vertical profile, airspace brief, print and share | `uk-site/plan/`, tiles and `navdata.json` from `tools/uk_site.py` |
| `/aip/` | UK-style AIP: GEN, ENR and AD 2 pages, plus the chart PDFs | `tools/uk_aip.py` |

## How the data flows

1. **Upstream data.** The [original project](https://github.com/RISCfuture/bleakrock-charts) extracts the island from the game and commits its atlas data: `site/map/features.json` (aerodromes, runways, radio aids, VRPs, significant points, airways and minima), `site/map/profile-terrain.bin` (a 64 m terrain grid) and `site/map/survey.json`. It also commits the route definitions in `src/bleakrock_charts/data/`.
2. **Sync.** `tools/uk_sync.py` copies those files from one upstream commit, renames the Victor airways V11–V17 to W11–W17, and records the commit in `src/bleakrock_charts/data/upstream.json`. The **Sync upstream data** workflow runs it every Monday and on demand. When the data has changed, the workflow runs the lint and tests and commits the result to main.
3. **Regenerate.** `tools/uk_atlas_cache.py` turns the atlas data back into the generator's cache. `tools/uk_site.py` then runs the UK enroute generator to render the 1:250 000 VFR chart and the ENR 6 chart. It cuts both into map tiles, builds the planner's `navdata.json` from the atlas data and the generated airspace, and writes the AIP. The **Publish UK site** workflow runs this on every push to main, after every sync and after a chart release, then deploys to GitHub Pages.

Upstream code changes, such as new chart features or generator fixes, are not merged automatically, because this fork has rewritten the chart styling. Merge them by hand:

```sh
git remote add upstream https://github.com/RISCfuture/bleakrock-charts.git
git fetch upstream
git merge upstream/main
```

Then resolve any conflicts, run `python -m pytest -q` and push.

## Build the site locally

```sh
python -m pip install -e ".[dev]"
python -m pip install --only-binary=:all: --require-hashes -r tools/requirements-maps.txt
python tools/uk_site.py --output _site
python -m http.server 8000 --directory _site
```

Open <http://127.0.0.1:8000/>. A build takes about a minute and produces about 50 MB. Use `--max-zoom 4` for a faster, smaller build while you are editing the pages.

## Charts from the atlas data and from the game

Without a game install, the charts are re-rendered from the atlas data and marked **PREVIEW**. Aerodromes, runways, radio aids, VRPs, airways, minima and terrain are all there. Settlements, rivers and scenery landmarks are not in the atlas data, so they are missing, and the terrain is the 64 m atlas grid.

For full-detail charts and the AD 2 terminal book, generate them from a game install (see the README) and publish them as a release in this repository with the release workflow. **Publish UK site** then downloads the PDFs of the latest release and publishes those charts and the terminal book in place of the preview. Locally:

```sh
python tools/uk_site.py --output _site --charts charts --terminal charts/Bleakrock-Terminal-Charts.pdf --edition v1.0.0 --effective 2026-12-18
```

## GitHub settings

- **Settings → Pages → Build and deployment → Source** must be **GitHub Actions**.
- **Actions** must be enabled for this fork. Forks start with workflows disabled until you enable them on the Actions tab.
- The sync workflow pushes to main with the built-in `GITHUB_TOKEN`. If main is protected, allow GitHub Actions to push, or change the workflow to open a pull request instead.

## The flight planner

The planner is plain JavaScript (`uk-site/plan/plan.js`) on [Leaflet](https://leafletjs.com/), with no build step. Everything is calculated in the browser:

- **Track and distance**: grid bearings from the game's X/Z coordinates (variation 0°).
- **Heading and groundspeed**: the wind triangle, with one wind for the whole route.
- **Safety altitude** (UK method): the higher of two figures, rounded up to 100 ft. The first is the highest atlas terrain within 5 NM of the leg, plus 300 ft for unmarked obstacles, plus 1000 ft. The second is the highest Maximum Elevation Figure (MEF) of the VFR chart quadrangles the leg crosses, plus 1000 ft. The MEF already includes the 300 ft allowance. The MEFs are the ones printed on the site's VFR chart, which the enroute generator writes to `Bleakrock-airspace.json` as `mef`. The Brief tab shows both figures for each leg.
- **Airspace**: the CTRs, CTAs and ATZs (circles), and the airways within their half-width of the leg.
- **Profile**: terrain under the track, a climb at the set rate, and a descent at 500 ft/min into a destination aerodrome.

**Aerodrome information.** As in a desktop planner, open an aerodrome from its map pop-up (*Info & charts*), from the ⓘ beside a route waypoint, from the brief, or from **Aerodromes** in the top bar. The panel has Info, Runways, Radio, Charts and Notes tabs. On the Charts tab, each AD 2 chart opens in a viewer with zoom and previous and next controls, or as its own PDF.

**The AIP layout.** The AIP follows the UK eAIS package. A contents frame on the left holds History, Help and About links, AIP, AMDT, SUPs and AICs tabs, the effective date, and a tree of the three parts with expandable chapters. Under AD 2, each aerodrome expands to its numbered subsections. The cover page carries the eAIP information, the amendment's PDFs and a list of the changes in this issue. Bleakrock has no NOTAM, AIP Supplements or AICs, so those boxes and pages are left blank. The content pages carry an AIP header and footer, item-numbered AD 2 tables and *ident AD 2.n* headings.

**Per-chart PDFs.** When the site is built with a terminal book, `tools/uk_site.py` splits it at its bookmarks into one PDF per chart in `aip/charts/ad2/<ident>/`, plus a JPEG of each page for the viewer. A chart with continuation sheets keeps all of its pages. AD 2.24 on each aerodrome page links to these files. The complete book is still published under GEN.

Routes, settings and saved routes are kept in the browser's local storage. A shared link encodes the waypoints and per-leg altitudes in the URL fragment. `#add=APT:BS` (used by the AIP's *Add to flight plan* buttons) appends a waypoint to the route in progress.

## Bleakrock Connect

The optional [Bleakrock Connect](../connect/README.md) mod pairs only with the original atlas at riscfuture.github.io, the origin built into the mod. The UK site has no live telemetry or moving map, so Connect is not used here.
