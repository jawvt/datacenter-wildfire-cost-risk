"""Measure direct wildfire hazard at every site (Phase 4).

Measures (decisions 28 to 32 in notes/decisions.md), all taken from the site's building outline
(or its point, for the 3 point-only sites):
* Fire Hazard Severity Zone (FHSZ): highest class touching the site, and whether it is state (SRA)
  or local (LRA) land. Sites touching no zone are "Not zoned".
* Wildland-urban interface (WUI25_1): whether the site touches Interface, Intermix or Influence Zone.
* Distance to the nearest Very High FHSZ (state or local land), in meters. 0 = inside.
* Distance to the nearest FHSZ of any class (Moderate, High or Very High). Used in pricing to tell
  wildland-adjacent sites from sites on urban or farm land (decision 42).
* Distance to the nearest fire perimeter since 1950, its name and year, and the number of fires
  since 1950 within 5 km.
* USFS Wildfire Risk to Communities rasters: burn probability at the site, mean within 1 km and
  within 5 km; conditional flame length and the chance of flames over 4 ft and 8 ft, at the site
  and mean within 1 km.

Distances and buffers are computed in California Albers (EPSG:3310). Raster zones are reprojected
to the rasters' own CRS (EPSG:5070) for sampling; pixels touching a zone count (all_touched).

Run from the project root (after 03_estimate_mw.py):
    .venv/bin/python scripts/04_direct_hazard.py
"""

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.mask import mask

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
CLEAN = ROOT / "data/clean"
TABLES = ROOT / "outputs/tables"

CRS = 3310
FIRE_SINCE = 1950
RINGS_M = {"1km": 1000, "5km": 5000}
FIRE_COUNT_RADIUS_M = 5000
CLIP_MARGIN_M = 10000
FHSZ_NAMES = {3: "Very High", 2: "High", 1: "Moderate", -3: "Non-wildland"}
WUI_CLASSES = ["Interface", "Intermix", "Influence Zone"]
RASTERS = {"bp": "BP_CA.tif", "cfl": "CFL_CA.tif", "flep4": "FLEP4_CA.tif", "flep8": "FLEP8_CA.tif"}
# Which zones each raster is summarized over.
RASTER_ZONES = {"bp": ["site", "1km", "5km"], "cfl": ["site", "1km"], "flep4": ["site", "1km"],
                "flep8": ["site", "1km"]}


def read_clipped(path: Path, clip_area, **kwargs) -> gpd.GeoDataFrame:
    """Read a vector layer within the study area (plus margin), fix invalid shapes, reproject to 3310."""
    bbox = tuple(gpd.GeoSeries([clip_area], crs=CRS).to_crs(4326).total_bounds)
    if path.suffix == ".parquet":
        g = gpd.read_parquet(path, **kwargs).cx[bbox[0]:bbox[2], bbox[1]:bbox[3]]
    else:
        g = gpd.read_file(path, bbox=bbox, **kwargs)
    if g.geometry.name != "geometry":
        g = g.rename_geometry("geometry")
    g = g.to_crs(CRS)
    g["geometry"] = g.geometry.make_valid()
    return g[g.intersects(clip_area)].reset_index(drop=True)


def load_layers(clip_area):
    sra = read_clipped(RAW / "calfire_fhsz/fhsz_sra_2024.gpkg", clip_area)
    lra = read_clipped(RAW / "calfire_fhsz/fhsz_lra_2025.gpkg", clip_area)
    fhsz = pd.concat([sra, lra], ignore_index=True)[["SRA", "FHSZ", "FHSZ_Description", "geometry"]]
    fhsz["FHSZ"] = fhsz.FHSZ.astype(int)

    perims = read_clipped(RAW / "calfire_fire_perimeters/fire_perimeters_all.gpkg", clip_area)
    perims = perims[perims.YEAR_ >= FIRE_SINCE][
        ["YEAR_", "FIRE_NAME", "ALARM_DATE", "GIS_ACRES", "AGENCY", "geometry"]].reset_index(drop=True)

    wui = read_clipped(RAW / "calfire_wui/WUI25_1.parquet", clip_area,
                       columns=["OBJECTID", "gridcode", "WUI_DESC", "Shape"])
    wui = wui[wui.WUI_DESC.isin(WUI_CLASSES)].reset_index(drop=True)
    return fhsz, perims, wui


def site_shape(g):
    """Polygon to sample rasters with: the outline, or a 15 m disk for points and mixed shapes."""
    return g if g.geom_type in ("Polygon", "MultiPolygon") else g.buffer(15)


def fhsz_at_sites(sites, fhsz) -> pd.DataFrame:
    hits = gpd.sjoin(sites[["site_id", "geometry"]], fhsz, predicate="intersects")
    hits = hits.sort_values("FHSZ", ascending=False).drop_duplicates("site_id")
    out = sites[["site_id"]].merge(hits[["site_id", "FHSZ", "SRA"]], on="site_id", how="left")
    out["fhsz_class"] = out.FHSZ.map(FHSZ_NAMES).fillna("Not zoned")
    out = out.rename(columns={"SRA": "fhsz_land"}).drop(columns="FHSZ")
    return out


def wui_at_sites(sites, wui) -> pd.DataFrame:
    hits = gpd.sjoin(sites[["site_id", "geometry"]], wui, predicate="intersects")
    rank = {c: i for i, c in enumerate(WUI_CLASSES)}
    hits["rank"] = hits.WUI_DESC.map(rank)
    hits = hits.sort_values("rank").drop_duplicates("site_id")
    out = sites[["site_id"]].merge(hits[["site_id", "WUI_DESC"]], on="site_id", how="left")
    out["wui_flag"] = out.WUI_DESC.notna()
    return out.rename(columns={"WUI_DESC": "wui_class"})


def nearest(sites, layer, cols, dist_col) -> pd.DataFrame:
    j = gpd.sjoin_nearest(sites[["site_id", "geometry"]], layer[cols + ["geometry"]], distance_col=dist_col)
    j = j.sort_values(dist_col).drop_duplicates("site_id")
    return sites[["site_id"]].merge(j[["site_id", dist_col] + cols], on="site_id", how="left")


def fire_counts(sites, perims) -> pd.DataFrame:
    zone = sites[["site_id"]].copy()
    zone["geometry"] = sites.geometry.buffer(FIRE_COUNT_RADIUS_M)
    zone = gpd.GeoDataFrame(zone, crs=CRS)
    hits = gpd.sjoin(zone, perims, predicate="intersects")
    n = hits.groupby("site_id").size().rename(f"fires_since_{FIRE_SINCE}_within_5km")
    return sites[["site_id"]].merge(n, on="site_id", how="left").fillna(0)


def raster_stats(sites) -> pd.DataFrame:
    zones = {"site": gpd.GeoSeries([site_shape(g) for g in sites.geometry], crs=CRS)}
    for name, m in RINGS_M.items():
        zones[name] = sites.geometry.buffer(m)
    out = pd.DataFrame({"site_id": sites.site_id})
    for key, fname in RASTERS.items():
        with rasterio.open(RAW / "usfs_wildfire_risk" / fname) as src:
            for zname in RASTER_ZONES[key]:
                shapes = zones[zname].to_crs(src.crs)
                vals = []
                for geom in shapes:
                    arr, _ = mask(src, [geom], crop=True, all_touched=True, filled=False)
                    a = arr.compressed()
                    a = a[np.isfinite(a) & (a > -1e30)]
                    vals.append(float(a.mean()) if a.size else np.nan)
                out[f"{key}_{zname}"] = vals
    return out


def main() -> None:
    sites = gpd.read_file(CLEAN / "sites_mw.gpkg").to_crs(CRS)
    study = gpd.read_file(CLEAN / "study_area.gpkg").to_crs(CRS).union_all()
    clip_area = study.buffer(CLIP_MARGIN_M)

    fhsz, perims, wui = load_layers(clip_area)
    print(f"Layers in study area: FHSZ {len(fhsz):,} shapes, fires since {FIRE_SINCE} {len(perims):,}, "
          f"WUI {len(wui):,} shapes")

    very_high = fhsz[fhsz.FHSZ == 3]
    parts = [
        fhsz_at_sites(sites, fhsz),
        wui_at_sites(sites, wui),
        nearest(sites, very_high, ["SRA"], "dist_very_high_m").rename(columns={"SRA": "nearest_very_high_land"}),
        nearest(sites, fhsz[fhsz.FHSZ >= 1], ["FHSZ"], "dist_fhsz_any_m").rename(
            columns={"FHSZ": "nearest_fhsz_code"}),
        nearest(sites, perims, ["FIRE_NAME", "YEAR_", "GIS_ACRES"], "dist_past_fire_m").rename(
            columns={"FIRE_NAME": "nearest_fire_name", "YEAR_": "nearest_fire_year",
                     "GIS_ACRES": "nearest_fire_acres"}),
        fire_counts(sites, perims),
        raster_stats(sites),
    ]
    out = sites
    for p in parts:
        out = out.merge(p, on="site_id", how="left")

    TABLES.mkdir(parents=True, exist_ok=True)
    out.to_file(CLEAN / "sites_hazard.gpkg", driver="GPKG")
    fhsz.to_file(CLEAN / "fhsz_study_area.gpkg", driver="GPKG")
    perims.to_file(CLEAN / f"fire_perimeters_since_{FIRE_SINCE}_study_area.gpkg", driver="GPKG")
    wui.to_file(CLEAN / "wui_study_area.gpkg", driver="GPKG")

    cols = ["site_id", "operator", "names", "county", "utility", "it_mw_mid", "fhsz_class", "fhsz_land",
            "wui_flag", "wui_class", "dist_very_high_m", "nearest_very_high_land", "dist_fhsz_any_m", "dist_past_fire_m",
            "nearest_fire_name", "nearest_fire_year", "nearest_fire_acres", f"fires_since_{FIRE_SINCE}_within_5km"] + \
        [f"{k}_{z}" for k in RASTERS for z in RASTER_ZONES[k]]
    table = out[cols].sort_values("dist_very_high_m")
    table.to_csv(TABLES / "site_hazard.csv", index=False, float_format="%.6g")

    # Summary
    mw = out.it_mw_mid.sum()
    print(f"\n{len(out)} sites, {mw:,.0f} IT MW (middle case)")
    print("\nFHSZ class at site (sites, IT MW, share of MW):")
    g = out.groupby("fhsz_class").agg(sites=("site_id", "count"), it_mw=("it_mw_mid", "sum"))
    g["share"] = (g.it_mw / mw).round(3)
    print(g.round(1).to_string())
    print(f"\nIn WUI: {out.wui_flag.sum()} sites, {out.loc[out.wui_flag, 'it_mw_mid'].sum():,.0f} MW")
    print(out.groupby("wui_class").agg(sites=("site_id", "count"), it_mw=("it_mw_mid", "sum")).round(1).to_string())
    for d in [500, 1000, 2000, 5000]:
        sel = out.dist_very_high_m <= d
        print(f"Within {d:>5} m of Very High: {sel.sum():>2} sites, {out.loc[sel, 'it_mw_mid'].sum():6,.0f} MW")
    for d in [1000, 5000]:
        sel = out.dist_past_fire_m <= d
        print(f"Within {d:>5} m of a fire since {FIRE_SINCE}: {sel.sum():>2} sites, "
              f"{out.loc[sel, 'it_mw_mid'].sum():6,.0f} MW")
    print("\nBurn probability (annual) across sites:")
    print(out[["bp_site", "bp_1km", "bp_5km"]].describe(percentiles=[.25, .5, .75, .9]).T.to_string(
        float_format=lambda x: f"{x:.2e}"))
    print("\nClosest 12 sites to Very High zones:")
    print(table.head(12)[["site_id", "operator", "names", "county", "it_mw_mid", "fhsz_class", "wui_class",
                          "dist_very_high_m", "dist_past_fire_m", "nearest_fire_name", "bp_site", "bp_1km"]]
          .to_string(index=False, max_colwidth=28, float_format=lambda x: f"{x:.3g}"))


if __name__ == "__main__":
    main()
