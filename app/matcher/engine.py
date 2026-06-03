"""
Vessel-to-Cargo Matching Engine — no LLM, pure scoring logic.

Algorithm:
  For a given vessel, score every VC and TC cargo requirement on:
  1. Port proximity  (exact match = 100, same region = 60, anywhere = 20)
  2. Size suitability (vessel DWT vs cargo quantity)
  3. Date compatibility (open date overlaps with laycan window)
  4. Cargo type fit   (bulk carrier suitable for grain/coal/steel/etc.)

Returns ranked list of matches with score 0-100 and reasoning.
"""

import re
from typing import List, Dict, Any, Optional
from app.database.models import TonnageRecord, CargoVCRecord, CargoTCRecord

# ---------------------------------------------------------------------------
# Port region groupings — vessels near same region score higher
# ---------------------------------------------------------------------------

PORT_REGIONS = {
    "EAST_ASIA":    ["CHINA", "JAPAN", "KOREA", "TAIWAN", "HONG KONG", "BUSAN",
                     "SHANGHAI", "GUANGZHOU", "TIANJIN", "XIAMEN", "QINGDAO",
                     "NINGBO", "DALIAN", "MANILA", "PHILIPPINES"],
    "SE_ASIA":      ["SINGAPORE", "MALAYSIA", "INDONESIA", "THAILAND", "VIETNAM",
                     "MYANMAR", "CAMBODIA", "SAMALAJU", "VUNG ANG", "MANILA",
                     "KOH SI CHANG", "BANGKOK"],
    "SOUTH_ASIA":   ["INDIA", "PAKISTAN", "BANGLADESH", "SRI LANKA", "MUMBAI",
                     "CHITTAGONG", "COLOMBO", "KARACHI", "GWADAR", "KANDLA",
                     "CHENNAI", "HALDIA", "PARADIP"],
    "MIDDLE_EAST":  ["OMAN", "UAE", "SAUDI", "KUWAIT", "QATAR", "BAHRAIN",
                     "MUSCAT", "DUBAI", "JEDDAH", "BUSHEHR", "DOHA", "JUBAIL"],
    "EUROPE":       ["ROTTERDAM", "HAMBURG", "ANTWERP", "AMSTERDAM", "BILBAO",
                     "BARCELONA", "GENOA", "ISTANBUL", "PIRAEUS", "ODESSA",
                     "CONSTANTA", "ISKENDERUN", "MED"],
    "WEST_AFRICA":  ["LAGOS", "DAKAR", "ABIDJAN", "ACCRA", "DOUALA"],
    "EAST_AFRICA":  ["MOMBASA", "DAR ES SALAAM", "DJIBOUTI"],
    "N_AMERICA":    ["HOUSTON", "NEW YORK", "BALTIMORE", "NORFOLK", "NEW ORLEANS",
                     "VANCOUVER", "MONTREAL"],
    "S_AMERICA":    ["SANTOS", "RIO", "PARANAGUA", "ROSARIO", "BUENAVENTURA"],
    "OCEANIA":      ["AUSTRALIA", "NEWCASTLE", "PORT HEDLAND", "DAMPIER", "GLADSTONE"],
}

def _get_region(port_str: str) -> Optional[str]:
    if not port_str:
        return None
    upper = port_str.upper()
    for region, keywords in PORT_REGIONS.items():
        for kw in keywords:
            if kw in upper:
                return region
    return None


def _port_score(vessel_port: Optional[str], cargo_port: Optional[str]) -> int:
    """Score port compatibility 0-100."""
    if not vessel_port or not cargo_port:
        return 30  # unknown — neutral

    v = vessel_port.upper()
    c = cargo_port.upper()

    # Exact match
    if v == c or v in c or c in v:
        return 100

    # Same region
    vr = _get_region(vessel_port)
    cr = _get_region(cargo_port)
    if vr and cr and vr == cr:
        return 65

    # Adjacent regions
    adjacency = {
        "EAST_ASIA": ["SE_ASIA"],
        "SE_ASIA": ["EAST_ASIA", "SOUTH_ASIA"],
        "SOUTH_ASIA": ["SE_ASIA", "MIDDLE_EAST"],
        "MIDDLE_EAST": ["SOUTH_ASIA", "EUROPE"],
        "EUROPE": ["MIDDLE_EAST", "N_AMERICA", "WEST_AFRICA"],
    }
    if vr and cr and cr in adjacency.get(vr, []):
        return 40

    return 15  # Different regions, still possible


def _parse_quantity_mt(qty_str: Optional[str]) -> Optional[float]:
    """Try to extract MT number from quantity string."""
    if not qty_str:
        return None
    # "15,000 - 20,000 MTS" → take midpoint
    nums = re.findall(r'[\d,]+', qty_str)
    if len(nums) >= 2:
        try:
            a = float(nums[0].replace(',', ''))
            b = float(nums[1].replace(',', ''))
            return (a + b) / 2
        except Exception:
            pass
    elif len(nums) == 1:
        try:
            return float(nums[0].replace(',', ''))
        except Exception:
            pass
    return None


def _size_score(vessel_dwt: Optional[int], cargo_qty: Optional[str]) -> int:
    """Score DWT vs cargo quantity compatibility."""
    if not vessel_dwt:
        return 50  # unknown vessel size

    qty = _parse_quantity_mt(cargo_qty)
    if not qty:
        return 50  # unknown quantity

    # Ideal: cargo = 85-95% of DWT
    ratio = qty / vessel_dwt
    if 0.80 <= ratio <= 0.97:
        return 100
    elif 0.65 <= ratio < 0.80:
        return 75
    elif 0.97 < ratio <= 1.05:
        return 60   # slight overload risk
    elif 0.50 <= ratio < 0.65:
        return 45
    elif ratio > 1.05:
        return 10   # cargo too large for vessel
    else:
        return 30   # vessel much larger than cargo


def _date_score(open_date: Optional[str], laycan: Optional[str]) -> int:
    """Score date compatibility — simple keyword overlap."""
    if not open_date or not laycan:
        return 50  # unknown

    MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUNE",
              "JUL", "JULY", "AUG", "SEP", "OCT", "NOV", "DEC"]

    od = open_date.upper()
    lc = laycan.upper()

    # Extract month from each
    od_month = next((m for m in MONTHS if m in od), None)
    lc_month = next((m for m in MONTHS if m in lc), None)

    if od_month and lc_month:
        # Normalize JUNE→JUN, JULY→JUL
        od_month = od_month[:3]
        lc_month = lc_month[:3]
        if od_month == lc_month:
            return 90
        # Adjacent months
        idx = ["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"]
        try:
            oi = idx.index(od_month)
            li = idx.index(lc_month)
            if abs(oi - li) == 1:
                return 60
            elif abs(oi - li) == 2:
                return 30
        except ValueError:
            pass

    return 20


CARGO_TYPE_FIT = {
    "BULK CARRIER": ["GRAIN", "COAL", "STEEL", "FERTILIZER", "CEMENT/CLINKER",
                     "BULK_MINERALS", "AGRI", "GENERAL", "BULK"],
    "BULK CARRIER (SCRUBBER)": ["GRAIN", "COAL", "STEEL", "FERTILIZER",
                                 "CEMENT/CLINKER", "BULK_MINERALS", "AGRI", "BULK"],
    "TANKER": [],
    "CONTAINER": [],
}

def _cargo_type_score(vessel_type: Optional[str], cargo_type: Optional[str]) -> int:
    if not vessel_type or not cargo_type:
        return 50
    suitable = CARGO_TYPE_FIT.get(vessel_type.upper(), [])
    if cargo_type.upper() in [s.upper() for s in suitable]:
        return 100
    return 10


# ---------------------------------------------------------------------------
# Main matching functions
# ---------------------------------------------------------------------------

def match_vessel_to_cargoes(vessel: TonnageRecord,
                             vc_cargoes: List[CargoVCRecord],
                             tc_cargoes: List[CargoTCRecord],
                             top_n: int = 10) -> List[Dict[str, Any]]:
    """
    Score a vessel against all VC and TC cargo requirements.
    Returns top_n matches sorted by score descending.
    """
    matches = []

    for cargo in vc_cargoes:
        port_s  = _port_score(vessel.open_port, cargo.loading_port)
        size_s  = _size_score(vessel.vessel_size_dwt, cargo.quantity)
        date_s  = _date_score(vessel.open_date, cargo.laycan)
        type_s  = _cargo_type_score(vessel.vessel_type, cargo.cargo_type)

        # Weighted average: port 35%, size 25%, date 25%, type 15%
        total = round(port_s * 0.35 + size_s * 0.25 + date_s * 0.25 + type_s * 0.15)

        matches.append({
            "match_type": "CARGO_VC",
            "cargo_id": cargo.id,
            "cargo_name": cargo.cargo_name,
            "cargo_type": cargo.cargo_type,
            "quantity": cargo.quantity,
            "loading_port": cargo.loading_port,
            "discharge_port": cargo.discharge_port,
            "laycan": cargo.laycan,
            "account_name": cargo.account_name,
            "score": total,
            "score_breakdown": {
                "port_match": port_s,
                "size_fit": size_s,
                "date_overlap": date_s,
                "cargo_type_fit": type_s,
            },
            "match_label": _score_label(total),
        })

    for tc in tc_cargoes:
        port_s  = _port_score(vessel.open_port, tc.delivery_port)
        size_s  = 70   # TC doesn't specify quantity — assume moderate fit
        date_s  = _date_score(vessel.open_date, tc.laycan)
        type_s  = _cargo_type_score(vessel.vessel_type, tc.cargo_type)

        total = round(port_s * 0.40 + size_s * 0.20 + date_s * 0.25 + type_s * 0.15)

        matches.append({
            "match_type": "CARGO_TC",
            "cargo_id": tc.id,
            "cargo_name": tc.cargo_name,
            "cargo_type": tc.cargo_type,
            "quantity": None,
            "loading_port": tc.delivery_port,
            "discharge_port": tc.redelivery_port,
            "laycan": tc.laycan,
            "account_name": tc.account_name,
            "duration": tc.duration,
            "score": total,
            "score_breakdown": {
                "port_match": port_s,
                "size_fit": size_s,
                "date_overlap": date_s,
                "cargo_type_fit": type_s,
            },
            "match_label": _score_label(total),
        })

    matches.sort(key=lambda x: x["score"], reverse=True)
    return matches[:top_n]


def match_cargo_to_vessels(cargo: CargoVCRecord,
                            vessels: List[TonnageRecord],
                            top_n: int = 10) -> List[Dict[str, Any]]:
    """
    Score a VC cargo requirement against all available vessels.
    Returns top_n matches sorted by score.
    """
    matches = []

    for vessel in vessels:
        port_s  = _port_score(vessel.open_port, cargo.loading_port)
        size_s  = _size_score(vessel.vessel_size_dwt, cargo.quantity)
        date_s  = _date_score(vessel.open_date, cargo.laycan)
        type_s  = _cargo_type_score(vessel.vessel_type, cargo.cargo_type)

        total = round(port_s * 0.35 + size_s * 0.25 + date_s * 0.25 + type_s * 0.15)

        matches.append({
            "vessel_id": vessel.id,
            "vessel_name": vessel.vessel_name,
            "vessel_type": vessel.vessel_type,
            "vessel_size_dwt": vessel.vessel_size_dwt,
            "open_port": vessel.open_port,
            "open_date": vessel.open_date,
            "account_name": vessel.account_name,
            "score": total,
            "score_breakdown": {
                "port_match": port_s,
                "size_fit": size_s,
                "date_overlap": date_s,
                "cargo_type_fit": type_s,
            },
            "match_label": _score_label(total),
        })

    matches.sort(key=lambda x: x["score"], reverse=True)
    return matches[:top_n]


def _score_label(score: int) -> str:
    if score >= 80:
        return "EXCELLENT"
    elif score >= 65:
        return "GOOD"
    elif score >= 50:
        return "FAIR"
    else:
        return "POOR"
