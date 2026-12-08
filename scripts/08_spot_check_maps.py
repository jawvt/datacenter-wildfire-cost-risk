"""Make one review map per spot-check site, on USGS NAIP aerial photos (Phase 7).

Sites (decision 41 in notes/decisions.md): Digital West, NTT RagingWire CA1 and CA2, the Equinix
Great Oaks campus, Kaiser Napa, and the Yosemite Community College District site.

For each site:
* Downloads two NAIP image chips from the USGS National Map service (public domain) to
  data/raw/usgs_naip/: a close view (2.4 km across) and a wide view (11 km across), with the
  photo dates in a download info file. Existing chips are not downloaded again.
* Draws the site outline, the 1 km and 5 km rings, fire hazard zones, wildland-urban interface,
  fires since 1950, every PG&E de-energized area from 2021 to 2026 and the CPUC fire-threat tiers.
* Writes outputs/review/spot_checks/<site_id>.png (working material, not a deliverable).

Run from the project root (after 06_price_exposure.py):
    .venv/bin/python scripts/08_spot_check_maps.py
"""

import importlib.util
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import requests
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
CLEAN = ROOT / "data/clean"
OUT = ROOT / "outputs/review/spot_checks"
NAIP_DIR = RAW / "usgs_naip"
NAIP = "https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPImagery/ImageServer"

CRS = 3310
SPOT_CHECK_SITES = ["S013", "S007", "S036", "S005", "S064"]
VIEWS = {"close": (1200, 2000), "wide": (5500, 2000)}  # half width in meters, pixels
ACCENT = "#e8590c"
FHSZ_COLORS = {"Moderate": "#ffd43b", "High": "#ff922b", "Very High": "#e03131"}
plt.rcParams.update({"font.family": "Times New Roman", "text.parse_math": False})


def load_psps_module():
    spec = importlib.util.spec_from_file_location("psps", ROOT / "scripts/05_psps_exposure.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def get_retry(url: str, params: dict, want: str) -> requests.Response:
    """GET with up to 4 tries; the USGS service often times out. `want` is the expected content type."""
    for attempt in range(4):
        try:
            r = requests.get(url, params=params, timeout=300)
            if r.ok and want in r.headers.get("content-type", ""):
                return r
            problem = f"HTTP {r.status_code}, {r.headers.get('content-type')}"
        except requests.RequestException as e:
            problem = str(e)
        time.sleep(20 * (attempt + 1))
    raise RuntimeError(f"{url}: failed after 4 tries ({problem})")


def naip_chip(site_id: str, view: str, x: float, y: float) -> tuple[Path, list]:
    half, px = VIEWS[view]
    bbox = [x - half, y - half, x + half, y + half]
    out = NAIP_DIR / f"{site_id}_{view}.jpg"
    NAIP_DIR.mkdir(parents=True, exist_ok=True)
    info_file = NAIP_DIR / "download_info.json"
    info = json.loads(info_file.read_text()) if info_file.exists() else {}
    if out.exists() and out.name in info:
        return out, bbox
    r = get_retry(f"{NAIP}/exportImage", {
        "bbox": ",".join(map(str, bbox)), "bboxSR": CRS, "imageSR": CRS, "size": f"{px},{px}",
        "format": "jpg", "f": "image"}, "image")
    ident = get_retry(f"{NAIP}/identify", {
        "geometry": json.dumps({"x": x, "y": y, "spatialReference": {"wkid": CRS}}),
        "geometryType": "esriGeometryPoint", "returnCatalogItems": "true", "returnGeometry": "false",
        "f": "json"}, "json").json()
    tiles = [a["attributes"] for a in ident.get("catalogItems", {}).get("features", [])
             if a["attributes"].get("acquisition_date")]
    out.write_bytes(r.content)
    info[out.name] = {
        "service": NAIP, "bbox_epsg3310": bbox, "pixels": px,
        "photo_tiles_at_center": [{"name": t["Name"], "date": datetime.fromtimestamp(
            t["acquisition_date"] / 1000, timezone.utc).date().isoformat()} for t in tiles],
        "downloaded_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    info_file.write_text(json.dumps(info, indent=2))
    return out, bbox


def draw(ax, img: Path, bbox, site, layers, rings):
    ax.imshow(plt.imread(img), extent=(bbox[0], bbox[2], bbox[1], bbox[3]))
    clip = gpd.GeoSeries.from_xy([bbox[0], bbox[2]], [bbox[1], bbox[3]], crs=CRS).total_bounds
    for name, g in layers["psps"].cx[clip[0]:clip[2], clip[1]:clip[3]].groupby(lambda _: 0):
        g.plot(ax=ax, facecolor="#4dabf7", alpha=0.25, edgecolor="#1c7ed6", linewidth=0.8)
    hftd = layers["hftd"].cx[clip[0]:clip[2], clip[1]:clip[3]]
    if len(hftd):
        hftd.boundary.plot(ax=ax, color="#ae3ec9", linewidth=1.2, linestyle="--")
    fires = layers["fires"].cx[clip[0]:clip[2], clip[1]:clip[3]]
    if len(fires):
        fires.plot(ax=ax, facecolor="none", edgecolor="#ffffff", hatch="////", linewidth=0.8, alpha=0.8)
    for cls, color in FHSZ_COLORS.items():
        z = layers["fhsz"][layers["fhsz"].fhsz_class == cls].cx[clip[0]:clip[2], clip[1]:clip[3]]
        if len(z):
            z.plot(ax=ax, facecolor=color, alpha=0.30, edgecolor=color, linewidth=1)
    wui = layers["wui"].cx[clip[0]:clip[2], clip[1]:clip[3]]
    if len(wui):
        wui.boundary.plot(ax=ax, color="#69db7c", linewidth=0.6)
    for m in rings:
        gpd.GeoSeries([site.geometry.buffer(m)], crs=CRS).boundary.plot(ax=ax, color="white", linewidth=1,
                                                                         linestyle=":")
    gpd.GeoSeries([site.geometry], crs=CRS).boundary.plot(ax=ax, color=ACCENT, linewidth=2)
    ax.set_xlim(bbox[0], bbox[2])
    ax.set_ylim(bbox[1], bbox[3])
    ax.set_xticks([])
    ax.set_yticks([])
    # Geopandas labels axes with the CRS unit name ("metre"); use American spelling.
    ax.set_xlabel("Easting (meters)")
    ax.set_ylabel("Northing (meters)")


def summary_text(r) -> str:
    def m(v):
        return "n/a" if v != v else f"{v:,.0f} m"
    return (f"{r.site_id}  {r.operator}  |  {r.names}\n"
            f"IT MW low/mid/high {r.it_mw_low:.1f} / {r.it_mw_mid:.1f} / {r.it_mw_high:.1f}  ({r.mw_methods or 'estimate'})\n"
            f"FHSZ {r.fhsz_class}  |  WUI {r.wui_class if r.wui_flag else 'no'}  |  to Very High {m(r.dist_very_high_m)}  |  "
            f"to fire since 1950 {m(r.dist_past_fire_m)} ({r.nearest_fire_name} {r.nearest_fire_year:.0f})\n"
            f"Burn prob. site {r.bp_site:.2e}  1 km {r.bp_1km:.2e}  5 km {r.bp_5km:.2e}  |  "
            f"to shutoff area {m(r.dist_nearest_shutoff_m)}  |  to HFTD Tier 2/3 {m(r.dist_hftd_m)}\n"
            f"Expected cost per year: low ${r.total_usd_low:,.0f}  middle ${r.total_usd_mid:,.0f}  "
            f"high ${r.total_usd_high:,.0f}")


def main() -> None:
    sites = gpd.read_file(CLEAN / "sites_cost.gpkg").to_crs(CRS)
    fhsz = gpd.read_file(CLEAN / "fhsz_study_area.gpkg").to_crs(CRS)
    fhsz["fhsz_class"] = fhsz.FHSZ.map({3: "Very High", 2: "High", 1: "Moderate"})
    layers = {
        "fhsz": fhsz,
        "fires": gpd.read_file(CLEAN / "fire_perimeters_since_1950_study_area.gpkg").to_crs(CRS),
        "wui": gpd.read_file(CLEAN / "wui_study_area.gpkg").to_crs(CRS),
        "psps": load_psps_module().load_event_areas(),
        "hftd": gpd.read_file(RAW / "cpuc_hftd/hftd_v4_2026_12_03.gpkg").to_crs(CRS),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    legend = [Line2D([], [], color=ACCENT, lw=2, label="Site outline"),
              Line2D([], [], color="white", lw=1, ls=":", label="1 km and 5 km rings"),
              *[Patch(facecolor=c, alpha=0.5, label=f"FHSZ {k}") for k, c in FHSZ_COLORS.items()],
              Line2D([], [], color="#69db7c", lw=1, label="WUI"),
              Patch(facecolor="none", edgecolor="black", hatch="////", label="Fire since 1950"),
              Patch(facecolor="#4dabf7", alpha=0.5, label="De-energized area 2021-2026"),
              Line2D([], [], color="#ae3ec9", lw=1.2, ls="--", label="HFTD Tier 2/3")]
    for sid in SPOT_CHECK_SITES:
        r = sites[sites.site_id == sid].iloc[0]
        c = r.geometry.centroid
        fig, axes = plt.subplots(1, 2, figsize=(16, 9.2))
        for ax, view, rings in [(axes[0], "close", [1000]), (axes[1], "wide", [1000, 5000])]:
            img, bbox = naip_chip(sid, view, c.x, c.y)
            draw(ax, img, bbox, r, layers, rings)
            ax.set_title(f"{view} view ({2 * VIEWS[view][0] / 1000:.1f} km across)", fontsize=10)
        fig.legend(handles=legend, loc="lower center", ncol=5, fontsize=9, frameon=False)
        fig.suptitle(summary_text(r), fontsize=10.5, x=0.01, ha="left", y=0.995)
        fig.text(0.99, 0.005, "Photo: USGS/USDA NAIP via The National Map", ha="right", fontsize=7)
        fig.subplots_adjust(left=0.01, right=0.99, top=0.86, bottom=0.08, wspace=0.02)
        fig.savefig(OUT / f"{sid}.png", dpi=110)
        plt.close(fig)
        print(f"{sid}: {OUT / f'{sid}.png'}")


if __name__ == "__main__":
    main()
