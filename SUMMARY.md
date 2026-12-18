# BLM MLRS Data Center ROW Cases — Summary

Source: BLM MLRS public ArcGIS REST service (`Land_Use_Authorizations/Rights_of_Way_Case_Disp`), all four case-disposition layers (Authorized, Pending, Interim, Closed). Two search passes are now used (see `MLRS_API_HOWTO.md` §7 for the methodology change and why it was added):

1. **Topic-keyword pass** (original method): `CSE_NAME`/`CUST_NM_SEC` matched against `DATA`, `HYPERSCALE`, `SERVER`, `COMPUTE`, `GIGASITE`, `STARGATE`, `CLOUD`, `SMR`, `AI`, `ARTIFICIAL INTELLIGENCE`, `COLOCATION`, `CO-LOCATION`, `NUCLEAR`, `MODULAR REACTOR`, `DIGITAL`. 128 raw hits from the original 14-keyword list.
2. **Known-developer pass** (added 2026-09-18): `CUST_NM_SEC` matched directly against the names of developers already confirmed (via corporate/SEC/news research) to be active in this space — `COPIA`, `VALAR`, `PROMETHEUS`, `SKYLAR`, `MEADOWLARK`, `AREVIA`, `TRACT`, `FLEET` — run independently of whether the case has a descriptive name at all. This pass exists because BLM case records are often filed with **no `CSE_NAME`** (null) in their early-Pending state, and applicant LLC names (e.g. "Copia GDC, LLC") frequently don't contain any topic keyword — so a topic-keyword-only search structurally cannot find them. See "Methodology gap found 2026-09-18" below.

Combined: 137 raw hits, manually reviewed down to 36 confirmed + 3 flagged-ambiguous cases. Full raw list: `candidates_raw.csv`. Filtered list: `data_center_row_cases.csv`.

## Added 2026-12-18: Red Chile Lateral to Project Jupiter (NM), as a mapped segment

One case added at Aaron's direction: **AZAZ106764403**, "Desert Southwest Pipeline in AZ and NM", Transwestern Pipeline Co LLC, **Pending** 2025-12-01, Oil and Gas Pipelines / Interstate Energy Facilities, Arizona State Office, 12,445.53 ac. It is the BLM case for Transwestern's whole Desert Southwest Expansion (FERC CP27-34, pre-filing PF26-9). Only its Red Chile Lateral is tied to a data center, so only that piece is mapped.

**The link.** Transwestern's FERC application (filed 2026-11-30) describes Red Chile as a 24-inch, 18.24-mile lateral that runs about 50 feet east of the Green Chile Lateral from lateral MP 2.5 and ends at a meter station next to Green Chile's. Resource Report 10 (items 10.40–10.41) says Red Chile's purpose is to diversify gas supply to "the end-use facility" Green Chile serves, from a different upstream system. 16.13 of its 18.24 miles cross BLM land at Las Cruces (RR1 land table); the rest are 1.03 mi state and 1.08 mi private.

**How it is mapped.** New file `case_segments.json`; `build_map_data.py` draws a listed segment in place of the case's own geometry and leaves it out of the unmapped list. Shape: Green Chile's BLM footprint (`NMNM106782620`). BLM draws that footprint as quarter-quarter sections, and the FERC route sheets (App. 1B-2, Red Chile sheets 3–11) put Red Chile in the same sections, T25S–T28S R2E. Acreage: 97.8 ac, from 16.13 mi × 50-ft permanent easement. The popup shows the segment's state (NM), the case's filing state (AZ) and the whole-case acreage. The map's totals count 97.8 ac, not 12,446.

**Caveats.** BLM's legal land description for this case still lists only Arizona lands, and its geometry covers Arizona only; the New Mexico lands may be added to this case or filed as a new Las Cruces case. On refresh, `add_geometry.py` will add the case's Arizona geometry to the geojson; `build_map_data.py` drops it from the map in favor of the segment. Tracked as supporting infrastructure, like Green Chile, and left out of `DC_APPLICATIONS_BY_STATE.md`.

**Mapped count: 38/45** (was 37/44), same 7 unmapped. Not deployed (`build_map_data.py --no-deploy`).

## Added 2026-12-18: Green Chile pipeline to Project Jupiter (NM)

Two cases added at Aaron's direction, found by checking an outside brief against MLRS. The cases are the BLM grant for Transwestern Pipeline's Green Chile natural gas lateral, which would supply Project Jupiter, the Oracle/OpenAI data center campus in Doña Ana County, NM. They are the dataset's first New Mexico cases. They are tracked as supporting infrastructure, like the Prometheus powerline and water pipeline, and are left out of `DC_APPLICATIONS_BY_STATE.md`.

- **NMNM106782620**: unnamed, Transwestern Pipeline Company LLC, Las Cruces District Office, **Authorized** 2026-05-29 (Land Use Authorization Issued), Oil and Gas Pipelines, 50 ft × 84,480 ft (16.0 mi), 96.99 ac. This matches BLM's description of a 50-foot permanent ROW across about 16 miles of public land.
- **NMNM106800849**: unnamed, same applicant, office and date, "Other FLPMA" product, 61.03 ac, same lands. Read as the temporary construction workspace: BLM's NEPA Register (DOI-BLM-NM-L000-2026-0023-EA) lists a 58.19-acre temporary strip plus 2.84 acres of additional workspace, which sum to 61.03 ac.

Lands for both cases are T26S–T28S R2E, NMPM, west of the Rio Grande between Las Cruces and Santa Teresa. BLM has geometry for both, so `add_geometry.py` maps them directly (centroid ~31.966, -106.768). Popup notes for both are in `case_notes.json`.

**How the link was made.** MLRS names neither the case nor the data center. The match rests on the applicant, field office, dimensions and acreage matching BLM's May 6, 2026 press release and NEPA page. The press release says the line would "serve a data center on private land in the county"; Bloomberg (via Energy Connects, 2026-08-18) and Pipeline & Gas Journal (2026-07-16) name that data center as Project Jupiter. Neither search pass can find these cases (no name; the applicant is a pipeline company), so they are tracked by case number only, like `WYWY105862062`.

**Dates.** BLM's NEPA page lists the decision as 2026-05-01; the press release (2026-05-06) said the grant had not yet been issued; MLRS records it as issued 2026-05-29, and Case_Lands records it as 2026-05-29 for the workspace and 2026-06-02 for the pipeline parcels.

**Reroute not yet in MLRS.** Transwestern told FERC on 2026-08-17 it would move a ~0.6-mile segment, twice refused by New Mexico's State Land Office, onto BLM land. As of today MLRS shows no new or amended Transwestern case at Las Cruces, and every Case_Lands parcel for the two cases dates from May 29 or June 2. Re-check each refresh with `UPPER(CUST_NM_SEC) LIKE '%TRANSWESTERN%'` limited to the Las Cruces District Office (the unfiltered name also matches many unrelated Carlsbad and Roswell Permian facility cases).

**Not added; worth watching.** No MLRS case is named Green Chile, Red Chile or Jupiter, and no BLM case exists for the Project Jupiter campus itself. A brief also mentions a parallel "Red Chile Lateral" (FERC PF26-9). One Pending Transwestern case, `NMNM106866523` "Springerville" (NM State Office, filed 2026-09-09, 50 ft × 644,160 ft ≈ 122 mi, 96 ac recorded), is long-haul and has nothing tying it to a data center; not reviewed further.

**Pipeline note.** `Case_Lands` was back up for this run, and `add_legal_land_desc.py` rebuilt five existing fallback shapes slightly differently (`AZAZ106760525`, `NVNV106699494`, `NVNV106714160`, `NVNV106836647`, `AZAZ106766456`). Four only split into more parts at the same area, but Meadowlark Data Center East (`NVNV106699494`, Closed) went from 5 parts to 29 and grew about 10% in area. Those five were restored to their committed geometry so this change adds only the two new cases; look at the Meadowlark East difference on the next refresh.

**Mapped count: 37/44** (was 35/42), same 7 unmapped. Not deployed (`build_map_data.py --no-deploy`).

## Refresh, 2026-12-15

Re-ran both search passes (same topic-keyword list and full §7 developer/watch list as 2026-12-08; 299 merged raw hits, all already logged in `candidates_raw.csv`) and re-queried all 42 tracked case numbers directly; all 42 still exist. Net result: **0 new cases, 0 status changes, 0 acreage changes, 0 date changes, 0 renames, 0 interest changes, 0 removals.** Every compared field matches the committed 2026-12-08 state.

**Pipeline oddity: BLM `Case_Lands` outage.** The geometry pipeline ran end to end with no script errors, but the `Case_Lands` service (used by `add_legal_land_desc.py`) was degraded the whole run. It returned intermittent HTTP 500s ("Gateway…", "Service not started"), empty or non-JSON bodies, and dropped connections, then went fully down. `add_legal_land_desc.py` treats an error response as "no records", so successive runs silently blanked the legal land description for a different set of 2–3 cases each time (e.g. `NVNV106392468`, `NVNV105864035`, then `AZAZ106760525`, `AZAZ106782092`, `AZAZ106760507`). A direct re-query confirmed those Case_Lands records still exist. Because the only CSV differences were these outage artifacts, `data_center_row_cases.csv` was restored to its committed state. **Fixed 2026-12-17:** `add_legal_land_desc.py` now treats error bodies, non-JSON responses and dropped connections as failures. After retries, a failed case keeps its previous legal land description and last-known Case_Lands geometry (from `data_center_row_cases.csv.bak`). After 3 failures in a row the script stops querying, and it lists every kept case in a WARNING. Tests are in `tests/test_case_lands_failures.py`. Case_Lands was still down on 2026-12-17; a live run kept all 42 cases unchanged.

**Mapped count: 35/42 (unchanged)**, same 7 unmapped (1 with an estimated location, Project Beehive). `estimated_locations.json` still applies, since that case still has no BLM geometry. The GeoJSON came out byte-identical; only the map's "last updated" date changed.

Status breakdown: unchanged, 29 Pending, 9 Closed, 3 Authorized, 1 Interim (42 total).

## Refresh, 2026-12-08

Re-ran both search passes (same topic-keyword list and full §7 developer/watch list as 2026-12-01; 299 merged raw hits this time, because the developer pass also matched `CSE_NAME` as well as `CUST_NM_SEC`, which pulled in more of the already-known `TRACT`/`FLEET` noise) and re-queried all 42 tracked case numbers directly; all 42 still exist. Net result: **0 new cases, 0 status changes, 0 acreage changes, 0 date changes, 0 renames, 0 removals, 1 interest-percentage change.** This refresh builds on the uncommitted 2026-12-01 working state.

**Interest-percentage drift:** `UTUT106801248` (Project Beehive Small Modular Reactor/Data Center, Valar Atomics, Price FO, still Pending) — `PCT_INT_SEC` **0.0 → 100.0**. This is a bookkeeping field only; no change to name, status, acreage or date.

**Noise reviewed, rejected:** 1 raw hit not already in `candidates_raw.csv`, `AKAK106093003` (BLM's own Campbell Tract facility complex in Anchorage, AK, Authorized 2017, 640.13 ac), which is part of the already-documented Campbell Tract false-positive family. Logged in `candidates_raw.csv`. No new developer names surfaced.

Geometry pipeline re-run end to end with no errors: **35/42 mapped (unchanged)**, same 7 unmapped (1 with an estimated location, Project Beehive; `estimated_locations.json` still applies, since that case still has no BLM geometry). The GeoJSON came out byte-identical; the CSV changed only in Project Beehive's interest percentage.

Status breakdown: unchanged, 29 Pending, 9 Closed, 3 Authorized, 1 Interim (42 total).

## Refresh, 2026-12-01

Re-ran both search passes (same lists as 2026-11-24, including the full §7 watch list; 246 merged raw hits, all already logged in `candidates_raw.csv`) and re-queried all 42 tracked case numbers directly; all 42 still exist. Net result: **0 new cases, 0 status changes, 0 acreage changes, 0 date changes, 0 renames, 0 removals.** Every compared field (name, applicant, interest, disposition, date, action, commodity, product, field office, acres, width, length) matches the 2026-11-24 working state. The BLM Closed layer was slow (repeated 120 s read timeouts on the `COPIA` query) but completed on retry.

Geometry pipeline re-run end to end with no errors: **35/42 mapped (unchanged)**, same 7 unmapped (1 with an estimated location, Project Beehive; `estimated_locations.json` still applies, since that case still has no BLM geometry). The CSV and GeoJSON came out byte-identical; only the map's "last updated" date changed.

Status breakdown: unchanged, 29 Pending, 9 Closed, 3 Authorized, 1 Interim (42 total).

## Refresh, 2026-11-24

Re-ran both search passes (same lists as 2026-11-17, including the full §7 watch list; 246 merged raw hits, all already logged in `candidates_raw.csv`) and re-queried all 42 tracked case numbers directly; all 42 still exist. Net result: **0 new cases, 0 status changes, 0 acreage changes, 0 date changes, 1 rename, 0 removals.** This refresh builds on the uncommitted 2026-11-17 working state.

**Rename / reclassification:** `NVNV105844791` (Townsite Data Center, Townsite Solar 2 LLC, Las Vegas FO, still **Authorized**, 85 ac, 2026-04-22) — BLM's `CSE_NAME` changed from "Townsite Data Center" to **"TS2 Solar Project (Townsite Data Center-amendment vacated by IBLA). Amendment to Data Center being reprocessed."**, and the case was reclassified from commodity OTHER / product "Other Federal Land Policy and Management Act" to **SOLAR ENERGY FACILITIES / "Solar Development Grant"**. This is MLRS catching up with the IBLA decision already noted in `case_notes.json` (approval vacated 2026-10-15 and sent back for new review): the case record now reflects the original solar grant, with the data-center amendment being reprocessed. Kept as a confirmed case since the name still says the data-center amendment is pending; the CSV/map now carry BLM's new name.

**Minor field fix:** `NVNV106774473` (Horizon Project, Skylar) commodity now returns OTHER (CSV had NONE). Prior refreshes didn't compare the commodity field, so this may have changed before this week.

Geometry pipeline re-run end to end with no errors: **35/42 mapped (unchanged)**, same 7 unmapped (1 with an estimated location, Project Beehive; `estimated_locations.json` still applies, since that case still has no BLM geometry).

Status breakdown: unchanged, 29 Pending, 9 Closed, 3 Authorized, 1 Interim (42 total).

## Refresh, 2026-11-17

Re-ran both search passes (same lists as 2026-11-10, including the full §7 watch list; 246 merged raw hits, all already logged in `candidates_raw.csv`) and re-queried all 42 tracked case numbers directly; all 42 still exist. Net result: **0 new cases, 0 status changes, 0 acreage changes, 0 date changes, 0 renames, 0 removals.** The only field-level difference is cosmetic: BLM now returns the field-office name in title case for three cases (`NVNV106774473` and `NVNV106392400` "Las Vegas Field Office", `IDID106725198` "Four Rivers Field Office"); the CSV keeps the upper-case form used for every other row.

Geometry pipeline re-run end to end with no errors: **35/42 mapped (unchanged)**, same 7 unmapped (1 with an estimated location, Project Beehive; `estimated_locations.json` still applies, since that case still has no BLM geometry). The regenerated GeoJSON differs from the committed one only in that SCUTA Fiber Line (`UTUT106859705`) now carries its legal land description (the CSV already had it).

Status breakdown: unchanged, 29 Pending, 9 Closed, 3 Authorized, 1 Interim (42 total).

## Refresh, 2026-11-10

Run late (the scheduled Tuesday run did not fire this morning). Re-ran both search passes (same lists as 2026-10-21; 246 merged raw hits) and re-queried all 41 previously tracked case numbers directly; all 41 still exist. Net result: **1 new case added (flagged-ambiguous, see below), 3 status changes, 2 acreage changes, 1 interest-percentage change, 1 disposition-date change, 0 renames, 0 removals.** Geometry pipeline re-run end to end (`add_geometry.py` hit one transient BLM read timeout on its first attempt and was simply re-run): **35/42 mapped (was 34/41)** — the new case has BLM geometry; same 7 unmapped.

**Status/acreage drift on existing cases:**
- **WYWY106759247** (Jacqueline Data Center Project, Copia Digital, Rock Springs FO) — Interim → **Closed, "Case Closed"** (was Interim / "Application Withdrawn"); disposition date now 2026-03-11 (was 2026-06-24).
- **NVNV105864035** (Eldorado GenTie (Skylar), Skylar Opportunities, Las Vegas FO) — Interim → **Closed, "Case Closed without Action"** (same 2026-08-28 disposition date); recorded acreage **42.0 → 21,571.88**. The acreage jump looks like a records artifact on a closed case — treat as provisional, same caveat as earlier acreage-drift findings.
- **IDID106725198** (unnamed, Copia Power Sawtooth DevCo, Four Rivers FO) — Pending → **Closed** (action "Case Closed", filed 2025-04-14; the CSV previously carried "Case Closed" under a Pending layer).
- **OROR106761793** (Charleston Data Center and BESS, Copia, Baker FO, still Pending) — recorded acreage **106.0 → 195.36**; interest percentage 0.0 → 100.0.
- **UTUT106833224** (unnamed Valar Atomics distribution-line case, Price FO, still Pending) — disposition date was blank, now **2026-07-23**.

**New case (flagged-ambiguous, added at Aaron's direction):** `UTUT106859705` — **SCUTA Fiber Line to Data Center**, South Central Utah Telephone Association, Cedar City FO, Pending, filed 2026-09-02, 10.727 ac (10 ft wide, ~46,728 ft / ~8.9 mi), **mapped** (centroid ~37.777, -113.328). Flagged-ambiguous because the case name says it serves a data center but a web search turned up nothing tying it to a named developer or project, and the applicant is a telecom cooperative rather than a data-center developer. Tracked as supporting infrastructure, similar to "Powerline to Prometheus facility."

**Noise reviewed, rejected:** `NMNM106000450` (Pano AI Inc, Roswell FO, Authorized communication site — wildfire-camera company); logged in `candidates_raw.csv` along with the SCUTA row. All other raw hits are the already-documented false-positive families. No new developer names surfaced. `WYWY105862062` (Powerline to Prometheus facility) was re-found by direct lookup only, as in prior passes.

Status breakdown: 29 Pending, 9 Closed, 3 Authorized, 1 Interim (42 total; was 29/6/3/3 of 41 on 2026-10-21).

## Refresh, 2026-10-21

**Host move.** After the ~2026-10-19 outage, BLM's ArcGIS REST services came back on a new host and path: `https://nlsdbpubgis.blm.gov/arcgis/rest/services/...` (was `https://gis.blm.gov/nlsdb/rest/services/...`; the old host now 301-redirects to the new root). Service names, layer IDs (Authorized 0 / Pending 1 / Interim 2 / Closed 3) and field names are unchanged. `add_geometry.py`, `add_legal_land_desc.py` and the docs were updated to the new base URL.

Re-ran both search passes (same lists as 2026-10-15; 244 merged raw hits, all already in `candidates_raw.csv`) and re-queried all 41 tracked case numbers directly. Net result: **0 new confirmed cases, 0 status changes, 0 acreage changes, 0 renames, 0 removals**; all 41 cases still exist. Geometry pipeline re-run end to end: **34/41 mapped (unchanged)**, same 7 unmapped. The regenerated CSV/GeoJSON differ from the prior versions only in the ordering of polygon parts within three MULTIPOLYGONs (same coordinates).

Status breakdown: unchanged, 29 Pending, 6 Closed, 3 Authorized, 3 Interim.

## Refresh, 2026-10-15

Re-ran both search passes (topic-keyword + developer-name, same lists as 2026-10-08, including the full sector-scan watch list from `MLRS_API_HOWTO.md` §7) and re-queried all 41 tracked case numbers directly. Net result: **0 new confirmed cases, 0 status changes, 0 acreage changes, 0 renames, 0 removals.** The dataset is unchanged since 2026-10-08 (which itself had not yet been committed to git — this refresh builds on that uncommitted working state, not on the last commit).

**Mapped count:** 34/41 (unchanged). Same 7 cases remain without BLM geometry: Dayton North, Horizon Project, Monarch Data Center, Project Beehive, Leo Energy Geotech, and two unnamed NV/ID parcels.

**Noise reviewed, nothing new confirmed:** 296 merged raw hits (same scale as the 2026-10-01 pull using the documented 15-term topic list; higher than 2026-10-08's 244 because this run, like 2026-10-01's, surfaced the full `TRACT`/`FLEET` noise set). The 52 raw hits not already logged in `candidates_raw.csv` were all reviewed: 51 are new instances of already-documented false-positive families (BLM's own "Campbell Tract" administrative/communication facility complex in Anchorage, AK — over 20 unrelated case records all matching the literal place name; scattered generic land-survey "TRACT" parcels in AL/AZ/CO/MT/NM/OR/SD/WY; "Van Fleet Road" and "Red Fleet" — place names matching `FLEET`; and **Orocopia** [CA, a desert place name containing the substring "copia," unrelated to Copia Power, 0.016 ac, long-closed]) and 1 (`WYWY105862062`, Powerline to Prometheus facility) is an already-tracked, already-confirmed case that had simply never been backfilled into `candidates_raw.csv` — added now, no change to `data_center_row_cases.csv`. No new developer names surfaced.

Status breakdown: unchanged, 29 Pending, 6 Closed, 3 Authorized, 3 Interim.

## Refresh, 2026-10-08

Re-ran both search passes (topic-keyword + developer-name, same lists as 2026-10-01, now including the full sector-scan watch list from `MLRS_API_HOWTO.md` §7: `TERRAPOWER`, `NATRIUM`, `SABEY`, `CRUSOE`, `KAIROS`, `DEEP ATOMIC`, `OLEARY`, `STRATOS`; 244 merged raw hits) and re-queried all 41 tracked case numbers directly. Net result: **0 new confirmed cases, 2 status changes, 1 acreage change, 0 renames, 0 removals.** All 41 tracked cases still exist and were re-found by direct lookup. (Also backfilled `candidates_raw.csv`, which hadn't actually been updated since the original 2026-09-18 pull despite the refresh instructions saying to — it now includes the ~107 additional raw rows surfaced by this and recent passes, all reviewed and still matching already-documented false-positive patterns; see below.)

**Status/acreage drift on existing cases:**
- **UTUT106784007** (Green River Gigasite Small Modular Reactor/Data Center, Valar Atomics, Price FO, 10,270.61 ac) — Pending → **Closed, "Case Closed without Action"** (disposition date now 2026-10-06). This is Valar's larger of its two Utah Gigasite campuses (the other, Project Beehive, is still Pending) — worth flagging prominently since it's a full case closure, not a drift artifact like the earlier acreage-consolidation cases.
- **NVNV106774473** (Horizon Project (Data Center), Skylar Opportunities LLC, Las Vegas FO) — Pending → **Interim** (disposition date also 2026-10-06; recorded acreage still 0.0). Note both this and the Green River closure carry the identical 2026-10-06 disposition-date timestamp, suggesting BLM ran a batch status update that day touching both records.
- **NVNV106392400** (unnamed Copia GDC, LLC parcel, Las Vegas FO, still Pending) — recorded acreage dropped **179.33 → 40.0** acres. Treat as provisional, same caveat as prior acreage-drift findings (Charleston, Rhea Data, On The Mark Geotech).

**Mapped count:** 34/41 (unchanged from 2026-10-01) — Horizon Project's move to Interim didn't gain it a digitized shape; it's still one of the 7 cases with no BLM geometry on file (Dayton North, Horizon Project, Monarch Data Center, Project Beehive, Leo Energy Geotech, and two unnamed NV/ID parcels).

**Noise reviewed, nothing new confirmed:** the broader merged pull (244 rows vs. 296 on 2026-10-01 — lower because this run's topic-keyword pass used the documented 15-term list rather than an ad hoc broader one) was almost entirely the same already-documented false-positive families (DigitalPath Inc. telecom tower sites, the "Digital 395" broadband fiber project [including two newly-seen segments, Barstow and Ridgecrest, filed by the CA Department of Technology], Arevia Power's non-data-center renewable portfolio [Pink Sky Solar, Newark Valley, Silver Peak, Pony Express Wind, Libra Solar I/II, San Emidio Solar I, Scorpio Energy Center plus a newly-seen small unnamed Scorpio-cluster sub-case, Taurus Wind, Snake River Energy], Fleet Call of UT/West Inc. [legacy radio, not Fleet Data Centers], Norfleet/Northfleet Land Services, FirstDigital Telecom, Prometheus Gold [an unrelated Montana mining company], and a large number of generic "CONTRACTING/CONTRACTOR/TRACTOR" matches from the `TRACT` keyword). Two borderline items got a closer look and were still rejected: **Whiting-Turner Contracting Company** (a single small, already-Closed 2024 ROW case in Las Vegas FO — Whiting-Turner is a known national data-center general contractor, but nothing ties this specific case to a tracked campus) and **Skylar Energy Resources LLC** (a large but unrelated, already-Closed-2020 Palm Springs solar lease — predates Skylar Opportunities' 2024-2025 Las Vegas data-center pivot and reads as a distinct corporate entity). No new developer names surfaced.

Status breakdown: 29 Pending, 6 Closed, 3 Authorized, 3 Interim (was 31/5/3/2 on 2026-10-01).

## Refresh, 2026-10-01

Re-ran both search passes (topic-keyword + developer-name, same lists as 2026-09-23; 296 raw hits) and re-queried all 41 tracked cases. Net result: **0 new cases, 0 status changes, 0 renames, 0 removals** — the dataset is stable since 2026-09-23.

- **Charleston Data Center and BESS** (OROR106761793, Copia, OR, Baker FO) is now **mapped**. BLM has added a legal land description (Case_Lands, T5N R28E Sec 22) that the ROW layer still lacks a Shape for, so geometry was recovered via `add_legal_land_desc.py`. Mapped cases: 33 → **34 of 41**.
- **Rhea Data LLC** (IDID106743948, ID, Arevia-linked) — recorded filing date changed **2026-02-02 → 2025-08-26** in BLM's system. Still Pending, 1 ac. Cause unknown; treat as provisional.
- All other noise hits match the false-positive patterns already documented (Arevia renewables incl. Scorpio Energy Center and its geotech case, Skylar solar in CA, Campbell Tract in AK, etc.).
- Added `build_map_data.py` as the final pipeline step (embeds the geojson into `map.html` and copies to `site/index.html`). **Run order: `add_geometry.py` → `add_legal_land_desc.py` → `restore_manual_geometry.py` → `build_map_data.py`.**

Status breakdown is unchanged: 31 Pending, 5 Closed, 3 Authorized, 2 Interim.

**Project Beehive location research (2026-10-01):** NPR's 2026-09-30 story puts it east/southeast of Price, Carbon County (9,000-9,500+ ac BLM, ~456 reactors, ~9.6 GW), and a Utah Trust Lands (SITLA) board packet (2026-09-17) shows a companion 640-acre state lease at T14S R11E Sec 16, ~5 mi north of Wellington (vote outcome not in packet). No coordinates or geometry published; the case stays in the "not yet mappable" count, but the map now shows a one-off **approximate centroid** (hand-estimated from NPR's map, ±~1 mi; `estimated_locations.json`) with an NPR-credited description.

## Refresh, 2026-09-23

Re-ran both search passes (topic-keyword + developer-name, the latter expanded with the sector-scan watch list from §7 of `MLRS_API_HOWTO.md`: `TERRAPOWER`, `NATRIUM`, `SABEY`, `CRUSOE`, `KAIROS`, `DEEP ATOMIC`, `OLEARY`, `STRATOS`) and separately re-queried all 39 previously-tracked case numbers directly to catch drift. Net result: **2 new confirmed cases, 2 status/acreage updates, 0 renames, 0 removals.**

**New cases:**
- **Leo Energy Geotech** (AZAZ106849711, Kingman FO, 39.53 ac, Pending, filed 2026-09-17) — Leo Data LLC, a geotech sub-case for the existing Leo Data Center (AZAZ106782092), same pattern as the geotech sub-cases already tracked for Silver Springs West, Skylar, and On The Mark.
- **Powerline to Prometheus facility** (WYWY105862062, Kemmerer FO, 13.23 ac, Pending, filed 2022-08-01) — applicant PacifiCorp (65% interest), explicitly named for Prometheus Hyperscale in BLM's own case name; a fourth Prometheus-linked supporting-infrastructure case (alongside the access road, water pipeline, and telecom line already tracked), and the oldest-filed case in this whole dataset by a wide margin — it predates every other Prometheus/Wyoming Hyperscale case here by over two years, suggesting this interconnection ROW has been in the pipeline since near the start of the Evanston build-out.

**Status/acreage drift on existing cases:**
- **NVNV106802346** (Silver Springs West Data Center Geotech) — Pending → **Authorized** (Land Use Authorization Issued, 2026-09-18).
- **NVNV106802350** (On The Mark Data Center Geotech) — Pending → **Authorized** (Land Use Authorization Issued, 2026-09-18); recorded acreage also jumped **4.05 → 560.0** acres in the same update — the geotech case now carries the same acreage as its parent On The Mark main site (NVNV106778200, 560 ac), which reads as BLM consolidating the geotech authorization's recorded footprint onto the main site rather than a real change in the geotech work itself. Flagged as provisional, same caveat as prior acreage-drift findings (Charleston, Rhea Data) — not independently confirmed.

**Broader keyword sweep, no other hits confirmed:** the wider raw pull (298 merged rows vs. 137 previously) was almost entirely noise from broadening `TRACT`/`FLEET`/`DIGITAL` further and adding the sector-scan names — same false-positive patterns already documented (DigitalPath Inc./California Broadband Coop, Arevia Power's renewable-only portfolio [Pink Sky Solar, Newark Valley, Silver Peak, Pony Express Wind, Libra Solar, San Emidio Solar I, Scorpio Energy Center — all already-known Arevia renewables, not data-center-linked], "Skylar Verano Solar" [Skylar Opportunities LLC's already-documented unrelated Riverside, CA solar lease], Norfleet/Northfleet Land Services, FirstDigital Telecom, and generic "CONTRACT/CONTRACTOR/TRACTOR" matches). No new developer names or sector players surfaced.

Geometry was refreshed for all 41 rows via `add_geometry.py` + `add_legal_land_desc.py`; **33/41 now have geometry** (up from 31/39 — both new cases lack a digitized Shape and Leo Energy Geotech has no Case_Lands record either, consistent with being a brand-new Pending filing). The manually-recovered Jacqueline Data Center Project polygon (see the "Geometry / mapping" section below) isn't reproducible by either script, and both of them overwrite the full CSV/geojson on every run, so it was getting silently wiped on each refresh. **Fixed 2026-09-23** by adding `restore_manual_geometry.py`, a third pipeline step that re-applies a small hardcoded table of one-off manual recoveries (currently just Jacqueline) after the other two scripts run — see its docstring for the exact provenance. **Run order going forward: `add_geometry.py` → `add_legal_land_desc.py` → `restore_manual_geometry.py`.**

**Excluded as false positives:** legacy telecom infrastructure using "SMR" (Specialized Mobile Radio, not Small Modular Reactor), company/place names containing "cloud" (St Cloud Mining, White Cloud Communications, McCloud, Cloud Peak Energy, etc.), cell-tower "co-location" cases (T-Mobile, BOR antenna sites), uranium/nuclear-fuel mining companies (Energy Fuels Nuclear, Western Nuclear, United Nuclear), federal facilities (NOAA data center, DOD comm sites, Nuclear Security Administration), generic "data collection" survey/monitoring permits, DigitalPath Inc./California Broadband Coop (rural broadband tower sites matched by "DIGITAL," unrelated), and Arevia Power's non-data-center wind/solar portfolio (Taurus Wind, Snake River Energy, Pink Sky Solar, Silver Peak, San Emidio Solar, Newark Valley, Scorpio Energy Center — all confirmed Arevia Power renewable-energy filings with no data-center connection).

## Methodology gap found 2026-09-18

The Washington Sun's Sept. 18, 2026 story ["Trump Is Considering More Data Centers on Public Lands Than Previously Known"](https://www.washingtonsun.com/climate-environment/trump-administration-data-centers-public-lands-proposals) reported an Oregon Copia Power right-of-way application. Our existing Charleston Data Center and BESS case (OR, Baker FO) already covered the named Oregon Copia project — but checking prompted a direct `CUST_NM_SEC LIKE '%COPIA%'` query (rather than relying on topic keywords), which turned up a **second, previously invisible Oregon case**:

- **OROR106695593** — applicant `Copia GDC, LLC`, Baker Field Office (same office as Charleston), 26 acres, **`CSE_NAME` is null** — no geographic name was ever assigned — status Closed ("Case Closed without Action," 2026-07-06).

This case could not have been found by the original method: it has no name to match `DATA`/etc. against, and "Copia GDC, LLC" itself doesn't contain any topic keyword. The same direct-developer-name query surfaced 8 more previously-missed cases nationally (new Copia Digital/Copia GDC parcels in Las Vegas FO totaling ~2,880 more acres, a Copia solar/transmission pair in Arizona, a new Valar Atomics Utah case, and a closed Skylar Opportunities transmission case) — all added below. It also caught a **live rename**: Valar's `UTUT106801248` is no longer named "Raceway Gigasite Small Modular Reactor/Data Center" in BLM's system — it's now "Project Beehive Small Modular Reactor/Data Center" (same case number/acreage/date), corrected throughout this project's files. Going forward, the known-developer pass should be re-run periodically and its keyword list extended every time a new developer is corporate-confirmed.

**Sector scan, 2026-09-18:** researched the broader AI-data-center/nuclear-SMR industry for other major players to add to the developer watch list. Checked directly against MLRS: established colo/REIT operators (Vantage, QTS, Aligned, EdgeConneX, Novva, Switch, Digital Realty, Compass, Stack), the highest-profile 2026 nuclear-SMR pairings (TerraPower/Natrium + Sabey in Kemmerer WY, Kairos/Google, Deep Atomic at Idaho National Lab), Tract/Fleet Data Centers' large Nevada expansion, Kevin O'Leary's 9GW "Wonder Valley"/Stratos project in Utah, and the major hyperscalers themselves (Microsoft, Meta, Amazon, Google, Oklo, Nvidia, Crusoe). **None currently have BLM MLRS records** — all confirmed to sit on private, military, DOE, or state-trust land rather than BLM parcels. Full detail and a standing watch list (for periodic re-checking, since a private-land project can spin off a BLM supporting-infrastructure filing later) is in `MLRS_API_HOWTO.md` §7.

## By developer / project cluster

**Copia Digital, LLC / Copia GDC, LLC / Copia Power Sawtooth DevCo, LLC** — serial multi-state filer, now 16 identified site/infrastructure proposals (up from 7 — 9 added 2026-09-18 via the developer-name search pass), mostly filed Oct 2025–early 2026:
- Frontier Data Center (AZ, Lower Sonoran FO, 798 ac, Pending)
- Harquahala Data Center (AZ, Lower Sonoran FO, 355 ac, Pending)
- TAP Data Center (AZ, Lower Sonoran FO, 999 ac, Pending)
- Harquahala to Hyder Transmission Line (AZ, Yuma FO, linear/no recorded acreage, Pending) — *new*, likely serves the Harquahala-cluster/Belmont Energy Center campus
- Stanley Solar (AZ, Hassayampa FO, 1,120 ac, Pending) — *new, flagged ambiguous*: solar-only filing, part of Copia Power's broader renewable portfolio; unconfirmed whether tied to a specific data-center campus
- Falcon Data Center (ID, Shoshone FO, 3,013 ac, Pending)
- Copia Power Sawtooth DevCo, LLC solar grant (ID, Four Rivers FO, no recorded acreage, Pending/contradictory "Case Closed" action) — *new, flagged ambiguous*: solar-only, different project name ("Sawtooth") than Falcon
- Monarch Data Center (NV, Sierra Front FO, 120 ac, Pending)
- (unnamed) Copia Digital, LLC — NV, Las Vegas FO, **2,519.57 ac**, Pending — *new*, no `CSE_NAME` assigned yet; largest single Copia parcel found, likely a major undisclosed Las Vegas-area site
- (unnamed) Copia GDC, LLC — NV, Las Vegas FO, 179.33 ac, Pending — *new*, no name
- (unnamed) Copia GDC, LLC — NV, Las Vegas FO, 183.29 ac, Pending — *new*, no name
- Charleston Data Center and BESS (OR, Baker FO, 106 ac [was 36 ac at our 2026-09-10 pull — BLM has since updated the acreage], Pending)
- (unnamed) Copia GDC, LLC — OR, Baker FO, 26 ac, Closed without Action 2026-07-06 — *new*: **the case our original search missed** (see "Methodology gap" above)
- Jacqueline Data Center Project (WY, Rock Springs FO, **Application Withdrawn**)

**Silver Springs cluster** (NV, Sierra Front FO, filed same day 2025-02-03) — appears to be one large multi-parcel campus split across shell LLCs:
- Silver Springs North — Moorman Ridge Data, LLC (1,160 ac)
- Silver Springs South — Silver Springs South, LLC (1,117 ac)
- Silver Springs West — Kimberly Mountain Data, LLC (680 ac) + geotech sub-case
- Dayton North Data Center — Dayton North, LLC (same field office/filing date, possibly related)

**Skylar Opportunities LLC** (NV, Las Vegas FO) — 4 related cases for one site: Horizon Project (Data Center), Skylar Opportunities Data Center & Bess, + geotech sub-case, + Eldorado GenTie (Skylar) transmission line (42 ac, Interim/Case Closed without Action 2026-08-28 — *new*, found via developer-name pass).

**On The Mark Data Center LLC** (NV, Sierra Front FO) — main site (560 ac, Pending) + geotech sub-case.

**Meadowlark Renewables Center LLC** (NV, Bristlecone FO) — East (3,026 ac) + West (1,009 ac), both **Closed 2025-03-05** — worth checking eplanning for why (denied/withdrawn vs. superseded).

**Valar Atomics** (UT, Price FO) — nuclear-powered compute campuses, all Pending:
- Green River Gigasite Small Modular Reactor/Data Center (10,271 ac)
- Project Beehive Small Modular Reactor/Data Center (renamed from "Raceway Gigasite Small Modular Reactor/Data Center" — same case # UTUT106801248, same filing date/acreage; BLM changed the name between our 2026-09-10 and 2026-09-18 pulls)
- (unnamed) distribution line / oil & gas pipeline case (0 ac recorded) — *new*, found via developer-name pass; likely supporting infrastructure for one of the two Gigasite sites

**Prometheus Hyperscale** (WY, Kemmerer FO) — 3 supporting infrastructure ROW cases (access road, water pipeline, telecom line) referencing "Data Center," all Pending; the main site case itself didn't surface under these keywords — worth a direct eplanning search for "Prometheus Hyperscale."

**Wyoming Hyperscale White Box LLC** (WY, Kemmerer FO) — access road + water facility, both **Closed 2024-07-09** — earliest-dated case in this set, likely an already-operational facility.

**Townsite Data Center** — Townsite Solar 2, LLC (NV, Las Vegas FO, 85 ac, **Authorized** 2026-04-22) — paired with a solar project.

**Rhea Data LLC** (ID, Four Rivers FO, 1 ac, Pending) — small early-stage case.

**Leo Data LLC** (AZ, Lake Havasu FO, 1,110 ac, Pending).

## Flagged for review (ambiguous)

- **Sandy Valley Mining Energy & Compute LLC** (NV, Las Vegas FO, 331.89 ac, Pending) — access road to the Goodsprings mining district; business name suggests a mining/crypto-compute operation rather than a conventional data center. Included for your judgment call.
- **Stanley Solar / Copia GDC, LLC** (AZ, Hassayampa FO, 1,120 ac, Pending) — *new*: a solar-only filing from a confirmed data-center developer; unconfirmed whether it's part of a specific data-center campus or Copia's separate 25GW solar/storage portfolio.
- **Copia Power Sawtooth DevCo, LLC solar grant** (ID, Four Rivers FO, no recorded acreage) — *new*: another solar-only Copia-affiliated filing, under a differently-named DevCo shell than Falcon Data Center; relationship to a specific data-center project unconfirmed.

## Status breakdown

(41 rows: 38 confirmed + 3 flagged ambiguous cases — updated 2026-09-23, see "Refresh" section above)

| Disposition | Count |
|---|---|
| Pending | 31 |
| Closed | 5 |
| Authorized | 3 |
| Interim | 2 |

## Geometry / mapping (added 2026-09-18)

`data_center_row_cases.csv` now includes `centroid_lat`, `centroid_lon`, and `polygon_wkt` columns, pulled directly from the same MLRS ArcGIS REST service (`returnGeometry=true`, `outSR=4326`) keyed by each case's disposition layer — see `add_geometry.py`. Centroids are computed with a proper area-weighted polygon-centroid formula (not a naive vertex average), so they land inside irregular parcel shapes correctly.

A standalone `data_center_row_cases.geojson` (FeatureCollection, full polygons + all case attributes) was also generated for direct import into QGIS, Google My Maps, kepler.gl, geojson.io, etc.

**30 of 39 cases got geometry from the ROW case-disposition layer; 9 did not** — BLM's system has no digitized Shape recorded for these yet in that layer (confirmed by checking all four dispositions directly, not a query bug). Most also have `0.0` recorded acreage — consistent with being early-stage filings BLM hasn't surveyed/digitized yet.

**Legal land descriptions / MTRS (added 2026-09-18, `add_legal_land_desc.py`):** a sibling ArcGIS service, `Case_Lands` (`https://nlsdbpubgis.blm.gov/arcgis/rest/services/Case_Lands/MapServer/0`), carries each case's Legal Land Description from BLM's LR2000 Case Recordation Database — Meridian/Township/Range/Section ("MTRS") strings, e.g. `AZ 14 0020S 0100W 032 Z W2NW,W2SW` (AZ, Meridian 14 [Gila and Salt River], T2S R10W, Sec 32, aliquot W½NW¼+W½SW¼) — independent of whether the ROW layer has a mapped Shape. Queried by `CSE_NR` and added as a new `legal_land_description` column (semicolon-joined per case, empty when BLM has no LLD on file yet). Where this service also had its own PLSS-derived geometry, it was unioned in to fill gaps in `polygon_wkt`/`centroid_lat`/`centroid_lon`.

Of the original 9 geometry-less cases, this recovered one more (10 → 29 missing... i.e. **31/39 now have geometry**):
- **`AZAZ106766456`** (Harquahala to Hyder Transmission Line) — full polygon + centroid recovered from `Case_Lands` (6 legal-description parcel segments).
- **`WYWY106759247`** (Jacqueline Data Center Project, withdrawn) — has an MTRS legal description (5 segments, WY Meridian 06) but BLM's own `Case_Lands` join failed for it (`QLTY: "TOWNSHIP NOT FOUND"`). **Recovered anyway, manually (2026-09-18):** the townships/sections it cites (T20N/T21N R100-101W, 6th PM) turned out to exist and be fully surveyed in BLM's *separate*, canonical national PLSS reference service (`https://gis.blm.gov/arcgis/rest/services/Cadastral/BLM_Natl_PLSS_CadNSDI/MapServer`, layer 3 "PLSS Intersected") — so the `Case_Lands` failure was a gap in BLM's internal case-to-land join, not an actual absence of surveyed land. Queried each cited aliquot/lot directly (Sec 2: SW¼ + Lots 3-4; Sec 10: N½NE¼ + N½NW¼; Sec 32: entire section, since its N½ + N½SW¼ + N½SE¼ + Lots 1-4 exhaustively cover it) and unioned the parts into one polygon. Lands right next to the Jim Bridger power plant near Rock Springs, WY — consistent with the site-selection logic of other cases in this set (grid interconnection already in place). Same recovery approach (per-case PLSS query, not a scripted pass) should work for any future geometry-less case whose `Case_Lands` join fails but that has a legal description on file.
- The remaining 7 (`NVNV106717443` Dayton North, `NVNV106774473` Horizon Project, `NVNV106758167` Monarch Data Center, `OROR106761793` Charleston Data Center and BESS, `UTUT106801248` Project Beehive, `UTUT106833224` and `IDID106725198`, both unnamed) have **no record at all** in `Case_Lands` either — BLM hasn't recorded a legal land description for these cases yet in any system checked so far, so there's nothing yet to query the national PLSS service with.

Worth re-running all three scripts periodically (`add_geometry.py`, `add_legal_land_desc.py`, `restore_manual_geometry.py` — see "Refresh, 2026-09-23" above), same as the acreage/rename drift noted above.

## Next step

Cross-reference each case (or the subset you care about) against eplanning.blm.gov's public project search to pull the full NEPA project description, documents, and comment-period status where one exists.
