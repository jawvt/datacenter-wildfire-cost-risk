"""Check the direct fire loss estimates against FEMA's National Risk Index (Phase 7).

Method (decision 40 in notes/decisions.md):
* Each site is matched to the census tract that holds a point inside its outline.
* FEMA's tract rate = wildfire expected annual building loss / all building value in the tract,
  per $1M of value (WFIR_EALB / BUILDVALUE). This is what FEMA expects for an average building in
  the tract. Also reported: FEMA's rate for a building in the exposed part of the tract
  (annual frequency x loss ratio, WFIR_AFREQ x WFIR_HLRB).
* Our rate = direct expected annual loss / facility value, per $1M, for each case.
* Sites where our rate is zero in every case and FEMA's is under $0.10 per $1M a year are labeled
  "both near zero" rather than "above our high".
* Compared three ways: whether FEMA's rate falls inside our low to high range, rank agreement
  (Spearman), and total dollars if FEMA's tract rates were applied to our middle facility values.

Run from the project root (after 06_price_exposure.py):
    .venv/bin/python scripts/07_validate.py
"""

from pathlib import Path

import geopandas as gpd
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
CLEAN = ROOT / "data/clean"
TABLES = ROOT / "outputs/tables"

CRS = 3310
CASES = ["low", "mid", "high"]
NEAR_ZERO_PER_1M = 0.10
NRI_COLS = ["TRACTFIPS", "BUILDVALUE", "WFIR_AFREQ", "WFIR_HLRB", "WFIR_EXPB", "WFIR_EALB", "WFIR_RISKR"]


def spearman(a: pd.Series, b: pd.Series) -> float:
    """Rank correlation (Pearson correlation of ranks; avoids a scipy dependency)."""
    return a.rank().corr(b.rank())


def compare(sites: gpd.GeoDataFrame, tracts: gpd.GeoDataFrame) -> pd.DataFrame:
    pts = sites[["site_id", "geometry"]].copy()
    pts["geometry"] = sites.geometry.representative_point()
    j = gpd.sjoin(pts, tracts[NRI_COLS + ["geometry"]], predicate="within").drop_duplicates("site_id")
    if len(j) != len(sites):
        raise ValueError(f"Sites with no tract: {sorted(set(sites.site_id) - set(j.site_id))}")
    d = sites.drop(columns="geometry").merge(j[["site_id"] + NRI_COLS], on="site_id")
    d["nri_usd_per_1m_tract"] = d.WFIR_EALB / d.BUILDVALUE * 1e6
    d["nri_usd_per_1m_exposed"] = d.WFIR_AFREQ * d.WFIR_HLRB * 1e6
    d["nri_exposed_share"] = d.WFIR_EXPB / d.BUILDVALUE
    for c in CASES:
        d[f"ours_usd_per_1m_{c}"] = d[f"direct_usd_{c}"] / d[f"value_usd_{c}"] * 1e6
    d["nri_vs_range"] = "inside"
    d.loc[d.nri_usd_per_1m_tract < d.ours_usd_per_1m_low, "nri_vs_range"] = "below our low"
    d.loc[d.nri_usd_per_1m_tract > d.ours_usd_per_1m_high, "nri_vs_range"] = "above our high"
    d.loc[(d.ours_usd_per_1m_high == 0) & (d.nri_usd_per_1m_tract < NEAR_ZERO_PER_1M),
          "nri_vs_range"] = "both near zero"
    d["nri_rank"] = d.nri_usd_per_1m_tract.rank(ascending=False, method="min")
    d["our_rank_mid"] = d.ours_usd_per_1m_mid.rank(ascending=False, method="min")
    d["nri_usd_on_our_value"] = d.nri_usd_per_1m_tract * d.value_usd_mid / 1e6
    return d


def main() -> None:
    sites = gpd.read_file(CLEAN / "sites_cost.gpkg").to_crs(CRS)
    tracts = gpd.read_file(RAW / "fema_nri/nri_census_tracts_ca_wildfire.gpkg").to_crs(CRS)
    d = compare(sites, tracts)

    cols = ["site_id", "operator", "names", "county", "it_mw_mid", "TRACTFIPS", "WFIR_RISKR",
            "nri_exposed_share", "nri_usd_per_1m_tract", "nri_usd_per_1m_exposed"] + \
        [f"ours_usd_per_1m_{c}" for c in CASES] + \
        ["nri_vs_range", "nri_rank", "our_rank_mid", "direct_usd_mid", "nri_usd_on_our_value"]
    TABLES.mkdir(parents=True, exist_ok=True)
    d[cols].sort_values("our_rank_mid").to_csv(TABLES / "validation_fema_nri.csv", index=False,
                                                float_format="%.6g")

    print(f"{len(d)} sites matched to FEMA tracts (NRI {tracts.NRI_VER.iloc[0]})")
    print("FEMA tract rate vs our range:", d.nri_vs_range.value_counts().to_dict())
    print("Rank agreement (Spearman) with FEMA tract rate:",
          {c: round(spearman(d[f"ours_usd_per_1m_{c}"], d.nri_usd_per_1m_tract), 2) for c in CASES})
    w = d.value_usd_mid
    print(f"Value-weighted rate per $1M: FEMA {(d.nri_usd_per_1m_tract * w).sum() / w.sum():.2f}; ours "
          + ", ".join(f"{c} {(d[f'ours_usd_per_1m_{c}'] * w).sum() / w.sum():.2f}" for c in CASES))
    print(f"Total per year at middle values: FEMA tract rates ${d.nri_usd_on_our_value.sum():,.0f}; "
          f"ours ${d.direct_usd_mid.sum():,.0f}")
    print("\nTop 10 by either rank:")
    top = d[(d.nri_rank <= 10) | (d.our_rank_mid <= 10)].sort_values("our_rank_mid")
    print(top[["site_id", "operator", "county", "it_mw_mid", "WFIR_RISKR", "nri_usd_per_1m_tract",
               "ours_usd_per_1m_low", "ours_usd_per_1m_mid", "ours_usd_per_1m_high", "nri_rank",
               "our_rank_mid"]].to_string(index=False, max_colwidth=22, float_format=lambda x: f"{x:.3g}"))


if __name__ == "__main__":
    main()
