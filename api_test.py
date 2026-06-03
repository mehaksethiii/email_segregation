import urllib.request, json

data = json.dumps({
    "subject": "TONNAGE LIST",
    "body": "MV SHENG AN HAI DWT 56564 OPEN XIAMEN, CHINA O/A 2ND JUNE 2026\nMV FENG HUI HAI DWT 63260 OPEN GUANGZHOU, CHINA O/A 6TH JUNE 2026\nPRIME MARITIME INC"
}).encode()

req = urllib.request.Request(
    "http://localhost:8000/api/process",
    data=data,
    headers={"Content-Type": "application/json"}
)
r = urllib.request.urlopen(req)
result = json.loads(r.read().decode())
print("Category:", result["category"])
print("Confidence:", result["confidence"])
print("Vessels:", len(result["extracted"].get("vessels", [])))
print("Saved IDs:", result["saved_ids"])
print()
print("Full extracted:")
print(json.dumps(result["extracted"], indent=2))
