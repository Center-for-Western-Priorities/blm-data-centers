"""Infrastructure-first discovery: new pipeline and power filings in the West, for triage.

Run weekly. Each run reports what changed since the last run (or --since):

  1. MLRS: rights-of-way cases in the Western states whose disposition date falls in the
     window and that are either filed by a watched pipeline company or utility, or are
     a pipeline or power line of at least --min-acres (watched applicants' roads and
     communication sites are skipped). "New" marks cases not seen in an earlier run.
  2. FERC eLibrary: pipeline certificate, Prior Notice and pre-filing filings (CP/PF
     dockets) that name a Western state or a Western pipeline in their description.
  3. FERC eLibrary: any CP/PF filing whose full text mentions "data center".

The point is triage: for each item, ask what it serves. Matches go to discovery/leads.csv
by hand, not to the map. Writes discovery/watch/infra_watch_<date>.md and remembers what
it has seen in discovery/watch/state.json.

    .venv/bin/python infra_watch.py                  # since the last run, minus 14 days' overlap
                                                     # (first run: the last 30 days)
    .venv/bin/python infra_watch.py --since 2026-11-01
    .venv/bin/python infra_watch.py --states AZ,NM --no-ferc
"""
import argparse
import datetime as dt
import json
import os
import sys

import discovery_sources as ds

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(ds.DISCOVERY_DIR, "watch")
STATE_PATH = os.path.join(OUT_DIR, "state.json")

WEST = ["AZ", "CA", "CO", "ID", "MT", "NM", "NV", "OR", "UT", "WA", "WY"]
STATE_NAMES = {"AZ": "Arizona", "CA": "California", "CO": "Colorado", "ID": "Idaho", "MT": "Montana",
               "NM": "New Mexico", "NV": "Nevada", "OR": "Oregon", "UT": "Utah", "WA": "Washington",
               "WY": "Wyoming"}

# Interstate and intrastate pipelines, gas utilities, electric utilities and transmission
# developers active in the BLM West. Matched as substrings of the upper-cased applicant.
WATCH_APPLICANTS = [
    # pipelines and gas utilities
    "TRANSWESTERN", "ENERGY TRANSFER", "EL PASO NATURAL GAS", "EPNG", "KINDER MORGAN", "KERN RIVER",
    "NORTHWEST PIPELINE", "WILLIAMS FIELD", "WILLIAMS FOUR CORNERS", "DOUBLE E", "MOJAVE PIPELINE", "TRANSCOLORADO", "QUESTAR",
    "DOMINION ENERGY", "RUBY PIPELINE", "PAIUTE", "SOUTHWEST GAS", "NEW MEXICO GAS", "GREAT BASIN GAS",
    "TALLGRASS", "ROCKIES EXPRESS", "COLORADO INTERSTATE", "WYOMING INTERSTATE", "CHEYENNE PLAINS",
    "GAS TRANSMISSION NORTHWEST", "TC ENERGY", "TUSCARORA", "SIERRITA", "ONEOK", "TARGA",
    # electric utilities and co-ops
    "NEVADA POWER", "SIERRA PACIFIC POWER", "NV ENERGY", "ARIZONA PUBLIC SERVICE", "SALT RIVER",
    "TUCSON ELECTRIC", "UNISOURCE", "ARIZONA ELECTRIC POWER", "AEPCO", "SULPHUR SPR", "PUBLIC SERVICE CO",
    "PNM", "EL PASO ELECTRIC", "XCEL", "TRI-STATE", "PACIFICORP", "ROCKY MOUNTAIN POWER", "IDAHO POWER",
    "PORTLAND GENERAL", "PUGET SOUND", "AVISTA", "NORTHWESTERN ENERGY", "BLACK HILLS", "CHEYENNE LIGHT",
    "BASIN ELECTRIC", "DESERET", "INTERMOUNTAIN POWER", "LOS ANGELES DEPARTMENT OF WATER",
    "SAN DIEGO GAS", "SOUTHERN CALIFORNIA EDISON", "IMPERIAL IRRIGATION",
    # federal power marketing and transmission developers
    "WESTERN AREA POWER", "BONNEVILLE", "SOUTHLINE", "SUNZIA", "PATTERN", "TRANSWEST EXPRESS",
    "GREAT BASIN TRANSMISSION", "LS POWER", "GRID UNITED", "GREENLINK", "CROSSING TRAILS",
]
WESTERN_PIPELINE_WORDS = [
    "Transwestern", "El Paso Natural Gas", "Kern River", "Northwest Pipeline", "Double E", "Mojave",
    "TransColorado", "Questar", "Ruby Pipeline", "Paiute", "Great Basin Gas", "Colorado Interstate",
    "Wyoming Interstate", "Cheyenne Plains", "Gas Transmission Northwest", "Tuscarora", "Sierrita",
    "Rockies Express", "Southwest Gas", "Kinder Morgan",
]
PIPELINE_QUERIES = ['"Prior Notice"', '"Certificate of Public Convenience"', '"Pre-Filing"',
                    '"blanket certificate"']
DATA_CENTER_QUERIES = ['"data center"', '"data centers"']


def watched_applicant(applicant):
    a = (applicant or "").upper()
    return next((w for w in WATCH_APPLICANTS if w in a), None)


def mlrs_reason(row, min_acres):
    """Why a case is worth triage, or None."""
    w = watched_applicant(row["applicant"])
    if w and row["category"] not in ("telecom", "road"):
        return f"applicant: {w.lower()}"
    if "INTERSTATE" in (row["commodity"] or "").upper():
        return "interstate energy facility"
    if row["category"] in ("gas/oil pipeline", "power line") and (row["acres"] or 0) >= min_acres:
        return f"{row['category']} ≥ {min_acres:g} ac"
    return None


def mlrs_watch(states, since, until, min_acres, query=ds.mlrs_query):
    st = ",".join(f"'{s}'" for s in states)
    where = (f"GEO_STATE IN ({st}) AND CSE_DISP_DT >= DATE '{since.isoformat()}' "
             f"AND CSE_DISP_DT < DATE '{(until + dt.timedelta(days=1)).isoformat()}'")
    rows = []
    for layer in ds.LAYERS:
        for feat in query(layer, where=where):
            row = ds.mlrs_row(feat)
            reason = mlrs_reason(row, min_acres)
            if reason:
                row["reason"] = reason
                rows.append(row)
    rows.sort(key=lambda r: (r["state"], r["date"] or dt.date.min))
    return rows


def ferc_mentions_west(hit, states):
    d = hit["description"]
    names = [STATE_NAMES[s] for s in states if s in STATE_NAMES]
    return any(n in d for n in names) or any(p.lower() in d.lower() for p in WESTERN_PIPELINE_WORDS)


def base_dockets(hit):
    """'CP27-34-000' -> 'CP27-34'."""
    return [d.rsplit("-", 1)[0] if d.count("-") >= 2 else d for d in hit["dockets"]]


def is_cp_pf(hit):
    return any(d.split("-")[0].rstrip("0123456789") in ("CP", "PF") for d in hit["dockets"])


def ferc_watch(states, since, until, search=ds.ferc_search):
    seen, pipeline, datacenter = set(), [], []
    for q in PIPELINE_QUERIES:
        for h in search(q, start=since, end=until, full_text=False, max_hits=300):
            if h["accession"] in seen or not is_cp_pf(h) or not ferc_mentions_west(h, states):
                continue
            seen.add(h["accession"])
            pipeline.append(h)
    for q in DATA_CENTER_QUERIES:
        for h in search(q, start=since, end=until, full_text=True, max_hits=300):
            if h["accession"] in seen or not is_cp_pf(h):
                continue
            seen.add(h["accession"])
            h["west"] = ferc_mentions_west(h, states)
            datacenter.append(h)
    # A comment's description rarely names the state; if any filing in the same docket
    # does (or the docket is a Western pipeline filing above), count the docket as Western.
    west_dockets = {d for h in pipeline + [h for h in datacenter if h["west"]] for d in base_dockets(h)}
    for h in datacenter:
        h["west"] = h["west"] or bool(set(base_dockets(h)) & west_dockets)
    key = lambda h: h["filed"] or dt.date.min  # noqa: E731
    return sorted(pipeline, key=key, reverse=True), sorted(datacenter, key=key, reverse=True)


def load_state(path=STATE_PATH):
    if os.path.exists(path):
        with open(path) as f:
            s = json.load(f)
        return {"last_run": s.get("last_run"), "mlrs_seen": set(s.get("mlrs_seen", [])),
                "ferc_seen": set(s.get("ferc_seen", []))}
    return {"last_run": None, "mlrs_seen": set(), "ferc_seen": set()}


def save_state(state, path=STATE_PATH):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump({"last_run": state["last_run"], "mlrs_seen": sorted(state["mlrs_seen"]),
                   "ferc_seen": sorted(state["ferc_seen"])}, f, indent=1)


def mlrs_key(row):
    return f"{row['case_number']}|{row['status']}|{row['date']}"


def render(since, until, states, mlrs_rows, pipeline, datacenter, state, ferc_error=None, mlrs_error=None):
    new = lambda flag: "**new** " if flag else ""  # noqa: E731
    lines = [f"# Infrastructure watch, {since} to {until}", "",
             f"States: {', '.join(states)}. Triage each item: what does it serve? "
             "Confirmed data center links go to discovery/leads.csv, then the map.", "",
             f"## MLRS pipeline and power cases ({len(mlrs_rows)})", ""]
    if mlrs_error:
        lines += [f"**Error:** {mlrs_error}", ""]
    if mlrs_rows:
        lines += ["| | State | Case | Status | Date | Action | Applicant | Name | Product | Acres | Why |",
                  "|---|---|---|---|---|---|---|---|---|---:|---|"]
        for r in mlrs_rows:
            acres = "" if r["acres"] in (None, "") else f"{r['acres']:,.1f}"
            lines.append(f"| {new(mlrs_key(r) not in state['mlrs_seen'])}| {r['state']} | {r['case_number']} | "
                         f"{r['status']} | {r['date']} | {r['action']} | {r['applicant']} | {r['name']} | "
                         f"{r['product']} | {acres} | {r['reason']} |")
    lines += ["", f"## FERC: Western pipeline certificates, Prior Notices and pre-filings ({len(pipeline)})", ""]
    if ferc_error:
        lines += [f"**Error:** {ferc_error}", ""]
    for h in pipeline:
        lines.append(f"- {new(h['accession'] not in state['ferc_seen'])}{h['filed']} · {', '.join(h['dockets'])} · "
                     f"[{h['accession']}]({h['url']}) · {h['description'][:260]}")
    west = [h for h in datacenter if h.get("west")]
    other = [h for h in datacenter if not h.get("west")]
    lines += ["", f"## FERC: CP/PF filings whose full text mentions data centers ({len(west)} West, "
              f"{len(other)} elsewhere)", ""]
    for h in west + other:
        tag = "" if h.get("west") else "(elsewhere) "
        lines.append(f"- {new(h['accession'] not in state['ferc_seen'])}{tag}{h['filed']} · "
                     f"{', '.join(h['dockets'])} · [{h['accession']}]({h['url']}) · {h['description'][:260]}")
    return "\n".join(lines) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--since", type=dt.date.fromisoformat, help="default: last run date, or 30 days ago")
    p.add_argument("--until", type=dt.date.fromisoformat, default=dt.date.today())
    p.add_argument("--states", default=",".join(WEST))
    p.add_argument("--min-acres", type=float, default=20.0,
                   help="size floor for pipelines and power lines from unwatched applicants")
    p.add_argument("--no-ferc", action="store_true")
    p.add_argument("--no-mlrs", action="store_true")
    p.add_argument("--overlap-days", type=int, default=14,
                   help="re-check this many days before the last run; eLibrary search results vary "
                        "from one call to the next, and items already seen are not marked new")
    p.add_argument("--dry-run", action="store_true", help="don't update state.json")
    args = p.parse_args(argv)

    state = load_state()
    since = args.since or (dt.date.fromisoformat(state["last_run"]) - dt.timedelta(days=args.overlap_days)
                           if state["last_run"] else args.until - dt.timedelta(days=30))
    states = [s.strip().upper() for s in args.states.split(",") if s.strip()]

    mlrs_rows, pipeline, datacenter, mlrs_error, ferc_error = [], [], [], None, None
    if not args.no_mlrs:
        try:
            mlrs_rows = mlrs_watch(states, since, args.until, args.min_acres)
        except ds.SourceError as e:
            mlrs_error = str(e)
    if not args.no_ferc:
        try:
            pipeline, datacenter = ferc_watch(states, since, args.until)
        except ds.SourceError as e:
            ferc_error = str(e)

    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, f"infra_watch_{args.until.isoformat()}.md")
    with open(out, "w") as f:
        f.write(render(since, args.until, states, mlrs_rows, pipeline, datacenter, state, ferc_error, mlrs_error))
    n_new = (sum(mlrs_key(r) not in state["mlrs_seen"] for r in mlrs_rows)
             + sum(h["accession"] not in state["ferc_seen"] for h in pipeline + datacenter))
    print(f"{len(mlrs_rows)} MLRS cases, {len(pipeline)} pipeline filings, {len(datacenter)} data center "
          f"mentions ({n_new} new). Wrote {os.path.relpath(out, HERE)}")
    for err in (mlrs_error, ferc_error):
        if err:
            print(f"ERROR: {err}", file=sys.stderr)

    if not args.dry_run and not (mlrs_error or ferc_error):
        state["mlrs_seen"] |= {mlrs_key(r) for r in mlrs_rows}
        state["ferc_seen"] |= {h["accession"] for h in pipeline + datacenter}
        state["last_run"] = args.until.isoformat()
        save_state(state)
    return 1 if (mlrs_error or ferc_error) else 0


if __name__ == "__main__":
    sys.exit(main())
