"""Put a dollar figure on each site's wildfire exposure, with low, middle and high cases (Phase 6).

Method (decision 39 in notes/decisions.md; inputs and sources in config/pricing_inputs.csv):
* Direct (fire reaching the site), FEMA National Risk Index structure:
      expected annual loss = burn probability x facility value x loss ratio
  Facility value = IT MW x value per IT MW (building, power and cooling; no servers).
  Burn probability: at the site (low), mean within 1 km (middle), mean within 5 km (high). A ring's
  mean counts only if a fire hazard zone (Moderate or higher) lies within that ring; otherwise the
  next smaller ring that qualifies is used, down to the site itself (decision 42). This keeps burn
  probability that the USFS layer assigns to farm fields and vacant lots from driving the result.
* Indirect (power shutoffs):
      shutoff cost per year = shutoff hours per year x whole-building MW x net backup cost per MWh
  Net backup cost = diesel gallons per MWh x diesel price + generator wear - grid energy not bought.
* Each case combines the low (or middle, or high) value of every input, so low and high are
  bounds, not likely outcomes.
* Roll up by operator and by owner.

Run from the project root (after 05_psps_exposure.py):
    .venv/bin/python scripts/06_price_exposure.py
"""

from pathlib import Path

import geopandas as gpd
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data/clean"
CONFIG = ROOT / "config"
TABLES = ROOT / "outputs/tables"

CASES = ["low", "mid", "high"]
BP_ZONE = {"low": "bp_site", "mid": "bp_1km", "high": "bp_5km"}
# Burn probability zones, largest first, with the radius a fire hazard zone must fall within.
ZONE_RADIUS_M = {"bp_5km": 5000, "bp_1km": 1000, "bp_site": 0}


def bp_zone(target: str, dist_fhsz_m: float) -> str:
    """Largest zone no bigger than the case's target whose ring holds a fire hazard zone."""
    zones = list(ZONE_RADIUS_M)
    for z in zones[zones.index(target):]:
        if z == "bp_site" or dist_fhsz_m <= ZONE_RADIUS_M[z]:
            return z
    return "bp_site"


def load_inputs() -> dict:
    p = pd.read_csv(CONFIG / "pricing_inputs.csv")
    table = p.pivot(index="input", columns="case", values="value")
    missing = [(i, c) for i in table.index for c in CASES if pd.isna(table.loc[i, c])]
    if missing:
        raise ValueError(f"Missing pricing inputs: {missing}")
    return {c: table[c].to_dict() for c in CASES}


def price(sites: gpd.GeoDataFrame, inputs: dict) -> gpd.GeoDataFrame:
    out = sites.copy()
    for c in CASES:
        x = inputs[c]
        backup = (x["diesel_gal_per_mwh"] * x["diesel_usd_per_gal"] + x["generator_om_usd_per_mwh"]
                  - x["avoided_grid_usd_per_mwh"])
        out[f"value_usd_{c}"] = out[f"it_mw_{c}"] * x["value_per_it_mw"]
        out[f"burn_prob_zone_{c}"] = [bp_zone(BP_ZONE[c], d) for d in out.dist_fhsz_any_m]
        out[f"burn_prob_{c}"] = [out.at[i, z] for i, z in out[f"burn_prob_zone_{c}"].items()]
        out[f"direct_usd_{c}"] = out[f"burn_prob_{c}"] * out[f"value_usd_{c}"] * x["loss_ratio"]
        out[f"backup_usd_per_mwh_{c}"] = backup
        out[f"psps_usd_{c}"] = out[f"psps_hours_per_year_{c}"] * out[f"facility_mw_{c}"] * backup
        out[f"total_usd_{c}"] = out[f"direct_usd_{c}"] + out[f"psps_usd_{c}"]
        # Expected annual cost per $1M of facility value, for comparing sites of different size.
        out[f"usd_per_1m_value_{c}"] = out[f"total_usd_{c}"] / out[f"value_usd_{c}"] * 1e6
    return out


def roll_up(out: pd.DataFrame, key: str) -> pd.DataFrame:
    cols = [f"{m}_{c}" for m in ["it_mw", "value_usd", "direct_usd", "psps_usd", "total_usd"] for c in CASES]
    g = out.groupby(key).agg(sites=("site_id", "count"), **{c: (c, "sum") for c in cols})
    for c in CASES:
        g[f"usd_per_1m_value_{c}"] = g[f"total_usd_{c}"] / g[f"value_usd_{c}"] * 1e6
    return g.sort_values("total_usd_mid", ascending=False)


def main() -> None:
    sites = gpd.read_file(CLEAN / "sites_psps.gpkg")
    inputs = load_inputs()
    out = price(sites, inputs)

    TABLES.mkdir(parents=True, exist_ok=True)
    out.to_file(CLEAN / "sites_cost.gpkg", driver="GPKG")
    cols = ["site_id", "operator", "owner", "names", "county", "utility", "fhsz_class", "wui_class",
            "dist_very_high_m", "dist_fhsz_any_m", "dist_hftd_m"] + \
        [f"{m}_{c}" for c in CASES for m in ["it_mw", "facility_mw", "value_usd", "burn_prob_zone", "burn_prob",
                                              "direct_usd",
                                              "psps_hours_per_year", "psps_usd", "total_usd",
                                              "usd_per_1m_value"]]
    out[cols].sort_values("total_usd_mid", ascending=False).to_csv(TABLES / "site_cost.csv", index=False,
                                                                   float_format="%.6g")
    for key in ["operator", "owner"]:
        roll_up(out, key).to_csv(TABLES / f"cost_by_{key}.csv", float_format="%.6g")

    # Summary
    print("Net backup cost per MWh: " + ", ".join(f"{c} ${out[f'backup_usd_per_mwh_{c}'].iloc[0]:,.0f}"
                                                  for c in CASES))
    for c in CASES:
        print(f"Burn probability zone used, {c}: {out[f'burn_prob_zone_{c}'].value_counts().to_dict()}")
    print(f"\n{len(out)} sites. Totals per year:")
    for c in CASES:
        v, d, p, t = (out[f"{m}_{c}"].sum() for m in ["value_usd", "direct_usd", "psps_usd", "total_usd"])
        print(f"  {c:>4}: value ${v / 1e9:5.1f}B | direct ${d:>12,.0f} | shutoffs ${p:>10,.0f} | "
              f"total ${t:>12,.0f} | ${t / v * 1e6:,.2f} per $1M of value")
    show = ["site_id", "operator", "names", "it_mw_mid", "direct_usd_mid", "psps_usd_mid", "total_usd_low",
            "total_usd_mid", "total_usd_high"]
    print("\nTop 10 sites by middle-case total:")
    print(out.sort_values("total_usd_mid", ascending=False).head(10)[show].to_string(
        index=False, max_colwidth=26, float_format=lambda x: f"{x:,.0f}"))
    print("\nBy operator (top 10, middle case):")
    print(roll_up(out, "operator").head(10)[["sites", "it_mw_mid", "direct_usd_mid", "psps_usd_mid",
                                              "total_usd_low", "total_usd_mid", "total_usd_high",
                                              "usd_per_1m_value_mid"]].to_string(
        float_format=lambda x: f"{x:,.0f}"))
    hi = out[out.psps_usd_high > 0]
    print("\nShutoff cost, high case:")
    print(hi[["site_id", "operator", "facility_mw_high", "psps_hours_per_year_high", "psps_usd_high"]].to_string(
        index=False, float_format=lambda x: f"{x:,.1f}"))


if __name__ == "__main__":
    main()
