"""Tests for the discovery scripts: discovery_sources.py, site_scan.py, infra_watch.py.

No network: MLRS and FERC are replaced with fakes.
"""
import datetime as dt
import os
import sys

import pytest
import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import discovery_sources as ds  # noqa: E402
import infra_watch as iw  # noqa: E402
import site_scan as ss  # noqa: E402

APACHE = (32.0611, -109.8931)


def ms(y, m, d):
    return int(dt.datetime(y, m, d, tzinfo=dt.timezone.utc).timestamp() * 1000)


def feat(layer, cse, date, geom=None, **attrs):
    a = {"CSE_NR": cse, "CSE_DISP_DT": date, "CUST_NM_SEC": "", "CSE_NAME": "", "BLM_PROD": "",
         "CMMDTY": "", "RCRD_ACRS": 1.0}
    a.update(attrs)
    return {"layer": layer, "attributes": a, "geometry": geom}


def square(lat, lon, half_deg):
    return {"rings": [[[lon - half_deg, lat - half_deg], [lon - half_deg, lat + half_deg],
                       [lon + half_deg, lat + half_deg], [lon + half_deg, lat - half_deg],
                       [lon - half_deg, lat - half_deg]]]}


# ------------------------------------------------------------ geometry

def test_distance_zero_inside_polygon():
    assert ds.distance_mi(*APACHE, square(*APACHE, 0.01)) == 0


def test_distance_to_line_matches_haversine():
    lat, lon = APACHE
    line = {"paths": [[[lon - 0.5, lat + 0.2], [lon + 0.5, lat + 0.2]]]}  # 0.2 deg north
    assert ds.distance_mi(lat, lon, line) == pytest.approx(ds.haversine_mi(lat, lon, lat + 0.2, lon), rel=0.01)


def test_distance_none_without_geometry():
    assert ds.distance_mi(*APACHE, None) is None
    assert ds.distance_mi(*APACHE, {"rings": []}) is None


def test_bbox_covers_radius():
    xmin, ymin, xmax, ymax = ds.bbox_around(*APACHE, 25)
    assert ds.haversine_mi(APACHE[0], APACHE[1], ymax, APACHE[1]) == pytest.approx(25, rel=0.01)
    assert ds.haversine_mi(APACHE[0], APACHE[1], APACHE[0], xmax) == pytest.approx(25, rel=0.02)


# ------------------------------------------------------------ classification

@pytest.mark.parametrize("prod,cmmdty,name,expected", [
    ("ROADS FEDERAL LAND POLICY AND MANAGEMENT ACT", "NON-ENERGY FACILITIES", "", "road"),
    ("Oil and Gas Pipelines", "INTERSTATE ENERGY FACILITIES", "Desert Southwest", "gas/oil pipeline"),
    ("POWER TRANSMISSION FEDERAL LAND POLICY AND MANAGEMENT ACT", "OTHER ENERGY FACILITIES", "", "power line"),
    ("Solar Development Grant", "SOLAR ENERGY FACILITIES", "", "power plant"),
    ("WATER FACILITY FEDERAL LAND POLICY AND MANAGEMENT ACT", "NON-ENERGY FACILITIES", "", "water"),
    ("OTHER FEDERAL LAND POLICY AND MANAGEMENT ACT", "NON-ENERGY FACILITIES", "", "other"),
    ("OTHER FEDERAL LAND POLICY AND MANAGEMENT ACT", "OIL & GAS FACILITIES", "", "gas/oil pipeline"),
])
def test_classify(prod, cmmdty, name, expected):
    assert ds.classify(prod, cmmdty, name) == expected


# ------------------------------------------------------------ MLRS client

class FakeResp:
    def __init__(self, body, status=200):
        self.body, self.status_code = body, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.exceptions.HTTPError(str(self.status_code))

    def json(self):
        if isinstance(self.body, Exception):
            raise self.body
        return self.body


class FakeSession:
    def __init__(self, bodies):
        self.bodies, self.calls = list(bodies), []

    def post(self, url, data=None, json=None, headers=None, timeout=None):
        self.calls.append(data if data is not None else json)
        return FakeResp(self.bodies.pop(0))


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(ds.time, "sleep", lambda s: None)


def test_mlrs_query_follows_pagination():
    f = {"attributes": {"CSE_NR": "X"}}
    sess = FakeSession([{"features": [f, f], "exceededTransferLimit": True}, {"features": [f]}])
    out = ds.mlrs_query(1, session=sess)
    assert len(out) == 3
    assert [c["resultOffset"] for c in sess.calls] == [0, 2]


def test_mlrs_query_raises_on_arcgis_error_body():
    sess = FakeSession([{"error": {"code": 500, "message": "boom"}}] * 4)
    with pytest.raises(ds.SourceError):
        ds.mlrs_query(1, session=sess)


def test_mlrs_row_flattens():
    r = ds.mlrs_row(feat(1, "AZAZ1", ms(2026, 2, 11), CUST_NM_SEC="TRANSWESTERN PIPELINE CO LLC",
                         BLM_PROD="Oil and Gas Pipelines", RCRD_ACRS=12.5))
    assert r["status"] == "Pending" and r["date"] == dt.date(2026, 2, 11)
    assert r["category"] == "gas/oil pipeline" and r["acres"] == 12.5


# ------------------------------------------------------------ FERC client

def test_ferc_search_parses_hits_and_date_filter():
    body = {"totalHits": 1, "searchHits": [{"acesssionNumber": "20261130-5269", "filedDate": "11/30/2026",
                                            "docketNumbers": ["CP27-34-000"],
                                            "description": "Transwestern  submits\nan application"}]}
    sess = FakeSession([body])
    hits = ds.ferc_search('"Willcox"', start=dt.date(2026, 11, 1), end=dt.date(2026, 12, 1), session=sess)
    assert hits == [{"filed": dt.date(2026, 11, 30), "accession": "20261130-5269", "dockets": ["CP27-34-000"],
                     "description": "Transwestern submits an application",
                     "url": ds.FERC_FILELIST.format("20261130-5269")}]
    sent = sess.calls[0]
    assert sent["allDates"] is False
    assert sent["dateSearches"] == [{"dateType": "filed_date", "startDate": "2026-11-01", "endDate": "2026-12-01"}]


def test_ferc_search_accepts_docket_dicts():
    body = {"totalHits": 1, "searchHits": [{"acesssionNumber": "A", "filedDate": "01/29/2026",
                                            "docketNumbers": [{"docketNumber": "CP26-80-000"}], "description": ""}]}
    assert ds.ferc_search("x", session=FakeSession([body]))[0]["dockets"] == ["CP26-80-000"]


def test_ferc_search_raises_if_shape_changes():
    with pytest.raises(ds.SourceError):
        ds.ferc_search("x", session=FakeSession([{"unexpected": True}]))


# ------------------------------------------------------------ site_scan

def test_keep_case_dates():
    since, pending_since = dt.date(2024, 1, 1), dt.date(2015, 1, 1)
    row = lambda status, d: {"status": status, "date": d}  # noqa: E731
    assert ss.keep_case(row("Pending", dt.date(2019, 3, 19)), since, pending_since)
    assert not ss.keep_case(row("Pending", dt.date(1983, 7, 28)), since, pending_since)
    assert not ss.keep_case(row("Authorized", dt.date(2016, 8, 22)), since, pending_since)
    assert ss.keep_case(row("Closed", dt.date(2025, 8, 1)), since, pending_since)
    assert not ss.keep_case(row("Authorized", None), since, pending_since)


def test_scan_mlrs_filters_radius_mapped_and_dates():
    lat, lon = APACHE
    near = square(lat + 0.05, lon, 0.01)       # ~3 mi north
    far = square(lat + 1.0, lon, 0.01)         # ~68 mi north, inside a loose envelope
    feats = {
        0: [feat(0, "OLD", ms(2016, 8, 22), near)],
        1: [feat(1, "NEAR", ms(2026, 2, 11), near, BLM_PROD="Oil and Gas Pipelines"),
            feat(1, "FAR", ms(2026, 2, 11), far),
            feat(1, "MAPPED", ms(2026, 2, 11), near),
            feat(1, "NOGEOM", ms(2026, 2, 11), None)],
        2: [], 3: [],
    }
    rows = ss.scan_mlrs({"lat": lat, "lon": lon}, 25, dt.date(2024, 1, 1), {"MAPPED"},
                        query=lambda layer, where, envelope, geometry: feats[layer])
    assert [r["case_number"] for r in rows] == ["NEAR"]
    assert 2.5 < rows[0]["distance_mi"] < 3.5


def test_load_mapped_sites_clusters_nearby_cases(tmp_path):
    p = tmp_path / "cases.csv"
    p.write_text("case_number,geographic_name,business_account_name,centroid_lat,centroid_lon\n"
                 "A,Alpha,,33.0,-113.0\nB,Beta,,33.01,-113.0\nC,Gamma,,36.0,-115.0\nD,,,,\n")
    sites = ss.load_mapped_sites(str(p), estimated=None)
    assert len(sites) == 2
    assert sites[0]["notes"] == "mapped: A, B"


def test_load_extra_sites(tmp_path):
    p = tmp_path / "sites.csv"
    p.write_text("name,lat,lon,radius_mi,ferc_terms,ferc_exclude,notes\n"
                 "Apache,32.06,-109.89,30,SpaceX;Willcox,LNG,note\n#skip,0,0,,,,\n")
    [s] = ss.load_extra_sites(str(p))
    assert s["radius_mi"] == 30 and s["ferc_terms"] == ["SpaceX", "Willcox"] and s["ferc_exclude"] == ["LNG"]


def test_ferc_relevant_and_grouping():
    h1 = {"dockets": ["CP27-34-000"], "description": "Transwestern application", "filed": dt.date(2026, 11, 30)}
    h2 = {"dockets": ["CP26-532-000"], "description": "Rio Grande LNG response", "filed": dt.date(2026, 12, 17)}
    h3 = {"dockets": ["RP27-194-000"], "description": "EPNG tariff", "filed": dt.date(2026, 11, 25)}
    h4 = {"dockets": ["CP27-34-000"], "description": "Benson comment", "filed": dt.date(2026, 12, 7)}
    assert ss.ferc_relevant(h1, ("CP", "PF"), ["LNG"])
    assert not ss.ferc_relevant(h2, ("CP", "PF"), ["LNG"])
    assert not ss.ferc_relevant(h3, ("CP", "PF"), [])
    assert ss.ferc_relevant(h3, (), [])
    groups = ss.group_by_docket([h1, h4, h3])
    assert [g[0] for g in groups] == ["CP27-34", "RP27-194"]
    assert groups[0][1][0] is h4  # newest first


# ------------------------------------------------------------ infra_watch

def row(applicant="", category="other", acres=1.0, commodity=""):
    return {"applicant": applicant, "category": category, "acres": acres, "commodity": commodity}


def test_mlrs_reason():
    assert iw.mlrs_reason(row("TRANSWESTERN PIPELINE CO LLC", "gas/oil pipeline"), 20) == "applicant: transwestern"
    assert iw.mlrs_reason(row("TUCSON ELECTRIC POWER", "telecom"), 20) is None
    assert iw.mlrs_reason(row("JOHN WILLIAMS", "road"), 20) is None
    assert iw.mlrs_reason(row("EAGL LLC", "power line", 105.0), 20) == "power line ≥ 20 ac"
    assert iw.mlrs_reason(row("SMALL CO", "gas/oil pipeline", 3.0), 20) is None
    assert iw.mlrs_reason(row("X", "other", 1, "INTERSTATE ENERGY FACILITIES"), 20) == "interstate energy facility"


def test_ferc_watch_filters_and_marks_west():
    pipe = [
        {"accession": "1", "dockets": ["CP27-37-000"], "filed": dt.date(2026, 12, 3),
         "description": "Double E Pipeline Prior Notice in Eddy County, New Mexico"},
        {"accession": "2", "dockets": ["CP27-35-000"], "filed": dt.date(2026, 12, 1),
         "description": "Enable Gas Transmission Prior Notice in Arkansas"},
        {"accession": "3", "dockets": ["RP27-1-000"], "filed": dt.date(2026, 12, 1),
         "description": "Transwestern tariff, New Mexico"},
    ]
    dc = [
        {"accession": "4", "dockets": ["PF26-15-000"], "filed": dt.date(2026, 12, 14),
         "description": "Comments of Sierra Club - Idaho Chapter on Silver Spur"},
        {"accession": "5", "dockets": ["PF26-15-000"], "filed": dt.date(2026, 12, 14),
         "description": "Comment of karen klitz"},
        {"accession": "6", "dockets": ["CP26-20-000"], "filed": dt.date(2026, 12, 3),
         "description": "Columbia Gas Transmission plan"},
    ]

    def search(q, start, end, full_text, max_hits):
        return [dict(h) for h in (dc if "data center" in q else pipe)]

    pipeline, datacenter = iw.ferc_watch(["NM", "ID"], dt.date(2026, 11, 1), dt.date(2026, 12, 18), search=search)
    assert [h["accession"] for h in pipeline] == ["1"]
    west = {h["accession"]: h["west"] for h in datacenter}
    assert west == {"4": True, "5": True, "6": False}


def test_state_roundtrip(tmp_path):
    p = str(tmp_path / "w" / "state.json")
    assert iw.load_state(p)["last_run"] is None
    iw.save_state({"last_run": "2026-12-18", "mlrs_seen": {"a"}, "ferc_seen": {"b"}}, p)
    s = iw.load_state(p)
    assert s == {"last_run": "2026-12-18", "mlrs_seen": {"a"}, "ferc_seen": {"b"}}


def test_ferc_search_retries_empty_answer():
    empty = {"totalHits": 0, "searchHits": []}
    full = {"totalHits": 1, "searchHits": [{"acesssionNumber": "A", "filedDate": "12/01/2026",
                                            "docketNumbers": ["CP27-34-000"], "description": "x"}]}
    sess = FakeSession([empty, full])
    assert [h["accession"] for h in ds.ferc_search("x", session=sess)] == ["A"]
    assert len(sess.calls) == 2


def test_ferc_search_accepts_genuinely_empty():
    empty = {"totalHits": 0, "searchHits": []}
    sess = FakeSession([empty, empty, empty])
    assert ds.ferc_search("x", session=sess) == []
    assert len(sess.calls) == 3


def test_ferc_search_pages_count_from_one():
    def page(accs):
        return {"totalHits": 250, "searchHits": [{"acesssionNumber": a, "filedDate": "12/01/2026",
                                                  "docketNumbers": [], "description": ""} for a in accs]}
    p1 = [f"A{i}" for i in range(100)]
    p2 = ["A99"] + [f"B{i}" for i in range(99)]  # eLibrary sometimes repeats an item across pages
    p3 = [f"C{i}" for i in range(10)]
    sess = FakeSession([page(p1), page(p2), page(p3)])
    hits = ds.ferc_search("x", max_hits=500, session=sess)
    assert [c["curPage"] for c in sess.calls] == [1, 2, 3]
    assert [h["accession"] for h in hits] == p1 + p2[1:] + p3
