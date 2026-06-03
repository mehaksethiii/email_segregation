---
title: Shipmail AI
emoji: 🚢
colorFrom: blue
colorTo: green
sdk: docker
app_port: 8000
pinned: false
---

# Shipping Email Segregation & Data Extraction System

A fully local, rule-based + ML system that automatically reads incoming shipping emails,
classifies them into categories, and extracts structured commercial data — **no third-party
LLM APIs used** (no OpenAI, no Claude, no Gemini).

---

## Table of Contents

1. [Overview](#overview)
2. [Email Categories](#email-categories)
3. [Data Extracted](#data-extracted)
4. [Project Structure](#project-structure)
5. [How It Works](#how-it-works)
6. [Tech Stack](#tech-stack)
7. [Installation](#installation)
8. [Usage](#usage)
9. [API Reference](#api-reference)
10. [Web UI](#web-ui)
11. [Database](#database)
12. [Testing](#testing)
13. [Future Scope](#future-scope)

---

## Overview

Shipping brokers and chartering desks receive hundreds of emails daily — vessel position
lists, cargo requirements, time charter inquiries. Currently this is processed manually.

This system automates the full pipeline:

```
Incoming Email
      │
      ▼
 Email Parser  ──── strips headers, extracts plain text + attachments
      │
      ▼
  Classifier   ──── rule-based keyword scoring + TF-IDF fallback
      │
      ├──► TONNAGE     → extract vessel name, open port, open date, size, type
      ├──► CARGO VC    → extract cargo name, load port, discharge port, laycan
      └──► CARGO TC    → extract cargo name, delivery, redelivery, duration, laycan
                │
                ▼
         Structured JSON
                │
                ▼
          SQLite Database
                │
                ▼
        REST API + Web UI
```

---

## Email Categories

| Category | Description | Key Signals |
|----------|-------------|-------------|
| **Tonnage** | Vessel availability / open position lists | "OPEN", "DWT", "LOA", "BUILT", vessel names, port + date combos |
| **Cargo VC** | Voyage charter cargo requirements | "LOAD PORT", "DISCHARGE PORT", "LAYCAN", "MTS", cargo names |
| **Cargo TC** | Time charter cargo requirements | "DELIVERY", "REDELIVERY", "DURATION", "TCT", "1 TCT" |

---

## Data Extracted

### Tonnage Emails
| Field | Example |
|-------|---------|
| Vessel Name | SARONIC CHAMPION |
| Account Name | PRIME MARITIME INC |
| Open Port | VUNG ANG, VIETNAM |
| Open Date | 08-12 JUNE |
| Vessel Type | BULK CARRIER |
| Vessel Size (DWT) | 93,000 |

### Cargo VC Emails
| Field | Example |
|-------|---------|
| Account Name | MCD LIDOMAR |
| Cargo Name | HRC (Hot Rolled Coil) |
| Loading Port | Jeddah |
| Discharge Port | Bilbao |
| Laycan | 25 June - 5 July |
| Cargo Type | Steel |

### Cargo TC Emails
| Field | Example |
|-------|---------|
| Account Name | DAI AN OCEAN SHIPPING |
| Cargo Name | Grains |
| Delivery Port | Vancouver |
| Redelivery Port | Chittagong |
| Duration | 1 TCT (~30 days) |
| Laycan | 10-17 June |
| Cargo Type | Bulk / Grains |

---

## Project Structure

```
email_segregation/
│
├── README.md
│
├── app/
│   ├── __init__.py
│   ├── main.py                  # FastAPI app entry point
│   │
│   ├── classifier/
│   │   ├── __init__.py
│   │   ├── rule_based.py        # Keyword scoring classifier
│   │   ├── tfidf_classifier.py  # TF-IDF + sklearn fallback classifier
│   │   └── pipeline.py          # Combines both classifiers
│   │
│   ├── extractor/
│   │   ├── __init__.py
│   │   ├── tonnage.py           # Regex extractors for Tonnage emails
│   │   ├── cargo_vc.py          # Regex extractors for Cargo VC emails
│   │   ├── cargo_tc.py          # Regex extractors for Cargo TC emails
│   │   └── common.py            # Shared extraction utilities
│   │
│   ├── parser/
│   │   ├── __init__.py
│   │   └── email_parser.py      # Parses .eml / raw text / IMAP emails
│   │
│   ├── database/
│   │   ├── __init__.py
│   │   ├── models.py            # SQLAlchemy ORM models
│   │   └── crud.py              # DB read/write operations
│   │
│   ├── api/
│   │   ├── __init__.py
│   │   ├── routes.py            # REST API endpoints
│   │   └── schemas.py           # Pydantic request/response schemas
│   │
│   └── ui/
│       ├── templates/
│       │   └── index.html       # Web dashboard (Jinja2)
│       └── static/
│           └── style.css
│
├── data/
│   ├── sample_emails/           # Sample .eml / .txt files for testing
│   │   ├── tonnage_sample_1.txt
│   │   ├── cargo_vc_sample_1.txt
│   │   └── cargo_tc_sample_1.txt
│   └── shipping.db              # SQLite database (auto-created)
│
├── tests/
│   ├── test_classifier.py
│   ├── test_extractor.py
│   └── test_api.py
│
├── requirements.txt
└── .env.example
```

---

## How It Works

### Step 1 — Email Parsing
- Accepts input as: raw `.eml` files, plain text paste, or IMAP inbox polling
- Strips email headers, extracts subject + body + any text attachments
- Normalises text: uppercase, remove excessive whitespace

### Step 2 — Classification (No LLM)
Two-stage classifier:

**Stage 1 — Rule-Based Keyword Scoring**
Each category has a weighted keyword dictionary. The email text is scanned and scored:
- Tonnage signals: `OPEN`, `DWT`, `LOA`, `BUILT`, `SCRUBBER`, `BULK CARRIER`, `OPEN PORT`
- Cargo VC signals: `LOAD PORT`, `DISCHARGE PORT`, `LAYCAN`, `MTS`, `PWWD`, `FIOS`, `MOLOCHOPT`
- Cargo TC signals: `DELIVERY`, `REDELIVERY`, `TCT`, `DURATION`, `DAYS WOG`, `ADDCOM`

The category with the highest score wins. If confidence is low, falls through to Stage 2.

**Stage 2 — TF-IDF + Logistic Regression (sklearn)**
- Trained on the provided sample emails
- Used as a fallback when rule-based scoring is ambiguous
- Fully local, no API calls

### Step 3 — Data Extraction
Category-specific regex patterns extract fields:

- Vessel names: patterns like `MV\s+([A-Z\s]+)`, `M/V[:\s]+([A-Z\s]+)`
- DWT: `(\d[\d,\.]+)\s*(?:DWT|MTDW|MT DW)`
- Open port/date: `OPEN\s+([A-Z\s,]+),?\s+([A-Z0-9\s\-]+(?:JUNE|JULY|MAY|AUG))`
- Laycan: `LAYCAN[:\s]+([A-Z0-9\s\-]+(?:JUNE|JULY|MAY|AUG|2026))`
- Load/Discharge ports: `LOAD\s*PORT\s*[:\-]?\s*(.+)`, `DISCHARGE\s*PORT\s*[:\-]?\s*(.+)`
- Duration: `(\d+)\s*(?:DAYS|MONTHS)\s*(?:WOG|ABT)?`

### Step 4 — Storage
Extracted data is saved to SQLite via SQLAlchemy ORM with three tables:
- `tonnage_records`
- `cargo_vc_records`
- `cargo_tc_records`

### Step 5 — API + UI
- REST API (FastAPI) for programmatic access
- Simple web dashboard to view, search, and filter records

---

## Tech Stack

| Component | Technology | Why |
|-----------|-----------|-----|
| Language | Python 3.10+ | Industry standard for NLP/ML |
| Classification | Rule-based + sklearn TF-IDF | No external LLM, fully local |
| NLP | regex, spaCy (optional) | Pattern matching on structured text |
| Web Framework | FastAPI | Fast, async, auto-docs |
| Database | SQLite + SQLAlchemy | Zero-config, portable |
| UI | Jinja2 + HTML/CSS | Lightweight dashboard |
| Email Parsing | Python `email` stdlib | Parse .eml files |
| Testing | pytest | Unit + integration tests |

---

## Installation

```bash
# 1. Clone / navigate to project
cd email_segregation

# 2. Create virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/Mac

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the app
uvicorn app.main:app --reload --port 8000
```

---

## Usage

### Option A — Web UI
Open `http://localhost:8000` in your browser.
- Paste email text or upload a `.txt` / `.eml` file
- Click **Process**
- See the classified category and extracted fields instantly
- All records saved to the database automatically

### Option B — REST API

**Process a single email:**
```bash
POST /api/process
Content-Type: application/json

{
  "subject": "OUR DIRECT OWS OPEN AS FOLLOWS",
  "body": "SARONIC CHAMPION (93K – SCRUBBER FITTED / 2011) – OPEN VUNG ANG, VIETNAM 08-12 JUNE"
}
```

**Response:**
```json
{
  "category": "TONNAGE",
  "confidence": 0.94,
  "extracted": {
    "vessel_name": "SARONIC CHAMPION",
    "account_name": "PRIME MARITIME INC",
    "open_port": "VUNG ANG, VIETNAM",
    "open_date": "08-12 JUNE",
    "vessel_type": "BULK CARRIER",
    "vessel_size_dwt": 93000
  }
}
```

**Get all tonnage records:**
```bash
GET /api/tonnage
GET /api/cargo-vc
GET /api/cargo-tc
```

**Search:**
```bash
GET /api/search?q=VUNG+ANG&category=tonnage
```

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/process` | Process a single email |
| POST | `/api/process/batch` | Process multiple emails |
| GET | `/api/tonnage` | List all tonnage records |
| GET | `/api/cargo-vc` | List all Cargo VC records |
| GET | `/api/cargo-tc` | List all Cargo TC records |
| GET | `/api/search` | Search across all records |
| GET | `/api/stats` | Summary statistics |
| DELETE | `/api/records/{id}` | Delete a record |

---

## Web UI

The dashboard at `http://localhost:8000` provides:
- Email input box (paste or upload)
- Real-time classification result with confidence score
- Extracted fields displayed in a clean table
- Tabs for Tonnage / Cargo VC / Cargo TC records
- Search and filter by port, date, vessel name, cargo type

---

## Database

Three tables in `data/shipping.db`:

**tonnage_records**
```
id, vessel_name, account_name, open_port, open_date,
vessel_type, vessel_size_dwt, raw_email, created_at
```

**cargo_vc_records**
```
id, account_name, cargo_name, loading_port, discharge_port,
laycan, cargo_type, quantity_mt, raw_email, created_at
```

**cargo_tc_records**
```
id, account_name, cargo_name, delivery_port, redelivery_port,
duration, laycan, cargo_type, raw_email, created_at
```

---

## Testing

```bash
pytest tests/ -v
```

Tests cover:
- Classifier accuracy on all 3 sample email types
- Regex extractor correctness for each field
- API endpoint responses
- Edge cases (mixed emails, missing fields)

---

## Future Scope

- IMAP integration to poll a live mailbox automatically
- Duplicate email detection (hash-based)
- Vessel-to-cargo matching engine
- Customer/broker-wise tracking dashboard
- Market opportunity alerts
- Export to Excel / CSV
- Integration with voyage and chartering workflows
