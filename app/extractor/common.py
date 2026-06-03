"""
Shared extraction utilities used across all email types.
"""

import re
from typing import Optional


def clean_text(text: str) -> str:
    """Normalize whitespace and strip leading/trailing spaces."""
    text = re.sub(r'\r\n', '\n', text)
    text = re.sub(r'[ \t]+', ' ', text)
    return text.strip()


def extract_account_name(text: str, subject: str = "") -> Optional[str]:
    """
    Try to extract the sender company / account name.
    Looks for company signatures, ACC lines, A/C lines.
    """
    upper = text.upper()

    # Pattern: ACC <Company Name>
    m = re.search(r'\bACC\s+([A-Z][A-Z\s]+?(?:LIMITED|LTD|INC|CO|CORP|DMCC|SHIPPING))', upper)
    if m:
        return m.group(1).strip().title()

    # Pattern: A/C <Company Name>
    m = re.search(r'\bA/C\s+([A-Z][A-Z\s]+(?:LIMITED|LTD|INC|CO|CORP|DMCC|SHIPPING)?)', upper)
    if m:
        return m.group(1).strip().title()

    # Pattern: company name in header block (e.g. "PRIME MARITIME INC")
    patterns = [
        r'([A-Z][A-Z\s]+(?:MARITIME|SHIPPING|CHARTERING|BROKERS?|DMCC|INC|LTD|LIMITED|CO\.?))',
    ]
    for pat in patterns:
        m = re.search(pat, text.upper())
        if m:
            name = m.group(1).strip()
            if len(name) > 4:
                return name.title()

    return None


def extract_laycan(text: str) -> Optional[str]:
    """Extract laycan / open date window from text."""
    upper = text.upper()

    # LAYCAN: 10-17 JUNE or LAYCAN: MID JULY 2026
    m = re.search(
        r'LAY\s*CAN\s*[:\-]?\s*([A-Z0-9\s\-/]+?(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)[A-Z0-9\s\-/]*?)(?:\n|COM|$)',
        upper
    )
    if m:
        return m.group(1).strip()

    # LC 10-17 JUNE (TC style)
    m = re.search(
        r'\bLC\s+([A-Z0-9\s\-/]+?(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)[A-Z0-9\s\-/]*?)(?:\n|$)',
        upper
    )
    if m:
        return m.group(1).strip()

    # Date range like "25 June - 5 July" or "16-20 July"
    m = re.search(
        r'(\d{1,2}[\s\-]+(?:JAN|FEB|MAR|APR|MAY|JUN|JUNE|JUL|JULY|AUG|SEP|OCT|NOV|DEC)[A-Z]*'
        r'(?:\s*[\-–]\s*\d{1,2}[\s\-]+(?:JAN|FEB|MAR|APR|MAY|JUN|JUNE|JUL|JULY|AUG|SEP|OCT|NOV|DEC)[A-Z]*)?'
        r'(?:\s+\d{4})?)',
        upper
    )
    if m:
        return m.group(1).strip()

    return None


def extract_cargo_type(text: str, cargo_name: Optional[str] = None) -> Optional[str]:
    """Infer cargo type from cargo name or text keywords."""
    upper = text.upper()

    cargo_type_map = {
        "GRAIN": ["GRAIN", "WHEAT", "CORN", "MAIZE", "SOYA", "SOYBEAN", "BARLEY", "RICE"],
        "COAL": ["COAL", "COKE", "COKING COAL", "STEAM COAL"],
        "STEEL": ["STEEL", "HRC", "HOT ROLLED", "IRON", "SCRAP", "BILLETS", "REBAR"],
        "FERTILIZER": ["UREA", "DAP", "MOP", "FERTILIZER", "POTASH", "AMMONIA"],
        "CEMENT/CLINKER": ["CLINKER", "CEMENT"],
        "BULK_MINERALS": ["IRON ORE", "BAUXITE", "MANGANESE", "CHROME", "SLAG", "IRON SLAG"],
        "AGRI": ["MOLASSES", "SUGAR", "SUNFLOWER", "PALM"],
        "GENERAL": ["GENERAL CARGO", "LAWFULS", "GENS", "STEELS/GENS"],
    }

    check_text = upper
    if cargo_name:
        check_text = cargo_name.upper() + " " + upper

    for cargo_type, keywords in cargo_type_map.items():
        for kw in keywords:
            if kw in check_text:
                return cargo_type

    return "BULK"
