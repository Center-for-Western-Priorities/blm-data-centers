"""Tests for add_legal_land_desc.py when BLM's Case_Lands service fails.

During the 2026-12-15 outage Case_Lands answered with ArcGIS error bodies
(HTTP 200 + {"error": ...}), non-JSON bodies and dropped connections. The
script used to treat every one of those as "no records" and blanked real
legal land descriptions. A failure must now keep the previous values.
"""
import csv
import json
import os
import sys

import pytest
import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import add_legal_land_desc as lld  # noqa: E402

RING = [[-113.0, 33.0], [-113.0, 33.1], [-112.9, 33.1], [-112.9, 33.0], [-113.0, 33.0]]
WKT = "MULTIPOLYGON(((" + ", ".join(f"{x} {y}" for x, y in RING) + ")))"
GOOD_BODY = {"features": [{"attributes": {"CSE_LND_META": "AZ 14 0020N 0080W 007 A SE", "QLTY": "OK"},
                           "geometry": {"rings": [RING]}}]}


class FakeResponse:
    def __init__(self, body=None, status=200, text=None):
        self.body, self.status_code, self.text = body, status, text

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.exceptions.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        if self.text is not None:
            raise requests.exceptions.JSONDecodeError("Expecting value", self.text, 0)
        return self.body


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(lld, "_sleep", lambda s: None)


def fake_post(responses):
    """requests.post stand-in: pops the next response for the queried case."""
    calls = []

    def post(url, data, timeout):
        case = data["where"].split("'")[1]
        calls.append(case)
        r = responses[case].pop(0) if isinstance(responses[case], list) else responses[case]
        if isinstance(r, Exception):
            raise r
        return r
    return post, calls


@pytest.mark.parametrize("bad", [
    FakeResponse({"error": {"code": 500, "message": "Service not started."}}),
    FakeResponse(text="<html>Bad gateway</html>"),
    FakeResponse({"error": "x"}, status=502),
    FakeResponse({"something": "else"}),
    requests.exceptions.ConnectionError("Remote end closed connection"),
])
def test_failures_raise_after_retries(monkeypatch, bad):
    post, calls = fake_post({"C1": bad})
    monkeypatch.setattr(lld.requests, "post", post)
    with pytest.raises(lld.CaseLandsUnavailable):
        lld.fetch_case_lands("C1")
    assert len(calls) == lld.MAX_ATTEMPTS


def test_retry_then_success(monkeypatch):
    post, _ = fake_post({"C1": [FakeResponse(text="oops"), FakeResponse(GOOD_BODY)]})
    monkeypatch.setattr(lld.requests, "post", post)
    assert lld.fetch_case_lands("C1") == GOOD_BODY["features"]


def test_empty_features_is_no_records(monkeypatch):
    post, _ = fake_post({"C1": FakeResponse({"features": []})})
    monkeypatch.setattr(lld.requests, "post", post)
    assert lld.fetch_case_lands("C1") == []


FIELDS = ["case_number", "geographic_name", "centroid_lat", "centroid_lon", "polygon_wkt",
          "legal_land_description"]


def write_csv(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def row(case, lld_text="", wkt="", lat="", lon=""):
    return {"case_number": case, "geographic_name": case, "centroid_lat": lat,
            "centroid_lon": lon, "polygon_wkt": wkt, "legal_land_description": lld_text}


def run_main(tmp_path, monkeypatch, current, previous, responses):
    monkeypatch.chdir(tmp_path)
    write_csv(lld.CSV_PATH, current)
    write_csv(lld.PREVIOUS_CSV_PATH, previous)
    with open(lld.GEOJSON_PATH, "w") as f:
        json.dump({"type": "FeatureCollection", "features": []}, f)
    post, calls = fake_post(responses)
    monkeypatch.setattr(lld.requests, "post", post)
    failed = lld.main()
    with open(lld.CSV_PATH, newline="") as f:
        out = {r["case_number"]: r for r in csv.DictReader(f)}
    with open(lld.GEOJSON_PATH) as f:
        mapped = {feat["properties"]["case_number"] for feat in json.load(f)["features"]}
    return failed, out, mapped, calls


def test_failure_keeps_previous_description_and_geometry(tmp_path, monkeypatch):
    # B's map shape came only from Case_Lands, so add_geometry.py blanked it;
    # the .bak snapshot still has it.
    current = [row("A", "old A desc"), row("B", "old B desc"), row("C", "old C desc")]
    previous = [row("A", "old A desc"), row("B", "old B desc", WKT, "33.05", "-112.95"),
                row("C", "old C desc")]
    down = FakeResponse({"error": {"code": 500}})
    failed, out, mapped, _ = run_main(tmp_path, monkeypatch, current, previous, {
        "A": FakeResponse(GOOD_BODY), "B": down, "C": FakeResponse({"features": []})})

    assert failed == ["B"]
    assert out["A"]["legal_land_description"] == "AZ 14 0020N 0080W 007 A SE"
    assert out["B"]["legal_land_description"] == "old B desc"
    assert out["B"]["polygon_wkt"] == WKT and out["B"]["centroid_lat"] == "33.05"
    assert out["C"]["legal_land_description"] == ""  # real "no records" still blanks
    assert mapped == {"A", "B"}


def test_service_down_stops_querying(tmp_path, monkeypatch):
    cases = [f"C{i}" for i in range(6)]
    current = [row(c, f"old {c}") for c in cases]
    down = FakeResponse(text="not json")
    failed, out, _, calls = run_main(tmp_path, monkeypatch, current, current,
                                     {c: down for c in cases})

    assert failed == cases
    assert all(out[c]["legal_land_description"] == f"old {c}" for c in cases)
    # gives up after MAX_CONSECUTIVE_FAILURES cases instead of retrying all of them
    assert len(calls) == lld.MAX_CONSECUTIVE_FAILURES * lld.MAX_ATTEMPTS
