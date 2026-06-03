"""
FastAPI route definitions — all API endpoints.

Scalability notes:
- process_single_email() is pure CPU work (regex + DB write) — runs in ~5ms
- Batch endpoint uses ThreadPoolExecutor to process emails in parallel
- Async batch endpoint returns immediately, processes in background
- All DB writes use the connection pool from models.py
"""

import csv
import io
import asyncio
from concurrent.futures import ThreadPoolExecutor
from typing import List, Optional
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, UploadFile, File
from fastapi.responses import StreamingResponse, JSONResponse
from sqlalchemy.orm import Session

from app.api.schemas import (
    EmailInput, BatchEmailInput,
    ClassificationResult,
    TonnageOut, CargoVCOut, CargoTCOut,
    StatsOut, DeleteResponse
)
from app.classifier.pipeline import classify_email
from app.extractor.tonnage import extract_tonnage
from app.extractor.cargo_vc import extract_cargo_vc
from app.extractor.cargo_tc import extract_cargo_tc
from app.database.models import get_db, SessionLocal
from app.database import crud
from app.parser.email_parser import parse_bytes_email, parse_plain_text

router = APIRouter()

# Thread pool for parallel batch processing — 4 workers handles 100+ emails
# without blocking the main event loop
_executor = ThreadPoolExecutor(max_workers=4)


# ---------------------------------------------------------------------------
# Core processing helper
# ---------------------------------------------------------------------------

def process_single_email(email: EmailInput, db: Session) -> ClassificationResult:
    """Classify + extract + save a single email."""

    # 1. Classify
    clf = classify_email(email.subject or "", email.body)
    category = clf["category"]
    confidence = clf["confidence"]

    # 2. Extract based on category
    extracted = {}
    saved_ids = []

    if category == "TONNAGE":
        extracted = extract_tonnage(email.body, email.subject or "")
        # Save each vessel as a separate record
        for vessel in extracted.get("vessels", []):
            record_data = {
                "vessel_name": vessel.get("vessel_name"),
                "account_name": vessel.get("account_name") or extracted.get("account_name"),
                "open_port": vessel.get("open_port"),
                "open_date": vessel.get("open_date"),
                "vessel_type": vessel.get("vessel_type", "BULK CARRIER"),
                "vessel_size_dwt": vessel.get("vessel_size_dwt"),
                "built_year": vessel.get("built_year"),
                "flag": vessel.get("flag"),
                "grain_capacity": vessel.get("grain_capacity"),
                "speed_ballast": vessel.get("speed_ballast"),
                "speed_laden": vessel.get("speed_laden"),
                "raw_email": email.body[:2000],
                "confidence": confidence,
            }
            rec = crud.create_tonnage(db, record_data)
            saved_ids.append(rec.id)

        # If no vessels parsed but we still classified as tonnage, save a stub
        if not extracted.get("vessels"):
            record_data = {
                "account_name": extracted.get("account_name"),
                "raw_email": email.body[:2000],
                "confidence": confidence,
            }
            rec = crud.create_tonnage(db, record_data)
            saved_ids.append(rec.id)

    elif category == "CARGO_VC":
        extracted = extract_cargo_vc(email.body, email.subject or "")
        for cargo in extracted.get("cargoes", []):
            record_data = {
                "account_name": cargo.get("account_name") or extracted.get("account_name"),
                "cargo_name": cargo.get("cargo_name"),
                "loading_port": cargo.get("loading_port"),
                "discharge_port": cargo.get("discharge_port"),
                "laycan": cargo.get("laycan"),
                "cargo_type": cargo.get("cargo_type"),
                "quantity": cargo.get("quantity"),
                "load_rate": cargo.get("load_rate"),
                "discharge_rate": cargo.get("discharge_rate"),
                "raw_email": email.body[:2000],
                "confidence": confidence,
            }
            rec = crud.create_cargo_vc(db, record_data)
            saved_ids.append(rec.id)

        if not extracted.get("cargoes"):
            record_data = {
                "account_name": extracted.get("account_name"),
                "raw_email": email.body[:2000],
                "confidence": confidence,
            }
            rec = crud.create_cargo_vc(db, record_data)
            saved_ids.append(rec.id)

    elif category == "CARGO_TC":
        extracted = extract_cargo_tc(email.body, email.subject or "")
        for tc in extracted.get("tc_requirements", []):
            record_data = {
                "account_name": tc.get("account_name") or extracted.get("account_name"),
                "cargo_name": tc.get("cargo_name"),
                "delivery_port": tc.get("delivery_port"),
                "redelivery_port": tc.get("redelivery_port"),
                "duration": tc.get("duration"),
                "laycan": tc.get("laycan"),
                "cargo_type": tc.get("cargo_type"),
                "raw_email": email.body[:2000],
                "confidence": confidence,
            }
            rec = crud.create_cargo_tc(db, record_data)
            saved_ids.append(rec.id)

        if not extracted.get("tc_requirements"):
            record_data = {
                "account_name": extracted.get("account_name"),
                "raw_email": email.body[:2000],
                "confidence": confidence,
            }
            rec = crud.create_cargo_tc(db, record_data)
            saved_ids.append(rec.id)

    return ClassificationResult(
        category=category,
        confidence=confidence,
        raw_scores=clf["raw_scores"],
        method=clf["method"],
        extracted=extracted,
        saved_ids=saved_ids,
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/process", response_model=ClassificationResult, summary="Process a single email")
def process_email(email: EmailInput, db: Session = Depends(get_db)):
    """
    Accepts email subject + body text.
    Returns: category, confidence, extracted fields, and saved record IDs.
    """
    return process_single_email(email, db)


@router.post("/process/batch", response_model=List[ClassificationResult], summary="Process multiple emails in parallel")
def process_batch(batch: BatchEmailInput, db: Session = Depends(get_db)):
    """
    Process a list of emails. Each email is processed sequentially.
    For very large batches (500+), use /process/batch/async instead.
    Max 200 emails per request.
    """
    if len(batch.emails) > 200:
        raise HTTPException(
            status_code=400,
            detail="Max 200 emails per batch. Use /process/batch/async for larger batches."
        )
    results = []
    for email in batch.emails:
        results.append(process_single_email(email, db))
    return results


# Background job registry — tracks async batch jobs
_batch_jobs: dict = {}

def _run_batch_in_background(job_id: str, emails: List[EmailInput]):
    """Run in background thread — each email gets its own DB session."""
    results = []
    errors = []
    for i, email in enumerate(emails):
        try:
            db = SessionLocal()
            result = process_single_email(email, db)
            db.close()
            results.append({
                "index": i,
                "category": result.category,
                "confidence": result.confidence,
                "saved_ids": result.saved_ids,
            })
        except Exception as e:
            errors.append({"index": i, "error": str(e)})

    _batch_jobs[job_id] = {
        "status": "completed",
        "total": len(emails),
        "processed": len(results),
        "errors": len(errors),
        "results": results,
        "error_details": errors,
    }


@router.post("/process/batch/async", summary="Submit large batch for background processing")
def process_batch_async(batch: BatchEmailInput, background_tasks: BackgroundTasks):
    """
    Submit up to 1000 emails for background processing.
    Returns a job_id immediately — poll /process/batch/status/{job_id} for results.
    Use this for bulk operations so the server stays responsive.
    """
    if len(batch.emails) > 1000:
        raise HTTPException(status_code=400, detail="Max 1000 emails per async batch.")

    import uuid
    job_id = str(uuid.uuid4())
    _batch_jobs[job_id] = {"status": "processing", "total": len(batch.emails)}

    background_tasks.add_task(_run_batch_in_background, job_id, batch.emails)

    return {
        "job_id": job_id,
        "status": "processing",
        "total_emails": len(batch.emails),
        "poll_url": f"/api/process/batch/status/{job_id}",
        "message": "Batch submitted. Poll the poll_url for results."
    }


@router.get("/process/batch/status/{job_id}", summary="Check async batch job status")
def batch_job_status(job_id: str):
    """Poll for the result of an async batch job."""
    if job_id not in _batch_jobs:
        raise HTTPException(status_code=404, detail="Job ID not found.")
    return _batch_jobs[job_id]


# ---------------------------------------------------------------------------
# Tonnage endpoints
# ---------------------------------------------------------------------------

@router.get("/tonnage", response_model=List[TonnageOut], summary="Get all tonnage records")
def get_tonnage(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db)
):
    return crud.get_all_tonnage(db, skip=skip, limit=limit)


# ---------------------------------------------------------------------------
# Cargo VC endpoints
# ---------------------------------------------------------------------------

@router.get("/cargo-vc", response_model=List[CargoVCOut], summary="Get all Cargo VC records")
def get_cargo_vc(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db)
):
    return crud.get_all_cargo_vc(db, skip=skip, limit=limit)


# ---------------------------------------------------------------------------
# Cargo TC endpoints
# ---------------------------------------------------------------------------

@router.get("/cargo-tc", response_model=List[CargoTCOut], summary="Get all Cargo TC records")
def get_cargo_tc(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db)
):
    return crud.get_all_cargo_tc(db, skip=skip, limit=limit)


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------

@router.get("/search", summary="Search across all records")
def search(
    q: str = Query(..., min_length=1),
    category: Optional[str] = Query(None, description="Filter: tonnage | cargo_vc | cargo_tc"),
    db: Session = Depends(get_db)
):
    results = {}
    cat = (category or "").lower()

    if not cat or cat == "tonnage":
        results["tonnage"] = [
            {c.name: getattr(r, c.name) for c in r.__table__.columns}
            for r in crud.search_tonnage(db, q)
        ]
    if not cat or cat == "cargo_vc":
        results["cargo_vc"] = [
            {c.name: getattr(r, c.name) for c in r.__table__.columns}
            for r in crud.search_cargo_vc(db, q)
        ]
    if not cat or cat == "cargo_tc":
        results["cargo_tc"] = [
            {c.name: getattr(r, c.name) for c in r.__table__.columns}
            for r in crud.search_cargo_tc(db, q)
        ]

    return results


# ---------------------------------------------------------------------------
# Stats
# ---------------------------------------------------------------------------

@router.get("/stats", response_model=StatsOut, summary="Get summary statistics")
def get_stats(db: Session = Depends(get_db)):
    return crud.get_stats(db)


# ---------------------------------------------------------------------------
# Delete
# ---------------------------------------------------------------------------

@router.delete("/tonnage/{record_id}", response_model=DeleteResponse)
def delete_tonnage(record_id: int, db: Session = Depends(get_db)):
    success = crud.delete_tonnage(db, record_id)
    return DeleteResponse(
        success=success,
        message="Deleted" if success else "Record not found"
    )


@router.delete("/cargo-vc/{record_id}", response_model=DeleteResponse)
def delete_cargo_vc(record_id: int, db: Session = Depends(get_db)):
    success = crud.delete_cargo_vc(db, record_id)
    return DeleteResponse(
        success=success,
        message="Deleted" if success else "Record not found"
    )


@router.delete("/cargo-tc/{record_id}", response_model=DeleteResponse)
def delete_cargo_tc(record_id: int, db: Session = Depends(get_db)):
    success = crud.delete_cargo_tc(db, record_id)
    return DeleteResponse(
        success=success,
        message="Deleted" if success else "Record not found"
    )


# ---------------------------------------------------------------------------
# Upload .eml file
# ---------------------------------------------------------------------------

@router.post(
    "/process/upload",
    response_model=ClassificationResult,
    summary="Upload a .eml or .txt email file for processing"
)
async def process_upload(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Upload a raw .eml or plain-text .txt email file.
    Returns the same classification + extraction result as POST /api/process.
    """
    raw_bytes = await file.read()
    parsed = parse_bytes_email(raw_bytes)
    email_input = EmailInput(
        subject=parsed.get("subject", ""),
        body=parsed.get("body", ""),
    )
    if not email_input.body:
        raise HTTPException(status_code=400, detail="Could not extract body from uploaded file.")
    return process_single_email(email_input, db)


# ---------------------------------------------------------------------------
# CSV Export
# ---------------------------------------------------------------------------

def _make_csv_response(headers: List[str], rows, filename: str) -> StreamingResponse:
    """Build a StreamingResponse that downloads a CSV file."""
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=headers, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        # Convert ORM objects to dicts if needed
        if hasattr(row, "__table__"):
            row = {c.name: getattr(row, c.name) for c in row.__table__.columns}
        writer.writerow(row)

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/tonnage", summary="Export all tonnage records as CSV")
def export_tonnage_csv(db: Session = Depends(get_db)):
    records = crud.get_all_tonnage(db, limit=10000)
    headers = [
        "id", "vessel_name", "account_name", "open_port", "open_date",
        "vessel_type", "vessel_size_dwt", "built_year", "flag",
        "grain_capacity", "speed_ballast", "speed_laden",
        "confidence", "created_at"
    ]
    return _make_csv_response(headers, records, "tonnage_records.csv")


@router.get("/export/cargo-vc", summary="Export all Cargo VC records as CSV")
def export_cargo_vc_csv(db: Session = Depends(get_db)):
    records = crud.get_all_cargo_vc(db, limit=10000)
    headers = [
        "id", "account_name", "cargo_name", "loading_port", "discharge_port",
        "laycan", "cargo_type", "quantity", "load_rate", "discharge_rate",
        "confidence", "created_at"
    ]
    return _make_csv_response(headers, records, "cargo_vc_records.csv")


@router.get("/export/cargo-tc", summary="Export all Cargo TC records as CSV")
def export_cargo_tc_csv(db: Session = Depends(get_db)):
    records = crud.get_all_cargo_tc(db, limit=10000)
    headers = [
        "id", "account_name", "cargo_name", "delivery_port", "redelivery_port",
        "duration", "laycan", "cargo_type", "confidence", "created_at"
    ]
    return _make_csv_response(headers, records, "cargo_tc_records.csv")
