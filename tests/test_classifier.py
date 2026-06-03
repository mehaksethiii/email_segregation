"""Tests for the rule-based classifier."""

import pytest
from app.classifier.rule_based import classify, get_all_scores


TONNAGE_EMAIL = """
OUR DIRECT OWS OPEN AS FOLLOWS
MV SHENG AN HAI DWT 56564 OPEN XIAMEN, CHINA O/A 2ND JUNE 2026
MV FENG HUI HAI DWT 63260 OPEN GUANGZHOU, CHINA O/A 6TH JUNE 2026
BULK CARRIER BUILT 2012 FLAG CHINA CLASS CCS
"""

VC_EMAIL = """
PLEASE OFFER FIRM FOR FOLL FULY FIRM CARGO
15,000 - 20,000 MTS 10PCT MOLOCHOPT
LOAD PORT : KOH SI CHANG , THAILAND
DISCHARGE PORT: KANDLA + CHENNAI
LAYCAN: MID JULY 2026
COM : 3.75 PCT TTL
"""

TC_EMAIL = """
ACC DAI AN OCEAN SHIPPING COMPANY LIMITED
DELIVERY TM VANCOUVER
LC 10-17 JUNE
1 TCT WITH GRAINS
REDELIVERY CHITTAGONG
DURATION ABT 30 DAYS WOG
3.75 ADDCOM PUS
"""


def test_tonnage_classification():
    cat, conf = classify(TONNAGE_EMAIL)
    assert cat == "TONNAGE"
    assert conf > 0.4


def test_cargo_vc_classification():
    cat, conf = classify(VC_EMAIL)
    assert cat == "CARGO_VC"
    assert conf > 0.4


def test_cargo_tc_classification():
    cat, conf = classify(TC_EMAIL)
    assert cat == "CARGO_TC"
    assert conf > 0.4


def test_scores_are_positive():
    scores = get_all_scores(TONNAGE_EMAIL)
    assert scores["TONNAGE"] > 0
    assert isinstance(scores["CARGO_VC"], int)
    assert isinstance(scores["CARGO_TC"], int)


def test_empty_text_returns_default():
    cat, conf = classify("")
    assert cat in ("TONNAGE", "CARGO_VC", "CARGO_TC")
