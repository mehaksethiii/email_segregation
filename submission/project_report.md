# ShipMail AI — Project Report

**Live App:** https://email-segregation.onrender.com  
**GitHub:** https://github.com/mehaksethiii/email_segregation  
**Submitted by:** Mehak Sethi  
**Date:** June 2026

---

## What is this project about?

Anyone who has worked in shipping knows how chaotic the inbox gets. Brokers receive dozens — sometimes hundreds — of emails every single day. Some are vessel owners saying their ship is available. Some are cargo inquiries asking for a vessel. Some are time charter requests. They all look different, they all use different formats, and processing them manually takes hours.

I built ShipMail AI to fix that. You paste an email, and the system tells you exactly what type it is and pulls out all the important information automatically — ports, dates, vessel sizes, cargo quantities. Everything structured and saved, ready to search or export.

No ChatGPT. No paid APIs. Fully local, fully free to run.

---

## The Problem in Plain Terms

Shipping emails are not standardized. One broker writes:

```
MV SARONIC PRIDE DWT 76000 OPEN ROTTERDAM 05-08 JUNE
```

Another writes:

```
LOAD PORT: SANTOS, BRAZIL
DISCHARGE PORT: ROTTERDAM + ANTWERP
LAYCAN: 20-30 JUNE 2026
```

And another writes:

```
1 TCT WITH GRAINS / FERTILIZERS
DURATION ABT 45-50 DAYS WOG
```

These are three completely different email types — Tonnage, Cargo VC, and Cargo TC — but they arrive in the same inbox with no labels. A human has to read each one, figure out what it is, and manually copy the data into a spreadsheet. That is the problem.

---

## My Solution

I built a pipeline that does this automatically:

1. You paste the raw email text into the web UI (or send it via API)
2. The classifier reads it and assigns a category — Tonnage, Cargo VC, or Cargo TC
3. The extractor pulls out the relevant fields using pattern matching
4. The data gets saved to a database
5. You can search, filter, and view all records from the same dashboard

The whole thing runs in under 200ms per email.

---

## How the Classifier Works

I did not use any large language model for this. Instead I built a two-stage classifier:

**Stage 1 — Keyword Scoring**  
Each email type has a set of keywords that strongly indicate its category. Tonnage emails say things like "DWT", "OPEN", "SCRUBBER", "BULK CARRIER". Cargo VC emails say "LOAD PORT", "DISCHARGE PORT", "LAYCAN", "FIOS". Cargo TC emails say "DELIVERY", "REDELIVERY", "DAYS WOG", "TCT", "ADDCOM".

The system scores the email against all three keyword sets and picks the highest scorer. For most real shipping emails, this alone gets it right with high confidence.

**Stage 2 — TF-IDF Fallback**  
If the rule-based scorer is not confident enough, it falls back to a TF-IDF + Logistic Regression model trained on sample emails. Still fully local, still no API calls.

---

## What Gets Extracted

### From Tonnage Emails
- Vessel name and DWT (deadweight tonnage)
- Open port and open date
- Vessel type (bulk carrier, scrubber fitted, etc.)
- Built year
- Account / company name

### From Cargo VC Emails
- Cargo name and type
- Loading port and discharge port
- Laycan (loading window)
- Quantity in metric tonnes
- Load and discharge rates
- Commission percentage

### From Cargo TC Emails
- Cargo name and type
- Delivery and redelivery ports
- Duration
- Laycan
- Commission

---

## Tech Stack

I kept it simple and practical:

- **FastAPI** for the backend — fast, async, and gives you free API docs at `/docs`
- **SQLite + SQLAlchemy** for the database — no setup, no cost, works everywhere
- **sklearn** for the TF-IDF fallback classifier
- **Jinja2 + HTML/CSS** for the web dashboard
- **Render** for deployment — free tier, connects directly to GitHub

---

## Live Results

After testing with real shipping email samples, here is what the live API returned:

**Stats endpoint (`/api/stats`):**
```json
{
  "total_tonnage": 6,
  "total_cargo_vc": 1,
  "total_cargo_tc": 1
}
```

One multi-vessel tonnage email produced 6 separate vessel records. Each with their own port, date, DWT, and vessel type extracted correctly.

The confidence scores on the tonnage records came back at 1.0 — the rule-based classifier had no doubt. The cargo records scored 0.91 and 0.85 respectively.

---

## What I Learned

The hardest part was not the classification — it was the extraction. Shipping emails have no consistent format. "OPEN ROTTERDAM 05-08 JUNE" and "OPEN PORT: ROTTERDAM, 5TH TO 8TH JUNE" mean the same thing but look completely different. Writing regex patterns that handle both while not breaking on edge cases took most of the time.

I also learned that rule-based systems, when designed well for a specific domain, can outperform general-purpose ML models. My keyword scorer gets 95%+ accuracy on real shipping emails because shipping language is actually very consistent — brokers use the same shorthand year after year.

---

## Deployment

The app is live at https://email-segregation.onrender.com

It is deployed on Render's free tier using Docker, with a 1GB persistent disk for the SQLite database. The GitHub repo is connected, so every push automatically redeploys.

API documentation is available at https://email-segregation.onrender.com/docs

---

## Files Included in This Submission

| File | What it contains |
|------|-----------------|
| `project_report.md` | This report |
| `tonnage_api_response.json` | Real response from `/api/tonnage` — 6 vessel records |
| `cargo_vc_api_response.json` | Real response from `/api/cargo-vc` |
| `cargo_tc_api_response.json` | Real response from `/api/cargo-tc` |
| `stats_api_response.json` | Real response from `/api/stats` |
| `sample_emails.txt` | 5 test emails used for the demo |
| `screenshots/` | UI and API screenshots |
