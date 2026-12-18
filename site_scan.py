"""Site-first discovery: look for BLM rights-of-way and FERC filings near data center sites.

MLRS case names rarely say "data center" when a pipeline company or utility files
for the line that serves one (Green Chile, NMNM106782620, was filed with no name).
This script searches by place instead of by name:

  1. Sites = the cases already on our map (clustered) + discovery/sites.csv, which
     holds sites with no BLM case of their own (e.g. data centers on private land).
  2. For each site, every MLRS case (all four layers) whose geometry comes within
     --radius miles, minus the cases already on the map. Authorized and Closed cases
     count if acted on since --since; Pending and Interim since --pending-since.
  3. For sites in discovery/sites.csv with ferc_terms, FERC eLibrary filings since
     --since that mention any of those terms, in CP/PF dockets by default
     (pipeline certificates and pre-filing), grouped by docket.

Writes discovery/scans/site_scan_<date>.md and .csv. Nothing here touches the map data.

    .venv/bin/python site_scan.py                      # all sites
    .venv/bin/python site_scan.py --only-extra         # just discovery/sites.csv
    .venv/bin/python site_scan.py --site Tombstone --radius 30
"""
import argparse
import csv
import datetime as dt
import json
import os
import sys

import discovery_sources as ds

HERE = os.path.dirname(os.path.abspath(__file__))
CASES_CSV = os.path.join(HERE, "data_center_row_cases.csv")
ESTIMATED = os.path.join(HERE, "estimated_locations.json")
SITES_CSV = os.path.join(ds.DISCOVERY_DIR, "sites.csv")
OUT_DIR = os.path.join(ds.DISCOVERY_DIR, "scans")
CLUSTER_MI = 5.0
KEEP_ANY_DATE = {"Pending", "Interim"}
DEFAULT_PREFIXES = "CP,PF"


def load_mapped_sites(cases_csv=CASES_CSV, estimated=ESTIMATED, cluster_mi=CLUSTER_MI):
    """Mapped cases as sites, merging cases within cluster_mi of each other."""
    pts = []
    with open(cases_csv, newline="") as f:
        for r in csv.DictReader(f):
            if r.get("centroid_lat") and r.get("centroid_lon"):
                label = r.get("geographic_name") or r.get("business_account_name") or r["case_number"]
                pts.append((float(r["centroid_lat"]), float(r["centroid_lon"]), r["case_number"], label))
    if estimated and os.path.exists(estimated):
        for cse, e in json.load(open(estimated)).items():
            pts.append((float(e["centroid_lat"]), float(e["centroid_lon"]), cse, cse))
    sites = []
    for lat, lon, cse, label in pts:
        for s in sites:
            if ds.haversine_mi(lat, lon, s["lat"], s["lon"]) <= cluster_mi:
                s["cases"].append(cse)
                if label not in s["labels"]:
                    s["labels"].append(label)
                break
        else:
            sites.append({"lat": lat, "lon": lon, "cases": [cse], "labels": [label]})
    out = []
    for s in sites:
        name = "; ".join(s["labels"][:3]) + (f" (+{len(s['labels']) - 3} more)" if len(s["labels"]) > 3 else "")
        out.append({"name": name, "lat": s["lat"], "lon": s["lon"], "radius_mi": None,
                    "ferc_terms": [], "ferc_exclude": [], "notes": "mapped: " + ", ".join(s["cases"]), "source": "map"})
    return out


def load_extra_sites(path=SITES_CSV):
    """discovery/sites.csv: name,lat,lon,radius_mi,ferc_terms,ferc_exclude,notes.

    ferc_terms and ferc_exclude are ;-separated. A filing whose description contains
    any ferc_exclude word (case-insensitive) is dropped, e.g. "LNG" so that "SpaceX"
    doesn't pull in every Rio Grande LNG filing near Starbase.
    """
    if not os.path.exists(path):
        return []
    out = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            if not (r.get("name") or "").strip() or (r["name"].startswith("#")):
                continue
            out.append({"name": r["name"].strip(), "lat": float(r["lat"]), "lon": float(r["lon"]),
                        "radius_mi": float(r["radius_mi"]) if (r.get("radius_mi") or "").strip() else None,
                        "ferc_terms": [t.strip() for t in (r.get("ferc_terms") or "").split(";") if t.strip()],
                        "ferc_exclude": [t.strip() for t in (r.get("ferc_exclude") or "").split(";") if t.strip()],
                        "notes": (r.get("notes") or "").strip(), "source": "sites.csv"})
    return out


def mapped_case_numbers(cases_csv=CASES_CSV, estimated=ESTIMATED):
    with open(cases_csv, newline="") as f:
        nums = {r["case_number"] for r in csv.DictReader(f)}
    if estimated and os.path.exists(estimated):
        nums |= set(json.load(open(estimated)))
    return nums


def keep_case(row, since, pending_since):
    """Pending/Interim cases count back to pending_since; Authorized/Closed back to since."""
    cutoff = pending_since if row["status"] in KEEP_ANY_DATE else since
    return row["date"] is not None and row["date"] >= cutoff


def scan_mlrs(site, radius_mi, since, exclude, pending_since=dt.date(2015, 1, 1), query=ds.mlrs_query):
    env = ds.bbox_around(site["lat"], site["lon"], radius_mi)
    best = {}
    for layer, status in ds.LAYERS.items():
        # Filter dates on the server too: the Closed layer alone holds decades of cases.
        cutoff = pending_since if status in KEEP_ANY_DATE else since
        where = f"CSE_DISP_DT >= DATE '{cutoff.isoformat()}'"
        for feat in query(layer, where=where, envelope=env, geometry=True):
            row = ds.mlrs_row(feat)
            if row["case_number"] in exclude or not keep_case(row, since, pending_since):
                continue
            d = ds.distance_mi(site["lat"], site["lon"], feat.get("geometry"))
            if d is None or d > radius_mi:
                continue
            row["distance_mi"] = d
            key = (row["case_number"], row["status"])
            if key not in best or d < best[key]["distance_mi"]:
                best[key] = row
    rows = list(best.values())
    rows.sort(key=lambda r: (ds.CATEGORY_ORDER.index(r["category"]), r["distance_mi"]))
    return rows


def ferc_relevant(hit, prefixes, exclude_words):
    """Keep filings in the wanted docket families (CP, PF, ...) without excluded words."""
    desc = hit["description"].lower()
    if any(w.lower() in desc for w in exclude_words):
        return False
    if not prefixes:
        return True
    return any(d.split("-")[0].rstrip("0123456789") in prefixes for d in hit["dockets"])


def group_by_docket(hits):
    """[(docket, [hits newest first])], dockets ordered by their newest filing."""
    groups = {}
    for h in hits:
        key = h["dockets"][0].rsplit("-", 1)[0] if h["dockets"] else "(no docket)"
        groups.setdefault(key, []).append(h)
    for g in groups.values():
        g.sort(key=lambda h: h["filed"] or dt.date.min, reverse=True)
    return sorted(groups.items(), key=lambda kv: kv[1][0]["filed"] or dt.date.min, reverse=True)


def scan_ferc(site, since, prefixes=("CP", "PF"), search=ds.ferc_search):
    seen, out = set(), []
    for term in site["ferc_terms"]:
        q = term if term.startswith('"') else f'"{term}"'
        for h in search(q, start=since, max_hits=100):
            if h["accession"] in seen:
                continue
            seen.add(h["accession"])
            h["term"] = term
            h["relevant"] = ferc_relevant(h, prefixes, site.get("ferc_exclude", []))
            out.append(h)
    out.sort(key=lambda h: h["filed"] or dt.date.min, reverse=True)
    return out


def fmt_acres(a):
    return "" if a in (None, "") else f"{a:,.1f}"


def render(results, args, run_date):
    lines = [f"# Site scan, {run_date}", "",
             f"Radius {args.radius} mi (unless the site sets its own). Authorized/Closed cases only if acted on "
             f"since {args.since}; Pending/Interim if acted on since {args.pending_since}. "
             "Cases already on the map are left out.",
             "Distances are from the site point to the nearest edge of the case's BLM geometry. "
             "Much MLRS geometry is whole PLSS sections or aliquots, so cases citing the same section "
             "show the same distance. Cases with no BLM geometry can't be found this way.", ""]
    for res in results:
        s = res["site"]
        lines += [f"## {s['name']}", "",
                  f"{s['lat']:.4f}, {s['lon']:.4f} · radius {res['radius']} mi · {s['notes']}", ""]
        if res.get("error"):
            lines += [f"**Error:** {res['error']}", ""]
        rows = res["mlrs"]
        if rows:
            lines += ["| Category | Mi | Case | Status | Date | Applicant | Name | Product | Acres | Office |",
                      "|---|---:|---|---|---|---|---|---|---:|---|"]
            for r in rows:
                lines.append(f"| {r['category']} | {r['distance_mi']} | {r['case_number']} | {r['status']} | "
                             f"{r['date'] or ''} | {r['applicant']} | {r['name']} | {r['product']} | "
                             f"{fmt_acres(r['acres'])} | {r['office']} |")
        else:
            lines.append("No MLRS cases in range.")
        lines.append("")
        if s["ferc_terms"]:
            rel = [h for h in res["ferc"] if h["relevant"]]
            lines.append(f"**FERC eLibrary since {args.since}** (terms: {', '.join(s['ferc_terms'])}; "
                         f"dockets {args.ferc_prefixes or 'all'}"
                         + (f"; excluding {', '.join(s['ferc_exclude'])}" if s.get("ferc_exclude") else "")
                         + f"): {len(rel)} of {len(res['ferc'])} filings, by docket")
            lines.append("")
            for docket, hs in group_by_docket(rel)[: args.ferc_limit]:
                terms = sorted({h["term"] for h in hs})
                first = hs[-1]
                lines.append(f"- **{docket}** · {len(hs)} filing(s), {first['filed']} to {hs[0]['filed']} · "
                             f"matched *{', '.join(terms)}* · e.g. [{first['accession']}]({first['url']}): "
                             f"{first['description'][:200]}")
            lines.append("")
    return "\n".join(lines) + "\n"


def write_csv(results, path):
    cols = ["site", "source", "kind", "category", "distance_mi", "case_or_accession", "status", "date",
            "applicant_or_dockets", "name", "product", "acres", "office", "description", "url", "relevant"]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for res in results:
            s = res["site"]
            for r in res["mlrs"]:
                w.writerow({"site": s["name"], "source": s["source"], "kind": "mlrs", "category": r["category"],
                            "distance_mi": r["distance_mi"], "case_or_accession": r["case_number"],
                            "status": r["status"], "date": r["date"], "applicant_or_dockets": r["applicant"],
                            "name": r["name"], "product": r["product"], "acres": r["acres"],
                            "office": r["office"]})
            for h in res["ferc"]:
                w.writerow({"site": s["name"], "source": s["source"], "kind": "ferc", "category": h["term"],
                            "case_or_accession": h["accession"], "date": h["filed"],
                            "applicant_or_dockets": " ".join(h["dockets"]), "description": h["description"],
                            "url": h["url"], "relevant": h["relevant"]})


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--radius", type=float, default=25.0)
    p.add_argument("--since", type=dt.date.fromisoformat, default=dt.date(2024, 1, 1))
    p.add_argument("--only-extra", action="store_true", help="scan only discovery/sites.csv")
    p.add_argument("--site", help="only sites whose name contains this text")
    p.add_argument("--pending-since", type=dt.date.fromisoformat, default=dt.date(2015, 1, 1),
                   help="ignore Pending/Interim cases last acted on before this (default 2015-01-01)")
    p.add_argument("--no-ferc", action="store_true")
    p.add_argument("--ferc-prefixes", default=DEFAULT_PREFIXES,
                   help="docket families to report, comma-separated; '' for all (default CP,PF)")
    p.add_argument("--ferc-limit", type=int, default=25, help="FERC dockets per site in the markdown")
    args = p.parse_args(argv)

    sites = load_extra_sites() + ([] if args.only_extra else load_mapped_sites())
    if args.site:
        sites = [s for s in sites if args.site.lower() in s["name"].lower()]
    if not sites:
        sys.exit("No sites to scan (check --site, or create discovery/sites.csv).")
    exclude = mapped_case_numbers()

    results = []
    for s in sites:
        radius = s["radius_mi"] or args.radius
        res = {"site": s, "radius": radius, "mlrs": [], "ferc": []}
        print(f"Scanning {s['name']} ({radius} mi)…", flush=True)
        try:
            res["mlrs"] = scan_mlrs(s, radius, args.since, exclude, args.pending_since)
            if s["ferc_terms"] and not args.no_ferc:
                prefixes = tuple(x.strip() for x in args.ferc_prefixes.split(",") if x.strip())
                res["ferc"] = scan_ferc(s, args.since, prefixes)
        except ds.SourceError as e:
            res["error"] = str(e)
            print(f"  ERROR: {e}", file=sys.stderr)
        n_rel = sum(1 for h in res["ferc"] if h.get("relevant"))
        print(f"  {len(res['mlrs'])} MLRS cases, {n_rel} relevant FERC filings ({len(res['ferc'])} matched)")
        results.append(res)

    os.makedirs(OUT_DIR, exist_ok=True)
    run_date = dt.date.today().isoformat()
    scope = "_extra" if args.only_extra else ""
    if args.site:
        scope += "_" + "".join(c if c.isalnum() else "-" for c in args.site.lower())
    md = os.path.join(OUT_DIR, f"site_scan_{run_date}{scope}.md")  # partial runs don't overwrite full ones
    with open(md, "w") as f:
        f.write(render(results, args, run_date))
    write_csv(results, md[:-3] + ".csv")
    print(f"Wrote {os.path.relpath(md, HERE)} and .csv")
    return 1 if any(r.get("error") for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
