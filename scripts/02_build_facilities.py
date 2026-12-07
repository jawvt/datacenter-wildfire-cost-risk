"""Build the facility layer for the study area.

Steps (each one follows a logged decision in notes/decisions.md):
1. Study area: PG&E's service area with the holes filled in (city and district utilities inside it),
   plus every utility whose border is at least half shared with PG&E (this brings in SMUD, Roseville
   and Palo Alto), plus Alameda and the Port of Oakland, whose borders are mostly Bay shoreline.
   (Decisions 6, 8 and 13)
2. Keep atlas records whose location falls inside the study area, minus records checked by hand
   and found not to be data centers or not yet operating (config/excluded_records.csv). (Decisions 14 and 22)
3. Tag each record with its utility, ignoring PWRPA. (Decision 9)
4. Clean operator names using config/operator_names.csv and config/operator_fill.csv. (Decision 11)
5. Merge records into sites. (Decision 10)
     * Outlines (buildings and campuses) within 50 m of each other merge if their operators match
       or one is Unknown.
     * A single point merges into the nearest site within 300 m that has the same operator.
6. Replace a point-only site's location with a building outline where one was identified by hand
   (config/site_outline_overrides.csv). The record stays a point for the MW rules. (Decision 33)
7. Write the cleaned layers and a review package (table plus maps) for checking every merge by hand.

Run from the project root:
    .venv/bin/python scripts/02_build_facilities.py
"""

from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parents[1]
ATLAS = (
    ROOT / "data/raw/pnnl_datacenter_atlas/im3_open_source_data_center_atlas_v2026.11.02"
    / "im3_open_source_data_center_atlas_v2026.11.02.gpkg"
)
UTILITIES = ROOT / "data/raw/cec_utility_service_areas/electric_load_serving_entities_iou_pou.geojson"
CONFIG = ROOT / "config"
CLEAN = ROOT / "data/clean"
REVIEW = ROOT / "outputs/review"

CRS = 3310  # California Albers, meters
SQFT_PER_M2 = 10.7639
BORDER_SHARE_MIN = 0.5  # share of a utility's border lying within 500 m of PG&E's area
BAY_UTILITIES = ["Alameda Power & Telecom", "Port of Oakland"]
MUST_INCLUDE = ["Sacramento Municipal Utility District", "Roseville Electric", "City of Palo Alto",
                "Silicon Valley Power"]
IGNORE_UTILITIES = ["Power and Water Resource Pooling Authority"]
OUTLINE_MERGE_M = 50
POINT_MERGE_M = 300
NEAR_MISS_M = 150  # sites closer than this that did NOT merge are shown for review


def load_utilities() -> gpd.GeoDataFrame:
    u = gpd.read_file(UTILITIES).to_crs(CRS)
    u["geometry"] = u.geometry.make_valid()  # 8 raw shapes have self-intersections
    return u


def build_study_area(u: gpd.GeoDataFrame):
    pge = u.loc[u.Utility == "Pacific Gas & Electric Company", "geometry"].union_all()
    parts = pge.geoms if hasattr(pge, "geoms") else [pge]
    filled = gpd.GeoSeries(
        [Polygon(p.exterior) for p in parts if p.geom_type == "Polygon"], crs=CRS
    ).union_all()
    near = pge.buffer(500)
    others = u[u.Utility != "Pacific Gas & Electric Company"]
    share = others.geometry.apply(lambda g: g.boundary.intersection(near).length / g.boundary.length)
    in_hole = others.geometry.representative_point().within(filled)
    chosen = others[(share >= BORDER_SHARE_MIN) | in_hole | others.Utility.isin(BAY_UTILITIES)]
    missing = set(MUST_INCLUDE + BAY_UTILITIES) - set(chosen.Utility)
    if missing:
        raise ValueError(f"Expected utilities missing from study area: {missing}")
    print("Utilities in study area besides PG&E:", ", ".join(sorted(chosen.Utility)))
    return filled.union(chosen.geometry.union_all())


def load_atlas() -> gpd.GeoDataFrame:
    frames = []
    for layer in ["point", "building", "campus"]:
        d = gpd.read_file(ATLAS, layer=layer)
        frames.append(d[d.state_abb == "CA"].assign(layer=layer))
    ca = gpd.GeoDataFrame(pd.concat(frames, ignore_index=True), crs=frames[0].crs).to_crs(CRS)
    # The atlas repeats a record once per county when it straddles a county line.
    ca = ca.drop_duplicates(subset=["layer", "id"]).reset_index(drop=True)
    ca["id"] = ca["id"].astype(str)
    return ca


def clean_operators(df: pd.DataFrame) -> pd.DataFrame:
    names = pd.read_csv(CONFIG / "operator_names.csv", dtype=str)
    fill = pd.read_csv(CONFIG / "operator_fill.csv", dtype=str)
    types = pd.read_csv(CONFIG / "operator_types.csv", dtype=str)

    raw = df["operator"].fillna("").str.strip()
    op = raw.map(dict(zip(names.raw_operator, names.operator))).fillna(raw)
    by_id = df["id"].map(dict(zip(fill.atlas_id, fill.operator)))
    op = op.where(op != "", by_id).fillna("Unknown").replace("", "Unknown")

    df = df.assign(operator_raw=df["operator"], operator=op)
    unmapped = sorted(set(df.operator) - set(types.operator))
    if unmapped:
        raise ValueError(f"Operators missing from config/operator_types.csv: {unmapped}")
    return df.merge(types[["operator", "facility_type"]], on="operator", how="left")


def tag_utility(df: gpd.GeoDataFrame, u: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    pts = df[["id", "layer"]].set_geometry(df.geometry.representative_point())
    keep = u[~u.Utility.isin(IGNORE_UTILITIES)][["Utility", "geometry"]]
    j = gpd.sjoin(pts, keep, how="left", predicate="within")
    found = j.groupby(level=0)["Utility"].apply(lambda s: sorted(s.dropna().unique()))
    df["utilities_all"] = found.apply(lambda v: " + ".join(v) if v else "None")
    # Where PG&E's map and a city utility's map both cover a spot, PG&E is listed first and the
    # record is flagged so the choice can be checked by hand.
    df["utility"] = found.apply(
        lambda v: "Pacific Gas & Electric Company" if "Pacific Gas & Electric Company" in v
        else (v[0] if v else "None")
    )
    df["utility_overlap"] = found.apply(len) > 1
    return df


def build_sites(df: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    df = df.copy()
    g = nx.Graph()
    g.add_nodes_from(df.index)

    outlines = df[df.layer != "point"]
    buf = outlines[["operator"]].set_geometry(outlines.buffer(OUTLINE_MERGE_M / 2))
    pairs = gpd.sjoin(buf, buf, predicate="intersects")
    pairs = pairs[pairs.index < pairs.index_right]
    for a, b in zip(pairs.index, pairs.index_right):
        oa, ob = df.at[a, "operator"], df.at[b, "operator"]
        if oa == ob or "Unknown" in (oa, ob):
            g.add_edge(a, b, rule="outline")

    # Points: join the nearest outline within range that has the same operator.
    points = df[df.layer == "point"]
    for i, p in points.iterrows():
        cand = outlines[(outlines.operator == p.operator) & (p.operator != "Unknown")]
        if cand.empty:
            continue
        d = cand.distance(p.geometry)
        if d.min() <= POINT_MERGE_M:
            g.add_edge(i, d.idxmin(), rule="point")
    df["point_merge_m"] = None
    for a, b, data in g.edges(data=True):
        if data["rule"] == "point":
            pt = a if df.at[a, "layer"] == "point" else b
            df.at[pt, "point_merge_m"] = round(df.geometry[a].distance(df.geometry[b]))

    comps = sorted(nx.connected_components(g), key=lambda c: min(c))
    for k, comp in enumerate(comps):
        df.loc[list(comp), "group"] = k
    df["group"] = df["group"].astype(int)

    rows = []
    for k, m in df.groupby("group"):
        ops = sorted(set(m.operator) - {"Unknown"})
        bld = m[m.layer == "building"]
        rows.append(
            {
                "group": k,
                "operator": ops[0] if len(ops) == 1 else ("Unknown" if not ops else " / ".join(ops)),
                "facility_type": m.facility_type.mode().iloc[0],
                "names": "; ".join(sorted(m.name.dropna().unique())),
                "county": m.county.mode().iloc[0],
                "utility": m.utility.mode().iloc[0],
                "utilities_all": " | ".join(sorted(m.utilities_all.unique())),
                "n_records": len(m),
                "layers": ", ".join(f"{n} {l}" for l, n in m.layer.value_counts().items()),
                "atlas_ids": ", ".join(m.id),
                "footprint_sqft": round(bld.geometry.union_all().area * SQFT_PER_M2) if len(bld) else None,
                "campus_land_sqft": round(m[m.layer == "campus"].geometry.union_all().area * SQFT_PER_M2)
                if (m.layer == "campus").any() else None,
                "flag_mixed_operators": len(ops) > 1,
                "flag_utility_overlap": bool(m.utility_overlap.any()),
                "flag_point_only": bool((m.layer == "point").all()),
                "geometry": m.geometry.union_all(),
            }
        )
    sites = gpd.GeoDataFrame(rows, crs=CRS)
    sites = sites.sort_values(["county", "operator", "names"]).reset_index(drop=True)
    sites["site_id"] = [f"S{i + 1:03d}" for i in range(len(sites))]
    df["site_id"] = df.group.map(dict(zip(sites.group, sites.site_id)))
    return df.drop(columns="group"), sites.drop(columns="group")


def near_misses(sites: gpd.GeoDataFrame) -> pd.DataFrame:
    b = sites[["site_id", "operator", "names", "geometry"]]
    j = gpd.sjoin(b.set_geometry(b.buffer(NEAR_MISS_M / 2)), b.set_geometry(b.buffer(NEAR_MISS_M / 2)),
                  predicate="intersects")
    j = j[j.site_id_left < j.site_id_right]
    out = []
    for _, r in j.iterrows():
        ga = sites.loc[sites.site_id == r.site_id_left, "geometry"].iloc[0]
        gb = sites.loc[sites.site_id == r.site_id_right, "geometry"].iloc[0]
        out.append({"site_a": r.site_id_left, "operator_a": r.operator_left, "names_a": r.names_left,
                    "site_b": r.site_id_right, "operator_b": r.operator_right, "names_b": r.names_right,
                    "gap_m": round(ga.distance(gb))})
    return pd.DataFrame(out).sort_values("gap_m") if out else pd.DataFrame()


def review_maps(records: gpd.GeoDataFrame, sites: gpd.GeoDataFrame, misses: pd.DataFrame) -> None:
    """One small map per merged site and per near miss, so each can be checked by eye."""
    out = REVIEW / "maps"
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*.png"):
        f.unlink()

    def draw(ax, focus_ids, title):
        focus = sites[sites.site_id.isin(focus_ids)]
        box = focus.total_bounds
        pad = 150
        ax.set_xlim(box[0] - pad, box[2] + pad)
        ax.set_ylim(box[1] - pad, box[3] + pad)
        around = records[records.intersects(focus.buffer(pad + 300).union_all())]
        colors = plt.cm.tab10.colors
        for n, (sid, m) in enumerate(around.groupby("site_id")):
            c = colors[n % 10] if sid in focus_ids else (0.75, 0.75, 0.75)
            poly = m[m.layer != "point"]
            pts = m[m.layer == "point"]
            if len(poly):
                poly.plot(ax=ax, facecolor=(*c, 0.35) if len(c) == 3 else c, edgecolor=c, linewidth=1.2)
            if len(pts):
                pts.plot(ax=ax, color=c, markersize=40, marker="^")
            for _, r in m.iterrows():
                p = r.geometry.representative_point()
                label = f"{sid}: {r['name'] if isinstance(r['name'], str) else '(no name)'}"
                ax.annotate(label, (p.x, p.y), fontsize=6, ha="center",
                            color="black" if sid in focus_ids else "gray")
        ax.set_title(title, fontsize=8)
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_aspect("equal")

    merged = sites[sites.n_records > 1]
    for _, s in merged.iterrows():
        fig, ax = plt.subplots(figsize=(6, 6))
        draw(ax, [s.site_id], f"{s.site_id} {s.operator}: merges {s.layers}")
        fig.savefig(out / f"merge_{s.site_id}.png", dpi=130, bbox_inches="tight")
        plt.close(fig)
    for _, r in misses.iterrows():
        fig, ax = plt.subplots(figsize=(6, 6))
        draw(ax, [r.site_a, r.site_b], f"Not merged: {r.site_a} ({r.operator_a}) and {r.site_b} ({r.operator_b}), {r.gap_m} m apart")
        fig.savefig(out / f"nearmiss_{r.site_a}_{r.site_b}.png", dpi=130, bbox_inches="tight")
        plt.close(fig)


def apply_outline_overrides(sites: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """Use a hand-identified building outline as the site's shape (for hazard and shutoff measures)."""
    from shapely import wkt

    ov = pd.read_csv(CONFIG / "site_outline_overrides.csv", dtype=str)
    sites = sites.copy()
    sites["location_note"] = None
    for _, o in ov.iterrows():
        hit = sites.atlas_ids.str.split(", ").apply(lambda ids: o.atlas_id in ids)
        if hit.sum() != 1:
            raise ValueError(f"Outline override {o.atlas_id} matches {hit.sum()} sites")
        shape = gpd.GeoSeries([wkt.loads(o.wkt_epsg4326)], crs=4326).to_crs(CRS).iloc[0]
        sites.loc[hit, "geometry"] = shape
        sites.loc[hit, "location_note"] = f"Outline from OSM way {o.osm_way} ({o.address}); see config"
    return sites


def main() -> None:
    u = load_utilities()
    study = build_study_area(u)
    ca = load_atlas()
    inside = ca.geometry.representative_point().within(study)
    print(f"Atlas records in California: {len(ca)}; inside study area: {inside.sum()}")
    excluded = pd.read_csv(CONFIG / "excluded_records.csv", dtype=str)
    drop = ca.id.isin(excluded.atlas_id)
    unknown_ids = set(excluded.atlas_id) - set(ca.id)
    if unknown_ids:
        raise ValueError(f"Excluded ids not in atlas: {unknown_ids}")
    print(f"Excluded after review (not data centers or not operating): {(inside & drop).sum()}")
    df = ca[inside & ~drop].copy()
    df = clean_operators(df)
    df = gpd.GeoDataFrame(df, geometry="geometry", crs=CRS)
    df = tag_utility(df, u)
    records, sites = build_sites(df)
    sites = apply_outline_overrides(sites)
    misses = near_misses(sites)

    CLEAN.mkdir(parents=True, exist_ok=True)
    REVIEW.mkdir(parents=True, exist_ok=True)
    gpd.GeoDataFrame({"name": ["study area"]}, geometry=[study], crs=CRS).to_file(
        CLEAN / "study_area.gpkg", driver="GPKG")
    records.to_file(CLEAN / "facility_records.gpkg", driver="GPKG")
    sites.to_file(CLEAN / "sites.gpkg", driver="GPKG")

    sites.drop(columns="geometry").to_csv(REVIEW / "sites.csv", index=False)
    misses.to_csv(REVIEW / "near_misses.csv", index=False)
    review_maps(records, sites, misses)

    print(f"Records: {len(records)} -> sites: {len(sites)}")
    print(f"Merged sites: {(sites.n_records > 1).sum()}; near misses to check: {len(misses)}")
    print("Flags:", {c: int(sites[c].sum()) for c in sites.columns if c.startswith("flag_")})


if __name__ == "__main__":
    main()
