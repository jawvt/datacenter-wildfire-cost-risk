"""Build the final maps and exposure tables (Phase 8).

Maps (maps/), in one plain style: Times New Roman, black and gray only, at most 5 legend classes,
and titles that state the finding. "High exposure" is marked in black; other sites are gray:
1. maps/1_statewide_hazard.png: facilities over the state's High and Very High fire hazard zones.
2. maps/2_bay_area_shutoffs.png: Bay Area close-up with every PG&E de-energized area, 2021 to 2026.
3. maps/3_expected_cost.png: facilities by expected annual cost (middle case), with a Central Coast inset.

Tables (outputs/tables/):
* exposure_by_facility.csv: one row per site, plain column names, low / middle / high.
* exposure_by_operator.csv: operator roll-up.

Run from the project root (after 07_validate.py):
    .venv/bin/python scripts/09_deliverables.py
"""

import importlib.util
import textwrap
from pathlib import Path

import geopandas as gpd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
CLEAN = ROOT / "data/clean"
MAPS = ROOT / "maps"
TABLES = ROOT / "outputs/tables"

CRS = 3310
CASES = ["low", "mid", "high"]

# Style: Times New Roman, black and gray only.
FONT = "Times New Roman"
ACCENT = "#000000"          # high exposure
SITE = "#8c8c8c"            # other data centers
LAND = "#ffffff"
COUNTY_LINE = "#cccccc"
STATE_LINE = "#000000"
HAZ_HIGH = "#d9d9d9"        # light gray
HAZ_VERY_HIGH = "#a6a6a6"   # mid gray
SHUTOFF = "#bfbfbf"         # gray
HFTD_LINE = "#808080"
TEXT = "#000000"
plt.rcParams.update({"font.family": FONT, "font.size": 9,
                     "text.parse_math": False,  # dollar signs are text, not math
                     "hatch.linewidth": 0.4})

# xmin, ymin, xmax, ymax in EPSG:3310, set from the site locations.
BAY_EXTENT = (-240000, -100000, -130000, 45000)    # Napa and Fairfield to south San Jose
COST_EXTENT = (-280000, -105000, -75000, 95000)    # Bay Area, Sacramento and Modesto
COAST_EXTENT = (-72000, -320000, -45000, -293000)  # San Luis Obispo inset
SOURCES = ("Sources: PNNL IM3 Data Center Atlas (OpenStreetMap); CAL FIRE OSFM Fire Hazard Severity Zones; "
           "PG&E PSPS event files; CPUC High Fire-Threat District; USFS Wildfire Risk to Communities; "
           "FEMA National Risk Index (county lines).")


def load_psps_module():
    spec = importlib.util.spec_from_file_location("psps", ROOT / "scripts/05_psps_exposure.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def load():
    sites = gpd.read_file(CLEAN / "sites_cost.gpkg").to_crs(CRS)
    sites["pt"] = sites.geometry.representative_point()
    tracts = gpd.read_file(RAW / "fema_nri/nri_census_tracts_ca_wildfire.gpkg").to_crs(CRS)
    counties = tracts.dissolve("STCOFIPS")[["geometry"]]
    state = gpd.GeoDataFrame(geometry=[counties.union_all()], crs=CRS)
    return sites, counties, state


def basemap(ax, counties, state):
    counties.plot(ax=ax, color=LAND, edgecolor=COUNTY_LINE, linewidth=0.6)
    state.boundary.plot(ax=ax, color=STATE_LINE, linewidth=0.6)


def scalebar(ax, km: int, loc=(0.04, 0.04)):
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    x = x0 + loc[0] * (x1 - x0)
    y = y0 + loc[1] * (y1 - y0)
    ax.plot([x, x + km * 1000], [y, y], color=TEXT, linewidth=1, solid_capstyle="butt")
    ax.text(x + km * 500, y + 0.012 * (y1 - y0), f"{km} km", ha="center", va="bottom", fontsize=8,
            color=TEXT)


def finish(ax, extent=None):
    if extent:
        ax.set_xlim(extent[0], extent[2])
        ax.set_ylim(extent[1], extent[3])
    ax.set_axis_off()


def title(fig, main: str, sub: str):
    main = textwrap.fill(main, 62)
    fig.text(0.02, 0.975, main, fontsize=14, fontweight="bold", va="top", color=TEXT)
    y = 0.975 - 0.03 * (main.count("\n") + 1) - 0.008
    fig.text(0.02, y, "\n".join(textwrap.fill(line, 105) for line in sub.split("\n")), fontsize=9.5,
             color=TEXT, va="top")
    fig.text(0.02, 0.008, textwrap.fill(SOURCES, 170), fontsize=6.5, color=TEXT, va="bottom")


def mw_size(mw):
    return 8 + mw * 2.2


# Map 1 -------------------------------------------------------------------------------------------
def map_statewide(sites, counties, state):
    parts = []
    for f in ["fhsz_sra_2024.gpkg", "fhsz_lra_2025.gpkg"]:
        g = gpd.read_file(RAW / "calfire_fhsz" / f, columns=["FHSZ"]).to_crs(CRS)
        g = g[g.FHSZ.astype(int) >= 2]
        g["geometry"] = g.geometry.simplify(150)
        parts.append(g)
    fhsz = pd.concat(parts, ignore_index=True)
    study = gpd.read_file(CLEAN / "study_area.gpkg").to_crs(CRS)

    fig, ax = plt.subplots(figsize=(8.5, 10))
    basemap(ax, counties, state)
    fhsz[fhsz.FHSZ.astype(int) == 2].plot(ax=ax, color=HAZ_HIGH, linewidth=0)
    fhsz[fhsz.FHSZ.astype(int) == 3].plot(ax=ax, color=HAZ_VERY_HIGH, linewidth=0)
    study.boundary.plot(ax=ax, color=TEXT, linewidth=0.7, linestyle="--")
    near = sites.dist_fhsz_any_m <= 1000
    pts = sites.set_geometry("pt")
    pts[~near].plot(ax=ax, markersize=mw_size(pts[~near].it_mw_mid), color=SITE,
                    edgecolor="white", linewidth=0.4)
    pts[near].plot(ax=ax, markersize=mw_size(pts[near].it_mw_mid), color=ACCENT, edgecolor="white",
                   linewidth=0.4)
    finish(ax)
    scalebar(ax, 200, loc=(0.06, 0.05))
    legend = [Patch(color=HAZ_VERY_HIGH, label="Very High fire hazard zone"),
              Patch(color=HAZ_HIGH, label="High fire hazard zone"),
              Line2D([], [], color=TEXT, ls="--", lw=0.8, label="Study area (PG&E and Bay Area city utilities)"),
              Line2D([], [], marker="o", ls="", color=SITE, ms=7, label="Data center (size = IT MW)"),
              Line2D([], [], marker="o", ls="", color=ACCENT, ms=7, label="Within 1 km of a fire hazard zone")]
    ax.legend(handles=legend, loc="upper right", frameon=False, fontsize=8.5)
    title(fig, "No data center in the study area sits in a High or Very High fire hazard zone",
          f"{len(sites)} sites, {sites.it_mw_mid.sum():,.0f} MW of IT capacity (middle estimate). "
          f"{near.sum()} sites ({sites.loc[near, 'it_mw_mid'].sum():,.0f} MW, "
          f"{sites.loc[near, 'it_mw_mid'].sum() / sites.it_mw_mid.sum():.0%}) are within 1 km of any fire hazard zone.")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.86, bottom=0.04)
    fig.savefig(MAPS / "1_statewide_hazard.png", dpi=200)
    plt.close(fig)


# Map 2 -------------------------------------------------------------------------------------------
def map_bay_shutoffs(sites, counties, state):
    areas = load_psps_module().load_event_areas()
    events = areas.event_start.nunique()
    clip = gpd.GeoSeries.from_xy([BAY_EXTENT[0], BAY_EXTENT[2]], [BAY_EXTENT[1], BAY_EXTENT[3]],
                                 crs=CRS).total_bounds
    areas = areas.cx[clip[0]:clip[2], clip[1]:clip[3]]
    hftd = gpd.read_file(RAW / "cpuc_hftd/hftd_v4_2026_12_03.gpkg").to_crs(CRS).cx[clip[0]:clip[2], clip[1]:clip[3]]

    fig, ax = plt.subplots(figsize=(8.5, 10))
    basemap(ax, counties, state)
    hftd.plot(ax=ax, facecolor="none", edgecolor=HFTD_LINE, hatch="////", linewidth=0)
    areas.plot(ax=ax, color=SHUTOFF, alpha=0.6, linewidth=0)
    hit = sites.reviewed_events_2018_2020 > 0
    pts = sites.set_geometry("pt")
    pts[~hit].plot(ax=ax, markersize=mw_size(pts[~hit].it_mw_mid), color=SITE,
                   edgecolor="white", linewidth=0.4)
    pts[hit].plot(ax=ax, markersize=mw_size(pts[hit].it_mw_mid), color=ACCENT, edgecolor="white", linewidth=0.4)
    for _, r in sites[hit].iterrows():
        label = "Kaiser, Napa" if r.operator.startswith("Kaiser") else f"{r.operator} Great Oaks campus"
        ax.annotate(label, (r.pt.x, r.pt.y), xytext=(8, 6), textcoords="offset points", fontsize=8.5,
                    color=TEXT)
    finish(ax, BAY_EXTENT)
    scalebar(ax, 20, loc=(0.72, 0.04))
    legend = [Patch(color=SHUTOFF, alpha=0.6, label=f"PG&E de-energized area, {events} events 2021-2026"),
              Patch(facecolor="none", edgecolor=HFTD_LINE, hatch="////", label="CPUC fire-threat Tier 2 or 3"),
              Line2D([], [], marker="o", ls="", color=SITE, ms=7, label="Data center (size = IT MW)"),
              Line2D([], [], marker="o", ls="", color=ACCENT, ms=7,
                     label="Possible shutoff in October 2019 (high case only)")]
    ax.legend(handles=legend, loc="lower left", frameon=True, facecolor="white", edgecolor="none", fontsize=8.5)
    near = sites.dist_nearest_shutoff_m.min() / 1000
    title(fig, "No Bay Area data center lost grid power in 21 mapped shutoffs",
          f"The closest site was {near:.1f} km from a de-energized area. Only two sites may have been cut in "
          "2019,\nbased on substation names in PG&E's reports; they count in the high case only.")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.03)
    fig.savefig(MAPS / "2_bay_area_shutoffs.png", dpi=200)
    plt.close(fig)


# Map 3 -------------------------------------------------------------------------------------------
COST_CLASSES = [  # (label, lower bound, upper bound, size, color)
    ("$0", -1, 0.5, 10, "#d9d9d9"),
    ("Under $1,000 a year", 0.5, 1000, 22, SITE),
    ("$1,000 to $10,000", 1000, 10000, 80, SITE),
    ("Over $10,000", 10000, float("inf"), 220, ACCENT),
]


def plot_cost(ax, pts):
    for _, lo, hi, size, color in COST_CLASSES:
        sel = pts[(pts.total_usd_mid > lo) & (pts.total_usd_mid <= hi)]
        if len(sel):
            sel.plot(ax=ax, markersize=size, color=color, edgecolor="white", linewidth=0.5,
                     zorder=3 if color == ACCENT else 2)


TOP_LABELS = {  # site: (label, offset in points)
    "S036": ("Equinix Great Oaks", (10, -14)), "S013": ("Digital West", (10, 4)),
    "S003": ("Hurricane Electric Fremont", (12, 2)), "S007": ("NTT RagingWire", (10, 4)),
    "S005": ("Kaiser Napa", (-62, 6))}


def label_top(ax, sites, extent):
    for sid, (name, offset) in TOP_LABELS.items():
        r = sites[sites.site_id == sid].iloc[0]
        if extent[0] <= r.pt.x <= extent[2] and extent[1] <= r.pt.y <= extent[3]:
            ax.annotate(f"{name}\n${r.total_usd_mid:,.0f}", (r.pt.x, r.pt.y), xytext=offset,
                        textcoords="offset points", fontsize=8, color=TEXT)


def map_cost(sites, counties, state):
    fig, ax = plt.subplots(figsize=(8.5, 10))
    basemap(ax, counties, state)
    pts = sites.set_geometry("pt")
    plot_cost(ax, pts)
    label_top(ax, sites, COST_EXTENT)
    finish(ax, COST_EXTENT)
    scalebar(ax, 20, loc=(0.72, 0.04))
    inset = ax.inset_axes([0.02, 0.02, 0.33, 0.31])
    basemap(inset, counties, state)
    plot_cost(inset, pts)
    label_top(inset, sites, COAST_EXTENT)
    finish(inset, COAST_EXTENT)
    for s in inset.spines.values():
        s.set_visible(True)
        s.set_color(TEXT)
        s.set_linewidth(0.6)
    inset.set_axis_on()
    inset.set_xticks([])
    inset.set_yticks([])
    inset.set_xlabel("")
    inset.set_ylabel("")
    inset.set_title("Central Coast (San Luis Obispo), 240 km south", fontsize=8)
    scalebar(inset, 5, loc=(0.06, 0.06))
    legend = [Line2D([], [], marker="o", ls="", color=c, ms=(s ** 0.5) * 0.9, label=lab)
              for lab, _, _, s, c in COST_CLASSES]
    ax.legend(handles=legend, title="Expected annual cost, middle case", loc="upper left", frameon=True,
              facecolor="white", edgecolor="none", fontsize=8.5, title_fontsize=8.5)
    top5 = sites.total_usd_mid.nlargest(5).sum() / sites.total_usd_mid.sum()
    zero = (sites.total_usd_mid == 0).sum()
    title(fig, f"Five sites carry {top5:.0%} of the expected annual wildfire cost",
          f"Middle case total ${sites.total_usd_mid.sum():,.0f} a year across {len(sites)} sites "
          f"(${sites.total_usd_mid.sum() / sites.value_usd_mid.sum() * 1e6:.2f} per $1M of facility value). "
          f"{zero} sites are at $0.\nAll of it is from fire reaching the site; shutoff cost is $0 in the middle case.")
    fig.subplots_adjust(left=0.01, right=0.99, top=0.9, bottom=0.03)
    fig.savefig(MAPS / "3_expected_cost.png", dpi=200)
    plt.close(fig)


# Tables ------------------------------------------------------------------------------------------
def tables(sites):
    km = lambda s: (s / 1000).round(2)  # noqa: E731
    t = pd.DataFrame({
        "site_id": sites.site_id,
        "operator": sites.operator,
        "owner": sites.owner,
        "facility_names": sites.names.replace("", None).fillna("(no name in the atlas)"),
        "county": sites.county,
        "electric_utility": sites.utility,
        **{f"it_mw_{c}": sites[f"it_mw_{c}"].round(1) for c in CASES},
        "fire_hazard_zone": sites.fhsz_class,
        "in_wui": sites.wui_flag.astype(bool),
        "km_to_any_fire_hazard_zone": km(sites.dist_fhsz_any_m),
        "km_to_very_high_zone": km(sites.dist_very_high_m),
        "km_to_past_fire_since_1950": km(sites.dist_past_fire_m),
        "nearest_past_fire": sites.nearest_fire_name.str.title() + " " + sites.nearest_fire_year.astype(int).astype(str),
        "burn_probability_at_site": sites.bp_site,
        "burn_probability_1km": sites.bp_1km,
        "burn_probability_5km": sites.bp_5km,
        "shutoffs_2021_2026": sites.mapped_events.astype(int),
        "possible_shutoffs_2019": sites.reviewed_events_2018_2020.astype(int),
        "km_to_nearest_shutoff_area": km(sites.dist_nearest_shutoff_m),
        "km_to_fire_threat_tier_2_3": km(sites.dist_hftd_m),
        **{f"fire_loss_usd_{c}": sites[f"direct_usd_{c}"].round(0) for c in CASES},
        **{f"shutoff_cost_usd_{c}": sites[f"psps_usd_{c}"].round(0) for c in CASES},
        **{f"total_usd_{c}": sites[f"total_usd_{c}"].round(0) for c in CASES},
        "usd_per_1m_value_mid": sites.usd_per_1m_value_mid.round(2),
    }).sort_values(["total_usd_mid", "it_mw_mid"], ascending=False)
    t.to_csv(TABLES / "exposure_by_facility.csv", index=False)

    g = t.groupby("operator").agg(
        sites=("site_id", "count"),
        **{f"it_mw_{c}": (f"it_mw_{c}", "sum") for c in CASES},
        sites_within_1km_of_hazard_zone=("km_to_any_fire_hazard_zone", lambda s: int((s <= 1).sum())),
        shutoffs_2021_2026=("shutoffs_2021_2026", "sum"),
        possible_shutoffs_2019=("possible_shutoffs_2019", "sum"),
        **{f"total_usd_{c}": (f"total_usd_{c}", "sum") for c in CASES},
    )
    value_mid = sites.groupby("operator").value_usd_mid.sum()
    g["usd_per_1m_value_mid"] = (g.total_usd_mid / value_mid * 1e6).round(2)
    g["share_of_study_total_mid"] = (g.total_usd_mid / g.total_usd_mid.sum()).round(3)
    g = g.sort_values(["total_usd_mid", "it_mw_mid"], ascending=False)
    g.round(1).to_csv(TABLES / "exposure_by_operator.csv")
    return t, g


def main() -> None:
    MAPS.mkdir(exist_ok=True)
    sites, counties, state = load()
    t, g = tables(sites)
    print(g.head(10)[["sites", "it_mw_mid", "total_usd_low", "total_usd_mid", "total_usd_high",
                      "share_of_study_total_mid"]].to_string())
    map_statewide(sites, counties, state)
    print("map 1 done")
    map_bay_shutoffs(sites, counties, state)
    print("map 2 done")
    map_cost(sites, counties, state)
    print("map 3 done")


if __name__ == "__main__":
    main()
