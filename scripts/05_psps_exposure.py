"""Measure power shutoff (PSPS) exposure at every site (Phase 5).

Method (decisions 34 to 38 in notes/decisions.md):
* Mapped record, August 2021 to October 2026: a site is hit in an event if its outline touches one
  of PG&E's de-energized areas. Hours run from power off to power restored for that area.
  Also recorded: distance to the nearest de-energized area in any event.
* Census tract check: whether the site falls in a tract PG&E reports as shut off in the 2021, 2023,
  2024 or 2025 season files (these cover events with no map file).
* 2018 to 2020: reviewed by hand from PG&E's PDF reports (config/psps_2018_2020_review.csv).
  Only rows marked in_high_case = yes enter the high case.
* Forward-looking warning (unpriced): distance to the CPUC High Fire-Threat District, Tier 2 or 3.
* Rates: low and middle = mapped events / 6 seasons (2021 to 2026). High = mapped events plus
  reviewed 2018 to 2020 events / 9 seasons (2018 to 2026). Hours per year = events per year x mean
  hours per event.

Run from the project root (after 04_direct_hazard.py):
    .venv/bin/python scripts/05_psps_exposure.py
"""

import warnings
import zipfile
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyogrio

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
CLEAN = ROOT / "data/clean"
CONFIG = ROOT / "config"
TABLES = ROOT / "outputs/tables"

CRS = 3310
MAPPED_SEASONS = 6  # 2021 to 2026
FULL_SEASONS = 9  # 2018 to 2026
CASES = ["low", "mid", "high"]

warnings.filterwarnings("ignore", message=".*organizePolygons.*")


def norm(name: str) -> str:
    return name.lower().replace("_", "")


def pick(cols, *keys):
    """First column whose normalized name contains all of the given pieces."""
    for c in cols:
        if all(k in norm(c) for k in keys):
            return c
    return None


def to_time(col: pd.Series) -> pd.Series:
    """Parse PG&E's mixed date formats to naive local timestamps."""
    t = pd.to_datetime(col.astype(str), errors="coerce", format="mixed")
    return t.dt.tz_localize(None) if t.dt.tz is not None else t


def load_event_areas() -> gpd.GeoDataFrame:
    """All de-energized areas from the event geodatabases, with harmonized fields."""
    files = pd.read_csv(CONFIG / "psps_files.csv", dtype=str)
    parts = []
    for _, f in files[files.kind == "event_areas"].iterrows():
        z = RAW / "pge_psps/event_areas" / f.url.split("/")[-1]
        gdb = sorted({n.split(".gdb/")[0] + ".gdb" for n in zipfile.ZipFile(z).namelist() if ".gdb/" in n})[0]
        path = f"/vsizip/{z}/{gdb}"
        layers = [l for l, _ in pyogrio.list_layers(path)
                  if "damage" not in l.lower() and "event_area" not in l.lower()]
        if len(layers) != 1:
            raise ValueError(f"{z.name}: expected one de-energized area layer, found {layers}")
        g = gpd.read_file(path, layer=layers[0]).to_crs(CRS)
        cols = list(g.columns)
        off = pick(cols, "deenerg", "date") or pick(cols, "deenerg", "time")
        on = pick(cols, "restoration")
        circ = pick(cols, "circuit")
        out = gpd.GeoDataFrame({
            "event_start": f.event_start,
            "file": z.name,
            "circuits": g[circ].astype(str) if circ else None,
            "off": to_time(g[off]) if off else pd.NaT,
            "restored": to_time(g[on]) if on else pd.NaT,
        }, index=g.index, geometry=g.geometry.make_valid(), crs=CRS)
        parts.append(out)
    areas = pd.concat(parts, ignore_index=True)
    areas["hours"] = (areas.restored - areas.off).dt.total_seconds() / 3600
    return areas


def load_tracts() -> gpd.GeoDataFrame:
    files = pd.read_csv(CONFIG / "psps_files.csv", dtype=str)
    parts = []
    for _, f in files[files.kind == "season_tracts"].iterrows():
        z = RAW / "pge_psps/season_tracts" / f.url.split("/")[-1]
        gdb = sorted({n.split(".gdb/")[0] + ".gdb" for n in zipfile.ZipFile(z).namelist() if ".gdb/" in n})[0]
        path = f"/vsizip/{z}/{gdb}"
        for layer, _ in pyogrio.list_layers(path):
            g = gpd.read_file(path, layer=layer).to_crs(CRS)
            parts.append(gpd.GeoDataFrame({"season": f.event_start}, index=g.index, geometry=g.geometry.make_valid(), crs=CRS))
    return pd.concat(parts, ignore_index=True)


def load_hftd() -> gpd.GeoDataFrame:
    h = gpd.read_file(RAW / "cpuc_hftd/hftd_v4_2026_12_03.gpkg").to_crs(CRS)
    h["geometry"] = h.geometry.make_valid()
    return h


def mapped_hits(sites, areas) -> pd.DataFrame:
    hits = gpd.sjoin(sites[["site_id", "geometry"]], areas, predicate="intersects")
    # One row per site and event; hours = longest area the site touches in that event.
    per_event = hits.groupby(["site_id", "event_start"]).agg(hours=("hours", "max")).reset_index()
    missing = per_event.hours.isna()
    if missing.any():
        raise ValueError("Sites hit by areas with no times; add hours from the event tables: "
                         f"{per_event[missing].to_dict('records')}")
    return per_event


def main() -> None:
    sites = gpd.read_file(CLEAN / "sites_hazard.gpkg").to_crs(CRS)
    areas = load_event_areas()
    tracts = load_tracts()
    hftd = load_hftd()
    review = pd.read_csv(CONFIG / "psps_2018_2020_review.csv", dtype=str)
    print(f"De-energized areas: {len(areas)} in {areas.event_start.nunique()} events; "
          f"tract seasons: {tracts.season.nunique()}; reviewed 2018 to 2020 rows: {len(review)}")

    # Mapped record
    per_event = mapped_hits(sites, areas)
    mapped = per_event.groupby("site_id").agg(mapped_events=("event_start", "nunique"),
                                              mapped_hours=("hours", "sum")).reset_index()
    near = gpd.sjoin_nearest(sites[["site_id", "geometry"]], areas[["event_start", "circuits", "geometry"]],
                             distance_col="dist_nearest_shutoff_m")
    near = near.sort_values("dist_nearest_shutoff_m").drop_duplicates("site_id")[
        ["site_id", "dist_nearest_shutoff_m", "event_start", "circuits"]].rename(
        columns={"event_start": "nearest_shutoff_event", "circuits": "nearest_shutoff_circuits"})

    # Tract check
    t = gpd.sjoin(sites[["site_id", "geometry"]], tracts, predicate="intersects")
    tract_seasons = t.groupby("site_id").season.nunique().rename("tract_seasons_with_shutoffs").reset_index()

    # Hand review of 2018 to 2020
    rv = review[review.in_high_case == "yes"].copy()
    rv["hours"] = rv.hours.astype(float)
    id_to_site = {i: sid for sid, ids in zip(sites.site_id, sites.atlas_ids) for i in ids.split(", ")}
    unknown = set(rv.atlas_id) - set(id_to_site)
    if unknown:
        raise ValueError(f"Reviewed atlas ids not in any site: {unknown}")
    rv["site_id"] = rv.atlas_id.map(id_to_site)
    hand = rv.groupby("site_id").agg(reviewed_events_2018_2020=("event_start", "nunique"),
                                     reviewed_hours_2018_2020=("hours", "sum")).reset_index()
    likely = review.assign(site_id=review.atlas_id.map(id_to_site)).groupby("site_id").likelihood.first()

    # Fire-threat map
    tier = gpd.sjoin(sites[["site_id", "geometry"]], hftd[["HFTD", "geometry"]], predicate="intersects")
    tier = tier.sort_values("HFTD", ascending=False).drop_duplicates("site_id")[["site_id", "HFTD"]]
    hu = hftd.union_all()

    out = sites
    for p in [mapped, near, tract_seasons, hand, tier.rename(columns={"HFTD": "hftd_tier"})]:
        out = out.merge(p, on="site_id", how="left")
    out["dist_hftd_m"] = out.geometry.distance(hu)
    out["review_2018_2020"] = out.site_id.map(likely)
    for c in ["mapped_events", "mapped_hours", "tract_seasons_with_shutoffs", "reviewed_events_2018_2020",
              "reviewed_hours_2018_2020"]:
        out[c] = out[c].fillna(0)

    # Rates by case
    for c in ["low", "mid"]:
        out[f"psps_events_per_year_{c}"] = out.mapped_events / MAPPED_SEASONS
        out[f"psps_hours_per_year_{c}"] = out.mapped_hours / MAPPED_SEASONS
    out["psps_events_per_year_high"] = (out.mapped_events + out.reviewed_events_2018_2020) / FULL_SEASONS
    out["psps_hours_per_year_high"] = (out.mapped_hours + out.reviewed_hours_2018_2020) / FULL_SEASONS
    for c in CASES:
        ev = out[f"psps_events_per_year_{c}"]
        out[f"psps_hours_per_event_{c}"] = (out[f"psps_hours_per_year_{c}"] / ev).where(ev > 0, 0)

    TABLES.mkdir(parents=True, exist_ok=True)
    out.to_file(CLEAN / "sites_psps.gpkg", driver="GPKG")
    cols = ["site_id", "operator", "names", "county", "utility", "it_mw_mid", "facility_mw_mid",
            "mapped_events", "mapped_hours", "dist_nearest_shutoff_m", "nearest_shutoff_event",
            "tract_seasons_with_shutoffs", "review_2018_2020", "reviewed_events_2018_2020",
            "reviewed_hours_2018_2020", "hftd_tier", "dist_hftd_m"] + \
        [f"psps_{m}_{c}" for c in CASES for m in ["events_per_year", "hours_per_event", "hours_per_year"]]
    out[cols].sort_values("dist_nearest_shutoff_m").to_csv(TABLES / "site_psps.csv", index=False,
                                                           float_format="%.4g")

    # Summary
    mw = out.it_mw_mid.sum()
    print(f"\n{len(out)} sites, {mw:,.0f} IT MW (middle case)")
    print(f"Hit in mapped events (2021 to 2026): {(out.mapped_events > 0).sum()} sites")
    print(f"In a shutoff census tract (2021, 2023, 2024, 2025 seasons): "
          f"{(out.tract_seasons_with_shutoffs > 0).sum()} sites")
    for d in [1000, 2000, 5000, 10000]:
        sel = out.dist_nearest_shutoff_m <= d
        print(f"Within {d:>6} m of a de-energized area: {sel.sum():>2} sites, {out.loc[sel, 'it_mw_mid'].sum():6,.0f} MW")
    print(f"Inside fire-threat Tier 2 or 3: {out.hftd_tier.notna().sum()} sites")
    for d in [1000, 2000, 5000]:
        sel = out.dist_hftd_m <= d
        print(f"Within {d:>6} m of Tier 2 or 3: {sel.sum():>2} sites, {out.loc[sel, 'it_mw_mid'].sum():6,.0f} MW")
    hi = out[out.psps_events_per_year_high > 0]
    print("\nSites with shutoffs in the high case:")
    print(hi[["site_id", "operator", "names", "it_mw_mid", "facility_mw_mid", "review_2018_2020",
              "psps_events_per_year_high", "psps_hours_per_event_high", "psps_hours_per_year_high"]]
          .to_string(index=False, max_colwidth=30, float_format=lambda x: f"{x:.3g}"))


if __name__ == "__main__":
    main()
