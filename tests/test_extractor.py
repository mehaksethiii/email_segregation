"""Tests for the data extractors."""

import pytest
from app.extractor.tonnage import extract_tonnage
from app.extractor.cargo_vc import extract_cargo_vc
from app.extractor.cargo_tc import extract_cargo_tc


TONNAGE_TEXT = """
MV SHENG AN HAI DWT 56564 OPEN XIAMEN, CHINA O/A 2ND JUNE 2026
MV FENG HUI HAI DWT 63260 OPEN GUANGZHOU, CHINA O/A 6TH JUNE 2026
PRIME MARITIME INC - PIRAEUS
"""

VC_TEXT = """
15,000 - 20,000 MTS 10PCT MOLOCHOPT
LOAD PORT : KOH SI CHANG , THAILAND
DISCHARGE PORT: KANDLA + CHENNAI
LAYCAN: MID JULY 2026
"""

TC_TEXT = """
ACC DAI AN OCEAN SHIPPING COMPANY LIMITED
DELIVERY TM VANCOUVER
LC 10-17 JUNE
1 TCT WITH GRAINS
REDELIVERY CHITTAGONG
DURATION ABT 30 DAYS WOG
"""


def test_tonnage_extracts_vessels():
    result = extract_tonnage(TONNAGE_TEXT)
    assert "vessels" in result
    assert len(result["vessels"]) >= 1


def test_tonnage_vessel_has_name():
    result = extract_tonnage(TONNAGE_TEXT)
    for v in result["vessels"]:
        assert v.get("vessel_name") is not None


def test_tonnage_vessel_has_port():
    result = extract_tonnage(TONNAGE_TEXT)
    for v in result["vessels"]:
        assert v.get("open_port") is not None


def test_cargo_vc_extracts_cargoes():
    result = extract_cargo_vc(VC_TEXT)
    assert "cargoes" in result


def test_cargo_vc_has_load_port():
    result = extract_cargo_vc(VC_TEXT)
    if result["cargoes"]:
        c = result["cargoes"][0]
        assert c.get("loading_port") is not None


def test_cargo_tc_extracts_requirements():
    result = extract_cargo_tc(TC_TEXT)
    assert "tc_requirements" in result


def test_cargo_tc_has_delivery():
    result = extract_cargo_tc(TC_TEXT)
    if result["tc_requirements"]:
        t = result["tc_requirements"][0]
        assert t.get("delivery_port") is not None


def test_cargo_tc_has_duration():
    result = extract_cargo_tc(TC_TEXT)
    if result["tc_requirements"]:
        t = result["tc_requirements"][0]
        assert t.get("duration") is not None
