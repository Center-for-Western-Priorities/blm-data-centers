"""Summarize active data center applications (not supporting infrastructure) by state.

Reads data_center_row_cases.csv and writes DC_APPLICATIONS_BY_STATE.md.

Classification rules (decided with Aaron, 2026-12-17):
- Count site-level data center applications only. Exclude supporting
  infrastructure (roads, water, telecom/fiber, power/transmission lines),
  geotech sub-cases, and solar-only filings.
- Unnamed Copia parcels count, footnoted as unconfirmed.
- TS2 Solar Project (Townsite Data Center amendment) counts.
- Sandy Valley Mining Energy & Compute counts, footnoted.
- Skylar's Horizon Project and Data Center & BESS count as two cases.
- Active only: Closed cases are dropped.
"""
import csv
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent

# Site-level data center applications, by case number. Value: footnote key or None.
DATA_CENTER_CASES = {
    # AZ
    "AZAZ106760527": None,  # Frontier Data Center (Copia)
    "AZAZ106760525": None,  # Harquahala Data Center (Copia)
    "AZAZ106760507": None,  # TAP Data Center (Copia)
    "AZAZ106782092": None,  # Leo Data Center
    # ID
    "IDID106743948": None,  # Rhea Data LLC (unnamed)
    "IDID106780021": None,  # Falcon Data Center (Copia)
    # NV
    "NVNV106717443": None,  # Dayton North Data Center
    "NVNV106774473": "skylar",  # Horizon Project (Data Center)
    "NVNV106699494": None,  # Meadowlark Data Center East (Closed)
    "NVNV106720896": None,  # Meadowlark Data Center West (Closed)
    "NVNV106758167": None,  # Monarch Data Center (Copia)
    "NVNV106778200": None,  # On The Mark DC
    "NVNV106717444": None,  # Silver Springs North
    "NVNV106717439": None,  # Silver Springs South
    "NVNV106717442": None,  # Silver Springs West
    "NVNV106360814": "skylar",  # Skylar Opportunities Data Center & Bess
    "NVNV105844791": "townsite",  # TS2 Solar Project (Townsite Data Center amendment)
    "NVNV106836647": "sandy",  # Sandy Valley Mining Energy & Compute
    "NVNV106760478": "copia",  # unnamed Copia Digital
    "NVNV106392400": "copia",  # unnamed Copia GDC
    "NVNV106392468": "copia",  # unnamed Copia GDC
    # OR
    "OROR106761793": None,  # Charleston Data Center and BESS (Copia)
    "OROR106695593": "copia",  # unnamed Copia GDC (Closed)
    # UT
    "UTUT106784007": None,  # Green River Gigasite (Closed)
    "UTUT106801248": None,  # Project Beehive
    # WY
    "WYWY106759247": None,  # Jacqueline Data Center Project (Closed)
}

FOOTNOTES = {
    "copia": "Unnamed Copia Digital / Copia GDC parcel. Copia files data centers, but BLM hasn't named the case, so its purpose is unconfirmed.",
    "sandy": "Sandy Valley Mining Energy & Compute LLC. Filed as an access road; it's the only case for what may be a compute or crypto-mining site.",
    "townsite": "TS2 Solar Project, amended for the Townsite Data Center. MLRS lists it as Authorized, but a federal appeals board revoked the approval on Oct. 15, 2026.",
    "skylar": "Skylar's Horizon Project and Data Center & BESS cases appear to be the same Las Vegas site; both are counted as filed.",
}
FOOTNOTE_ORDER = ["copia", "sandy", "townsite", "skylar"]
STATUSES = ["Pending", "Authorized", "Interim"]


SHORT_NAMES = {
    "NVNV106836647": "Sandy Valley Mining Energy & Compute",
    "NVNV105844791": "Townsite Data Center (TS2 Solar amendment)",
    "UTUT106801248": "Project Beehive SMR/Data Center",
    "UTUT106784007": "Green River Gigasite SMR/Data Center",
    "IDID106743948": "Rhea Data (unnamed, 1 ac)",
}


def label(row):
    if row["case_number"] in SHORT_NAMES:
        return SHORT_NAMES[row["case_number"]]
    name = (row["geographic_name"] or "").strip()
    if name:
        return name
    owner = row["business_account_name"].split(",")[0]
    return f"Unnamed {owner} parcel ({float(row['acres'] or 0):,.0f} ac)"


def main():
    rows = list(csv.DictReader(open(HERE / "data_center_row_cases.csv")))
    by_num = {r["case_number"]: r for r in rows}
    missing = set(DATA_CENTER_CASES) - set(by_num)
    if missing:
        raise SystemExit(f"Cases not in CSV: {sorted(missing)}")

    states = defaultdict(lambda: {"n": 0, "acres": 0.0, "no_acres": 0,
                                  "status": defaultdict(int), "cases": []})
    closed = []
    for num, note in DATA_CENTER_CASES.items():
        r = by_num[num]
        if r["disposition"] == "Closed":
            closed.append(r)
            continue
        s = states[r["geo_state"]]
        s["n"] += 1
        s["status"][r["disposition"]] += 1
        acres = float(r["acres"] or 0)
        s["acres"] += acres
        if acres == 0:
            s["no_acres"] += 1
        mark = f"[^{FOOTNOTE_ORDER.index(note) + 1}]" if note else ""
        s["cases"].append(f"{label(r)}{mark}")

    out = ["# Active data center applications on BLM land, by state", "",
           "Source: `data_center_row_cases.csv` (BLM MLRS, refresh of 2026-12-15). "
           "Site-level data center applications only, Closed cases dropped. "
           "Supporting infrastructure, geotech sub-cases and solar-only filings are left out.", "",
           "| State | Applications | Pending | Authorized | Interim | Recorded acres | Cases |",
           "|---|---:|---:|---:|---:|---:|---|"]
    tot = {"n": 0, "acres": 0.0, "no_acres": 0, **{k: 0 for k in STATUSES}}
    for st in sorted(states):
        s = states[st]
        ac = f"{s['acres']:,.0f}" + (f" ({s['no_acres']} unrecorded)" if s["no_acres"] else "")
        out.append(f"| {st} | {s['n']} | " + " | ".join(str(s['status'][k]) for k in STATUSES)
                   + f" | {ac} | {'; '.join(sorted(s['cases']))} |")
        tot["n"] += s["n"]; tot["acres"] += s["acres"]; tot["no_acres"] += s["no_acres"]
        for k in STATUSES:
            tot[k] += s["status"][k]
    out.append(f"| **Total** | **{tot['n']}** | " + " | ".join(f"**{tot[k]}**" for k in STATUSES)
               + f" | **{tot['acres']:,.0f}** ({tot['no_acres']} unrecorded) | |")
    out += ["", "Wyoming has no active site applications (Jacqueline was withdrawn); "
            "its remaining active cases are Prometheus Hyperscale infrastructure.",
            "",
            "Utah's 0 recorded acres is a gap in MLRS, not the project's size: "
            "NPR reported Project Beehive at more than 9,000 acres.", ""]
    out.append("Left out as Closed: " + "; ".join(
        f"{label(r)} ({r['geo_state']})" for r in sorted(closed, key=lambda r: r["geo_state"])) + ".")
    out.append("")
    for i, k in enumerate(FOOTNOTE_ORDER, 1):
        out.append(f"[^{i}]: {FOOTNOTES[k]}")
    text = "\n".join(out) + "\n"
    (HERE / "DC_APPLICATIONS_BY_STATE.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
