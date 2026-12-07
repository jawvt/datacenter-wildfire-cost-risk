# Wildfire and Northern California Data Centers: Small Cost, Concentrated in a Few Sites

**The answer:** Almost none of the data center capacity in PG&E's territory and the Bay Area city
utilities sits in a fire hazard zone or lost power in a mapped shutoff. Expected wildfire cost is about
$66,000 a year across $11.8 billion of facilities, and five sites at the wildland edge carry 92% of it.

## Three numbers

| | |
|---|---|
| **0 MW** | of 887 MW of IT capacity (64 sites) sits in a High or Very High fire hazard zone, and none sat inside any of PG&E's 21 mapped power shutoffs from 2021 to 2026. |
| **$66,000 a year** | expected wildfire cost in the middle case, or $5.56 per $1 million of facility value. The range runs from $3,000 (low) to $9.1 million (high, an upper bound). |
| **92%** | of that cost sits at five sites: Equinix Great Oaks (San Jose), Digital West (San Luis Obispo), Hurricane Electric (Fremont), NTT RagingWire (Sacramento) and Kaiser (Napa). |

![Five sites carry 92% of the expected annual wildfire cost](../maps/3_expected_cost.png)

## The hypothesis, tested

We expected few facilities to face flames and more to face power shutoffs. The first half holds: only
2 sites (15 MW, 1.7% of capacity) touch any fire hazard zone, both at the lowest class (Moderate). The
second half does not: no site lost grid power in the mapped record, and at most 2 sites may have lost
it in October 2019. Power shutoffs add cost only in the high case.

## Four operators that tell the story

* **Vantage Data Centers: the safe core.** The largest operator in the study (159 MW, 3 sites) has $0
  of expected cost in every case. Its sites sit in Santa Clara, about 10 km from any fire hazard zone,
  on Silicon Valley Power, a city utility with no fire shutoffs in the record reviewed (2018 to 2026). Silicon Valley Power
  serves 610 MW (69% of all capacity) with an expected cost of $84 a year.
* **Equinix: one campus carries the exposure.** Equinix's 7 sites (89 MW) carry $20,700 a year, 32% of
  the total, and 98% of that comes from the Great Oaks campus in south San Jose. The campus is 840 m from
  open grassland and 2 km from fire-threat land, and it may have lost power in October 2019. Its high
  case is $6.2 million a year, the largest of any site.
* **Digital West: small, but the most exposed per dollar.** A 2.5 MW site with $17,000 a year of
  expected cost, or $510 per $1 million of value, 92 times the study average. It is the only site in the
  wildland-urban interface, it sits inside the 1985 Las Pilitas fire perimeter, and it is 120 m from
  fire-threat land.
* **Kaiser Permanente (Napa): the shutoff case.** Open grassland lies across the rail line from this
  12.9 MW site. Its middle case is modest ($3,700 a year), but its high case reaches $773,000, about half
  from two possible 2019 shutoffs of 41 and 91 hours on backup power.

## What it means for investors

For a Northern California portfolio, wildfire is a site-by-site diligence item, not a portfolio-wide
cost. Even the high case comes to 0.04% of facility value a year. Diligence belongs at the handful of
wildland-edge sites (Digital West, Equinix Great Oaks, the Fremont sites and Kaiser Napa): clearance
around buildings, construction type, and enough backup fuel for a shutoff of 90 hours or more. The
risk to watch is change, not history: two sites lie within 1 km of the CPUC fire-threat map, where
future shutoffs can start.

*Scope: 64 sites in PG&E's service area and the Bay Area city utilities, from the PNNL data center atlas
(OpenStreetMap). Capacity is estimated. Costs are long-run annual averages, not the cost of a single
fire. Method, assumptions and limitations: [method note](method_note.md). Full tables:
[by facility](tables/exposure_by_facility.csv), [by operator](tables/exposure_by_operator.csv).*
