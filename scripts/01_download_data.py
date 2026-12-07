"""Download raw data into data/raw/.

Each source gets its own folder. Raw files are never edited after download.
After a download, add or update its row in data/raw/SOURCES.md.

Run from the project root (all datasets, skipping any already downloaded):
    .venv/bin/python scripts/01_download_data.py
or name the ones you want:
    .venv/bin/python scripts/01_download_data.py fhsz perimeters wui usfs psps hftd

Heavy download: the USFS rasters come as an 11 GB zip. The script keeps only the 4 rasters the
analysis uses and deletes the zip after recording its SHA-256.
"""

from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import sys
import zipfile

import geopandas as gpd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"


def download_cec_utility_areas() -> None:
    """California Energy Commission: Electric Load Serving Entities (IOU & POU).

    Service areas of investor-owned and publicly owned utilities in California.
    We use it to draw the PG&E boundary. Pulled from the CEC's ArcGIS feature service as GeoJSON.
    """
    out_dir = RAW / "cec_utility_service_areas"
    if (out_dir / "electric_load_serving_entities_iou_pou.geojson").exists():
        print("CEC utility service areas: already downloaded")
        return
    out_dir.mkdir(parents=True, exist_ok=True)
    layer = (
        "https://services3.arcgis.com/bWPjFyq029ChCGur/ArcGIS/rest/services/"
        "ElectricLoadServingEntities_IOU_POU/FeatureServer/0"
    )

    meta = requests.get(layer, params={"f": "json"}, timeout=60).json()
    count = requests.get(
        f"{layer}/query", params={"where": "1=1", "returnCountOnly": "true", "f": "json"}, timeout=60
    ).json()["count"]
    if count > meta.get("maxRecordCount", 2000):
        raise RuntimeError(f"{count} features is more than one request returns; add paging.")

    resp = requests.get(
        f"{layer}/query",
        params={"where": "1=1", "outFields": "*", "outSR": "4326", "f": "geojson"},
        timeout=300,
    )
    resp.raise_for_status()
    geojson = resp.json()
    if len(geojson["features"]) != count:
        raise RuntimeError(f"Expected {count} features, got {len(geojson['features'])}.")

    (out_dir / "electric_load_serving_entities_iou_pou.geojson").write_text(json.dumps(geojson))

    last_edit_ms = meta.get("editingInfo", {}).get("lastEditDate")
    info = {
        "source_url": layer,
        "downloaded_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "layer_last_edited_utc": (
            datetime.fromtimestamp(last_edit_ms / 1000, timezone.utc).isoformat(timespec="seconds")
            if last_edit_ms
            else None
        ),
        "feature_count": count,
        "fields": [f["name"] for f in meta.get("fields", [])],
    }
    (out_dir / "download_info.json").write_text(json.dumps(info, indent=2))
    print(f"CEC utility service areas: {count} polygons, layer last edited {info['layer_last_edited_utc']}")


CALFIRE = "https://services1.arcgis.com/jUJYIo9tSA7EHvfZ/arcgis/rest/services"
UA = {"User-Agent": "datacenter-wildfire-research/0.1"}


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def fetch_feature_layer(layer: str, page: int = 1000, where: str = "1=1",
                        fields: str = "*") -> tuple[gpd.GeoDataFrame, dict]:
    """Download the features of an ArcGIS feature layer matching `where`, in pages, as WGS84 (EPSG:4326)."""
    meta = requests.get(layer, params={"f": "json"}, headers=UA, timeout=60).json()
    count = requests.get(f"{layer}/query", params={"where": where, "returnCountOnly": "true", "f": "json"},
                         headers=UA, timeout=60).json()["count"]
    parts = []
    for offset in range(0, count, page):
        for attempt in range(3):
            try:
                r = requests.get(f"{layer}/query", headers=UA, timeout=600, params={
                    "where": where, "outFields": fields, "outSR": "4326", "f": "geojson",
                    "orderByFields": "OBJECTID", "resultOffset": offset, "resultRecordCount": page})
                r.raise_for_status()
                parts.append(gpd.GeoDataFrame.from_features(r.json()["features"], crs=4326))
                break
            except (requests.RequestException, KeyError, ValueError):
                if attempt == 2:
                    raise
        print(f"  {min(offset + page, count):,} of {count:,}")
    gdf = gpd.pd.concat(parts, ignore_index=True)
    if len(gdf) != count or gdf.OBJECTID.duplicated().any():
        raise RuntimeError(f"{layer}: expected {count} unique features, got {len(gdf)}.")
    last_edit_ms = meta.get("editingInfo", {}).get("lastEditDate")
    info = {
        "source_url": layer,
        "layer_name": meta.get("name"),
        "downloaded_utc": now_utc(),
        "layer_last_edited_utc": (datetime.fromtimestamp(last_edit_ms / 1000, timezone.utc)
                                  .isoformat(timespec="seconds") if last_edit_ms else None),
        "feature_count": count,
        "where": where,
        "out_fields": fields,
        "fields": [f["name"] for f in meta.get("fields", [])],
    }
    return gdf, info


def save_layer(layer: str, out_dir: Path, name: str, page: int = 1000, where: str = "1=1",
               fields: str = "*") -> None:
    """Save a feature layer unchanged (format only: GeoPackage) with a download_info file."""
    out_file = out_dir / f"{name}.gpkg"
    if out_file.exists():
        print(f"{name}: already downloaded")
        return
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"{name}: downloading")
    gdf, info = fetch_feature_layer(layer, page, where, fields)
    gdf.to_file(out_file, driver="GPKG")
    (out_dir / f"{name}_download_info.json").write_text(json.dumps(info, indent=2))
    print(f"{name}: {len(gdf):,} features, layer last edited {info['layer_last_edited_utc']}")


def download_fhsz() -> None:
    """CAL FIRE / OSFM Fire Hazard Severity Zones: the two layers used by CAL FIRE's official lookup map.

    SRA = State Responsibility Area zones, effective April 1, 2024.
    LRA = Local Responsibility Area zones, as recommended by the State Fire Marshal, 2025.
    """
    out = RAW / "calfire_fhsz"
    save_layer(f"{CALFIRE}/FHSZSRA_23_3/FeatureServer/0", out, "fhsz_sra_2024")
    save_layer(f"{CALFIRE}/FHSALRA25_v1_All/FeatureServer/0", out, "fhsz_lra_2025")


def download_fire_perimeters() -> None:
    """CAL FIRE FRAP historical fire perimeters, all years (firep25_1, released May 2026)."""
    save_layer(f"{CALFIRE}/California_Historic_Fire_Perimeters/FeatureServer/0",
               RAW / "calfire_fire_perimeters", "fire_perimeters_all", page=500)


def download_wui() -> None:
    """CAL FIRE FRAP Wildland Urban Interface, Intermix and Influence Zones (WUI25_1), GeoParquet.

    CAL FIRE's download page blocks scripts, so this takes the file attached to CAL FIRE's own
    ArcGIS Online item (d65f0daa414a40f083b0f6e3a69e80fb).
    """
    out_dir = RAW / "calfire_wui"
    out_file = out_dir / "WUI25_1.parquet"
    if out_file.exists():
        print("WUI: already downloaded")
        return
    out_dir.mkdir(parents=True, exist_ok=True)
    item = "https://www.arcgis.com/sharing/rest/content/items/d65f0daa414a40f083b0f6e3a69e80fb"
    res = requests.get(f"{item}/resources", params={"f": "json"}, headers=UA, timeout=60).json()["resources"]
    files = [r for r in res if r["resource"].endswith(".parquet")]
    if len(files) != 1:
        raise RuntimeError(f"Expected one parquet file on the WUI item, found {len(files)}.")
    url = f"{item}/resources/{files[0]['resource']}"
    with requests.get(url, headers=UA, stream=True, timeout=600) as r:
        r.raise_for_status()
        with open(out_file, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    meta = requests.get(item, params={"f": "json"}, headers=UA, timeout=60).json()
    info = {"source_url": url, "item_title": meta.get("title"), "downloaded_utc": now_utc(),
            "item_modified_utc": datetime.fromtimestamp(meta["modified"] / 1000, timezone.utc)
            .isoformat(timespec="seconds"),
            "bytes": out_file.stat().st_size, "sha256": sha256(out_file)}
    (out_dir / "download_info.json").write_text(json.dumps(info, indent=2))
    print(f"WUI: {info['bytes'] / 1e6:.0f} MB")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 24), b""):
            h.update(chunk)
    return h.hexdigest()


USFS_LAYERS = ["BP", "CFL", "FLEP4", "FLEP8"]


def download_usfs_rasters() -> None:
    """USFS Wildfire Risk to Communities, 2nd edition (RDS-2020-0016-2), California, 30 m rasters.

    Downloads the official California zip (about 11 GB), records its SHA-256, extracts only the
    4 rasters the analysis uses, then deletes the zip to save disk space.
    """
    out_dir = RAW / "usfs_wildfire_risk"
    out_dir.mkdir(parents=True, exist_ok=True)
    if all((out_dir / f"{k}_CA.tif").exists() for k in USFS_LAYERS):
        print("USFS rasters: already extracted")
        return
    url = "https://usfs-public.box.com/shared/static/et4mghz8sq0kxsk2ag6fpey5uec4f8fn.zip"
    zpath = out_dir / "RDS-2020-0016-2_California.zip"
    if not zpath.exists():
        print("USFS rasters: downloading about 11 GB")
        with requests.get(url, headers=UA, stream=True, timeout=600) as r:
            r.raise_for_status()
            with open(zpath, "wb") as f:
                for chunk in r.iter_content(1 << 22):
                    f.write(chunk)
    digest = sha256(zpath)
    with zipfile.ZipFile(zpath) as z:
        members = z.namelist()
        # Keep the raster, its world file and its metadata. Skip .ovr display pyramids (QGIS can rebuild them).
        keep = [m for m in members
                if any(Path(m).name in (f"{k}_CA.tif", f"{k}_CA.tfw", f"{k}_CA.tif.xml") for k in USFS_LAYERS)]
        if len([m for m in keep if m.endswith(".tif")]) != len(USFS_LAYERS):
            raise RuntimeError(f"Could not find all 4 rasters in the zip. Members: {members}")
        for m in keep:
            with z.open(m) as src, open(out_dir / Path(m).name, "wb") as dst:
                while chunk := src.read(1 << 24):
                    dst.write(chunk)
    info = {"source_url": url, "catalog": "https://www.fs.usda.gov/rds/archive/catalog/RDS-2020-0016-2",
            "doi": "10.2737/RDS-2020-0016-2", "downloaded_utc": now_utc(),
            "zip_bytes": zpath.stat().st_size, "zip_sha256": digest, "zip_members": members,
            "kept": [Path(m).name for m in keep],
            "note": "Zip, unused layers and .ovr pyramids deleted after extraction to save disk space."}
    (out_dir / "download_info.json").write_text(json.dumps(info, indent=2))
    zpath.unlink()
    print(f"USFS rasters: kept {info['kept']}, deleted the {info['zip_bytes'] / 1e9:.1f} GB zip")


def download_file(url: str, out_file: Path) -> dict:
    """Stream one file to disk and return its size and SHA-256."""
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, stream=True, timeout=600) as r:
        r.raise_for_status()
        with open(out_file, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    return {"url": url, "file": str(out_file.relative_to(RAW)), "bytes": out_file.stat().st_size,
            "sha256": sha256(out_file), "downloaded_utc": now_utc()}


def download_pge_psps() -> None:
    """PG&E Public Safety Power Shutoff files listed in config/psps_files.csv.

    For each event: the geodatabase of de-energized areas (August 2021 on) and the supplemental
    Excel tables. For each season: the post-season PSPS data by census tract. All come from
    PG&E's PSPS page; the file list was built from that page on 2026-12-06.
    """
    import pandas as pd

    files = pd.read_csv(ROOT / "config/psps_files.csv", dtype=str)
    out_dir = RAW / "pge_psps"
    info_file = out_dir / "download_info.json"
    info = json.loads(info_file.read_text()) if info_file.exists() else {}
    for _, f in files.iterrows():
        target = out_dir / f.kind / f.url.split("/")[-1]
        if target.exists():
            continue
        info[f.url] = download_file(f.url, target) | {"event_start": f.event_start, "kind": f.kind}
        print(f"  {f.kind}: {target.name} ({info[f.url]['bytes'] / 1e6:.1f} MB)")
    out_dir.mkdir(parents=True, exist_ok=True)
    info_file.write_text(json.dumps(info, indent=2))
    print(f"PG&E PSPS: {len(files)} files listed, {len(info)} downloaded")


def download_hftd() -> None:
    """CPUC High Fire-Threat District map, Tier 2 and Tier 3.

    Version 4 (dated 2026-12-03) from the CPUC's feature service, and Version 3 (2021-08-19), the
    map in force during the 2021 to 2026 shutoffs, from the CPUC's file server.
    """
    out = RAW / "cpuc_hftd"
    save_layer("https://services2.arcgis.com/VofPZYDe2pLxSP5G/arcgis/rest/services/"
               "CPUC_High_Fire_Threat_District/FeatureServer/1", out, "hftd_v4_2026_12_03")
    v3 = out / "CPUC_FireThreatMap_v3r_08_19_2021(Tier2Tier3).gdb.zip"
    if not v3.exists():
        i = download_file("https://files.cpuc.ca.gov/Safety/fire-threat_map/2021/GIS_Files/"
                          "CPUC_FireThreatMap_v3r_08_19_2021(Tier2Tier3).gdb.zip", v3)
        (out / "hftd_v3_download_info.json").write_text(json.dumps(i, indent=2))
        print(f"HFTD version 3: {i['bytes'] / 1e6:.1f} MB")


def download_pge_tariff() -> None:
    """PG&E electric rate schedule B-20 (customers with demand of 1,000 kW or more).

    Gives the grid energy price a site avoids while it runs on backup power during a shutoff.
    PG&E replaces this file whenever rates change; the copy used is the one effective 2026-03-01
    (Advice 7846-E). Its SHA-256 is in the download info file.
    """
    out = RAW / "pge_tariffs"
    target = out / "ELEC_SCHEDS_B-20.pdf"
    if not target.exists():
        i = download_file("https://www.pge.com/tariffs/assets/pdf/tariffbook/ELEC_SCHEDS_B-20.pdf", target)
        (out / "b20_download_info.json").write_text(json.dumps(i, indent=2))
        print(f"PG&E B-20 tariff: {i['bytes'] / 1e6:.1f} MB")


NRI_FIELDS = ("OBJECTID,STATEABBRV,COUNTY,STCOFIPS,TRACTFIPS,BUILDVALUE,AREA,NRI_VER,WFIR_EVNTS,WFIR_AFREQ,"
              "WFIR_EXP_AREA,WFIR_EXPB,WFIR_HLRB,WFIR_EALB,WFIR_EALT,WFIR_EALS,WFIR_EALR,WFIR_ALRB,"
              "WFIR_RISKS,WFIR_RISKR")


def download_fema_nri() -> None:
    """FEMA National Risk Index (December 2025), California census tracts, wildfire fields only.

    FEMA's file downloads refuse scripts, so this reads FEMA's own ArcGIS feature service.
    """
    save_layer("https://services.arcgis.com/XG15cJAlne2vxtgt/arcgis/rest/services/"
               "National_Risk_Index_Census_Tracts/FeatureServer/0", RAW / "fema_nri",
               "nri_census_tracts_ca_wildfire", page=500, where="STATEABBRV='CA'", fields=NRI_FIELDS)


DATASETS = {
    "cec": download_cec_utility_areas,
    "fhsz": download_fhsz,
    "perimeters": download_fire_perimeters,
    "wui": download_wui,
    "usfs": download_usfs_rasters,
    "psps": download_pge_psps,
    "hftd": download_hftd,
    "tariff": download_pge_tariff,
    "nri": download_fema_nri,
}

if __name__ == "__main__":
    names = sys.argv[1:] or list(DATASETS)
    for n in names:
        DATASETS[n]()
