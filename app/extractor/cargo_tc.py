"""
Extractor for Cargo TC (Time Charter) emails.
Extracts: account_name, cargo_name, delivery_port, redelivery_port, duration, laycan, cargo_type
"""

import re
from typing import Dict, Any, List, Optional
from app.extractor.common import clean_text, extract_account_name, extract_laycan, extract_cargo_type


def extract_tc_entries(text: str) -> List[Dict[str, Any]]:
    """Extract one or more TC cargo entries from the email."""
    entries = []

    # Split on separator lines
    blocks = re.split(r'[+\-]{5,}|(?=\bACC\s|\bA/C\s)', text)

    for block in blocks:
        entry = _extract_single_tc_entry(block)
        if entry and (entry.get("delivery_port") or entry.get("cargo_name") or entry.get("duration")):
            entries.append(entry)

    if not entries:
        entry = _extract_single_tc_entry(text)
        if entry:
            entries.append(entry)

    return entries


def _extract_single_tc_entry(text: str) -> Dict[str, Any]:
    """Extract TC fields from a single block."""
    upper = text.upper()
    result: Dict[str, Any] = {}

    # --- Account Name ---
    m = re.search(r'(?:ACC|A/C)\s+([A-Z][A-Z\s]+(?:LIMITED|LTD|INC|CO|CORP|DMCC|SHIPPING)?)', upper)
    if m:
        result["account_name"] = m.group(1).strip().title()

    # --- Cargo Name ---
    # "1 TCT WITH GRAINS" or "1 TCT WITH CLINKER TO BDESH"
    m = re.search(r'(?:\d\s+)?TCT\s+WITH\s+([A-Z][A-Z\s/]+?)(?:\s+TO\s+[A-Z]+|\n|$)', upper)
    if m:
        result["cargo_name"] = m.group(1).strip().title()
    elif not result.get("cargo_name"):
        m = re.search(r'(?:\d\s+)?TCT\s+WITH\s+([A-Z][A-Z\s/]+)', upper)
        if m:
            result["cargo_name"] = m.group(1).strip().title()

    # --- Delivery Port ---
    # "DELIVERY TM VANCOUVER" or "DELY TO MAKE SANGATTA"
    m = re.search(
        r'(?:DELIVERY|DELY)\s+(?:TM|TO\s+MAKE|TO)?\s+([A-Z][A-Z\s,\(\)]+?)(?:\n|LC\s|LAYCAN|REDEL|$)',
        upper
    )
    if m:
        result["delivery_port"] = m.group(1).strip().title()

    # "Delivery: ECI"
    m = re.search(r'DELIVERY\s*[:\-]\s*([A-Z][A-Z\s]+?)(?:\n|$)', upper)
    if m:
        result["delivery_port"] = m.group(1).strip().title()

    # --- Redelivery Port ---
    # "REDELIVERY CHITTAGONG" or "REDEL: MED"
    m = re.search(
        r'(?:REDELIVERY|REDEL)\s*[:\-]?\s*([A-Z][A-Z\s,]+?)(?:\n|DURATION|$)',
        upper
    )
    if m:
        result["redelivery_port"] = m.group(1).strip().title()

    # "Redel: Med via GOA transit"
    m = re.search(r'REDEL\s*[:\-]\s*([A-Z][A-Z\s]+?)(?:\n|$)', upper)
    if m:
        result["redelivery_port"] = m.group(1).strip().title()

    # --- Duration ---
    # "DURATION ABT 30 DAYS WOG" or "abt 35-40 days wog"
    m = re.search(
        r'DURATION\s+(?:ABT\s+)?([\d\-]+)\s*(?:DAYS?|MONTHS?)\s*(?:WOG)?',
        upper
    )
    if m:
        result["duration"] = m.group(1).strip() + " DAYS"
    else:
        # "Duration: abt 35-40 days wog"
        m = re.search(r'DURATION\s*[:\-]\s*(?:ABT\s+)?([\d\-]+\s*(?:DAYS?|MONTHS?)(?:\s+WOG)?)', upper)
        if m:
            result["duration"] = m.group(1).strip()

    # "1-3 YEARS" period
    m = re.search(r'(\d[\d\-]+\s*(?:YEARS?|MONTHS?))\s+(?:TRY\s+)?(?:SHORT\s+)?PERIOD', upper)
    if m:
        result["duration"] = m.group(1).strip()

    # --- Laycan ---
    laycan = extract_laycan(text)
    if laycan:
        result["laycan"] = laycan

    # --- Cargo Type ---
    cargo_type = extract_cargo_type(text, result.get("cargo_name"))
    result["cargo_type"] = cargo_type

    return result


def extract_cargo_tc(text: str, subject: str = "") -> Dict[str, Any]:
    """
    Main extractor for Cargo TC emails.
    Returns structured data dict.
    """
    text = clean_text(text)
    account_name = extract_account_name(text, subject)
    entries = extract_tc_entries(text)

    # Enrich with top-level account name if not found per entry
    for e in entries:
        if not e.get("account_name"):
            e["account_name"] = account_name

    return {
        "account_name": account_name,
        "tc_requirements": entries,
        "raw_tc_count": len(entries),
    }
