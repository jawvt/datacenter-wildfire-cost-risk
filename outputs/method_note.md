# Method Note: Wildfire Risk to Northern California Data Centers

This note covers the data, steps, assumptions and limitations behind the [summary](summary.md). Every
choice is logged with its alternatives in [notes/decisions.md](../notes/decisions.md) (decision numbers
in brackets below), and every raw file is listed in [data/raw/SOURCES.md](../data/raw/SOURCES.md).

## Question

What share of data center capacity (MW) sits in high wildfire hazard or inside past power shutoff
areas, and what is the expected annual cost of that exposure per site and per operator? Two channels
are priced separately:

* **Direct (fire reaching the site)**, in the structure of FEMA's National Risk Index:
  expected annual loss = annual burn probability x facility value x loss ratio.
* **Indirect (power shutoffs, PSPS)**:
  annual cost = shutoff hours per year x whole-building MW x net cost per MWh on backup power.

Every input that cannot be observed has a low, middle and high value. Each case combines the low (or
middle, or high) value of every input, so the low and high cases are bounds, not likely outcomes.

## Data

| Layer | Source | Used for |
|---|---|---|
| Data center locations and outlines | PNNL IM3 Open Source Data Center Atlas, v2026.11.02 (from OpenStreetMap) | Sites |
| Utility service areas | California Energy Commission | Study area |
| Fire Hazard Severity Zones | CAL FIRE OSFM, state land (2024) and local land (2025) | Hazard class, distances |
| Wildland-urban interface | CAL FIRE FRAP WUI25_1 | WUI flag |
| Fire perimeters | CAL FIRE FRAP, all years (firep25_1); fires since 1950 used | Distance to past fire |
| Burn probability, flame length | USFS Wildfire Risk to Communities (RDS-2020-0016-2), 30 m | Burn probability |
| Shutoff areas and reports | PG&E PSPS files: 21 event maps (2021 to 2026), event tables, season census tract files, PDF reports (2018 to 2020) | Shutoff record |
| Fire-threat map | CPUC High Fire-Threat District, Tier 2 and 3 (version 4) | Forward-looking warning |
| Grid energy price | PG&E rate schedule B-20 (effective March 1, 2026) | Net backup cost |
| Benchmark loss | FEMA National Risk Index, December 2025, census tracts | Validation |
| Aerial photos | USGS NAIP (2022) | Spot-checks |

All data are free and public and were downloaded on December 6, 2026. Distances and areas are measured
in California Albers (EPSG:3310).

## Steps

1. **Study area [1, 6, 8, 9, 13, 15].** PG&E's service area with interior holes filled, plus every
   utility whose border is at least half shared with PG&E (such as Silicon Valley Power, Palo Alto,
   SMUD and Roseville), plus Alameda and the Port of Oakland. Each site is tagged with its utility.
2. **Facility layer [7, 10, 11, 14, 16, 22, 23, 33].** 89 atlas records (points, building outlines,
   campuses) grouped into 64 sites. Records that are not data centers and sites not yet operating are
   dropped. Operator names are cleaned and every merge was checked by hand. One outline (Digital West)
   was corrected by hand.
3. **Capacity [12, 17 to 21, 24 to 27].** Each building is classed as new multistory, legacy or unclear.
   Watts per square foot of footprint per class come from published MW figures of high or medium
   confidence (new multistory 295 / 413 / 563 W per sq ft; legacy 23 / 79 / 128; unclear spans both).
   Published figures replace the estimate where they exist. Whole-building MW = IT MW x PUE
   (1.3 / 1.5 / 1.7). Study total: 528 / 887 / 1,247 IT MW.
4. **Direct hazard [28 to 32].** For each site outline: highest fire hazard class touched, WUI class,
   distance to the nearest Very High zone and to any fire hazard zone, distance to the nearest fire
   since 1950, and USFS burn probability at the site and averaged within 1 km and 5 km.
5. **Shutoff exposure [34 to 38].** A site counts as shut off in an event if its outline touches a
   de-energized area; hours run from power off to power restored. Census tract season files cover
   events with no map. The 2018 to 2020 events exist only as PDF reports; circuits near each site were
   matched by substation name and reviewed by hand (config/psps_2018_2020_review.csv).
6. **Pricing [39, 42].** The formulas above, with the inputs in the table below.
7. **Validation [40, 41].** Comparison with FEMA's tract loss rates, and hand spot-checks of five
   sites on aerial photos (notes/spot_checks.md).

## Assumptions (low / middle / high)

| Input | Low | Middle | High | Source |
|---|---|---|---|---|
| Facility value per IT MW (building, power, cooling; no servers) | $11.7M | $13.3M | $17.6M | Cushman & Wakefield 2025 average; Turner & Townsend 2025, Silicon Valley; Cushman & Wakefield 2026 U.S. average |
| Loss ratio if fire reaches the site | 0.1 | 0.3 | 1.0 | FEMA NRI (0.3 in all study counties); total loss |
| Burn probability | At the site | Mean within 1 km if a fire hazard zone lies within 1 km; else at the site | Mean within 5 km if a fire hazard zone lies within 5 km; else at the site | USFS; rule from spot-checks [42] |
| Shutoffs per year | Mapped events 2021 to 2026 / 6 | Same | Mapped events plus possible 2019 cases / 9 | PG&E |
| Diesel per MWh | 70 gal | 75 gal | 95 gal | Generator fuel charts; Caterpillar |
| Diesel price | $5.50 | $7.73 | $8.40 | EIA, AAA (California, 2026) |
| Generator wear | $20 | $35 | $50 per MWh | Assumption |
| Grid energy not bought | $120 | $120 | $120 per MWh | PG&E B-20, primary voltage |
| Net backup cost | $285 | $495 | $728 per MWh | Result of the four rows above |

## Results

| | Low | Middle | High |
|---|---|---|---|
| Facility value | $6.2B | $11.8B | $21.9B |
| Expected fire loss a year | $3,100 | $65,600 | $8.16M |
| Expected shutoff cost a year | $0 | $0 | $950,000 |
| Total a year | $3,100 | $65,600 | $9.11M |
| Per $1M of facility value | $0.50 | $5.56 | $415 |

Exposure: no site is in a High or Very High fire hazard zone; 2 sites (15 MW) touch a Moderate zone;
1 site is in the WUI; 6 sites (90 MW) are within 1 km of any fire hazard zone. No site touched a
de-energized area in 21 mapped events (closest: 3.2 km) or fell in a shutoff census tract. Two sites
(64 MW) may have lost power in October 2019. Five sites carry 92% of the middle-case cost.

## Validation

* **FEMA National Risk Index.** Applying FEMA's tract loss rates to our middle facility values gives
  $43,900 a year, against our $65,600. Site rankings agree moderately (Spearman 0.65). FEMA's rate falls
  inside our range at 11 sites, below our low at 10, and both are near zero at the other 43. Both rank
  Digital West first.
* **Spot-checks.** Five sites checked on 2022 aerial photos for location, MW, hazard and shutoffs. Three
  passed. Two (NTT RagingWire and a Modesto college site) showed burn probability from farm fields and
  vacant lots driving the result, which led to the wildland rule for the burn probability rings [42].
  MW checked against published figures where they exist (NTT CA1 and CA2 match exactly).

## Limitations

* **Hazard is not risk.** Fire hazard zones describe the land, not the building. Concrete data centers
  with cleared ground likely lose less than the FEMA loss ratio assumes; the low case reflects this.
* **Burn probability is for relative comparison.** The USFS rasters smear burn probability into
  developed land. The wildland rule removes most of this from the rings, but values at the site can
  still be above zero in fully urban areas.
* **Facility data is incomplete.** The atlas comes from OpenStreetMap and misses some data centers.
  Capacity is estimated from footprints; the Equinix Great Oaks campus, for example, spans 10.6 to
  96.8 MW. Servers and tenant equipment are not valued.
* **The fire record has gaps**, especially before 1950 and for small fires.
* **The shutoff record varies.** Maps exist only from August 2021. The 2019 cases are inferred from
  substation names, not maps, and enter only the high case. City utilities publish no shutoff maps;
  their sites count as shut off only where PG&E's record shows it [36].
* **Dollar figures depend on assumptions**, listed above with sources in config/pricing_inputs.csv.
  Not priced: backup power failing during a long shutoff, smoke, staff access, fiber cuts, and
  insurance or reputational effects. Costs are long-run averages; one fire at one site could cost far
  more than a year's expected value.
* **Scope.** PG&E territory and the Bay Area city utilities only. Southern California (SCE and SDG&E),
  where shutoffs are more frequent, is not covered.

## Reproduce

Python scripts in `scripts/`, run in order (see the [README](../README.md)):
`01_download_data.py` downloads every source, and `02` to `09` build the sites, capacity, hazard,
shutoff record, pricing, validation, review maps, and final maps and tables. Inputs that need judgment
are in `config/`, and every decision is in `notes/decisions.md`.
