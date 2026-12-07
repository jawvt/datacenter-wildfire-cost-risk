# Spot-checks (Phase 7)

Five sites checked by hand on 2026-12-06 (decision 41). Each site has a review map on USGS NAIP aerial
photos from May and June 2022, made by `scripts/08_spot_check_maps.py` (saved to
`outputs/review/spot_checks/`, not in git). Each site is checked for:

1. **Location**: is the outline on the right building?
2. **MW**: is the estimate plausible against public figures?
3. **Hazard**: do the burn probability and distance figures match the map and photo?
4. **Shutoffs**: is the shutoff record right?

Calls: **pass** (no change), **adjust** (the model needs a change; decided by the project owner before
anything changes), **fail** (wrong site or data).

## Summary

| Site | Location | MW | Hazard | Shutoffs | Call |
|---|---|---|---|---|---|
| S013 Digital West, San Luis Obispo | pass | pass (small, low confidence) | pass | pass | **pass** |
| S007 NTT RagingWire CA1 and CA2, Sacramento | pass | pass (matches NTT) | adjust | pass | **adjust** |
| S036 Equinix Great Oaks campus, San Jose | pass | pass (wide range) | pass, high case is a bound | pass | **pass** |
| S005 Kaiser, Napa | pass | pass | pass | pass | **pass** |
| S064 Yosemite Community College District, Modesto | pass | pass | adjust | pass | **adjust** |

The two "adjust" calls share one cause. They are sites on flat urban or farm land with no fire hazard
zone within 5 km. Their middle-case loss comes from burn probability that the USFS layer assigns to
fallow lots and farm fields within the 1 km ring. FEMA rates both tracts Very Low or not rated.

## Outcome of the "adjust" calls (decision 42)

Burn probability rings now count only near wildland: the 1 km mean (middle case) and the 5 km mean
(high case) are used only where a fire hazard zone (Moderate or higher) lies within that ring;
otherwise the next smaller ring that qualifies is used, down to the at-site value. The rule applies to
every site, not just the two checked here.

| | Before | After |
|---|---|---|
| Middle total, all sites | $100,600 | $65,600 |
| High total, all sites | $9.71M | $9.11M |
| NTT RagingWire CA1 and CA2, middle / high | $35,900 / $309,600 | $9,000 / $39,700 |
| Yosemite college site, middle / high | $588 / $13,300 | $0 / $0 |
| Rank agreement with FEMA, middle case | 0.43 | 0.65 |
| FEMA's tract rates on our middle values | $43,900 | $43,900 |

## S013 Digital West (San Luis Obispo)

* **Location: pass.** Outline is the building at 3620 Sacramento Dr (decision 33). The other candidate
  address, 711 Tank Farm Rd, gives similar hazard values.
* **MW: pass.** 1.2 / 2.5 / 3.8 MW from a low-confidence published figure at a point. Small either way.
* **Hazard: pass.** The site sits at the edge of an industrial park, with dry grass in a Moderate fire
  hazard zone at its east edge. It lies inside the 1985 Las Pilitas fire perimeter (the land around it
  has been built up since). Fire-threat Tier 2 or 3 land is 123 m away. FEMA agrees: it is the
  highest-rated tract of all 64 sites (Relatively High, $312 per $1M of value against our middle $510).
* **Shutoffs: pass.** Nearest de-energized area 3.7 km. No shutoffs in the record.

## S007 NTT RagingWire CA1 and CA2 (Sacramento)

* **Location: pass.** Two buildings on Striker Ave in the Natomas industrial park.
* **MW: pass.** 38.7 MW equals NTT's published critical IT load for CA1 (12.6 MW) plus CA2 (26.1 MW).
* **Hazard: adjust.** The site is surrounded by warehouses, homes and a fallow lot. The nearest fire
  hazard zone is 5.5 km away and the nearest fire since 1950 is 9.1 km away (Locust, 2015). Mean burn
  probability within 1 km (2.3e-4) comes from fallow lots and farm fields, a known USFS limitation. FEMA
  rates the tract Very Low ($0.03 per $1M against our middle $70). This site carries $35,900 of the
  $100,600 middle-case total.
* **Shutoffs: pass.** Nearest de-energized area 43 km (SMUD territory).

## S036 Equinix Great Oaks campus (San Jose)

* **Location: pass.** Four buildings (SV1, SV5, SV10, SV11) on Great Oaks Blvd at the Highway 85 and 101
  interchange.
* **MW: pass, wide range.** No published MW. Equinix and Baxtel list SV1 at 82,850 sq ft of colocation
  space, SV5 at 126,500 sq ft, SV10 at 183,000 sq ft and SV11 at 121,930 sq ft of colocation space. The
  10.6 / 51.1 / 96.8 MW range is plausible for that floor area.
* **Hazard: pass; the high case is an upper bound.** Suburbs and office parks surround the campus. The
  nearest fire hazard zone (grass, Moderate) is 842 m away. The 5 km ring reaches the Santa Teresa and
  Silver Creek hills (High zones), which drives the $6.2M high case. FEMA's tract rate ($48.9 per $1M)
  is inside our range (middle $29.9).
* **Shutoffs: pass.** The possible October 2019 Edenvale shutoff enters the high case only (decision 38).

## S005 Kaiser (Napa)

* **Location: pass.** Large building in the Napa Valley Corporate Park, with open grassland across the
  rail line to the east.
* **MW: pass.** 12.9 MW (range 3.7 to 20.8) against a listed load of 10 to 25 MW. The building is about
  213,600 sq ft after a 2011 expansion. The low case is below the listed range.
* **Hazard: pass.** The outline touches a Moderate zone at its east edge. Syar fire (2018) 1.8 km away;
  fire-threat Tier 2 or 3 land 877 m away. Burn probability within 1 km (7.1e-5) is, if anything, low for a
  site next to open grass. FEMA tract rate $1.11 per $1M (middle $21.4).
* **Shutoffs: pass.** The two possible 2019 Tulucay 1101 shutoffs enter the high case only (decision 38).

## S064 Yosemite Community College District (Modesto)

* **Location: pass.** Small building on the Modesto Junior College West campus.
* **MW: pass.** 0.5 MW, a small campus data center.
* **Hazard: adjust.** Irrigated orchards, sports fields and suburbs. Nearest fire hazard zone 12.3 km.
  Burn probability at the site is 0; within 1 km it is 3.1e-4, all from farm fields. FEMA gives the tract
  no wildfire rating. Dollars are small ($588 middle), but it ranks second by loss per dollar of value.
* **Shutoffs: pass.** Nearest de-energized area 16.5 km.

## Other checks

* **Cushman & Wakefield 2026 cost figure ($17.6M per MW, high case): confirmed** by the firm's press
  release on its 2026 Data Center Development Cost Guide (all-in greenfield, U.S. and Canada, excluding
  chips and GPUs).

Sources: [NTT Sacramento CA1](https://www.nttdata.com/en-us/services/global-data-centers/global-locations/americas/sacramento-data-centers/sacramento-ca-1-data-center),
[NTT Sacramento CA2](https://www.nttdata.com/en-us/services/global-data-centers/global-locations/americas/sacramento-data-centers/sacramento-ca-2-data-center),
[Equinix SV1](https://www.equinix.com/locations/united-states-colocation/silicon-valley-data-centers/sv1/),
[Equinix SV11](https://www.equinix.com/data-centers/americas-colocation/united-states-colocation/silicon-valley-data-centers/sv11),
[Baxtel Equinix San Jose campus](https://baxtel.com/campus/equinix-san-jose-campus),
[North Bay Business Journal on the Kaiser Napa expansion](https://www.northbaybusinessjournal.com/article/industry-news/kaiser-to-undertake-30-million-expansion-of-napa-data-center/),
[Interconnection.fyi Kaiser listing](https://www.interconnection.fyi/data-center/project/kaiser-permanente-670ac4c9),
[IREI on the 2026 Cushman & Wakefield guide](https://irei.com/news/cushman-wakefield-releases-2026-data-center-development-cost-guide-citing-21-rise-in-per-mw-construction-costs/).
