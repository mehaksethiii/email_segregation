"""Quick verification script — tests classifier + extractors on real sample data."""

from app.classifier.rule_based import classify
from app.extractor.tonnage import extract_tonnage
from app.extractor.cargo_vc import extract_cargo_vc
from app.extractor.cargo_tc import extract_cargo_tc

TONNAGE = """
OUR DIRECT OWS OPEN AS FOLLOWS
MV SHENG AN HAI DWT 56564 OPEN XIAMEN, CHINA O/A 2ND JUNE 2026
MV FENG HUI HAI DWT 63260 OPEN GUANGZHOU, CHINA O/A 6TH JUNE 2026
MV YIN HUA 1 DWT 46613 OPEN CHITTAGONG, B.DESH O/A 5TH JUNE 2026
PRIME MARITIME INC - PIRAEUS
"""

VC = """
PLEASE OFFER FIRM FOR FOLL FULY FIRM CARGO
15,000 - 20,000 MTS 10PCT MOLOCHOPT
LOAD PORT : KOH SI CHANG , THAILAND
DISCHARGE PORT: KANDLA + CHENNAI
LAYCAN: MID JULY 2026
COM : 3.75 PCT TTL
"""

TC = """
ACC DAI AN OCEAN SHIPPING COMPANY LIMITED
DELIVERY TM VANCOUVER
LC 10-17 JUNE
1 TCT WITH GRAINS
REDELIVERY CHITTAGONG
DURATION ABT 30 DAYS WOG
3.75 ADDCOM PUS
"""

print("=" * 60)
print("CLASSIFIER TESTS")
print("=" * 60)

for label, text in [("TONNAGE", TONNAGE), ("CARGO_VC", VC), ("CARGO_TC", TC)]:
    cat, conf = classify(text)
    status = "✅" if cat == label else "❌"
    print(f"{status} Expected: {label:10s} | Got: {cat:10s} | Confidence: {conf:.0%}")

print()
print("=" * 60)
print("EXTRACTOR TESTS")
print("=" * 60)

result = extract_tonnage(TONNAGE)
print(f"\n📦 Tonnage — {result['raw_vessel_count']} vessel(s) found:")
for v in result["vessels"]:
    print(f"   • {v.get('vessel_name')} | Port: {v.get('open_port')} | Date: {v.get('open_date')} | DWT: {v.get('vessel_size_dwt')}")

result = extract_cargo_vc(VC)
print(f"\n🚢 Cargo VC — {result['raw_cargo_count']} cargo(es) found:")
for c in result["cargoes"]:
    print(f"   • {c.get('cargo_name')} | Load: {c.get('loading_port')} | Disch: {c.get('discharge_port')} | Laycan: {c.get('laycan')}")

result = extract_cargo_tc(TC)
print(f"\n⏱  Cargo TC — {result['raw_tc_count']} TC requirement(s) found:")
for t in result["tc_requirements"]:
    print(f"   • {t.get('cargo_name')} | Delivery: {t.get('delivery_port')} | Redel: {t.get('redelivery_port')} | Duration: {t.get('duration')}")

print()
print("=" * 60)
print("All checks complete. Run: uvicorn app.main:app --reload")
print("=" * 60)
