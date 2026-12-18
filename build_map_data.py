"""
Final pipeline step: embed the refreshed geojson (plus the not-yet-mapped
CSV rows, as `unmapped`) into map.html's `const DATA = ...;` line and copy
the result to site/index.html.

Run order: add_geometry.py -> add_legal_land_desc.py ->
restore_manual_geometry.py -> build_map_data.py

Cases listed in case_segments.json are drawn as a hand-derived segment
(shape and acreage) instead of their whole BLM case.

Then deploys site/ to the linked Netlify site (production). Pass --no-deploy
to skip that and only rebuild locally.
"""
import csv
import datetime
import json
import re
import os
import shutil
import subprocess
import sys

G = json.load(open("data_center_row_cases.geojson"))
cols = [c for c in G["features"][0]["properties"].keys()]
by_case = {r["case_number"]: r for r in csv.DictReader(open("data_center_row_cases.csv"))}
geom_by_case = {f["properties"]["case_number"]: f for f in G["features"]}
# Mapped segments of larger cases (see case_segments.json): only the part of the
# case tied to a data center is drawn, with a hand-derived shape and acreage.
# The case's own BLM geometry, if any, is dropped from the map in its favor.
segments = json.load(open("case_segments.json"))
seg_features = []
for case, s in segments.items():
    assert case in by_case, case
    src = geom_by_case[s["geometry_from"]]
    props = {c: by_case[case].get(c, "") for c in cols}
    props.update(
        geo_state=s["geo_state"],
        acres=str(s["acres"]),
        centroid_lat=src["properties"]["centroid_lat"],
        centroid_lon=src["properties"]["centroid_lon"],
        segment={k: s[k] for k in ("segment_name", "description", "method", "source_name", "source_url", "source_date")}
              | {"case_acres": by_case[case]["acres"], "case_state": by_case[case]["geo_state"]},
    )
    seg_features.append({"type": "Feature", "geometry": src["geometry"], "properties": props})
G = dict(G, features=[f for f in G["features"] if f["properties"]["case_number"] not in segments] + seg_features)
mapped = {f["properties"]["case_number"] for f in G["features"]}
unmapped = [
    {c: r[c] for c in cols}
    for r in csv.DictReader(open("data_center_row_cases.csv"))
    if r["case_number"] not in mapped
]
# One-off hand-estimated locations for cases BLM has no geometry for (see
# estimated_locations.json). Kept out of the CSV/geojson so the pipeline
# scripts can't wipe them and nothing downstream mistakes them for BLM data.
est_src = json.load(open("estimated_locations.json"))
estimated = []
for case, e in est_src.items():
    assert case in by_case and case not in mapped, case
    estimated.append({**{c: by_case[case][c] for c in cols}, **e})
# Per-case notes drawn from outside reporting (see case_notes.json). They are
# shown in the case's popup alongside, never in place of, BLM's recorded data.
notes = json.load(open("case_notes.json"))
for case in notes:
    assert case in by_case, case
data = dict(G, unmapped=unmapped, estimated=estimated, notes=notes)
line = "const DATA = " + json.dumps(data, separators=(",", ":")) + ";"

html = open("map.html").read()
html, n = re.subn(r"^const DATA = .*;$", lambda m: line, html, flags=re.M)
assert n == 1
today = datetime.date.today()
html, n = re.subn(r'(<span id="lastUpdated">)[^<]*(</span>)', lambda m: f"{m[1]}{today:%B} {today.day}, {today.year}{m[2]}", html)
assert n == 1
open("map.html", "w").write(html)
shutil.copyfile("map.html", "site/index.html")
os.remove("blm-data-center-tracker.zip") if os.path.exists("blm-data-center-tracker.zip") else None
subprocess.run(["zip", "-rq", "blm-data-center-tracker.zip", "site", "-x", "*.DS_Store"], check=True)
print(f"map.html + site/index.html: {len(G['features'])} mapped ({len(seg_features)} as segments), {len(unmapped)} unmapped ({len(estimated)} with estimated location)")

if "--no-deploy" in sys.argv:
    print("Skipping Netlify deploy (--no-deploy).")
else:
    subprocess.run(["netlify", "deploy", "--prod", "--dir=site"], check=True)
