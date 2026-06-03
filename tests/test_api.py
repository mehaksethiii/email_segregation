"""
Integration tests for the FastAPI endpoints.
Run with:  pytest tests/test_api.py -v
Requires the app to be importable (no server needed — uses TestClient).
"""

import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


# ---------------------------------------------------------------------------
# Fixtures — sample email bodies
# ---------------------------------------------------------------------------

TONNAGE_BODY = """
OUR DIRECT OWS OPEN AS FOLLOWS
MV SHENG AN HAI DWT 56564 OPEN XIAMEN, CHINA O/A 2ND JUNE 2026
MV FENG HUI HAI DWT 63260 OPEN GUANGZHOU, CHINA O/A 6TH JUNE 2026
PRIME MARITIME INC - PIRAEUS
"""

VC_BODY = """
PLEASE OFFER FIRM FOR FOLL FULY FIRM CARGO
15,000 - 20,000 MTS 10PCT MOLOCHOPT
LOAD PORT : KOH SI CHANG , THAILAND
DISCHARGE PORT: KANDLA + CHENNAI
LAYCAN: MID JULY 2026
COM : 3.75 PCT TTL
"""

TC_BODY = """
ACC DAI AN OCEAN SHIPPING COMPANY LIMITED
DELIVERY TM VANCOUVER
LC 10-17 JUNE
1 TCT WITH GRAINS
REDELIVERY CHITTAGONG
DURATION ABT 30 DAYS WOG
3.75 ADDCOM PUS
"""


# ---------------------------------------------------------------------------
# Health + UI
# ---------------------------------------------------------------------------

def test_health_endpoint():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_root_returns_html():
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]


# ---------------------------------------------------------------------------
# POST /api/process — classification
# ---------------------------------------------------------------------------

def test_process_tonnage():
    r = client.post("/api/process", json={
        "subject": "OUR DIRECT OWS OPEN AS FOLLOWS",
        "body": TONNAGE_BODY
    })
    assert r.status_code == 200
    data = r.json()
    assert data["category"] == "TONNAGE"
    assert data["confidence"] > 0.4
    assert "extracted" in data
    assert "vessels" in data["extracted"]


def test_process_cargo_vc():
    r = client.post("/api/process", json={
        "subject": "FIRM CARGO OFFER",
        "body": VC_BODY
    })
    assert r.status_code == 200
    data = r.json()
    assert data["category"] == "CARGO_VC"
    assert data["confidence"] > 0.4
    assert "cargoes" in data["extracted"]


def test_process_cargo_tc():
    r = client.post("/api/process", json={
        "subject": "TC CARGO REQUIREMENTS",
        "body": TC_BODY
    })
    assert r.status_code == 200
    data = r.json()
    assert data["category"] == "CARGO_TC"
    assert data["confidence"] > 0.4
    assert "tc_requirements" in data["extracted"]


def test_process_empty_body_fails():
    r = client.post("/api/process", json={"body": ""})
    assert r.status_code == 422   # Pydantic validation error (min length)


def test_process_no_subject():
    """Subject is optional — should still work."""
    r = client.post("/api/process", json={"body": TONNAGE_BODY})
    assert r.status_code == 200
    assert r.json()["category"] == "TONNAGE"


def test_process_response_has_saved_ids():
    r = client.post("/api/process", json={"body": TC_BODY})
    assert r.status_code == 200
    assert isinstance(r.json()["saved_ids"], list)
    assert len(r.json()["saved_ids"]) >= 1


# ---------------------------------------------------------------------------
# POST /api/process/batch
# ---------------------------------------------------------------------------

def test_batch_process():
    r = client.post("/api/process/batch", json={
        "emails": [
            {"subject": "TONNAGE", "body": TONNAGE_BODY},
            {"subject": "CARGO VC", "body": VC_BODY},
            {"subject": "CARGO TC", "body": TC_BODY},
        ]
    })
    assert r.status_code == 200
    results = r.json()
    assert len(results) == 3
    categories = [res["category"] for res in results]
    assert "TONNAGE" in categories
    assert "CARGO_VC" in categories
    assert "CARGO_TC" in categories


# ---------------------------------------------------------------------------
# GET endpoints
# ---------------------------------------------------------------------------

def test_get_tonnage_list():
    r = client.get("/api/tonnage")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_get_cargo_vc_list():
    r = client.get("/api/cargo-vc")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_get_cargo_tc_list():
    r = client.get("/api/cargo-tc")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_get_stats():
    r = client.get("/api/stats")
    assert r.status_code == 200
    data = r.json()
    assert "total_tonnage" in data
    assert "total_cargo_vc" in data
    assert "total_cargo_tc" in data
    assert isinstance(data["total_tonnage"], int)


def test_get_tonnage_pagination():
    r = client.get("/api/tonnage?skip=0&limit=5")
    assert r.status_code == 200
    assert len(r.json()) <= 5


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------

def test_search_all_categories():
    # First insert something to search for
    client.post("/api/process", json={"body": TONNAGE_BODY})
    r = client.get("/api/search?q=XIAMEN")
    assert r.status_code == 200
    data = r.json()
    assert "tonnage" in data


def test_search_with_category_filter():
    r = client.get("/api/search?q=XIAMEN&category=tonnage")
    assert r.status_code == 200
    data = r.json()
    assert "tonnage" in data
    assert "cargo_vc" not in data


def test_search_missing_q_fails():
    r = client.get("/api/search")
    assert r.status_code == 422


# ---------------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------------

def test_delete_tonnage_record():
    # Insert a record then delete it
    r = client.post("/api/process", json={
        "subject": "TONNAGE",
        "body": TONNAGE_BODY
    })
    record_id = r.json()["saved_ids"][0]

    r = client.delete(f"/api/tonnage/{record_id}")
    assert r.status_code == 200
    assert r.json()["success"] is True


def test_delete_nonexistent_record():
    r = client.delete("/api/tonnage/999999")
    assert r.status_code == 200
    assert r.json()["success"] is False


# ---------------------------------------------------------------------------
# CSV export
# ---------------------------------------------------------------------------

def test_export_tonnage_csv():
    r = client.get("/api/export/tonnage")
    assert r.status_code == 200
    assert "text/csv" in r.headers["content-type"]


def test_export_cargo_vc_csv():
    r = client.get("/api/export/cargo-vc")
    assert r.status_code == 200
    assert "text/csv" in r.headers["content-type"]


def test_export_cargo_tc_csv():
    r = client.get("/api/export/cargo-tc")
    assert r.status_code == 200
    assert "text/csv" in r.headers["content-type"]
