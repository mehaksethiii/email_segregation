"""
Extractor for Tonnage (Open Vessel) emails.

Extracts per vessel:
  vessel_name, vessel_size_dwt, vessel_type, built_year, flag,
  open_port, open_date, grain_capacity, speed_ballast, speed_laden

Handles emails with 1 to N vessels — every line is checked independently
so a single email listing 10 vessels yields 10 separate records.

No LLM / no external API — pure regex + heuristics.
Runs in microseconds per email, scales to any volume.
"""

import re
from typing import Dict, Any, List, Optional
from app.extractor.common import clean_text, extract_account_name


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def extract_tonnage(text: str, subject: str = "") -> Dict[str, Any]:
    text = clean_text(text)
    account_name = extract_account_name(text, subject)
    vessels = extract_vessel_entries(text)

    for v in vessels:
        v["account_name"] = account_name

    return {
        "account_name": account_name,
        "vessels": vessels,
        "raw_vessel_count": len(vessels),
    }


# ---------------------------------------------------------------------------
# Multi-vessel extractor
# ---------------------------------------------------------------------------

def extract_vessel_entries(text: str) -> List[Dict[str, Any]]:
    """
    Walk through the email and extract every vessel entry found.
    Three pass strategy:
      Pass 1 — inline one-liner format:  MV NAME DWT 56564 OPEN PORT O/A DATE
      Pass 2 — bracketed format:         NAME (93K – SCRUBBER / 2011) – OPEN PORT DATE
      Pass 3 — slash format:             MV NAME/51K/09 - PORT, DATE ONW
    If still nothing, fall back to a particulars-block scan.
    """
    vessels: List[Dict[str, Any]] = []

    vessels.extend(_pass1_mv_inline(text))
    vessels.extend(_pass2_named_bracket(text))
    vessels.extend(_pass3_slash_format(text))

    if not vessels:
        v = _pass4_particulars_block(text)
        if v:
            vessels.append(v)

    return _deduplicate(vessels)


# ---------------------------------------------------------------------------
# Pass 1 — "MV SHENG AN HAI DWT 56564 OPEN XIAMEN, CHINA O/A 2ND JUNE 2026"
# ---------------------------------------------------------------------------

_P1 = re.compile(
    r'(?:MV|M/V)\s+'
    r'([A-Z][A-Z0-9 ]+?)'          # vessel name
    r'\s+DWT\s*([\d,\.]+)'          # DWT
    r'\s+OPEN\s+'
    r'([A-Z][A-Z ,\.]+?)'           # open port
    r'\s+O/A\s+'
    r'(\d+(?:ST|ND|RD|TH)?\s+[A-Z]+(?:\s+\d{4})?)',  # open date
    re.IGNORECASE,
)

def _pass1_mv_inline(text: str) -> List[Dict[str, Any]]:
    results = []
    for m in _P1.finditer(text):
        results.append({
            "vessel_name": m.group(1).strip().upper(),
            "vessel_size_dwt": _parse_dwt(m.group(2)),
            "open_port": m.group(3).strip().title(),
            "open_date": m.group(4).strip(),
            "vessel_type": _infer_vessel_type(text),
        })
    return results


# ---------------------------------------------------------------------------
# Pass 2 — "SARONIC CHAMPION (93K – SCRUBBER FITTED / 2011) – OPEN VUNG ANG, VIETNAM 08-12 JUNE"
# ---------------------------------------------------------------------------

_P2 = re.compile(
    r'([A-Z][A-Z ]+?)'              # vessel name
    r'\s*\((\d+K?)\s*[–\-]'        # DWT like 93K
    r'[^)]*?\)'                     # rest of bracket (scrubber, year, etc.)
    r'\s*[–\-]\s*OPEN\s+'
    r'([A-Z][A-Z ,\.]+?),?\s*'     # port
    r'([A-Z]+)\s+'                  # country
    r'(\d{1,2}[-–]\d{1,2}\s+[A-Z]+)',  # date range
    re.IGNORECASE,
)

_P2_YEAR = re.compile(r'/\s*(\d{4})\s*\)')

def _pass2_named_bracket(text: str) -> List[Dict[str, Any]]:
    results = []
    for m in _P2.finditer(text):
        # Try to pull built year from inside the bracket
        bracket_text = text[m.start():m.start() + 80]
        yr_m = _P2_YEAR.search(bracket_text)
        built_year = int(yr_m.group(1)) if yr_m else None

        results.append({
            "vessel_name": m.group(1).strip().upper(),
            "vessel_size_dwt": _parse_dwt_k(m.group(2)),
            "open_port": f"{m.group(3).strip()}, {m.group(4).strip()}".title(),
            "open_date": m.group(5).strip(),
            "vessel_type": _infer_vessel_type(text),
            "built_year": built_year,
        })
    return results


# ---------------------------------------------------------------------------
# Pass 3 — "MV TRUE FRIEND/51K/09 - BEJAIA, 1ST JUNE ONW"
# ---------------------------------------------------------------------------

_P3 = re.compile(
    r'(?:MV|M/V)\s+([A-Z][A-Z ]+?)'
    r'/(\d+K?)/\s*\d+\s*[-–]\s*'
    r'([A-Z][A-Z ,]+?),?\s+'
    r'(\d+(?:ST|ND|RD|TH)?\s+[A-Z]+)',
    re.IGNORECASE,
)

def _pass3_slash_format(text: str) -> List[Dict[str, Any]]:
    results = []
    for m in _P3.finditer(text):
        results.append({
            "vessel_name": m.group(1).strip().upper(),
            "vessel_size_dwt": _parse_dwt_k(m.group(2)),
            "open_port": m.group(3).strip().title(),
            "open_date": m.group(4).strip(),
            "vessel_type": _infer_vessel_type(text),
        })
    return results


# ---------------------------------------------------------------------------
# Pass 4 — detailed particulars block (single vessel, many fields)
# ---------------------------------------------------------------------------

def _pass4_particulars_block(text: str) -> Optional[Dict[str, Any]]:
    upper = text.upper()
    result: Dict[str, Any] = {}

    # Vessel name
    m = re.search(r'(?:M/V[:\s]+|MV\s+)([A-Z][A-Z ]+?)(?:\n|$)', upper)
    if m:
        result["vessel_name"] = m.group(1).strip()

    # DWT
    m = re.search(r'(?:DWT|MTDW|MTDWT)\s*([\d,\.]+)', upper)
    if m:
        result["vessel_size_dwt"] = _parse_dwt(m.group(1))

    # Built year
    m = re.search(r'BUILT[:\s]+(\d{4})', upper)
    if m:
        result["built_year"] = int(m.group(1))

    # Flag
    m = re.search(r'FLAG[:\s]+([A-Z]+(?:\s[A-Z]+)?)', upper)
    if m:
        result["flag"] = m.group(1).strip().title()

    # Grain capacity
    m = re.search(r'GRAIN\s*(?:CAP|CAPACITY)?[:\s]*([\d,]+)\s*(?:CBM|M3)?', upper)
    if m:
        result["grain_capacity"] = _parse_int(m.group(1))

    # Speed/consumption  — "14.0/32 BALLAST  13.5/31 LADEN"
    m = re.search(r'([\d\.]+)\s*/\s*[\d\.]+\s+BALLAST', upper)
    if m:
        result["speed_ballast"] = m.group(1).strip() + " KN"
    m = re.search(r'([\d\.]+)\s*/\s*[\d\.]+\s+LADEN', upper)
    if m:
        result["speed_laden"] = m.group(1).strip() + " KN"

    # Open port
    m = re.search(
        r'OPEN\s+([A-Z][A-Z ,\.]+?)'
        r'(?:\s+O/A\s+|\s+)(\d+(?:ST|ND|RD|TH)?\s+[A-Z]+(?:\s+\d{4})?)',
        upper
    )
    if m:
        result["open_port"] = m.group(1).strip().title()
        result["open_date"] = m.group(2).strip()

    result["vessel_type"] = _infer_vessel_type(text)

    return result if result.get("vessel_name") else None


# ---------------------------------------------------------------------------
# Shared field enrichment — applied to every vessel dict after all passes
# ---------------------------------------------------------------------------

def _enrich_vessel(vessel: Dict[str, Any], full_text: str) -> Dict[str, Any]:
    """
    Pull extra fields from the full email text that aren't in the inline line.
    Only fills fields not already set by the primary pass.
    """
    upper = full_text.upper()

    # Built year — "BUILT 2011" or "/ 2011"
    if not vessel.get("built_year"):
        m = re.search(r'BUILT[:\s/]+(\d{4})', upper)
        if not m:
            m = re.search(r'/\s*(\d{4})\s*[)\s]', upper)
        if m:
            year = int(m.group(1))
            if 1970 <= year <= 2030:
                vessel["built_year"] = year

    # Flag
    if not vessel.get("flag"):
        m = re.search(r'FLAG[:\s]+([A-Z]+(?:\s[A-Z]+)?)', upper)
        if m:
            vessel["flag"] = m.group(1).strip().title()

    # Grain capacity
    if not vessel.get("grain_capacity"):
        m = re.search(r'GRAIN\s*(?:CAP|CAPACITY)?[:\s]*([\d,]+)\s*(?:CBM|M3)?', upper)
        if m:
            vessel["grain_capacity"] = _parse_int(m.group(1))

    # Speed ballast / laden  "14.0/32 BALLAST  13.5/31 LADEN"
    if not vessel.get("speed_ballast"):
        m = re.search(r'([\d\.]+)\s*/\s*[\d\.]+\s+BALLAST', upper)
        if m:
            vessel["speed_ballast"] = m.group(1).strip() + " KN"
    if not vessel.get("speed_laden"):
        m = re.search(r'([\d\.]+)\s*/\s*[\d\.]+\s+LADEN', upper)
        if m:
            vessel["speed_laden"] = m.group(1).strip() + " KN"

    # Scrubber — note it in vessel type
    if "SCRUBBER" in upper and vessel.get("vessel_type") == "BULK CARRIER":
        vessel["vessel_type"] = "BULK CARRIER (SCRUBBER)"

    return vessel


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def extract_vessel_entries(text: str) -> List[Dict[str, Any]]:
    vessels: List[Dict[str, Any]] = []
    vessels.extend(_pass1_mv_inline(text))
    vessels.extend(_pass2_named_bracket(text))
    vessels.extend(_pass3_slash_format(text))
    if not vessels:
        v = _pass4_particulars_block(text)
        if v:
            vessels.append(v)

    # Enrich every vessel with extra fields from the full email
    vessels = [_enrich_vessel(v, text) for v in vessels]
    return _deduplicate(vessels)


def _infer_vessel_type(text: str) -> str:
    upper = text.upper()
    if "TANKER" in upper or "VLCC" in upper or "SUEZMAX" in upper:
        return "TANKER"
    if "CONTAINER" in upper or "FEEDER" in upper:
        return "CONTAINER"
    if "BULK CARRIER" in upper or "SDBC" in upper or "DWT" in upper:
        return "BULK CARRIER"
    return "BULK CARRIER"


def _parse_dwt(raw: str) -> Optional[int]:
    try:
        return int(float(raw.replace(',', '').replace(' ', '')))
    except Exception:
        return None


def _parse_dwt_k(raw: str) -> Optional[int]:
    raw = raw.strip().upper()
    if raw.endswith('K'):
        try:
            return int(float(raw[:-1])) * 1000
        except Exception:
            return None
    return _parse_dwt(raw)


def _parse_int(raw: str) -> Optional[int]:
    try:
        return int(raw.replace(',', '').replace(' ', ''))
    except Exception:
        return None


def _deduplicate(vessels: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    seen: set = set()
    unique = []
    for v in vessels:
        key = v.get("vessel_name", "")
        if key and key not in seen:
            seen.add(key)
            unique.append(v)
        elif not key:
            unique.append(v)
    return unique
