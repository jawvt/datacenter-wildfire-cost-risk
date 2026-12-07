"""Build the full project summary as a PDF: problem, method, every finding, checks and limits.

Numbers are read from the result tables (outputs/tables/) so the PDF stays in step with the
analysis. Maps come from maps/ (scripts/09_deliverables.py). One chart is drawn here.

Output: outputs/project_summary.pdf

Run from the project root (after 09_deliverables.py):
    .venv/bin/python scripts/10_project_report.py
"""

from io import BytesIO
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (CondPageBreak, HRFlowable, Image, KeepTogether, ListFlowable, ListItem, PageBreak,
                                Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "outputs/tables"
MAPS = ROOT / "maps"
CONFIG = ROOT / "config"
OUT = ROOT / "outputs/project_summary.pdf"

ACCENT = "#d9480f"   # same accent as the maps: high exposure
INK = "#222222"
MUTED = "#666666"
RULE = "#cccccc"
SHADE = "#f3f3f3"
CASES = ["low", "mid", "high"]
REPO = "https://github.com/jawvt/datacenter-wildfire-cost-risk"
AUTHOR = "Alex Wood"
DATE = "December 2026"

# Short names for sites the text discusses (facility names in the atlas are long lists).
SITE_LABELS = {
    "S036": "Equinix Great Oaks campus, San Jose",
    "S013": "Digital West, San Luis Obispo",
    "S003": "Hurricane Electric Fremont 2",
    "S007": "NTT RagingWire CA1 and CA2, Sacramento",
    "S005": "Kaiser Permanente, Napa",
    "S004": "XO (Verizon), Fremont",
    "S063": "PG&E data center, Solano County",
    "S008": "NTT RagingWire CA3, Sacramento",
}

# ---------------------------------------------------------------- fonts and styles
FONT_DIR = Path(matplotlib.get_data_path()) / "fonts/ttf"
pdfmetrics.registerFont(TTFont("DV", FONT_DIR / "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DV-B", FONT_DIR / "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("DV-I", FONT_DIR / "DejaVuSans-Oblique.ttf"))
pdfmetrics.registerFont(TTFont("DV-BI", FONT_DIR / "DejaVuSans-BoldOblique.ttf"))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DV-B", italic="DV-I", boldItalic="DV-BI")
plt.rcParams.update({"font.family": "DejaVu Sans", "text.parse_math": False})

S = {
    "kicker": ParagraphStyle("kicker", fontName="DV-B", fontSize=8.5, leading=11, textColor=ACCENT,
                             spaceAfter=6),
    "title": ParagraphStyle("title", fontName="DV-B", fontSize=21, leading=26, textColor=INK, spaceAfter=8),
    "subtitle": ParagraphStyle("subtitle", fontName="DV", fontSize=10.5, leading=14.5, textColor=MUTED,
                               spaceAfter=14),
    "cover_title": ParagraphStyle("cover_title", fontName="DV-B", fontSize=27, leading=34, textColor=INK,
                                  spaceAfter=12),
    "cover_subtitle": ParagraphStyle("cover_subtitle", fontName="DV", fontSize=14, leading=19, textColor=MUTED,
                                     spaceAfter=10),
    "cover_meta": ParagraphStyle("cover_meta", fontName="DV", fontSize=10.5, leading=15, textColor=INK),
    "cover_label": ParagraphStyle("cover_label", fontName="DV", fontSize=9, leading=12, textColor=MUTED),
    "cover_name": ParagraphStyle("cover_name", fontName="DV-B", fontSize=15, leading=20, textColor=INK,
                                 spaceAfter=2),
    "h1": ParagraphStyle("h1", fontName="DV-B", fontSize=13.5, leading=17, textColor=INK, spaceBefore=12,
                         spaceAfter=6),
    "h2": ParagraphStyle("h2", fontName="DV-B", fontSize=10.5, leading=14, textColor=INK, spaceBefore=8,
                         spaceAfter=3),
    "body": ParagraphStyle("body", fontName="DV", fontSize=9.3, leading=13.2, textColor=INK, spaceAfter=6,
                           alignment=TA_LEFT),
    "lead": ParagraphStyle("lead", fontName="DV", fontSize=11, leading=15.5, textColor=INK, spaceAfter=8),
    "question": ParagraphStyle("question", fontName="DV-B", fontSize=12, leading=16, textColor=INK,
                               leftIndent=12, borderPadding=(6, 8, 6, 8), spaceBefore=6, spaceAfter=10),
    "formula": ParagraphStyle("formula", fontName="DV", fontSize=9.3, leading=13.5, textColor=INK,
                              leftIndent=12, spaceAfter=4),
    "cell": ParagraphStyle("cell", fontName="DV", fontSize=8.2, leading=10.6, textColor=INK),
    "cellb": ParagraphStyle("cellb", fontName="DV-B", fontSize=8.2, leading=10.6, textColor=INK),
    "cellr": ParagraphStyle("cellr", fontName="DV", fontSize=8.2, leading=10.6, textColor=INK, alignment=2),
    "cellrb": ParagraphStyle("cellrb", fontName="DV-B", fontSize=8.2, leading=10.6, textColor=INK,
                             alignment=2),
    "big": ParagraphStyle("big", fontName="DV-B", fontSize=22, leading=26, textColor=ACCENT),
    "bigtext": ParagraphStyle("bigtext", fontName="DV", fontSize=8.6, leading=11.6, textColor=INK),
    "caption": ParagraphStyle("caption", fontName="DV-I", fontSize=7.8, leading=10.2, textColor=MUTED,
                              spaceBefore=3, spaceAfter=8),
}


def esc(text: str) -> str:
    return text.replace("&", "&amp;")


def P(text: str, style: str = "body") -> Paragraph:
    return Paragraph(esc(text), S[style])


def bullets(items: list[str], style: str = "body") -> ListFlowable:
    return ListFlowable([ListItem(P(t, style), leftIndent=12) for t in items], bulletType="bullet",
                        start="•", leftIndent=12, bulletFontName="DV", bulletFontSize=8)


def numbered(items: list[str]) -> ListFlowable:
    return ListFlowable([ListItem(P(t), leftIndent=16) for t in items], bulletType="1",
                        leftIndent=16, bulletFontName="DV-B", bulletFontSize=9)


def grid(rows: list[list], widths: list[float], right_cols: tuple = (), bold_last: bool = False) -> Table:
    """A plain table: header row in bold on a light band, thin rules, numbers aligned right."""
    out = []
    for r, row in enumerate(rows):
        cells = []
        for c, v in enumerate(row):
            bold = r == 0 or (bold_last and r == len(rows) - 1)
            right = c in right_cols
            style = ("cellrb" if bold else "cellr") if right else ("cellb" if bold else "cell")
            cells.append(Paragraph(esc(str(v)), S[style]))
        out.append(cells)
    t = Table(out, colWidths=[w * inch for w in widths], repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(SHADE)),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor(INK)),
        ("LINEBELOW", (0, 1), (-1, -1), 0.3, colors.HexColor(RULE)),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    if bold_last:
        style.append(("LINEABOVE", (0, -1), (-1, -1), 0.6, colors.HexColor(INK)))
    t.setStyle(TableStyle(style))
    return t


def usd(x: float) -> str:
    """Round dollars for reading: $570; $3,100; $65,600; $9.11M; $680M; $11.8B."""
    if abs(x) >= 1e9:
        return f"${x / 1e9:.1f}B"
    if abs(x) >= 1e8:
        return f"${x / 1e6:,.0f}M"
    if abs(x) >= 1e6:
        return f"${x / 1e6:.2f}M"
    if abs(x) >= 1e3:
        return f"${round(x, -2):,.0f}"
    return f"${x:,.0f}"


def per1m(x: float) -> str:
    return f"${x:,.2f}" if x < 10 else f"${x:,.0f}"


def map_image(name: str, width_in: float) -> Image:
    path = MAPS / name
    img = Image(str(path))
    ratio = img.imageHeight / img.imageWidth
    return Image(str(path), width=width_in * inch, height=width_in * ratio * inch)


# ---------------------------------------------------------------- numbers
def load() -> dict:
    f = pd.read_csv(TABLES / "exposure_by_facility.csv")
    op = pd.read_csv(TABLES / "exposure_by_operator.csv")
    cost = pd.read_csv(TABLES / "site_cost.csv")
    val = pd.read_csv(TABLES / "validation_fema_nri.csv")
    psps = pd.read_csv(CONFIG / "psps_2018_2020_review.csv")
    n = {"f": f, "op": op, "cost": cost, "val": val, "psps": psps}

    n["sites"] = len(f)
    n["operators"] = f.operator.nunique()
    for c in CASES:
        # Totals from the unrounded pricing table; the exposure tables round each row.
        n[f"mw_{c}"] = cost[f"it_mw_{c}"].sum()
        n[f"value_{c}"] = cost[f"value_usd_{c}"].sum()
        n[f"fire_{c}"] = cost[f"direct_usd_{c}"].sum()
        n[f"shutoff_{c}"] = cost[f"psps_usd_{c}"].sum()
        n[f"total_{c}"] = cost[f"total_usd_{c}"].sum()
        n[f"per1m_{c}"] = n[f"total_{c}"] / n[f"value_{c}"] * 1e6

    hi_zone = f.fire_hazard_zone.isin(["High", "Very High"])
    n["mw_high_zone"] = f.loc[hi_zone, "it_mw_mid"].sum()
    mod = f[f.fire_hazard_zone == "Moderate"]
    n["mod_sites"], n["mod_mw"] = len(mod), mod.it_mw_mid.sum()
    n["wui_sites"] = int(f.in_wui.sum())
    near = f[f.km_to_any_fire_hazard_zone <= 1]
    n["near_sites"], n["near_mw"] = len(near), near.it_mw_mid.sum()
    n["min_km_very_high"] = f.km_to_very_high_zone.min()
    n["median_km_fhsz"] = f.km_to_any_fire_hazard_zone.median()
    n["hit_sites"] = int((f.shutoffs_2021_2026 > 0).sum())
    n["min_km_shutoff"] = f.km_to_nearest_shutoff_area.min()
    n["closest_shutoff_site"] = f.loc[f.km_to_nearest_shutoff_area.idxmin(), "site_id"]
    p19 = f[f.possible_shutoffs_2019 > 0]
    n["p19_sites"], n["p19_mw"] = len(p19), p19.it_mw_mid.sum()
    n["hftd_sites"] = int((f.km_to_fire_threat_tier_2_3 <= 1).sum())

    ranked = f.sort_values("total_usd_mid", ascending=False)
    n["ranked"] = ranked
    n["top5_share"] = ranked.head(5).total_usd_mid.sum() / n["total_mid"]
    zero = f[f.total_usd_mid == 0]
    n["zero_sites"], n["zero_mw"] = len(zero), zero.it_mw_mid.sum()

    by_util = cost.groupby("utility").agg(mw=("it_mw_mid", "sum"), usd=("total_usd_mid", "sum"))
    n["svp_mw"], n["svp_usd"] = by_util.loc["Silicon Valley Power", ["mw", "usd"]]

    n["fema_total"] = val.nri_usd_on_our_value.sum()
    n["fema_rho"] = val.ours_usd_per_1m_mid.rank().corr(val.nri_usd_per_1m_tract.rank())
    n["fema_counts"] = val.nri_vs_range.value_counts().to_dict()
    n["fema_top"] = val.sort_values("nri_usd_per_1m_tract", ascending=False).iloc[0].site_id
    n["our_top_per1m"] = f.sort_values("usd_per_1m_value_mid", ascending=False).iloc[0].site_id
    n["study_per1m_mid"] = n["per1m_mid"]
    return n


def label(site_id: str, f: pd.DataFrame) -> str:
    if site_id in SITE_LABELS:
        return SITE_LABELS[site_id]
    r = f.set_index("site_id").loc[site_id]
    return f"{r.operator}, {r.county.replace(' County', '')}"


# ---------------------------------------------------------------- chart
def concentration_chart(n: dict) -> Image:
    """Middle-case cost by site: the top 10 sites, then all others as one bar."""
    ranked, f = n["ranked"], n["f"]
    top = ranked.head(10)
    rest = ranked.iloc[10:]
    names = [label(s, f) for s in top.site_id] + [f"Other {len(rest)} sites"]
    vals = list(top.total_usd_mid) + [rest.total_usd_mid.sum()]
    cum = (pd.Series(vals).cumsum() / n["total_mid"]).tolist()
    fig, ax = plt.subplots(figsize=(7.0, 3.6), dpi=220)
    ypos = range(len(vals))[::-1]
    col = [ACCENT if i < 5 else "#b8b8b8" for i in range(len(vals))]
    ax.barh(list(ypos), vals, color=col, height=0.66)
    for y, v, c in zip(ypos, vals, cum):
        ax.text(v + n["total_mid"] * 0.006, y, f"${v:,.0f}  ({c:.0%} cumulative)", va="center", fontsize=7.6,
                color=INK)
    ax.set_yticks(list(ypos), names, fontsize=7.8, color=INK)
    ax.set_xlim(0, max(vals) * 1.45)
    ax.xaxis.set_visible(False)
    for s in ["top", "right", "bottom"]:
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color("#999999")
    ax.tick_params(axis="y", length=0)
    fig.text(0.01, 0.97, f"Five sites carry {n['top5_share']:.0%} of the expected annual wildfire cost",
             fontsize=9.6, color=INK, fontweight="bold", va="top")
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    buf = BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    w = 6.6
    return Image(buf, width=w * inch, height=w * 3.6 / 7.0 * inch)


# ---------------------------------------------------------------- pages
def footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("DV", 7.5)
    canvas.setFillColor(colors.HexColor(MUTED))
    canvas.drawString(0.8 * inch, 0.5 * inch, "California data centers and wildfire: project summary")
    canvas.drawRightString(letter[0] - 0.8 * inch, 0.5 * inch, f"Page {doc.page}")
    canvas.restoreState()


def three_numbers(n: dict) -> Table:
    cells = [
        (f"{n['mw_high_zone']:,.0f} MW",
         f"of {n['mw_mid']:,.0f} MW of IT capacity ({n['sites']} sites) sits in a High or Very High fire hazard "
         f"zone. No site sat inside any of PG&E's 21 mapped power shutoffs from 2021 to 2026."),
        (usd(n['total_mid']),
         f"a year of expected wildfire cost in the middle case across {usd(n['value_mid'])} of facilities, or "
         f"${n['per1m_mid']:.2f} per $1 million of value. The range runs from {usd(n['total_low'])} to "
         f"{usd(n['total_high'])} (an upper bound)."),
        (f"{n['top5_share']:.0%}",
         "of that cost sits at five sites at the wildland edge, in San Jose, San Luis Obispo, Fremont, "
         "Sacramento and Napa."),
    ]
    row = [[Paragraph(esc(big), S["big"]), Spacer(1, 4), Paragraph(esc(txt), S["bigtext"])] for big, txt in cells]
    t = Table([row], colWidths=[2.3 * inch] * 3)
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(SHADE)),
        ("LINEBEFORE", (1, 0), (-1, -1), 2, colors.white),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    return t


def build(n: dict) -> list:
    f, op = n["f"], n["op"]
    st = []

    # ---- Title page
    st += [
        Spacer(1, 1.7 * inch),
        P("PORTFOLIO PROJECT", "kicker"),
        P("Are California's Data Centers<br/>at Risk from Wildfire,<br/>and What Could It Cost?", "cover_title"),
        P("Exposure to fire and utility power shutoffs, priced in dollars", "cover_subtitle"),
        HRFlowable(width="18%", thickness=3, color=colors.HexColor(ACCENT), hAlign="LEFT", spaceBefore=4,
                   spaceAfter=14),
        P(f"{n['sites']} data centers  |  {n['mw_mid']:,.0f} MW of IT capacity  |  PG&E's service area and the "
          f"Bay Area city utilities", "cover_meta"),
        Spacer(1, 2.6 * inch),
        P("Prepared by", "cover_label"),
        P(AUTHOR, "cover_name"),
        P(DATE, "cover_meta"),
        Spacer(1, 6),
        P(f'<a href="{REPO}" color="{ACCENT}">{REPO.replace("https://", "")}</a>', "cover_meta"),
        PageBreak(),
    ]

    # ---- Problem
    st += [
        P("1. The problem", "h1"),
        P("California's fire seasons now reach the edges of its cities, and its largest utility cuts power to "
          "whole regions when fire weather builds. Data centers sit in the path of both. They put a large amount "
          "of capital into a few buildings, and they must run every hour of the year."),
        P("Are California data centers at risk of being affected by wildfire, and what could the financial "
          "impact be?", "question"),
        P("Wildfire can reach a data center in two ways:"),
        bullets([
            "<b>Direct:</b> fire or embers reach the site and damage the building and its power and cooling "
            "equipment.",
            "<b>Indirect:</b> the utility cuts power during fire weather so its lines do not start a fire. This is "
            "a Public Safety Power Shutoff (PSPS). The site then runs on diesel generators for as long as the "
            "shutoff lasts.",
        ]),
        P("The project answers two questions. <b>Exposure:</b> what share of data center capacity (MW) sits in "
          "high wildfire hazard or inside past power shutoff areas? <b>Cost:</b> what is the expected annual cost "
          "of that exposure, per site and per operator?"),
        P("<b>Working hypothesis:</b> few data centers face flames, but more face power shutoffs. "
          "<b>Audience:</b> data center REIT investors, operators choosing sites, and insurers."),
        P("2. The answer", "h1"),
        P(f"<b>Mostly no.</b> Almost none of the capacity sits in a fire hazard zone or lost power in a mapped "
          f"shutoff. Expected wildfire cost is about {usd(n['total_mid'])} a year across {usd(n['value_mid'])} "
          f"of facilities, and five sites at the wildland edge carry {n['top5_share']:.0%} of it.", "lead"),
        three_numbers(n),
        Spacer(1, 8),
        P(f"Even the high case, which stacks the worst value of every input, comes to {usd(n['total_high'])} a "
          f"year, or {n['total_high'] / n['value_high']:.2%} of facility value. The first half of the hypothesis "
          f"holds (few sites face flames). The second half does not: no site lost power in the mapped shutoff "
          f"record."),
    ]

    # ---- Method
    st += [
        PageBreak(),
        P("3. How the risk was measured", "h1"),
        P(f"<b>Study area.</b> PG&E's service area, plus the city utilities it surrounds (Silicon Valley Power, "
          f"Palo Alto, SMUD in Sacramento, Roseville, Alameda). PG&E publishes the richest shutoff record of any "
          f"California utility. Southern California (SCE and SDG&E) is not covered."),
        P(f"<b>Facilities.</b> {n['sites']} operating data center sites run by {n['operators']} operators, built "
          f"from 89 records in the PNNL IM3 Open Source Data Center Atlas (from OpenStreetMap). Records that are "
          f"not data centers or not yet operating were dropped, and every merge was checked by hand."),
        P(f"<b>Capacity.</b> Few sites publish their megawatts, so IT capacity is estimated from each building's "
          f"footprint and type (new multistory or older), calibrated on sites that do publish. Published figures "
          f"replace the estimate where they exist. Study total: {n['mw_low']:,.0f} / {n['mw_mid']:,.0f} / "
          f"{n['mw_high']:,.0f} MW (low / middle / high)."),
        P("<b>Two formulas.</b> Fire damage follows the structure of FEMA's National Risk Index. Shutoff cost "
          "uses the whole building's load, since generators must carry cooling as well as servers."),
        P("Expected fire loss per year = burn probability per year x facility value x loss ratio", "formula"),
        P("Shutoff cost per year = shutoff hours per year x whole-building MW x net cost per MWh on backup power",
          "formula"),
        Spacer(1, 4),
        P("<b>Three cases.</b> Every input that cannot be observed has a low, middle and high value (Appendix A). "
          "Each case combines the low (or middle, or high) value of every input, so the low and high cases are "
          "bounds, not likely outcomes. The middle case is the main estimate."),
        P("<b>Steps.</b>", "h2"),
        numbered([
            "Build the facility layer: locate each site, group buildings into campuses, clean operator and owner "
            "names.",
            "Estimate capacity (IT MW) and whole-building MW for each site.",
            "Measure direct hazard at each building outline: CAL FIRE fire hazard class, wildland-urban interface, "
            "distance to hazard zones and past fires, and USFS burn probability at the site and within 1 km and "
            "5 km.",
            "Match each site to PG&E's shutoff record: 21 mapped events from 2021 to 2026, census tract files for "
            "events with no map, and the 2018 to 2020 PDF reports read by hand.",
            "Price both channels in all three cases, then roll up by operator and owner.",
            "Check the results against FEMA's National Risk Index and with hand spot-checks of five sites on "
            "aerial photos.",
            "Package the results: maps, tables, a method note and this summary.",
        ]),
        P("Every choice was made explicitly and logged with its alternatives (43 decisions in "
          "notes/decisions.md). Distances and areas are measured in California Albers (EPSG:3310). All data are "
          "free and public; the sources are listed in Appendix B."),
    ]

    # ---- Finding 1
    st += [
        PageBreak(),
        P("4. Finding 1: Few data centers face flames", "h1"),
        P(f"No site sits in a High or Very High fire hazard zone. {n['sites'] - n['mod_sites']} of {n['sites']} "
          f"sites stand on land CAL FIRE classes as non-wildland, and the median site is "
          f"{n['median_km_fhsz']:.1f} km from any fire hazard zone.", "lead"),
        bullets([
            f"<b>{n['mod_sites']} sites ({n['mod_mw']:.1f} MW, {n['mod_mw'] / n['mw_mid']:.1%} of capacity)</b> "
            f"touch a Moderate zone, the lowest class: Digital West in San Luis Obispo and Kaiser Permanente in "
            f"Napa.",
            f"<b>{n['wui_sites']} site</b> is in the wildland-urban interface: Digital West, which also sits inside "
            f"the 1985 Las Pilitas fire perimeter. The nearest Very High zone to any site is "
            f"{n['min_km_very_high']:.2f} km away, also at Digital West.",
            f"<b>{n['near_sites']} sites ({n['near_mw']:.0f} MW, {n['near_mw'] / n['mw_mid']:.0%})</b> are within "
            f"1 km of any fire hazard zone, about the distance embers can travel. These are the wildland-edge "
            f"sites that carry nearly all of the cost.",
            "The large Santa Clara cluster sits on flat, built-up land about 10 km from any fire hazard zone.",
        ]),
        Spacer(1, 4),
        map_image("1_statewide_hazard.png", 5.0),
        P("Map 1. Data center sites over CAL FIRE fire hazard severity zones (state land 2024, local land 2025).",
          "caption"),
    ]

    # ---- Finding 2
    psps = n["psps"]
    st += [
        PageBreak(),
        P("5. Finding 2: No data center lost power in the mapped shutoffs", "h1"),
        P(f"PG&E mapped 216 de-energized areas in 21 shutoff events from 2021 to 2026. None touched a data "
          f"center. The closest came within {n['min_km_shutoff']:.1f} km ({label(n['closest_shutoff_site'], f)}).",
          "lead"),
        bullets([
            "PG&E's census tract files for events with no map show no site in a shutoff tract either.",
            f"<b>October 2019, the worst shutoff season,</b> exists only in PDF reports, which list circuits and "
            f"substations but no maps. Matching circuits near each site by substation name gives "
            f"<b>{n['p19_sites']} possible cases ({n['p19_mw']:.0f} MW)</b>: Kaiser Napa (two events, 41 and 91 "
            f"hours) and the Equinix Great Oaks campus (one event, 43 hours). They cannot be confirmed, so they "
            f"enter only the high case.",
            f"<b>Silicon Valley Power serves {n['svp_mw']:,.0f} MW ({n['svp_mw'] / n['mw_mid']:.0%} of "
            f"capacity).</b> The city utility had no fire shutoffs in the record reviewed (2018 to 2026). Its sites "
            f"still depend on PG&E transmission lines, which is noted as a limitation.",
            f"<b>Looking forward,</b> {n['hftd_sites']} sites lie within 1 km of the CPUC High Fire-Threat District "
            f"(Tier 2 or 3), where PG&E's shutoffs start: Digital West (0.12 km) and Kaiser Napa (0.88 km). This "
            f"is reported as a warning, not priced.",
        ]),
        Spacer(1, 4),
        map_image("2_bay_area_shutoffs.png", 4.3),
        P("Map 2. Bay Area data centers and the areas PG&E de-energized in 21 mapped shutoffs, 2021 to 2026.",
          "caption"),
    ]

    # ---- Finding 3
    rows = [["", "Low", "Middle", "High"]]
    rows.append(["Facility value"] + [usd(n[f"value_{c}"]) for c in CASES])
    rows.append(["Expected fire loss a year"] + [usd(n[f"fire_{c}"]) for c in CASES])
    rows.append(["Expected shutoff cost a year"] + [usd(n[f"shutoff_{c}"]) for c in CASES])
    rows.append(["Total a year"] + [usd(n[f"total_{c}"]) for c in CASES])
    rows.append(["Per $1M of facility value"] + [per1m(n[f"per1m_{c}"]) for c in CASES])
    st += [
        PageBreak(),
        P("6. Finding 3: The cost is small and sits at five sites", "h1"),
        P(f"In the middle case, expected wildfire cost is {usd(n['total_mid'])} a year, all of it from fire "
          f"damage. {n['zero_sites']} of {n['sites']} sites ({n['zero_mw']:,.0f} MW, "
          f"{n['zero_mw'] / n['mw_mid']:.0%} of capacity) have an expected cost of $0.", "lead"),
        grid(rows, [2.6, 1.3, 1.3, 1.3], right_cols=(1, 2, 3)),
        P("Expected annual cost for all sites. Low and high combine the low or high value of every input, so they "
          "are bounds.", "caption"),
        P(f"The high case is about {n['total_high'] / n['total_mid']:.0f} times the middle case. Four inputs move "
          f"together: a total loss if fire arrives (loss ratio 1.0 instead of 0.3), burn probability averaged "
          f"over 5 km instead of 1 km, a higher facility value, and the two possible 2019 shutoffs "
          f"({usd(n['shutoff_high'])} a year). It shows how large the cost could be, not how large it is likely "
          f"to be."),
        concentration_chart(n),
        P("Middle-case expected annual cost by site. Orange marks the five sites that carry most of the cost.",
          "caption"),
    ]
    st += [
        PageBreak(),
        P("The five sites share one feature: wildland within about 1 km. The Equinix Great Oaks campus in south San "
          "Jose is 840 m from open grassland. Digital West sits in the wildland-urban interface. Hurricane Electric's "
          "Fremont site is 690 m from a fire hazard zone. Kaiser Napa faces grassland across a rail line. NTT RagingWire in "
          "Sacramento is the exception: it is large (39 MW), so a small rate still adds up."),
        Spacer(1, 2),
        map_image("3_expected_cost.png", 5.4),
        P("Map 3. Expected annual wildfire cost by site, middle case. Circle size shows the cost.", "caption"),
    ]

    # ---- Finding 4: operators
    show = op[op.total_usd_mid >= 500]
    big_zero = op[op.total_usd_mid == 0].sort_values("it_mw_mid", ascending=False).head(4)
    t = pd.concat([show, big_zero])
    orow = [["Operator", "Sites", "IT MW", "Low", "Middle", "High", "Per $1M (mid)"]]
    for _, r in t.iterrows():
        orow.append([r.operator, f"{r.sites:.0f}", f"{r.it_mw_mid:,.0f}", usd(r.total_usd_low),
                     usd(r.total_usd_mid), usd(r.total_usd_high), per1m(r.usd_per_1m_value_mid)])
    orow.append([f"All {len(op)} operators", f"{op.sites.sum():.0f}", f"{op.it_mw_mid.sum():,.0f}",
                 usd(n["total_low"]), usd(n["total_mid"]), usd(n["total_high"]), per1m(n["per1m_mid"])])
    eq = op.set_index("operator").loc["Equinix"]
    dw = f.set_index("site_id").loc["S013"]
    kp = f.set_index("site_id").loc["S005"]
    eq_site = f.set_index("site_id").loc["S036"]
    vt = op.set_index("operator").loc["Vantage Data Centers"]
    st += [
        PageBreak(),
        P("7. Finding 4: What it means for each operator", "h1"),
        P("Exposure follows location, not operator size. The largest operators sit in the Santa Clara core at or "
          "near zero, while small operators at the wildland edge carry the highest cost per dollar.", "lead"),
        grid(orow, [1.75, 0.5, 0.6, 0.85, 0.85, 0.85, 0.9], right_cols=(1, 2, 3, 4, 5, 6), bold_last=True),
        P("Expected annual cost by operator: every operator with at least $500 a year in the middle case, plus the "
          "four largest at $0. IT MW is the middle case. Full table: outputs/tables/exposure_by_operator.csv.",
          "caption"),
        P("Four operators that tell the story", "h2"),
        bullets([
            f"<b>Vantage Data Centers: the safe core.</b> The largest operator in the study ({vt.it_mw_mid:.0f} MW, "
            f"{vt.sites:.0f} sites) has $0 of expected cost in every case. Its Santa Clara sites are about 10 km "
            f"from any fire hazard zone, on Silicon Valley Power. All {n['svp_mw']:,.0f} MW on that utility come "
            f"to {usd(n['svp_usd'])} a year.",
            f"<b>Equinix: one campus carries the exposure.</b> Equinix's {eq.sites:.0f} sites "
            f"({eq.it_mw_mid:.0f} MW) carry {usd(eq.total_usd_mid)} a year, "
            f"{eq.total_usd_mid / n['total_mid']:.0%} of the study total, and "
            f"{eq_site.total_usd_mid / eq.total_usd_mid:.0%} of that comes from the Great Oaks campus in south San "
            f"Jose. Its high case, {usd(eq_site.total_usd_high)} a year, is the largest of any site.",
            f"<b>Digital West: small, but the most exposed per dollar.</b> A {dw.it_mw_mid:.1f} MW site with "
            f"{usd(dw.total_usd_mid)} a year of expected cost, or ${dw.usd_per_1m_value_mid:,.0f} per $1 million of "
            f"value, {dw.usd_per_1m_value_mid / n['per1m_mid']:.0f} times the study average.",
            f"<b>Kaiser Permanente (Napa): the shutoff case.</b> A {kp.it_mw_mid:.1f} MW site with a modest middle "
            f"case ({usd(kp.total_usd_mid)} a year). Its high case reaches {usd(kp.total_usd_high)}, about "
            f"{kp.shutoff_cost_usd_high / kp.total_usd_high:.0%} of it from the two possible 2019 shutoffs.",
        ]),
    ]

    # ---- Hypothesis and checks
    fc = n["fema_counts"]
    hyp = [["Claim", "Result", "Verdict"],
           ["Few data centers face flames",
            f"0 MW in High or Very High zones; {n['mod_sites']} sites ({n['mod_mw']:.0f} MW) in a Moderate zone; "
            f"{n['near_sites']} sites within 1 km of any zone",
            "Supported"],
           ["More face power shutoffs",
            f"0 sites in 21 mapped shutoffs (closest {n['min_km_shutoff']:.1f} km); {n['p19_sites']} possible "
            f"2019 cases",
            "Not supported"],
           ["Shutoffs cost more than fire",
            f"Shutoff cost is $0 in the low and middle cases and {n['shutoff_high'] / n['total_high']:.0%} of the "
            f"high case",
            "Not supported"]]
    st += [
        CondPageBreak(3 * inch),
        P("8. The hypothesis, tested", "h1"),
        P("The working idea was half right. Few sites face flames, but even fewer have lost power to a shutoff. "
          "PG&E's shutoffs follow lines through high fire-threat land, and the data centers sit on urban "
          "circuits away from it.", "lead"),
        grid(hyp, [1.9, 3.7, 1.1]),
        Spacer(1, 6),
        KeepTogether([
            P("9. Checking the results", "h1"),
            P("<b>FEMA National Risk Index.</b> Applying FEMA's census tract wildfire loss rates to our middle "
              f"facility values gives {usd(n['fema_total'])} a year, against our {usd(n['total_mid'])}. Site "
              f"rankings agree moderately (Spearman rank correlation {n['fema_rho']:.2f}). FEMA's rate falls "
              f"inside our low to high range at {fc.get('inside', 0)} sites, below our low at "
              f"{fc.get('below our low', 0)}, and both are near zero at the other {fc.get('both near zero', 0)}. "
              f"Both rank Digital West first."),
            P("<b>Hand spot-checks.</b> Five sites were checked on 2022 aerial photos for location, capacity, "
              "hazard and shutoffs. Three passed. Two (NTT RagingWire and a Modesto college site) showed burn "
              "probability from farm fields and vacant lots driving the result. The fix: burn probability rings "
              "count only where a fire hazard zone lies within the ring. It lowered the middle total from "
              "$100,600 to $65,600 and raised rank agreement with FEMA from 0.43 to 0.65. Estimated capacity "
              "matched NTT's published figures for CA1 and CA2 exactly."),
        ]),
    ]

    # ---- Implications
    eq_value = n["cost"].set_index("site_id").loc["S036", "value_usd_mid"]
    st += [
        CondPageBreak(2.5 * inch),
        P("10. What it means", "h1"),
        P("<b>For investors.</b> In a Northern California portfolio, wildfire is a site-by-site diligence item, "
          f"not a portfolio-wide cost. Even the high case is {n['total_high'] / n['value_high']:.2%} of facility "
          "value a year. Diligence belongs at the handful of wildland-edge sites: Equinix Great Oaks, Digital West, "
          "Hurricane Electric in Fremont, NTT RagingWire and Kaiser Napa."),
        P("<b>For operators choosing sites.</b> Distance to wildland is the screen that matters. Sites more than "
          "1 km from any fire hazard zone carry close to no expected cost. At the edge, check clearance around "
          "buildings, construction type, and enough backup fuel for a shutoff of 90 hours or more, the longest "
          "possible case in the record. Distance to the CPUC fire-threat map shows where future shutoffs can "
          "start."),
        P("<b>For insurers.</b> At the portfolio level our estimate and FEMA's tract rates land close together, but "
          f"the loss concentrates. A long-run average of {usd(n['total_mid'])} a year hides the size of a single "
          f"event: the Equinix Great Oaks campus alone is worth about {usd(eq_value)} in the middle case, so one "
          f"fire there would cost many years of expected loss."),
        P("<b>The risk to watch is change, not history.</b> The cost comes from the past fire and shutoff record. "
          "New hazard maps, a drier climate, or growth of data centers toward the hills would move sites into "
          "the exposed group."),
    ]

    # ---- Limitations and next steps
    st += [
        CondPageBreak(3 * inch),
        P("11. Limitations", "h1"),
        bullets([
            "<b>Hazard is not risk.</b> Fire hazard zones describe the land, not the building. Concrete data "
            "centers with cleared ground likely lose less than FEMA's loss ratio assumes; the low case reflects "
            "this.",
            "<b>Burn probability is for relative comparison.</b> The USFS rasters smear burn probability into "
            "developed land. The wildland rule removes most of this from the rings, but values at the site can "
            "still be above zero in fully urban areas.",
            "<b>Facility data is incomplete.</b> The atlas comes from OpenStreetMap and misses some data centers. "
            "Capacity is estimated; the Equinix Great Oaks campus, for example, spans 10.6 to 96.8 MW. Servers "
            "and tenant equipment are not valued.",
            "<b>The fire record has gaps,</b> especially before 1950 and for small fires.",
            "<b>The shutoff record varies.</b> Maps exist only from August 2021. The 2019 cases are inferred from "
            "substation names. City utilities publish no shutoff maps.",
            "<b>Not priced:</b> backup power failing during a long shutoff, smoke, staff access, fiber cuts, and "
            "insurance or reputational effects. Costs are long-run averages, not the cost of one fire.",
            "<b>Scope.</b> PG&E territory and the Bay Area city utilities only.",
        ]),
        P("12. Next steps", "h1"),
        bullets([
            "Add Southern California (SCE and SDG&E), where shutoffs are more frequent.",
            "Add facilities missing from OpenStreetMap and published capacity from other directories.",
            "Price backup power failure during long shutoffs, if a public failure rate becomes available.",
            "Add a forward-looking shutoff rate based on distance to the CPUC fire-threat map.",
        ]),
    ]

    # ---- Appendices
    pin = pd.read_csv(CONFIG / "pricing_inputs.csv").pivot(index="input", columns="case", values="value")
    a = [["Input", "Low", "Middle", "High", "Source"],
         ["Facility value per IT MW (building, power, cooling; no servers)",
          *[f"${pin.loc['value_per_it_mw', c] / 1e6:.1f}M" for c in CASES],
          "Cushman & Wakefield 2025 and 2026; Turner & Townsend 2025 (Silicon Valley)"],
         ["Loss ratio if fire reaches the site", *[f"{pin.loc['loss_ratio', c]:.1f}" for c in CASES],
          "FEMA NRI (0.3 in all study counties); total loss"],
         ["Burn probability", "At the site", "1 km mean if a hazard zone is within 1 km",
          "5 km mean if a hazard zone is within 5 km", "USFS Wildfire Risk to Communities"],
         ["Shutoffs per year", "Mapped 2021 to 2026 events / 6", "Same",
          "Plus possible 2019 cases / 9", "PG&E PSPS records"],
         ["Diesel per MWh", *[f"{pin.loc['diesel_gal_per_mwh', c]:.0f} gal" for c in CASES],
          "Generator fuel charts; Caterpillar"],
         ["Diesel price", *[f"${pin.loc['diesel_usd_per_gal', c]:.2f}" for c in CASES], "EIA, AAA (California, 2026)"],
         ["Generator wear per MWh", *[f"${pin.loc['generator_om_usd_per_mwh', c]:.0f}" for c in CASES],
          "Assumption"],
         ["Grid energy not bought per MWh", *[f"${pin.loc['avoided_grid_usd_per_mwh', c]:.0f}" for c in CASES],
          "PG&E rate B-20, primary voltage"],
         ["Net backup cost per MWh",
          *[f"${pin.loc['diesel_gal_per_mwh', c] * pin.loc['diesel_usd_per_gal', c] + pin.loc['generator_om_usd_per_mwh', c] - pin.loc['avoided_grid_usd_per_mwh', c]:,.0f}"
            for c in CASES],
          "Result of the four rows above"],
         ["PUE (whole-building MW / IT MW)", "1.3", "1.5", "1.7", "Assumption (decision 19)"]]
    data = [["Layer", "Source", "Used for"],
            ["Data center locations", "PNNL IM3 Open Source Data Center Atlas v2026.11.02 (OpenStreetMap)", "Sites"],
            ["Utility service areas", "California Energy Commission", "Study area"],
            ["Fire hazard severity zones", "CAL FIRE OSFM, state land (2024) and local land (2025)", "Hazard class"],
            ["Wildland-urban interface", "CAL FIRE FRAP WUI25_1", "WUI flag"],
            ["Fire perimeters", "CAL FIRE FRAP firep25_1 (fires since 1950)", "Distance to past fire"],
            ["Burn probability", "USFS Wildfire Risk to Communities (RDS-2020-0016-2), 30 m", "Fire loss"],
            ["Shutoff areas and reports", "PG&E PSPS event maps (2021 to 2026), tract files, PDF reports (2018 to "
             "2020)", "Shutoff record"],
            ["Fire-threat map", "CPUC High Fire-Threat District, Tier 2 and 3", "Forward-looking warning"],
            ["Grid energy price", "PG&E rate schedule B-20 (March 2026)", "Net backup cost"],
            ["Benchmark loss", "FEMA National Risk Index, census tracts (December 2025)", "Validation"],
            ["Aerial photos", "USGS NAIP (2022)", "Spot-checks"]]
    files = [["What", "Where in the repository"],
             ["One-page summary", "outputs/summary.md"],
             ["Method note (data, steps, assumptions, limitations)", "outputs/method_note.md"],
             ["Maps", "maps/1_statewide_hazard.png, 2_bay_area_shutoffs.png, 3_expected_cost.png"],
             ["Exposure tables", "outputs/tables/exposure_by_facility.csv, exposure_by_operator.csv"],
             ["Decision log", "notes/decisions.md"],
             ["Spot-checks", "notes/spot_checks.md"],
             ["Pricing inputs with sources", "config/pricing_inputs.csv"],
             ["Data sources, versions and download dates", "data/raw/SOURCES.md"],
             ["Analysis scripts, run in order", "scripts/01_download_data.py to 10_project_report.py"]]
    st += [
        PageBreak(),
        P("Appendix A. Assumptions (low / middle / high)", "h1"),
        grid(a, [1.9, 0.95, 1.05, 1.05, 1.75], right_cols=()),
        P("Each input's source, link and access date are in config/pricing_inputs.csv.", "caption"),
        P("Appendix B. Data", "h1"),
        grid(data, [1.6, 3.6, 1.5]),
        P("All data are free and public, downloaded December 6, 2026. Versions and checksums are in "
          "data/raw/SOURCES.md.", "caption"),
        KeepTogether([
            P("Appendix C. Project files", "h1"),
            P(f'Repository: <a href="{REPO}" color="{ACCENT}">{REPO.replace("https://", "")}</a>. Every result '
              f'in this summary can be rebuilt from public data by running the scripts in order.'),
            grid(files, [2.7, 4.0]),
        ]),
    ]
    return st


def main() -> None:
    n = load()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(OUT), pagesize=letter, leftMargin=0.8 * inch, rightMargin=0.8 * inch,
                            topMargin=0.75 * inch, bottomMargin=0.8 * inch,
                            title="Are California's Data Centers at Risk from Wildfire?", author=AUTHOR,
                            subject="Wildfire exposure and expected annual cost for Northern California data centers")
    doc.build(build(n), onLaterPages=footer)  # no footer on the title page
    print(f"Wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
