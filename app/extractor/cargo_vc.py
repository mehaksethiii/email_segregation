"""
Extractor for Cargo VC (Voyage Charter) emails.

Extracts per cargo entry:
  cargo_name, quantity, loading_port, discharge_port,
  laycan, cargo_type, load_rate, discharge_rate

Handles emails with multiple cargo blocks separated by +++ or --- lines.
No LLM. Zero API cost. Scales to any volume.
"""

import re
from typing import Dict, Any, List, Optional
from app.extractor.common import (
    clean_text, extract_account_name,
    extract_laycan, extract_cargo_type,
)

# Terms that appear near MT quantities but are NOT cargo names
_NOT_CARGO = frozenset({
    "FIOS", "FILO", "FIOST", "PWWD", "SSHEX", "FHINC", "CQD",
    "MOLOCHOPT", "MOLOO", "ATTN", "PLEASE", "OFFER", "FIRM",
    "MAX", "MIN", "ABOUT", "ABT", "HERE", "LATER",
})


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def extract_cargo_vc(text: str, subject: str = "") -> Dict[str, Any]:
    text = clean_text(text)
    account_name = extract_account_name(text, subject)
    entries = _extract_cargo_entries(text)
    return {
        "account_name": account_name,
        "cargoes": entries,
        "raw_cargo_count": len(entries),
    }


# ---------------------------------------------------------------------------
# Block splitter
# ---------------------------------------------------------------------------

def _extract_cargo_entries(text: str) -> List[Dict[str, Any]]:
    # Split on +++ or --- separator lines (5+ chars)
    blocks = re.split(r'(?m)^[+\-]{5,}$', text)
    entries = []
    for block in blocks:
        block = block.strip()
        if not block:
            continue
        entry = _extract_single_vc_entry(block)
        if entry and (
            entry.get("cargo_name") or
            entry.get("loading_port") or
            entry.get("discharge_port")
        ):
            entries.append(entry)

    if not entries:
        entry = _extract_single_vc_entry(text)
        if entry:
            entries.append(entry)
    return entries


# ---------------------------------------------------------------------------
# Single block extractor
# ---------------------------------------------------------------------------

def _extract_single_vc_entry(text: str) -> Dict[str, Any]:
    upper = text.upper()
    result: Dict[str, Any] = {}

    # --- Cargo Name ---

    # "20 000 mt HRC max ..."  short code right after MT
    m = re.search(r'[\d,\. ]+\s*(?:MTS?|MT)\s+([A-Z]{2,6})(?:\s+MAX|\s+MIN|\s*\n|$)', upper)
    if m:
        cname = m.group(1).strip()
        if cname not in _NOT_CARGO:
            result["cargo_name"] = _clean_field(cname)

    # "30,000 mts of Urea in bulk"
    m = re.search(
        r'([\d,]+)\s+(?:MTS?|MT)\s+OF\s+([A-Z][A-Z ]+?)(?:\s+IN\s+BULK|\n|$)',
        upper,
    )
    if m:
        result["quantity"] = m.group(1).strip()
        if not result.get("cargo_name"):
            result["cargo_name"] = _clean_field(m.group(2))

    # "20-30,000 mts iron slag in bulk"
    m = re.search(r'[\d,\-\. ]+\s*(?:MTS?|MT)\s+([A-Z][A-Z ]+?)\s+IN\s+BULK', upper)
    if m and not result.get("cargo_name"):
        cname = m.group(1).strip()
        if cname not in _NOT_CARGO:
            result["cargo_name"] = _clean_field(cname)

    # "Cargo: HRC"
    m = re.search(
        r'CARGO\s*[:\-]\s*(?:[\d,]+\s*(?:MTS?|MT)\s+(?:OF\s+)?)?([A-Z][A-Z ,]+?)(?:\n|POL|POD|LOAD|$)',
        upper,
    )
    if m and not result.get("cargo_name"):
        cname = m.group(1).strip()
        if cname not in _NOT_CARGO:
            result["cargo_name"] = _clean_field(cname)

    # Quantity fallback
    if not result.get("quantity"):
        mq = re.search(r'([\d,\. ]+(?:\s*[-]\s*[\d,\. ]+)?\s*(?:MTS?|MT|TONS?))', upper)
        if mq:
            result["quantity"] = mq.group(1).strip()

    # --- Loading Port ---

    m = re.search(
        r'(?:LOAD(?:ING)?\s*PORT)\s*[:\-]?\s*([A-Z][A-Z ,\.+]+?)(?:\n|DISCH|POD|DP:|$)',
        upper,
    )
    if m:
        result["loading_port"] = _clean_field(m.group(1))

    m = re.search(r'\bLP\s*[:\-]\s*([A-Z][A-Z ,\.]+?)(?:\n|DP|POD|$)', upper)
    if m and not result.get("loading_port"):
        result["loading_port"] = _clean_field(m.group(1))

    m = re.search(r'\bPOL\s*[:\-]\s*([A-Z][A-Z ,\.]+?)(?:\n|POD|DP|$)', upper)
    if m and not result.get("loading_port"):
        result["loading_port"] = _clean_field(m.group(1))

    # "Jeddah / Bilbao"
    m = re.search(r'^([A-Z][A-Z ]{2,}?)\s*/\s*([A-Z][A-Z ]{2,}?)$', upper, re.MULTILINE)
    if m and not result.get("loading_port"):
        result["loading_port"] = _clean_field(m.group(1))
        if not result.get("discharge_port"):
            result["discharge_port"] = _clean_field(m.group(2))

    # --- Discharge Port ---

    m = re.search(
        r'(?:DISCH(?:ARGE)?\s*PORT|DP)\s*[:\-]?\s*([A-Z][A-Z ,\.+]+?)(?:\n|LAYCAN|LAY|COMM|COM|$)',
        upper,
    )
    if m and not result.get("discharge_port"):
        result["discharge_port"] = _clean_field(m.group(1))

    m = re.search(r'\bPOD\s*[:\-]\s*([A-Z][A-Z ,\.]+?)(?:\n|LAYCAN|$)', upper)
    if m and not result.get("discharge_port"):
        result["discharge_port"] = _clean_field(m.group(1))

    # --- Load Rate / Discharge Rate ---

    m = re.search(
        r'LOAD\s*RATE\s*[:\-]?\s*([\d,]+\s*(?:MTS?|MT)?\s*(?:PWWD|PDPR|CQD|FHINC)?[A-Z ]*?)(?:\n|DISCH|$)',
        upper,
    )
    if m:
        result["load_rate"] = m.group(1).strip()

    m = re.search(
        r'(?:DISCH(?:ARGE)?\s*RATE)\s*[:\-]?\s*([\d,]+\s*(?:MTS?|MT)?\s*(?:PWWD|PDPR|CQD|FHINC)?[A-Z ]*?)(?:\n|LAYCAN|LAY|$)',
        upper,
    )
    if m:
        result["discharge_rate"] = m.group(1).strip()

    # "4000 mt fhinc / CQD disch"
    m = re.search(
        r'([\d,]+\s*(?:MTS?|MT)\s+(?:FHINC|PWWD|PDPR))\s*/\s*(CQD(?:\s+DISCH)?)',
        upper,
    )
    if m and not result.get("load_rate"):
        result["load_rate"] = m.group(1).strip()
        result["discharge_rate"] = m.group(2).strip()

    # "10000/12000" bare rate numbers
    m = re.search(r'\b(\d{4,6})\s*/\s*(\d{4,6})\b', upper)
    if m and not result.get("load_rate"):
        result["load_rate"] = m.group(1) + " MT/DAY"
        result["discharge_rate"] = m.group(2) + " MT/DAY"

    # --- Laycan ---
    laycan = extract_laycan(text)
    if laycan:
        result["laycan"] = laycan

    # --- Cargo Type ---
    result["cargo_type"] = extract_cargo_type(text, result.get("cargo_name"))

    return result


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _clean_field(raw: str) -> str:
    """Strip, title-case, preserve short abbreviations like HRC, CQD."""
    raw = raw.strip().rstrip(".,;:")
    words = raw.split()
    out = []
    for w in words:
        if len(w) <= 4 and w.isupper():
            out.append(w)
        else:
            out.append(w.capitalize())
    return " ".join(out)
