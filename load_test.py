"""
Load test — simulates 100 concurrent users hitting the API simultaneously.

Run with server already started:
    uvicorn app.main:app --reload --port 8000

Then in a separate terminal:
    python load_test.py

What it tests:
    1. 100 concurrent users each sending a different email type
    2. Batch of 50 emails sent at once
    3. Async batch of 200 emails
    4. Response times and error rates
    5. Whether any requests fail or timeout
"""

import time
import random
import threading
import urllib.request
import urllib.error
import json
from datetime import datetime

BASE_URL = "http://localhost:8000"

# ---------------------------------------------------------------------------
# Sample emails for load testing
# ---------------------------------------------------------------------------

TONNAGE_EMAILS = [
    {
        "subject": f"OPEN POSITIONS - VESSEL {i}",
        "body": f"""
OUR DIRECT OWS OPEN AS FOLLOWS
MV OCEAN GLORY {i} DWT {50000 + i*100} OPEN SINGAPORE, SINGAPORE O/A {i}TH JULY 2026
MV PACIFIC STAR {i} DWT {60000 + i*100} OPEN BUSAN, SOUTH KOREA O/A {i+1}TH JULY 2026
MV GOLDEN WAVE {i} DWT {75000 + i*100} OPEN GUANGZHOU, CHINA O/A {i+2}TH JULY 2026
BEST REGARDS
GLOBAL MARITIME SHIPPING INC
""",
    }
    for i in range(1, 11)
]

VC_EMAILS = [
    {
        "subject": f"FIRM CARGO OFFER #{i}",
        "body": f"""
PLEASE OFFER FIRM FOR FOLL FULY FIRM CARGO
{10000 + i*1000},000 MTS
LOAD PORT : SINGAPORE
DISCHARGE PORT: MUMBAI, INDIA
LOAD RATE: 2,000 MTS PWWD SSHEX
DISCHARGE RATE: 1500 MTS PWWD SSHEX
LAYCAN: {i+10}-{i+15} JULY 2026
COM : 3.75 PCT TTL
""",
    }
    for i in range(1, 11)
]

TC_EMAILS = [
    {
        "subject": f"TC REQUIREMENT #{i}",
        "body": f"""
ACC SHIPPING COMPANY {i} LIMITED
DELIVERY TM SINGAPORE
LC {i+5}-{i+10} JULY 2026
SMX-UMX
1 TCT WITH GRAINS
REDELIVERY CHITTAGONG
DURATION ABT {25 + i} DAYS WOG
3.75 ADDCOM PUS
""",
    }
    for i in range(1, 11)
]

ALL_EMAILS = TONNAGE_EMAILS + VC_EMAILS + TC_EMAILS

# ---------------------------------------------------------------------------
# Request helpers
# ---------------------------------------------------------------------------

def post_json(path: str, data: dict, timeout: int = 30) -> tuple:
    """Returns (status_code, response_time_ms, response_data)."""
    url = f"{BASE_URL}{path}"
    payload = json.dumps(data).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            elapsed = (time.time() - start) * 1000
            return resp.status, elapsed, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        elapsed = (time.time() - start) * 1000
        return e.code, elapsed, {"error": str(e)}
    except Exception as e:
        elapsed = (time.time() - start) * 1000
        return 0, elapsed, {"error": str(e)}


def get_url(path: str, timeout: int = 10) -> tuple:
    start = time.time()
    try:
        with urllib.request.urlopen(f"{BASE_URL}{path}", timeout=timeout) as resp:
            elapsed = (time.time() - start) * 1000
            return resp.status, elapsed
    except Exception as e:
        elapsed = (time.time() - start) * 1000
        return 0, elapsed


# ---------------------------------------------------------------------------
# Test 1 — 100 concurrent users, each sends one email
# ---------------------------------------------------------------------------

def test_concurrent_users(n_users: int = 100):
    print(f"\n{'='*60}")
    print(f"TEST 1: {n_users} CONCURRENT USERS")
    print(f"{'='*60}")

    results = []
    lock = threading.Lock()

    def worker(user_id: int):
        email = ALL_EMAILS[user_id % len(ALL_EMAILS)]
        status, elapsed, data = post_json("/api/process", email)
        with lock:
            results.append({
                "user": user_id,
                "status": status,
                "elapsed_ms": elapsed,
                "ok": status == 200,
            })

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(n_users)]

    start = time.time()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    total_time = time.time() - start

    ok = sum(1 for r in results if r["ok"])
    failed = n_users - ok
    times = [r["elapsed_ms"] for r in results if r["ok"]]
    avg_ms = sum(times) / len(times) if times else 0
    max_ms = max(times) if times else 0
    min_ms = min(times) if times else 0

    print(f"  Total time:     {total_time:.2f}s")
    print(f"  Successful:     {ok}/{n_users}")
    print(f"  Failed:         {failed}")
    print(f"  Avg response:   {avg_ms:.0f}ms")
    print(f"  Min response:   {min_ms:.0f}ms")
    print(f"  Max response:   {max_ms:.0f}ms")
    print(f"  Throughput:     {ok/total_time:.1f} req/s")

    if failed == 0:
        print(f"  Result:         PASS ✅")
    elif failed <= n_users * 0.05:
        print(f"  Result:         PASS with warnings (< 5% failure) ⚠️")
    else:
        print(f"  Result:         FAIL ❌ ({failed} errors)")

    return ok, failed


# ---------------------------------------------------------------------------
# Test 2 — Batch of 50 emails at once
# ---------------------------------------------------------------------------

def test_batch_processing(n_emails: int = 50):
    print(f"\n{'='*60}")
    print(f"TEST 2: BATCH OF {n_emails} EMAILS")
    print(f"{'='*60}")

    emails = [ALL_EMAILS[i % len(ALL_EMAILS)] for i in range(n_emails)]
    payload = {"emails": emails}

    start = time.time()
    status, elapsed, data = post_json("/api/process/batch", payload, timeout=120)
    total = time.time() - start

    if status == 200 and isinstance(data, list):
        cats = {}
        for r in data:
            cats[r["category"]] = cats.get(r["category"], 0) + 1
        print(f"  Status:         {status}")
        print(f"  Time:           {total:.2f}s ({elapsed:.0f}ms)")
        print(f"  Processed:      {len(data)}/{n_emails}")
        print(f"  Categories:     {cats}")
        print(f"  Per email avg:  {elapsed/n_emails:.1f}ms")
        print(f"  Result:         PASS ✅")
    else:
        print(f"  Status:         {status}")
        print(f"  Error:          {data}")
        print(f"  Result:         FAIL ❌")


# ---------------------------------------------------------------------------
# Test 3 — Async batch of 200 emails
# ---------------------------------------------------------------------------

def test_async_batch(n_emails: int = 200):
    print(f"\n{'='*60}")
    print(f"TEST 3: ASYNC BATCH OF {n_emails} EMAILS")
    print(f"{'='*60}")

    emails = [ALL_EMAILS[i % len(ALL_EMAILS)] for i in range(n_emails)]
    payload = {"emails": emails}

    # Submit
    status, elapsed, data = post_json("/api/process/batch/async", payload, timeout=30)
    if status != 200:
        print(f"  Submit failed: {status} {data}")
        return

    job_id = data.get("job_id")
    print(f"  Submitted:      job_id={job_id}")
    print(f"  Submit time:    {elapsed:.0f}ms (server didn't block)")

    # Poll for completion
    poll_url = f"/api/process/batch/status/{job_id}"
    for attempt in range(30):
        time.sleep(2)
        s, t = get_url(poll_url)
        with urllib.request.urlopen(f"{BASE_URL}{poll_url}") as r:
            result = json.loads(r.read())
        if result.get("status") == "completed":
            print(f"  Completed:      {result['processed']}/{result['total']} in ~{attempt*2}s")
            print(f"  Errors:         {result['errors']}")
            print(f"  Result:         PASS ✅")
            return

    print(f"  Result:         TIMEOUT ❌ (job still running after 60s)")


# ---------------------------------------------------------------------------
# Test 4 — Rate limiter check
# ---------------------------------------------------------------------------

def test_rate_limiter():
    print(f"\n{'='*60}")
    print("TEST 4: RATE LIMITER (expect 429 after 60 req/min)")
    print(f"{'='*60}")

    statuses = []
    for i in range(70):
        s, t = get_url("/health")
        statuses.append(s)

    ok = statuses.count(200)
    limited = statuses.count(429)
    print(f"  200 OK:         {ok}")
    print(f"  429 Limited:    {limited}")
    if limited > 0:
        print(f"  Result:         Rate limiter WORKING ✅")
    else:
        print(f"  Result:         Rate limiter not triggered (check config) ⚠️")


# ---------------------------------------------------------------------------
# Test 5 — DB read under concurrent load
# ---------------------------------------------------------------------------

def test_concurrent_reads(n: int = 50):
    print(f"\n{'='*60}")
    print(f"TEST 5: {n} CONCURRENT DB READS")
    print(f"{'='*60}")

    results = []
    lock = threading.Lock()

    def reader():
        endpoints = ["/api/tonnage", "/api/cargo-vc", "/api/cargo-tc", "/api/stats"]
        ep = random.choice(endpoints)
        s, t = get_url(ep)
        with lock:
            results.append((s, t))

    threads = [threading.Thread(target=reader) for _ in range(n)]
    start = time.time()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    total = time.time() - start

    ok = sum(1 for s, _ in results if s == 200)
    times = [t for s, t in results if s == 200]
    print(f"  Successful:     {ok}/{n}")
    print(f"  Avg:            {sum(times)/len(times):.0f}ms" if times else "  No successes")
    print(f"  Total time:     {total:.2f}s")
    print(f"  Result:         {'PASS ✅' if ok == n else 'PARTIAL ⚠️'}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print(f"\nSHIPPING EMAIL SEGREGATION — LOAD TEST")
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Target: {BASE_URL}")

    # Check server is up
    try:
        s, t = get_url("/health")
        if s != 200:
            print(f"\nERROR: Server not responding at {BASE_URL}")
            print("Start it with: uvicorn app.main:app --reload --port 8000")
            exit(1)
        print(f"Server OK ({t:.0f}ms)")
    except Exception:
        print(f"\nERROR: Cannot connect to {BASE_URL}")
        print("Start it with: uvicorn app.main:app --reload --port 8000")
        exit(1)

    # Run tests
    test_concurrent_users(100)
    test_batch_processing(50)
    test_async_batch(200)
    test_concurrent_reads(50)
    # test_rate_limiter()  # uncomment to test rate limiter (takes ~70 requests)

    print(f"\n{'='*60}")
    print("LOAD TEST COMPLETE")
    print(f"{'='*60}\n")
