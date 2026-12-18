"""Shared clients for the discovery scripts (site_scan.py, infra_watch.py).

Two sources:
  * BLM MLRS rights-of-way (same ArcGIS service as the map pipeline).
  * FERC eLibrary's JSON search endpoint. It is what elibrary.ferc.gov's own
    search page calls. It is undocumented, so if FERC changes it these calls
    fail loudly rather than returning "no results".

Research output goes in discovery/, which is gitignored.
"""
import datetime as dt
import math
import os
import time

import requests
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Point, Polygon

HERE = os.path.dirname(os.path.abspath(__file__))
DISCOVERY_DIR = os.path.join(HERE, "discovery")

MLRS_BASE = ("https://nlsdbpubgis.blm.gov/arcgis/rest/services/Land_Use_Authorizations/"
             "Rights_of_Way_Case_Disp/MapServer")
LAYERS = {0: "Authorized", 1: "Pending", 2: "Interim", 3: "Closed"}
MLRS_FIELDS = ("CSE_NR,CSE_NAME,CUST_NM_SEC,CSE_DISP,CSE_DISP_DT,CSE_DISP_ACTION,BLM_PROD,CMMDTY,"
               "RCRD_ACRS,CSE_WIDTH,CSE_LGTH,CSE_JURIS_DESC,GEO_STATE")
MLRS_PAGE = 1000

FERC_SEARCH = "https://elibrary.ferc.gov/eLibraryWebAPI/api/Search/AdvancedSearch"
FERC_FILELIST = "https://elibrary.ferc.gov/eLibrary/filelist?accession_num={}"
UA = {"User-Agent": "Mozilla/5.0 (data-center-discovery research script)"}

MI_PER_DEG_LAT = 69.0


class SourceError(RuntimeError):
    """A source answered with an error, or with something that isn't data."""


# ---------------------------------------------------------------- geometry

def haversine_mi(lat1, lon1, lat2, lon2):
    r = 3958.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def bbox_around(lat, lon, radius_mi):
    """(xmin, ymin, xmax, ymax) in degrees covering a circle of radius_mi."""
    dlat = radius_mi / MI_PER_DEG_LAT
    dlon = radius_mi / (MI_PER_DEG_LAT * math.cos(math.radians(lat)))
    return (lon - dlon, lat - dlat, lon + dlon, lat + dlat)


def _to_miles(lat0, lon0):
    kx = MI_PER_DEG_LAT * math.cos(math.radians(lat0))

    def f(pt):
        x, y = pt[0], pt[1]
        return ((x - lon0) * kx, (y - lat0) * MI_PER_DEG_LAT)
    return f


def esri_to_shape(geom, lat0, lon0):
    """Esri JSON geometry (WGS84) -> shapely shape in local miles around (lat0, lon0)."""
    if not geom:
        return None
    f = _to_miles(lat0, lon0)
    if "rings" in geom:
        polys = [Polygon([f(p) for p in ring]) for ring in geom["rings"] if len(ring) >= 4]
        polys = [p if p.is_valid else p.buffer(0) for p in polys]
        return MultiPolygon([g for p in polys for g in getattr(p, "geoms", [p])]) if polys else None
    if "paths" in geom:
        lines = [LineString([f(p) for p in path]) for path in geom["paths"] if len(path) >= 2]
        return MultiLineString(lines) if lines else None
    if "x" in geom and "y" in geom:
        return Point(f((geom["x"], geom["y"])))
    return None


def distance_mi(lat, lon, geom):
    """Shortest distance in miles from (lat, lon) to an Esri geometry; 0 if inside. None if no geometry."""
    shape = esri_to_shape(geom, lat, lon)
    if shape is None or shape.is_empty:
        return None
    return round(shape.distance(Point(0, 0)), 2)


# ---------------------------------------------------------------- MLRS

CATEGORY_RULES = [
    ("gas/oil pipeline", ("PIPELINE", "OIL & GAS", "OIL AND GAS", "INTERSTATE ENERGY", "COMPRESSOR")),
    ("power line", ("TRANSMISSION", "POWER LINE", "SUBSTATION", "DISTRIBUTION LINE")),
    ("power plant", ("SOLAR", "WIND", "GEOTHERMAL", "POWER FACILIT", "GENERATING", "ENERGY FACILIT",
                     "POWER TRANSMISSION")),
    ("water", ("WATER", "WELL", "IRRIGATION", "RESERVOIR", "DITCH")),
    ("telecom", ("FIBER", "TELEPHONE", "COMMUNICATION")),
    ("road", ("ROAD", "HIGHWAY")),
]
CATEGORY_ORDER = [c for c, _ in CATEGORY_RULES] + ["other"]


def classify(blm_prod, cmmdty, name=""):
    """Rough category from the BLM product and case name, falling back to the commodity.

    The product ("ROADS FEDERAL LAND POLICY...") is more specific than the commodity
    ("NON-ENERGY FACILITIES"), so it is tried first.
    """
    for text in (" ".join(s or "" for s in (blm_prod, name)), cmmdty or ""):
        text = text.upper().replace("NON-ENERGY", "")
        for cat, keys in CATEGORY_RULES:
            if any(k in text for k in keys):
                return cat
    return "other"


def epoch_ms_to_date(ms):
    if ms in (None, ""):
        return None
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).date()


def _post_json(url, data=None, json_body=None, retries=4, timeout=90, session=requests):
    last = None
    for attempt in range(retries):
        try:
            if json_body is not None:
                resp = session.post(url, json=json_body, headers=UA, timeout=timeout)
            else:
                resp = session.post(url, data=data, headers=UA, timeout=timeout)
            resp.raise_for_status()
            body = resp.json()
            if isinstance(body, dict) and "error" in body:
                raise SourceError(f"{url}: {body['error']}")
            return body
        except (requests.exceptions.RequestException, ValueError, SourceError) as e:
            last = e
            time.sleep(2 * (attempt + 1))
    raise SourceError(f"{url} failed after {retries} tries: {last}")


def mlrs_query(layer, where="1=1", envelope=None, geometry=False, session=requests):
    """All features from one MLRS layer matching where (and envelope), following pagination.

    Returns a list of {"layer", "attributes", "geometry"} dicts. Raises SourceError on any
    failure instead of returning a partial or empty list.
    """
    out, offset = [], 0
    while True:
        params = {"where": where, "outFields": MLRS_FIELDS, "f": "json",
                  "returnGeometry": "true" if geometry else "false",
                  "resultOffset": offset, "resultRecordCount": MLRS_PAGE, "orderByFields": "OBJECTID"}
        if geometry:
            params.update({"outSR": "4326", "maxAllowableOffset": "0.0005"})
        if envelope:
            params.update({"geometry": ",".join(f"{v:.6f}" for v in envelope),
                           "geometryType": "esriGeometryEnvelope", "inSR": "4326",
                           "spatialRel": "esriSpatialRelIntersects"})
        body = _post_json(f"{MLRS_BASE}/{layer}/query", data=params, session=session)
        if "features" not in body:
            raise SourceError(f"MLRS layer {layer}: no 'features' in response")
        feats = body["features"]
        out += [{"layer": layer, "attributes": f["attributes"], "geometry": f.get("geometry")} for f in feats]
        if not body.get("exceededTransferLimit") or not feats:
            return out
        offset += len(feats)


def mlrs_row(feature):
    """Flatten an MLRS feature into the fields the reports use."""
    a = feature["attributes"]
    return {
        "case_number": a.get("CSE_NR"),
        "status": LAYERS[feature["layer"]],
        "date": epoch_ms_to_date(a.get("CSE_DISP_DT")),
        "action": a.get("CSE_DISP_ACTION") or "",
        "applicant": a.get("CUST_NM_SEC") or "",
        "name": a.get("CSE_NAME") or "",
        "product": a.get("BLM_PROD") or "",
        "commodity": a.get("CMMDTY") or "",
        "acres": a.get("RCRD_ACRS"),
        "width": a.get("CSE_WIDTH") or "",
        "length": a.get("CSE_LGTH") or "",
        "office": a.get("CSE_JURIS_DESC") or "",
        "state": a.get("GEO_STATE") or "",
        "category": classify(a.get("BLM_PROD"), a.get("CMMDTY"), a.get("CSE_NAME")),
    }


# ---------------------------------------------------------------- FERC

def parse_ferc_date(s):
    """eLibrary dates come as MM/DD/YYYY."""
    if not s:
        return None
    return dt.datetime.strptime(s.strip()[:10], "%m/%d/%Y").date()


def ferc_search(text, start=None, end=None, docket=None, full_text=True, max_hits=200, empty_retries=2,
                session=requests):
    """Search eLibrary. Dates are datetime.date; docket like 'CP27-34' or 'CP27-34-000'.

    Returns a list of dicts: filed (date), accession, dockets, description, url.
    """
    # curPage counts from 1; eLibrary reads 0 as 1, so starting at 0 repeats the first page.
    hits, seen, page, per = [], set(), 1, min(100, max_hits)
    while len(hits) < max_hits:
        body = {"searchText": text or "*", "searchFullText": bool(full_text), "searchDescription": True,
                "dateSearches": [], "availability": None, "affiliations": [], "categories": [],
                "libraries": [], "accessionNumber": None, "eFiling": False,
                "docketSearches": [], "resultsPerPage": per, "curPage": page, "classTypes": [],
                "sortBy": "", "groupBy": "NONE", "idolResultID": "", "allDates": True}
        if start or end:
            body["allDates"] = False
            body["dateSearches"] = [{"dateType": "filed_date",
                                     "startDate": (start or dt.date(1900, 1, 1)).isoformat(),
                                     "endDate": (end or dt.date.today()).isoformat()}]
        if docket:
            body["docketSearches"] = [{"docketNumber": docket, "subDocketNumbers": []}]
        data = _post_json(FERC_SEARCH, json_body=body, session=session)
        # eLibrary now and then answers a query with zero hits that returns dozens a
        # moment later (seen 2026-12-18). Ask again before believing an empty answer.
        for _ in range(empty_retries if page == 1 else 0):
            if not isinstance(data, dict) or data.get("totalHits", 1) != 0:
                break
            time.sleep(2)
            data = _post_json(FERC_SEARCH, json_body=body, session=session)
        if not isinstance(data, dict) or "totalHits" not in data:
            raise SourceError("FERC eLibrary: unexpected response shape (endpoint may have changed)")
        batch = data.get("searchHits") or []
        for h in batch:
            acc = h.get("acesssionNumber") or h.get("accessionNumber")  # sic: FERC's spelling
            if acc and acc in seen:
                continue
            seen.add(acc)
            dockets = [d.get("docketNumber") if isinstance(d, dict) else d
                       for d in (h.get("docketNumbers") or [])]
            hits.append({"filed": parse_ferc_date(h.get("filedDate")), "accession": acc,
                         "dockets": [d for d in dockets if d],
                         "description": " ".join((h.get("description") or "").split()),
                         "url": FERC_FILELIST.format(acc) if acc else ""})
        if len(batch) < per:
            break
        page += 1
    return hits[:max_hits]
