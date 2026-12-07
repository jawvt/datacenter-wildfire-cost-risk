"""Build the AI use statement as a PDF: how AI was used in this project, organized by the 4Ds of
Anthropic's AI Fluency framework (Delegation, Description, Discernment, Diligence).

Uses the same fonts and styles as the project summary (scripts/10_project_report.py).

Output: outputs/ai_use.pdf

Run from the project root:
    .venv/bin/python scripts/11_ai_use_report.py
"""

import importlib.util
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.platypus import CondPageBreak, KeepTogether, SimpleDocTemplate, Spacer

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs/ai_use.pdf"

_spec = importlib.util.spec_from_file_location("report", ROOT / "scripts/10_project_report.py")
r = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(r)
P, bullets, grid, S, ACCENT, MUTED = r.P, r.bullets, r.grid, r.S, r.ACCENT, r.MUTED

COURSE = "https://academy.claude.com/courses/ai-fluency-framework-foundations"
REPO = r.REPO


def footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("DV", 7.5)
    canvas.setFillColor(r.colors.HexColor(MUTED))
    canvas.drawString(0.8 * inch, 0.5 * inch, "California data centers and wildfire: AI use statement")
    canvas.drawRightString(letter[0] - 0.8 * inch, 0.5 * inch, f"Page {doc.page}")
    canvas.restoreState()


def count_decisions() -> int:
    text = (ROOT / "notes/decisions.md").read_text()
    return sum(1 for line in text.splitlines() if line.startswith("| ") and line[2:3].isdigit())


def build() -> list:
    n_dec = count_decisions()
    st = [
        P("PORTFOLIO PROJECT  |  AI USE STATEMENT", "kicker"),
        P("How AI Was Used in This Project", "title"),
        P("California wildfire risk to data center infrastructure, described through the 4Ds of Anthropic's AI "
          "Fluency framework: Delegation, Description, Discernment and Diligence.", "subtitle"),

        P("Summary", "h1"),
        P(f"I owned the question and every decision; Claude did the execution. Claude wrote the code, downloaded "
          f"and processed the data, drew the maps and drafted the documents. I set the scope, chose among the "
          f"options Claude laid out at every step that could change a result, questioned what looked wrong, and "
          f"reviewed each output before it went into the repository. {n_dec} of those choices are logged with "
          f"their alternatives in notes/decisions.md.", "lead"),
        P("This statement says which work went to the AI and why, how I directed it, how the results were "
          "checked, and how AI's role is disclosed. It is written so a reader can judge how far to trust the "
          "results."),

        P("Tools", "h1"),
        grid([
            ["Tool", "What it did"],
            ["Claude Code (Anthropic), running Claude Opus 5.5",
             "The working agent in my terminal: wrote and ran the Python scripts, read files and PDFs, searched "
             "and opened web pages for sources, ran git, and drafted the README, notes and reports."],
            ["Claude Docs (claude.ai)", "Holds the project brief, the source of truth for scope, formulas, data "
             "and deliverables."],
            ["Python scripts (geopandas, rasterio, matplotlib, reportlab)",
             "Every result comes from scripts/01 to 11, not from AI answers in chat. The AI wrote the code; the "
             "code produced the numbers, and anyone can rerun it."],
        ], [2.3, 4.4]),
        Spacer(1, 4),
        P("<b>Timeline.</b> The brief planned 8 phases over 8 to 10 weeks. With Claude doing the execution, all "
          "eight ran over two days, December 6 and 7, 2026. That speed is the main benefit of AI here, and also "
          "the main risk: it puts the weight on review, which the Discernment section covers."),

        CondPageBreak(3.2 * inch),
        P("The 4D framework", "h1"),
        P("Anthropic's AI Fluency course, built on a framework by Rick Dakan (Ringling College of Art and Design) "
          "and Joseph Feller (University College Cork), names four competencies for working with AI effectively, "
          "efficiently, ethically and safely:"),
        grid([
            ["Competency", "Course definition", "Its three parts"],
            ["Delegation", "Thoughtfully deciding what work to do with AI vs. doing yourself",
             "Problem awareness, platform awareness, task delegation"],
            ["Description", "Communicating clearly with AI systems",
             "Product, process and performance description"],
            ["Discernment", "Evaluating AI outputs and behavior with a critical eye",
             "Product, process and performance discernment"],
            ["Diligence", "Ensuring you interact with AI responsibly",
             "Creation, transparency and deployment diligence"],
        ], [1.2, 2.9, 2.6]),
        P(f'Source: <a href="{COURSE}" color="{ACCENT}">AI Fluency: Framework and Foundations</a>, Claude '
          f'Academy. Framework copyright 2025 Rick Dakan, Joseph Feller and Anthropic, CC BY-NC-SA 4.0.',
          "caption"),
    ]

    # ---- Delegation
    st += [
        CondPageBreak(3 * inch),
        P("1. Delegation: who did what", "h1"),
        P("The split followed one rule: the AI does the work, and I make every call that could change a "
          "result.", "lead"),
        P("<b>Problem awareness.</b> I defined the problem before any code: the core question (what share of "
          "California data center capacity sits in wildfire hazard or past shutoff areas, and what does that "
          "exposure cost per operator), the audience (REIT investors, operators, insurers), the working "
          "hypothesis to test, and the five deliverables. That brief was the yardstick for every later step."),
        P("<b>Platform awareness.</b> The project needed many public datasets, heavy geospatial processing, and "
          "results that can be rerun. An agent that writes and runs code fit that better than a chat window, so "
          "I used Claude Code. I chose Python scripts over a desktop GIS workflow (\"Stick with python "
          "scripts\") so every number traces to code. A chatbot's answer about wildfire risk would not be "
          "reproducible; a script is."),
        P("<b>Task delegation.</b>", "h2"),
        grid([
            ["Me (the project owner)", "Claude"],
            ["Project idea, question, scope, audience and hypothesis",
             "Found and downloaded the public data (16 entries in SOURCES.md; I downloaded the data center atlas by "
             "hand); recorded versions, licenses and checksums"],
            ["Every method choice: study area, which records count as data centers, capacity rules, which "
             "shutoff events count, pricing inputs, the burn probability rule",
             "Wrote and ran scripts/01 to 11: facility layer, capacity estimates, hazard measures, shutoff "
             "matching, pricing, FEMA check, maps, reports"],
            ["Approval before any new data source", "Laid out options with tradeoffs and a recommendation before "
             "each choice that affects results"],
            ["Which operators tell the story; how results are packaged",
             "Read PG&E's 2019 and 2020 shutoff PDFs and matched circuits to sites for review"],
            ["Review of every output; final judgment on what ships",
             "Drafted the README, method note, summaries and this statement; made the maps"],
        ], [3.35, 3.35]),
        Spacer(1, 4),
        P("Mechanical steps (making folders, installing libraries, formatting tables) went ahead with a short "
          "note. Anything that could move a number came back to me as a choice. My replies were often just the "
          "option letters (\"A, A, Add it\"; \"all, net\"; \"Use option b\"), because the options were laid out "
          "in full first."),
    ]

    # ---- Description
    st += [
        CondPageBreak(3 * inch),
        P("2. Description: how I directed the AI", "h1"),
        P("I gave Claude three kinds of instructions: what to build, how to work, and how to behave with me. "
          "The durable ones live in the repository (CLAUDE.md and the brief) so they apply in every session.",
          "lead"),
        P("<b>Product description (what to build).</b> The brief fixed the formulas (expected loss = burn "
          "probability x value x loss ratio; shutoff cost = hours x MW x cost per MWh), low, middle and high "
          "values for every unobservable input, the per-site metrics, and the deliverables. It also set the map "
          "style: one font, a muted basemap, one accent color, at most five legend classes, and titles that state "
          "the finding. Later requests were just as specific: \"Start with the problem statement... then include "
          "all the findings in one document,\" and \"not in an artifact, as a pdf document uploaded to the "
          "repo.\""),
        P("<b>Process description (how to work).</b>"),
        bullets([
            "Raw downloads stay untouched; cleaned layers go to data/clean; every raw file gets a row in "
            "SOURCES.md.",
            "Reproject to California Albers (EPSG:3310) before any distance or area.",
            "Log every decision with its alternatives in notes/decisions.md.",
            "New data sources are allowed, but tell me before using one. Install packages only from PyPI.",
            "Delete unused data to save disk space, and note where the heavy data lives.",
            "Commit in steps and push to GitHub after every commit.",
        ]),
        P("<b>Performance description (how to behave).</b> \"You build, I review, but I want to know every single "
          "detail of each part and make the decisions. You just execute.\" In practice: present options with a "
          "recommendation, wait for my call, explain each step in plain terms, and write in plain American "
          "English. I also set a style rule against em dashes, which often mark AI-written text, and asked for "
          "\"meters\" rather than \"metre\" on the maps."),
    ]

    # ---- Discernment
    st += [
        CondPageBreak(3 * inch),
        P("3. Discernment: how the output was checked", "h1"),
        P("Checks ran at three levels: the results themselves, the method behind them, and how the AI behaved "
          "while working. Several caught real problems.", "lead"),
        P("<b>Product discernment (are the results right?)</b>", "h2"),
        grid([
            ["Check", "What it found", "What changed"],
            ["Outside benchmark: FEMA National Risk Index by census tract",
             "Our first middle-case total was 2.3 times FEMA's, with weak rank agreement (0.43); the "
             "Yosemite college site disagreed most",
             "The Yosemite site was added to the hand spot-checks (decision 41)"],
            ["Hand spot-checks of 5 sites on aerial photos",
             "At 2 sites, the USFS burn probability layer gave fire risk to farm fields and vacant lots with no "
             "wildland within 5 km",
             "I chose a rule: burn probability rings count only near wildland (decision 42). Middle total fell "
             "from $100,600 to $65,600; rank agreement rose to 0.65"],
            ["My question: why drop UC Berkeley's record but keep Stanford's?",
             "The Berkeley record was a student computer lab, not a data center; Stanford's is a purpose-built "
             "data center",
             "No change; the exclusion evidence is in config/excluded_records.csv"],
            ["My observation: Digital West is a location outlier",
             "243 km from any other site, and its directory addresses disagreed",
             "Verified the building outline and kept the site (decision 33). It became the most exposed site per "
             "dollar"],
            ["Capacity estimates against published figures",
             "Estimated MW matched NTT's published figures for CA1 and CA2",
             "Kept the method; published figures replace estimates where they exist"],
        ], [1.9, 2.5, 2.3]),
        Spacer(1, 4),
        P("<b>Process discernment (was the method sound?)</b> Each option Claude offered came with its tradeoff, "
          "so I judged the method, not just the output. The decision log records the options I did not choose, "
          "so a reviewer can check the path as well as the answer. Choices also weighed how solid each piece of "
          "evidence was. For example, the 2019 shutoff cases were matched by substation name rather than by "
          "map, so they count only in the high case (decision 38)."),
        P("<b>Performance discernment (how did the AI behave?)</b> The AI made mistakes. Running the code, and "
          "Claude's own checks, caught them before they reached a deliverable:"),
        bullets([
            "Claude first told me our middle case was about 100 times below FEMA's, based on county averages. At "
            "the tract level, the right comparison, ours is above FEMA's. Claude flagged and corrected the "
            "claim.",
            "A first draft of the map script imported a library that does not exist. It failed when run and was "
            "rewritten.",
            "The method note cited the wrong decision numbers in places; they were checked against the log and "
            "fixed.",
            "Map defects (stray lines, cut-off labels, dollar signs read as math, \"metre\" labels) were found by "
            "looking at each rendered map, then fixed.",
            "After a fix, the FEMA check labeled 33 sites \"above our high\". All 33 were zero against a "
            "near-zero FEMA rate ($31 a year in total), so the label was corrected to \"both near zero\". Their "
            "numbers did not change.",
        ]),
        P("The lesson: an AI's confident summary can be wrong even when its code is right. Every number in the "
          "deliverables comes from a script's output table, not from the AI's prose."),
    ]

    # ---- Diligence
    st += [
        CondPageBreak(3 * inch),
        P("4. Diligence: responsibility for the result", "h1"),
        P("<b>Creation diligence.</b> I used a mainstream AI tool, working inside this project folder. Every "
          "dataset is free and public, with its version, download date, license and checksum in "
          "data/raw/SOURCES.md. Claude told me before adding each new source beyond the brief (for example the CPUC "
          "fire-threat map, PG&E's rate schedule and USGS aerial photos). No private or personal data "
          "was used. Inputs with no public figure, such as generator wear per MWh, are labeled as assumptions "
          "rather than presented as facts."),
        P("<b>Transparency diligence.</b> This statement is the disclosure. In addition:"),
        bullets([
            "CLAUDE.md, the instructions file the AI read in every session, stays in the repository, so anyone "
            "can see how it was directed.",
            f"The decision log ({n_dec} entries) shows which choices were mine and what the alternatives were.",
            "Commits are made under my name, without AI co-author lines; the AI's role is disclosed here and in "
            "the README instead.",
        ]),
        P("<b>Deployment diligence.</b> I take responsibility for what this project claims. Before sharing:"),
        bullets([
            "I reviewed each phase's output and every decision, and can explain the reason behind each one.",
            "Every result can be rebuilt from public data by running the scripts in order.",
            "The limits are stated in the method note and the summary: hazard is not risk, capacity is "
            "estimated, the shutoff record is uneven, and dollar figures depend on assumptions.",
            "The low and high cases are labeled as bounds, and the cost is presented as a long-run average, not "
            "a forecast for any single fire.",
        ]),
    ]

    # ---- Reflection
    st += [
        CondPageBreak(2.5 * inch),
        P("What worked, and what to watch", "h1"),
        bullets([
            "<b>Options before action.</b> Asking for options with a recommendation, then choosing, kept me in "
            "charge of the method without writing the code. It also produced the decision log as a side effect.",
            "<b>Rules in files.</b> Instructions kept in CLAUDE.md and the brief applied in every session "
            "without being repeated, and they double as a record of how the AI was directed.",
            "<b>Speed shifts the work to review.</b> Two days of execution meant a lot to check. The outside "
            "benchmark and the hand spot-checks earned their time: they led to the largest correction in "
            "the analysis.",
            "<b>Trust the table, not the sentence.</b> The AI's most misleading error was a sentence, not a "
            "calculation. Deliverables cite numbers straight from the output tables.",
        ]),
        Spacer(1, 6),
        KeepTogether([
            P("Sources", "h2"),
            P(f'<a href="{COURSE}" color="{ACCENT}">AI Fluency: Framework and Foundations</a> (Claude Academy), '
              f'including the lessons "The 4D Framework" and "A closer look at" Delegation, Description, '
              f'Discernment and Diligence. Accessed December 7, 2026.', "caption"),
            P(f'Project repository: <a href="{REPO}" color="{ACCENT}">{REPO.replace("https://", "")}</a>. See '
              f'notes/decisions.md, notes/spot_checks.md, data/raw/SOURCES.md and CLAUDE.md.', "caption"),
        ]),
    ]
    return st


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(OUT), pagesize=letter, leftMargin=0.8 * inch, rightMargin=0.8 * inch,
                            topMargin=0.75 * inch, bottomMargin=0.8 * inch, title="How AI Was Used in This Project",
                            subject="AI use statement organized by the AI Fluency 4D framework")
    doc.build(build(), onFirstPage=footer, onLaterPages=footer)
    print(f"Wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
