"""Download raw data into data/raw/.

Each source gets its own folder. Raw files are never edited after download.
After a download, add or update its row in data/raw/SOURCES.md.

Run from the project root:
    .venv/bin/python scripts/01_download_data.py
"""

from datetime import datetime, timezone
from pathlib import Path
import json

import requests

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"


def download_cec_utility_areas() -> None:
    """California Energy Commission: Electric Load Serving Entities (IOU & POU).

    Service areas of investor-owned and publicly owned utilities in California.
    We use it to draw the PG&E boundary. Pulled from the CEC's ArcGIS feature service as GeoJSON.
    """
    out_dir = RAW / "cec_utility_service_areas"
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


if __name__ == "__main__":
    download_cec_utility_areas()
