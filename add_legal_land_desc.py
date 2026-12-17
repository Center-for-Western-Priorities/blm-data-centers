"""
Fallback/supplement to add_geometry.py.

Queries BLM's sibling `Case_Lands` ArcGIS REST service (derived from the
LR2000 Case Recordation Database's Legal Land Descriptions, geocoded via
PLSS - i.e. Meridian/Township/Range/Section "MTRS"), keyed by CSE_NR:

  https://nlsdbpubgis.blm.gov/arcgis/rest/services/Case_Lands/MapServer/0

This is a different dataset than Rights_of_Way_Case_Disp (the one
add_geometry.py uses) and sometimes has records - including mapped
PLSS polygon geometry - for cases where the ROW case-disposition
layer's own Shape is null.

For every row in data_center_row_cases.csv:
  - adds a `legal_land_description` column: semicolon-joined MTRS
    strings from CSE_LND_META (e.g. "AZ 14 0020S 0100W 032 Z W2NW,W2SW"
    = AZ, Meridian 14, T2S, R10W, Sec 32, aliquot W2NW+W2SW; township
    and range are three digits plus a trailing fractional digit), when
    Case_Lands has any record for that case - independent of whether
    geometry was recoverable.
  - for rows that are STILL missing centroid/polygon_wkt after
    add_geometry.py, tries to recover geometry by unioning all of that
    case's Case_Lands parcel-part rings and recomputing the centroid.

If Case_Lands fails for a case (HTTP error, dropped connection, a non-JSON
body, or an ArcGIS {"error": ...} body, which comes back as HTTP 200) after
retries, that case keeps its previous legal_land_description and, if
add_geometry.py blanked it, its last-known Case_Lands geometry from
data_center_row_cases.csv.bak. If several cases in a row fail, the
service is treated as down and the remaining cases keep their previous
values without being queried. A WARNING at the end lists every such case;
re-run once the service is back. Only a real "no records" answer
(an empty features list) blanks a description.

Run add_geometry.py first, and run restore_manual_geometry.py after this
script - it reapplies any one-off manual geometry recoveries that neither
this script nor add_geometry.py can reproduce, since both overwrite the
CSV/geojson wholesale on every run.
"""
import csv
import json
import os
import shutil
import time

import requests

CL_URL = "https://nlsdbpubgis.blm.gov/arcgis/rest/services/Case_Lands/MapServer/0/query"
CSV_PATH = "data_center_row_cases.csv"
GEOJSON_PATH = "data_center_row_cases.geojson"
PREVIOUS_CSV_PATH = CSV_PATH + ".bak"  # written by add_geometry.py before it overwrites

# reuse the same centroid math as add_geometry.py
from add_geometry import polygon_centroid, rings_to_geojson_geometry, rings_to_wkt
from restore_manual_geometry import wkt_to_rings


MAX_ATTEMPTS = 4
RETRY_DELAYS = (5, 15, 30)  # seconds to wait after attempts 1, 2, 3
# If this many cases in a row fail, assume the service is down and stop
# querying, keeping the previous values for every remaining case.
MAX_CONSECUTIVE_FAILURES = 3
_sleep = time.sleep  # swapped out in tests


class CaseLandsUnavailable(Exception):
    """Case_Lands didn't give a usable answer for a case after every retry."""


def fetch_case_lands(case_number):
    """Return the Case_Lands features for a case ([] means no records).

    Raises CaseLandsUnavailable when the service fails. An ArcGIS error
    body ({"error": ...}, which arrives with HTTP 200), a non-JSON body, or
    a JSON body with no "features" key is a failure, not "no records":
    treating those as empty is what blanked real legal land descriptions
    during the 2026-12-15 outage.
    """
    params = {
        "where": f"CSE_NR='{case_number}'",
        "outFields": "CSE_LND_META,QLTY",
        "returnGeometry": "true",
        "outSR": "4326",
        "f": "json",
    }
    # Case_Lands is sometimes very slow (30s+ per query), so use a long
    # timeout and retry rather than dying mid-run.
    last_error = None
    for attempt in range(MAX_ATTEMPTS):
        try:
            resp = requests.post(CL_URL, data=params, timeout=120)
            resp.raise_for_status()
            body = resp.json()
            if not isinstance(body, dict):
                raise ValueError(f"unexpected response: {str(body)[:100]}")
            if "error" in body:
                raise ValueError(f"ArcGIS error: {str(body['error'])[:150]}")
            if "features" not in body:
                raise ValueError(f"no 'features' key in response: {str(body)[:100]}")
            return body["features"] or []
        except (requests.exceptions.RequestException, ValueError) as e:
            # requests' JSONDecodeError is both of these
            last_error = e
            if attempt < MAX_ATTEMPTS - 1:
                _sleep(RETRY_DELAYS[min(attempt, len(RETRY_DELAYS) - 1)])
    raise CaseLandsUnavailable(f"{case_number}: {last_error}")


def main():
    with open(CSV_PATH, newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        rows = list(reader)

    shutil.copy(CSV_PATH, CSV_PATH + ".bak2")

    if "legal_land_description" not in fieldnames:
        fieldnames = fieldnames + ["legal_land_description"]

    with open(GEOJSON_PATH) as f:
        geojson = json.load(f)
    features_by_case = {
        feat["properties"]["case_number"]: feat for feat in geojson["features"]
    }

    recovered = []
    lld_found = []
    failed = []  # cases whose previous values were kept because Case_Lands failed
    kept_geometry = []  # of those, cases whose last-known geometry was put back
    consecutive_failures = 0
    # add_geometry.py's pre-run snapshot: the last-known geometry, used
    # only for cases Case_Lands fails on this run.
    previous_rows = {}
    if os.path.exists(PREVIOUS_CSV_PATH):
        with open(PREVIOUS_CSV_PATH, newline="") as f:
            previous_rows = {r["case_number"]: r for r in csv.DictReader(f)}
    service_down = False

    def keep_previous(row):
        """Case_Lands failed for this row: keep its legal_land_description
        (add_geometry.py carries it over) and put back any geometry that
        Case_Lands had supplied last time, since add_geometry.py blanks
        geometry for every case without a ROW-layer Shape."""
        failed.append(row["case_number"])
        if row.get("polygon_wkt"):
            return
        prev = previous_rows.get(row["case_number"])
        if not prev or not prev.get("polygon_wkt"):
            return
        for col in ("centroid_lat", "centroid_lon", "polygon_wkt"):
            row[col] = prev.get(col, "")
        geojson["features"].append({
            "type": "Feature",
            "geometry": rings_to_geojson_geometry(wkt_to_rings(row["polygon_wkt"])),
            "properties": {k: v for k, v in row.items() if k != "polygon_wkt"},
        })
        kept_geometry.append(row["case_number"])

    for row in rows:
        case_number = row["case_number"]
        # On failure, keep the row's previous values instead of blanking it.
        if service_down:
            keep_previous(row)
            continue
        try:
            feats = fetch_case_lands(case_number)
        except CaseLandsUnavailable as e:
            print(f"  WARNING: Case_Lands failed, keeping previous values for {e}")
            keep_previous(row)
            consecutive_failures += 1
            if consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                service_down = True
                print(f"  WARNING: {consecutive_failures} cases failed in a row; "
                      "Case_Lands looks down, so not querying the remaining cases")
            continue
        consecutive_failures = 0
        if not feats:
            row["legal_land_description"] = ""
            continue

        lld_strings = sorted({
            feat["attributes"].get("CSE_LND_META") or ""
            for feat in feats
            if feat["attributes"].get("CSE_LND_META")
        })
        row["legal_land_description"] = "; ".join(lld_strings)
        lld_found.append(case_number)

        already_has_geometry = bool(row.get("polygon_wkt"))
        if already_has_geometry:
            continue

        all_rings = []
        for feat in feats:
            geom = feat.get("geometry")
            if geom and geom.get("rings"):
                all_rings.extend(geom["rings"])

        if not all_rings:
            continue

        lat, lon = polygon_centroid(all_rings)
        row["centroid_lat"] = f"{lat:.6f}" if lat is not None else ""
        row["centroid_lon"] = f"{lon:.6f}" if lon is not None else ""
        row["polygon_wkt"] = rings_to_wkt(all_rings)
        recovered.append(case_number)

        geojson["features"].append({
            "type": "Feature",
            "geometry": rings_to_geojson_geometry(all_rings),
            "properties": {k: v for k, v in row.items() if k != "polygon_wkt"},
        })

        print(f"  recovered geometry for {case_number} ({row.get('geographic_name') or 'unnamed'}) "
              f"via Case_Lands -> ({lat:.5f}, {lon:.5f})")

    with open(CSV_PATH, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    with open(GEOJSON_PATH, "w") as f:
        json.dump(geojson, f, indent=2)

    print(f"\nlegal_land_description found for {len(lld_found)}/{len(rows)} cases")
    print(f"Recovered geometry for {len(recovered)} previously-missing cases: {recovered}")
    print(f"Updated {CSV_PATH} (2nd backup at {CSV_PATH}.bak2) and {GEOJSON_PATH}")
    if failed:
        print(f"\nWARNING: Case_Lands failed for {len(failed)}/{len(rows)} cases; their previous "
              f"legal_land_description and geometry were kept unchanged: {failed}")
        if kept_geometry:
            print(f"Put back last-known Case_Lands geometry (from {PREVIOUS_CSV_PATH}) for: "
                  f"{kept_geometry}")
        print("Re-run this script (then restore_manual_geometry.py and build_map_data.py) "
              "once Case_Lands is back to refresh them.")
    return failed


if __name__ == "__main__":
    main()
