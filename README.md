# Data Center Wildfire Cost Risk

How exposed are California's data centers to wildfire, and what does that exposure cost each year?

Wildfire can hurt a data center in two ways:

1. **Direct:** fire, embers or smoke reach the site.
2. **Indirect:** the utility cuts power during fire weather to keep its lines from starting a fire. This is called a Public Safety Power Shutoff (PSPS). The site then runs on backup generators.

Our working idea was that few data centers face flames, but more face power shutoffs. This project tests that idea and puts a dollar figure on each risk, for every facility and every operator.

**Status:** complete for PG&E's service area and the Bay Area city utilities in Northern and Central California (64 sites, 887 MW of IT capacity). Southern California is not covered.

## Findings

Almost none of the data center capacity in the study area sits in a fire hazard zone or lost power in a mapped shutoff. Expected wildfire cost is about $66,000 a year across $11.8 billion of facilities (middle case), and five sites at the wildland edge carry 92% of it. The first half of the working idea holds (few face flames); the second does not (no site lost power in the 21 mapped shutoffs from 2021 to 2026).

* [Project summary (PDF)](outputs/project_summary.pdf): the problem, method and every finding in one document
* [One-page summary](outputs/summary.md)
* [Method note](outputs/method_note.md): data, steps, assumptions and limitations
* Maps: [statewide hazard](maps/1_statewide_hazard.png), [Bay Area shutoffs](maps/2_bay_area_shutoffs.png), [expected annual cost](maps/3_expected_cost.png)
* Exposure tables: [by facility](outputs/tables/exposure_by_facility.csv), [by operator](outputs/tables/exposure_by_operator.csv)
* Checks: [spot-checks](notes/spot_checks.md), [FEMA comparison](outputs/tables/validation_fema_nri.csv)

## AI use

This project was built with Claude (Anthropic) through Claude Code. I set the question and made every decision that affects the results; Claude wrote and ran the code and drafted the documents. The [AI use statement](outputs/ai_use.pdf) explains the split using the 4D framework from Anthropic's AI Fluency course (Delegation, Description, Discernment, Diligence).

## How the costs are measured

**Fire damage per year** = chance the site burns in a year × value of the site × share of that value lost in a fire.
This follows the same approach as FEMA's National Risk Index.

**Shutoff cost per year** = shutoffs per year × hours per shutoff × megawatts × cost per megawatt hour on backup power.

Some of these inputs can't be observed directly. For those, the project uses a low, a middle and a high value, and reports the results as a range.

## What's in this repository

* `scripts/` holds the analysis as numbered Python scripts.
* `data/raw/` holds the downloaded data, which is never edited. It isn't stored in git. `data/raw/SOURCES.md` lists where each file comes from.
* `data/clean/` holds the cleaned layers the scripts produce. It isn't stored in git either.
* `outputs/` holds the summary, the method note and the tables.
* `maps/` holds the final maps.
* `notes/` holds the decision log and working notes.

## How to run it

Set up Python with these two commands:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

## Getting the data

Most data downloads with one command:

```bash
.venv/bin/python scripts/01_download_data.py
```

One dataset has to be downloaded by hand, because its archive has no direct download link:

1. Open the [IM3 Open Source Data Center Atlas](https://data.msdlive.org/records/qxpk8-yae09) on MSD-LIVE (version v2026.11.02).
2. Download the data files and save the zip as `data/raw/pnnl_datacenter_atlas/DataCenters.zip`.
3. Unzip it in that folder.

`data/raw/SOURCES.md` lists every dataset with its version, download date and license.

### Disk space

The raw data takes about 5.6 GB. Almost all of it is one folder, `data/raw/usfs_wildfire_risk/` (5.2 GB), which holds the four USFS wildfire rasters the analysis uses. The download script fetches the Forest Service's full 11.9 GB California zip, keeps only those four rasters, and deletes the rest. Make sure about 18 GB is free while it runs.

## Running the analysis

Run the scripts in order from the project folder:

```bash
.venv/bin/python scripts/02_build_facilities.py   # data center sites in the study area
.venv/bin/python scripts/03_estimate_mw.py        # megawatts per site (low, middle, high)
.venv/bin/python scripts/04_direct_hazard.py      # fire hazard measures per site
.venv/bin/python scripts/05_psps_exposure.py      # power shutoff record per site
.venv/bin/python scripts/06_price_exposure.py      # expected annual cost per site, operator and owner
.venv/bin/python scripts/07_validate.py            # check direct loss against FEMA's National Risk Index
.venv/bin/python scripts/08_spot_check_maps.py     # review maps on aerial photos for the 5 spot-check sites
.venv/bin/python scripts/09_deliverables.py        # final maps and exposure tables
.venv/bin/python scripts/10_project_report.py      # full project summary as a PDF
.venv/bin/python scripts/11_ai_use_report.py       # AI use statement as a PDF
```

Tables are written to `outputs/tables/`. The 2019 and 2020 shutoffs exist only as PDF reports, so they were read by hand; the result is in `config/psps_2018_2020_review.csv`. Every dollar input, with its source, is in `config/pricing_inputs.csv`. Every choice behind them is logged in `notes/decisions.md`.
