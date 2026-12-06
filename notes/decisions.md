# Decision log

One entry per choice that shapes the results. Newest at the bottom.

| # | Date | Decision | Options considered | Why |
|---|---|---|---|---|
| 1 | 2026-12-06 | Start with PG&E service territory; add SCE and SDG&E later if time allows | PG&E first; statewide from the start | PG&E publishes a map of the de-energized area for every shutoff event, so both direct and shutoff exposure can be measured. The Bay Area cluster is inside PG&E territory. |
| 2 | 2026-12-06 | Value facilities two ways: replacement cost per MW for fire damage; backup-power or revenue cost per MW-hour for shutoffs | Both; replacement cost only; revenue only | Matches the two loss formulas. Fire damages the asset; a shutoff costs money for every hour on backup power. |
| 3 | 2026-12-06 | Run the analysis as Python scripts (geopandas, rasterio). Use RustGIS or QGIS only to inspect layers and build final map layouts. | Python scripts; rustgis-cli processing; clicking through the GUI | Reviewers can read the code, and the whole analysis reruns with one command. |
| 4 | 2026-12-06 | Use the project as a git repo; keep raw and cleaned data out of git | Git repo; plain folder | Version history shows how the work progressed. Data files are large and can be downloaded again from the listed sources. |
| 5 | 2026-12-06 | Additional data sources are allowed (starting with the California Energy Commission's utility service areas), but each one is flagged to the project owner before it is used | Brief's sources only; add as needed | The brief's list has no PG&E boundary layer. New sources get logged in data/raw/SOURCES.md. |
| 6 | 2026-12-06 | Study area is PG&E's outer boundary, including the 17 city and district utilities inside it (for example Silicon Valley Power in Santa Clara). Each facility is tagged with its utility; shutoff results are reported separately for PG&E customers and city utility customers. | PG&E outer boundary with city utilities; PG&E customers only | Santa Clara holds most of the state's largest data centers and is served by Silicon Valley Power, not PG&E. Dropping it would remove the biggest cluster. City utilities buy power over PG&E transmission lines, so whether shutoffs reached them is checked, not assumed. |
| 7 | 2026-12-06 | Get the PNNL data center atlas (v2026.11.02) by hand from the MSD-LIVE web page | Download by hand; install the MSD-LIVE command line tool; pull from OpenStreetMap directly | Fastest, adds no new tool, and keeps PNNL's cleanup work. The manual step will be documented in the README. |
