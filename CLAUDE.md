# California Wildfire Risk to Data Center Infrastructure

Portfolio project. Full brief (source of truth, editable doc):
https://claude.ai/artifact/FGPVhBiipFChvg2VUopKtJ (brief dated 2026-12-04)

## Project statement
Measure how exposed California data centers are to wildfire, both from fire reaching a site (direct)
and from utilities cutting power to prevent fires (indirect, PSPS), and translate that exposure into
dollars an investor or operator can act on.

**Core question:** What share of California data center capacity (MW) sits in high wildfire hazard or
inside past power-shutoff areas, and what is the expected annual cost of that exposure per operator?

**Working hypothesis:** Few facilities face flames; more face power shutoffs. Test it and price each.

**Audience:** data center REIT investors, operators choosing sites, insurers. Headline readable by a
non-specialist; method holds up to a specialist.

## Formulas
- Direct: `EAL_direct = P(burn per year) × Asset value × Loss ratio` (FEMA NRI structure)
- Indirect: `Cost_PSPS = Shutoff events/yr × Hours/event × MW × Cost per MW-hour on backup`
- Every unobservable input gets low / base / high values.

## Data (free, public; record download date for each)
| Layer | Source | Type |
|---|---|---|
| Data center locations | PNNL IM3 Open Source Data Center Atlas (OSM-derived) | Points |
| Capacity + owners | Baker Institute data center map (check for download) | Points |
| Fire Hazard Severity Zones | CAL FIRE OSFM FHSZ (2024–2025 maps) | Polygons |
| Wildland-urban interface | CAL FIRE FRAP GIS data (2025) | Polygons |
| Historical fire perimeters | CAL FIRE FRAP fire perimeters (Apr 2025 release) | Polygons |
| Burn probability, flame length | USFS Wildfire Risk to Communities (RDS-2020-0016-2), 30 m | Raster |
| PSPS event areas | PG&E PSPS reports (one geodatabase per event) | Polygons |
| PSPS planning areas | PG&E planning maps | Polygons |
| Benchmark loss | FEMA National Risk Index, wildfire EAL by tract | Polygons, CSV |

Start with PG&E territory (richest shutoff data); add SCE / SDG&E if time allows.

## Per-facility metrics
FHSZ class, WUI flag, distance to nearest Very High zone, distance to nearest past fire,
mean burn probability within 1 km and 5 km, PSPS events and hours, direct EAL, PSPS cost.
Roll up by operator.

## Phases (~8–10 weeks)
1. Brief yourself  2. Set up  3. Build facility layer  4. Direct hazard  5. Indirect (PSPS) exposure
6. Price it (low/base/high)  7. Validate vs FEMA tract EAL + 5 hand spot-checks  8. Package

## Deliverables
1. One-page summary (one-sentence answer, 3 numbers, 1 map, investor implication)
2. Three maps: statewide facilities over hazard; Bay Area close-up with PSPS areas; facilities by expected annual cost
3. Exposure table (row per facility + operator roll-up)
4. Method note (2–3 pages: data, steps, assumptions, limitations)
5. Reproducible project folder + README

Map style: one font, muted basemap, one accent color for "high exposure", ≤5 legend classes,
titles state the finding, not the topic.

## Conventions
- Raw downloads in `data/raw/` stay untouched; cleaned layers go to `data/clean/`.
- Reproject to California Albers **EPSG:3310** before any distance or area.
- Folders: `data/raw`, `data/clean`, `maps`, `outputs`, `notes`, `scripts`. Decision log: `notes/decisions.md`.
  Every raw file gets a row in `data/raw/SOURCES.md`.
- Analysis runs as Python scripts in `scripts/` using `.venv` (Python 3.14, geopandas, rasterio; see
  requirements.txt). RustGIS or QGIS are only for inspecting layers and building final map layouts.
- Git repo, branch `main`. Data files stay out of git.
- Heavy data: `data/raw/usfs_wildfire_risk/` (5.2 GB, 4 USFS rasters). The 11.9 GB source zip and unused layers were deleted to save disk; keep only what the analysis uses.
- New data sources are allowed, but tell the user before using one.

## Known limitations (for the method note)
FHSZ measures hazard, not risk; USFS rasters are for relative comparison and smear burn probability
into developed areas; facility data is incomplete and capacity is estimated; fire perimeter record
has gaps; PSPS data varies by utility; dollar figures depend on assumptions.

## Language
Use plan american english to write any thing that I dont write. 
No em dashes ("—") in the README, commit messages or other written text. Regular hyphens are fine.

## Git
GitHub repo: jawvt/datacenter-wildfire-cost-risk. Push to GitHub after every commit. No "Co-Authored-By: Claude" lines or other Claude
attribution in commits or pull requests.