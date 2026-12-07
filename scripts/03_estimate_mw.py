"""Estimate IT and whole-building megawatts (MW) for every site, with low, middle and high cases.

Method (decisions 12, 17 to 20 and 24 to 27 in notes/decisions.md):
1. Each building outline gets a class from config/building_class.csv: new_multistory, legacy or unclear.
2. Watts per square foot of footprint for each class come from the published figures in
   config/published_mw.csv (building scope, high or medium confidence): low = smallest,
   middle = median, high = largest. Unclear buildings span both classes.
3. Estimate per building = footprint (sq ft) x watts per sq ft.
4. Published figures with high or medium confidence replace the estimate for their buildings.
   Low confidence figures are kept for comparison only, except for point sites with no footprint,
   which use the figure as middle with 0.5x (low) and 1.5x (high).
5. Site IT MW = sum of its buildings. Whole-building MW = IT MW x PUE (1.3 low, 1.5 middle, 1.7 high).
6. Roll up by operator and by owner (config/owners.csv).

Run from the project root (after 02_build_facilities.py):
    .venv/bin/python scripts/03_estimate_mw.py
"""

from pathlib import Path

import geopandas as gpd
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config"
CLEAN = ROOT / "data/clean"
TABLES = ROOT / "outputs/tables"

SQFT_PER_M2 = 10.7639
CASES = ["low", "mid", "high"]
PUE = {"low": 1.3, "mid": 1.5, "high": 1.7}
POINT_FACTORS = {"low": 0.5, "mid": 1.0, "high": 1.5}
CALIBRATION_CONFIDENCE = ["high", "medium"]


def load_inputs():
    records = gpd.read_file(CLEAN / "facility_records.gpkg")
    sites = gpd.read_file(CLEAN / "sites.gpkg")
    classes = pd.read_csv(CONFIG / "building_class.csv", dtype=str)
    published = pd.read_csv(CONFIG / "published_mw.csv", dtype=str)
    published["it_mw"] = published["it_mw"].astype(float)
    published["ids"] = published["atlas_ids"].str.split(";")
    owners = pd.read_csv(CONFIG / "owners.csv", dtype=str)
    return records, sites, classes, published, owners


def class_rates(records, classes, published) -> pd.DataFrame:
    """Watts per footprint sq ft by class, from published building-scope figures."""
    cls = classes.set_index("atlas_id")["class"]
    fp = records.set_index("id").footprint_sqft
    rows = []
    for _, p in published[published.source_type != "assumption"].iterrows():
        ids = [i for i in p.ids if i in fp.index and pd.notna(fp[i])]
        if not ids or p.confidence not in CALIBRATION_CONFIDENCE:
            continue
        kinds = set(cls[ids])
        if len(kinds) != 1:
            continue
        rows.append({"class": kinds.pop(), "w_per_sqft": p.it_mw * 1e6 / fp[ids].sum()})
    cal = pd.DataFrame(rows)
    rates = cal.groupby("class").w_per_sqft.agg(low="min", mid="median", high="max", n="count")
    rates.loc["unclear"] = {
        "low": rates.loc["legacy", "low"],
        "mid": (rates.loc["legacy", "mid"] + rates.loc["new_multistory", "mid"]) / 2,
        "high": rates.loc["new_multistory", "high"],
        "n": 0,
    }
    return rates


def estimate_records(records, classes, published, rates) -> pd.DataFrame:
    r = records.copy()
    r = r.merge(classes[["atlas_id", "class", "status"]].rename(columns={"atlas_id": "id", "status": "class_status"}),
                on="id", how="left")
    is_bldg = r.layer == "building"
    if r.loc[is_bldg, "class"].isna().any():
        raise ValueError("Building records missing from config/building_class.csv: "
                         f"{list(r.loc[is_bldg & r['class'].isna(), 'id'])}")

    for c in CASES:
        r[f"it_mw_{c}"] = 0.0
        r.loc[is_bldg, f"it_mw_{c}"] = (
            r.loc[is_bldg, "footprint_sqft"] * r.loc[is_bldg, "class"].map(rates[c]) / 1e6
        )
    r["mw_method"] = r["layer"].map({"building": "estimate", "campus": "none (land area)", "point": "none"})
    r["published_mw_comparison"] = None

    for _, p in published.iterrows():
        hit = r.id.isin(p.ids)
        if not hit.any():
            continue
        layers = set(r.loc[hit, "layer"])
        if layers == {"point"}:
            for c in CASES:
                r.loc[hit, f"it_mw_{c}"] = p.it_mw * POINT_FACTORS[c]
            r.loc[hit, "mw_method"] = f"published, point ({p.confidence})"
        elif p.confidence in CALIBRATION_CONFIDENCE:
            # Spread the figure across its buildings in proportion to footprint.
            share = r.loc[hit, "footprint_sqft"] / r.loc[hit, "footprint_sqft"].sum()
            for c in CASES:
                r.loc[hit, f"it_mw_{c}"] = p.it_mw * share
            r.loc[hit, "mw_method"] = f"published ({p.confidence})"
        else:
            r.loc[hit, "published_mw_comparison"] = p.it_mw
    return r


def summarize_sites(sites, r, owners) -> gpd.GeoDataFrame:
    owner_by_id = dict(zip(owners.atlas_id, owners.owner))
    r["owner"] = r.id.map(owner_by_id).fillna(r.operator)
    agg = r.groupby("site_id").agg(
        **{f"it_mw_{c}": (f"it_mw_{c}", "sum") for c in CASES},
        mw_methods=("mw_method", lambda s: "; ".join(sorted(set(s) - {"none", "none (land area)"}))),
        building_classes=("class", lambda s: ", ".join(sorted(s.dropna().unique()))),
        owner=("owner", lambda s: s.mode().iloc[0]),
        published_mw_comparison=("published_mw_comparison", lambda s: s.dropna().sum() or None),
    ).reset_index()
    out = sites.merge(agg, on="site_id", how="left")
    for c in CASES:
        out[f"facility_mw_{c}"] = out[f"it_mw_{c}"] * PUE[c]
    if (out.it_mw_mid <= 0).any():
        raise ValueError(f"Sites with no MW: {list(out.loc[out.it_mw_mid <= 0, 'site_id'])}")
    return out


def main() -> None:
    records, sites, classes, published, owners = load_inputs()
    records = records.to_crs(3310)
    records["footprint_sqft"] = None
    b = records.layer == "building"
    records.loc[b, "footprint_sqft"] = records.loc[b].geometry.area * SQFT_PER_M2
    records["footprint_sqft"] = records["footprint_sqft"].astype(float)

    rates = class_rates(records, classes, published)
    print("Watts per sq ft of footprint by class:")
    print(rates.round(0).to_string())

    r = estimate_records(records, classes, published, rates)
    out = summarize_sites(sites, r, owners)

    TABLES.mkdir(parents=True, exist_ok=True)
    rates.round(1).to_csv(TABLES / "mw_calibration_rates.csv")
    out.to_file(CLEAN / "sites_mw.gpkg", driver="GPKG")
    cols = ["site_id", "operator", "owner", "facility_type", "names", "county", "utility",
            "building_classes", "mw_methods", "published_mw_comparison"] + \
        [f"it_mw_{c}" for c in CASES] + [f"facility_mw_{c}" for c in CASES]
    out[cols].round(2).sort_values("it_mw_mid", ascending=False).to_csv(TABLES / "site_capacity.csv", index=False)

    mw_cols = [f"it_mw_{c}" for c in CASES]
    for key in ["operator", "owner"]:
        roll = out.groupby(key).agg(sites=("site_id", "count"), **{c: (c, "sum") for c in mw_cols})
        roll.sort_values("it_mw_mid", ascending=False).round(1).to_csv(TABLES / f"capacity_by_{key}.csv")

    tot = out[mw_cols].sum()
    print(f"\nSites: {len(out)}. Study area IT MW: low {tot.it_mw_low:,.0f}, middle {tot.it_mw_mid:,.0f}, "
          f"high {tot.it_mw_high:,.0f}")
    print("\nIT MW (middle) by utility:")
    print(out.groupby("utility").it_mw_mid.sum().round(0).sort_values(ascending=False).to_string())
    print("\nMW method by site:", out.mw_methods.replace("", "estimate only").value_counts().to_dict())


if __name__ == "__main__":
    main()
