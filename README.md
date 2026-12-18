# BLM Data Center Tracker

A Center for Western Priorities project that tracks right-of-way (ROW) cases on federal public lands, managed by the Bureau of Land Management (BLM), that appear to be tied to data center and AI-compute development, including nuclear-powered "gigasite" proposals. It combines a systematic search of BLM's public land-records database with corporate, news, and local-records research, and publishes the result as an interactive map.

**Live map:** https://blm-data-centers.netlify.app

## What's in the repo

| Path | What it is |
|---|---|
| `data_center_row_cases.csv` / `.geojson` | The core dataset: one row per confirmed or flagged case, with BLM attributes, polygon geometry, and centroids |
| `candidates_raw.csv` | Every raw search hit reviewed, including the false positives that were rejected |
| `map.html` → `site/index.html` | The interactive Leaflet map (`map.html` is the source; `site/` is what gets deployed) |
| `SUMMARY.md` | Running dataset summary and a dated log of every refresh |
| `MLRS_API_HOWTO.md` | Step-by-step guide to querying BLM's MLRS ArcGIS REST service, so the search can be reproduced |
| `FERC_ELIBRARY_API_HOWTO.md` | Guide to FERC eLibrary's undocumented JSON API: searching filings, listing and downloading a filing's files, and the service's quirks |
| `estimated_locations.json` | Hand-estimated locations for cases BLM has no geometry for (currently Project Beehive) |
| `case_segments.json` | Hand-derived segments of larger cases: only the part tied to a data center is drawn, with its own shape, acreage and sourcing (currently the Red Chile Lateral's New Mexico segment of Transwestern's Desert Southwest case) |
| `case_notes.json` | One-sentence notes from outside reporting, shown in a case's popup without changing BLM's recorded data (currently Townsite Data Center's revoked approval). To add one, add an entry keyed by case number with `note`, `source_name`, `source_url` and `source_date`, then rebuild |
| `external_research/` | Supporting research by source type (corporate filings, SEC EDGAR, news, local records, utility interconnection), each with a `findings.md` and archived source documents |
| `add_geometry.py`, `add_legal_land_desc.py`, `restore_manual_geometry.py`, `build_map_data.py` | The geometry and map-build pipeline (see below) |
| `site_scan.py`, `infra_watch.py`, `ferc_fetch.py`, `discovery_sources.py` | Discovery tools for supporting infrastructure that name searches miss (see "Finding supporting infrastructure" below). Their output goes to a local `discovery/` folder that is not committed |

## Methodology

### 1. Data source

All case data comes from BLM's Mineral & Land Records System (MLRS), via its public ArcGIS REST service (`Land_Use_Authorizations/Rights_of_Way_Case_Disp`). No login or API key is needed. The service exposes four case-disposition layers: **Pending**, **Authorized**, **Interim**, and **Closed**. We query all four. `MLRS_API_HOWTO.md` documents the endpoints, field names, and query patterns in full.

### 2. Finding candidate cases

BLM's ROW records have no "data center" category, so cases must be found by searching names. We use two independent passes:

1. **Topic-keyword pass.** Matches the case's geographic name (`CSE_NAME`) or applicant (`CUST_NM_SEC`) against terms such as `DATA`, `HYPERSCALE`, `GIGASITE`, `STARGATE`, `COMPUTE`, `SMR`, `MODULAR REACTOR`, `COLOCATION`, and similar.
2. **Known-developer pass.** Matches applicant names directly against developers already confirmed, through corporate, SEC, or press research, to be active in this space (for example Copia, Valar, Prometheus, Skylar, Meadowlark, Arevia, Tract, Fleet), plus a watch list of other sector players.

The second pass exists because the first has a structural blind spot. Early-stage BLM cases are often filed with no case name at all, and applicant LLC names (e.g. "Copia GDC, LLC") frequently contain no topic keyword. We found this gap on 2026-09-18, when a direct developer-name query surfaced a case, and eight others, that keyword search could never have found.

### 2a. Finding supporting infrastructure

Name searches can't find a pipeline or power line built to serve a data center. These are filed by utilities and pipeline companies, often with no case name. The Green Chile pipeline to Project Jupiter (NMNM106782620) is the example. Its FERC filing in January 2026 named the data center months before the BLM case appeared. Three scripts look for this kind of case:

- **`site_scan.py`** works site first. For each mapped campus, and each private-land site listed in `discovery/sites.csv`, it lists every MLRS case within a radius (default 25 miles). It also lists FERC eLibrary pipeline filings (CP and PF dockets) that mention the site's search terms.
- **`infra_watch.py`** works infrastructure first, and is meant to run weekly. It lists new pipeline and power-line cases in MLRS across the Western states, new Western pipeline certificate, Prior Notice and pre-filing filings at FERC, and any CP or PF filing whose full text mentions data centers.
- **`ferc_fetch.py`** lists and downloads the public files of a FERC filing, which eLibrary's JavaScript-only pages otherwise hide.

```bash
.venv/bin/python site_scan.py                    # every mapped site plus discovery/sites.csv (about 5 minutes)
.venv/bin/python site_scan.py --only-extra       # just the private-land sites in sites.csv
.venv/bin/python infra_watch.py                  # weekly: everything since the last run, with 14 days' overlap
.venv/bin/python ferc_fetch.py 20261130-5270     # list a filing's files; add --get "RR10" to download matches
```

Reports go to `discovery/scans/` and `discovery/watch/`. Downloads go to `discovery/downloads/`. All of `discovery/` is gitignored, along with research notes, because it holds working leads and large PDFs.

**FERC is often the earliest public record.** A pipeline company usually files at FERC months before BLM rules, and the FERC filing, unlike the MLRS case, often names the customer. Transwestern's Desert Southwest Expansion application (FERC docket CP27-34, filed 2026-11-30) is the second example. Its environmental resource reports describe the Red Chile Lateral running alongside Green Chile to the same end-use facility. That lateral sits inside a 12,446-acre BLM case filed for the whole project, so only the Red Chile piece is mapped, as a segment (section 4).

**FERC eLibrary's JSON API is undocumented.** `FERC_ELIBRARY_API_HOWTO.md` documents it. Quirks the scripts handle:

- Result pages count from 1. Page 0 is read as page 1, and items can repeat across pages, so the client removes duplicates by accession number.
- A search sometimes answers zero, then dozens moments later. The client retries an empty first answer.
- Results vary a little between calls. The weekly watch re-checks the two weeks before its last run, and marks only unseen filings as new.
- If the response shape changes, the scripts stop with an error rather than report "no results."
- FERC refuses some large file downloads (about 100 MB and up) to scripts, apparently through Cloudflare's bot screening, while a browser gets them. `ferc_fetch.py` says so and gives the link; download those files in a browser. Don't try to get around the screening.

Every hit is a lead for manual review. A case goes on the map only when a primary record, such as a FERC filing, BLM decision, county record or company statement, ties it to a named data center.

### 3. Manual review

Raw hits are noisy: the combined passes return roughly 300 rows per run, and most are false positives. Every hit is reviewed by hand against corporate records, press coverage, and the case's own details, and sorted into confirmed, flagged-ambiguous, or rejected. Rejected hits stay logged in `candidates_raw.csv`. Recurring false-positive families include legacy radio and telecom ("SMR" meaning Specialized Mobile Radio), place and company names containing "cloud" or "fleet," cell-tower "co-location" cases, uranium mining companies, "Digital 395" broadband fiber, and renewable-only projects by developers who also build data centers.

A case is "confirmed" only when its name, applicant, or surrounding research ties it to a data center or compute campus. Solar, transmission, or geotechnical cases from developers on the watch list are included when they appear to support a campus, and are flagged as ambiguous when that link is unconfirmed.

### 4. Geometry

Geometry is recovered in order of reliability:

1. **BLM's own polygon** from the ROW layer (`add_geometry.py`), reprojected to WGS84, with an area-weighted centroid.
2. **PLSS legal-land-description fallback** (`add_legal_land_desc.py`). When the ROW layer has no shape, we join BLM's `Case_Lands` service by case number and union the geocoded Township/Range/Section parcels.
3. **Manual recovery** (`restore_manual_geometry.py`) for one-off cases where both automated routes fail. Currently this is the Jacqueline Data Center Project, rebuilt from BLM's national PLSS reference service.
4. **Estimated location** (`estimated_locations.json`) for cases with no geometry at all. These show on the map as an approximate marker, clearly labeled as an estimate with its uncertainty and source. Only Project Beehive qualifies so far, hand-placed from NPR's locator map (about ±1 mile).
5. **Mapped segment** (`case_segments.json`) for a large case where only one piece is tied to a data center. The map draws that piece instead of the whole case, uses its estimated acreage in the totals, and says in the popup how the shape and acreage were derived. Only the Red Chile Lateral qualifies so far: it is drawn with Green Chile's BLM footprint, since FERC's route sheets put the two lines side by side in the same survey sections, and its acreage (97.8) is 16.13 BLM miles times the 50-foot permanent easement. `build_map_data.py` drops the case's own BLM geometry from the map in favor of the segment.

Cases that still have no location appear in the "Not yet mappable" list in the sidebar.

### 5. Refresh process

Each refresh re-runs both search passes, then re-queries every tracked case number directly to catch status changes, acreage changes, renames, and removals. Results are logged by date in `SUMMARY.md`. BLM changes records without notice (cases are renamed, closed, or have acreage rewritten), so changes are treated as provisional until corroborated.

Pipeline order after the search passes:

```bash
.venv/bin/python add_geometry.py
.venv/bin/python add_legal_land_desc.py
.venv/bin/python restore_manual_geometry.py   # must run after the two above, which rewrite the CSV/geojson wholesale
.venv/bin/python build_map_data.py            # embeds data in map.html, copies to site/, stamps "Last updated", deploys to Netlify
```

Pass `--no-deploy` to `build_map_data.py` to rebuild without deploying. Python dependencies are in `requirements.txt`.

The ring-to-GeoJSON conversion (`rings_to_geojson_geometry` in `add_geometry.py`) has tests, including a check that every hole in the published geojson sits inside its shell. `tests/test_discovery.py` covers the discovery tools, including the FERC paging, retry and shape checks. Run them with `.venv/bin/pip install -r requirements-dev.txt && .venv/bin/python -m pytest tests`.

## Reading the map

- **Disposition** is BLM's case status. *Pending* means an application is under review. *Authorized* means a land-use authorization has been issued. *Interim* is a BLM status between pending and final; in this dataset it includes some withdrawn applications and cases BLM moved out of Pending without a final decision. *Closed* means the case ended, usually without action. The map opens with Closed hidden; the checkbox turns it on.
- **The overview numbers** (cases, acres, states) follow whichever dispositions are checked.
- **Acres** are BLM's recorded acreage, summed across cases, plus acreage reported by the press for cases BLM has not yet recorded (currently Project Beehive's "more than 9,000 acres," per NPR). A mapped segment counts its estimated acreage, not the whole case's (the Red Chile Lateral counts 97.8 acres, not 12,446). The total is shown as "at least" and rounded down to the nearest 500 acres.

## Limitations

- **Discovery is name-based and may miss cases.** A case with no name and an applicant we haven't identified will not be found. The developer watch list is extended whenever new players are confirmed. The site scan and FERC watch (section 2a) catch some supporting infrastructure, but only near known sites or where another public record names the data center.
- **Acreage is not always reliable.** BLM sometimes records 0 acres for early-stage and linear cases, and has rewritten recorded acreage on existing cases without explanation. Some tracked cases have no geometry yet.
- **A BLM case is not a project approval.** A ROW application is a request to use federal land. Pending cases may be withdrawn, denied, or never built, and one project can span several cases filed under different LLCs.
- **Multi-case campuses.** Some campuses are split across shell LLCs or supporting-infrastructure cases (roads, pipelines, transmission, geotechnical work), so case counts overstate the number of distinct projects.
- **Estimated locations** are approximations from published maps, not BLM data. **Mapped segments** are estimates too, derived from FERC filings, not from BLM geometry for that segment.
- **BLM's NEPA register** (eplanning.blm.gov) has no open API and is checked manually. It is not part of the automated search.

## Credits and license

A project of the [Center for Western Priorities](https://westernpriorities.org). Land-records data is from the Bureau of Land Management; corporate and press sources are cited in `SUMMARY.md` and under `external_research/`. Released under the MIT License (see `LICENSE`).
