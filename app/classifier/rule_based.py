"""
Rule-based keyword scoring classifier for shipping emails.
Each category has weighted keywords derived from real sample emails.
"""

from typing import Tuple, Dict

# ---------------------------------------------------------------------------
# Keyword dictionaries with weights
# Higher weight = stronger signal for that category
# ---------------------------------------------------------------------------

TONNAGE_KEYWORDS: Dict[str, int] = {
    # Strong signals
    "OPEN": 5,
    "DWT": 6,
    "LOA": 5,
    "BUILT": 4,
    "BULK CARRIER": 6,
    "SCRUBBER": 4,
    "GRAIN CAP": 5,
    "GRAIN CAPACITY": 5,
    "HO/HA": 5,
    "BALLAST": 3,
    "LADEN": 3,
    "CRANES": 4,
    "GRAB": 3,
    "HATCH": 3,
    "SPEED/CONS": 4,
    "SPD/CONS": 4,
    "SPEED & CONSUMPTION": 4,
    "VESSEL": 3,
    "VSL": 3,
    "MV ": 4,
    "M/V": 4,
    "FLAG": 3,
    "CLASS": 2,
    "IMO": 3,
    "MMSI": 3,
    "SDBC": 4,
    "SDSTBC": 4,
    "OPEN PORT": 5,
    "OPEN DATE": 5,
    "OWS OPEN": 6,
    "DIRECT OWS": 5,
    "TONNAGE LIST": 6,
    "PROPOSE FOR THE BELOW TONNAGE": 7,
    "PLS PROPOSE": 4,
    "PPSE SUIT": 4,
    "O/A": 4,
    "SCANTLING": 3,
    "TPC": 3,
    "GRT": 3,
    "GT/NT": 3,
    "BALE": 3,
    "CBM": 3,
    "LSFO": 2,
    "MGO": 2,
    "BUNKER": 2,
    "KNOTS": 3,
}

CARGO_VC_KEYWORDS: Dict[str, int] = {
    # Strong signals
    "LOAD PORT": 7,
    "LOADING PORT": 7,
    "DISCHARGE PORT": 7,
    "DISCHARGING PORT": 7,
    "LAYCAN": 6,
    "LAY CAN": 6,
    "MTS": 4,
    "MT ": 3,
    "PWWD": 5,
    "SSHEX": 4,
    "FIOS": 5,
    "FILO": 4,
    "MOLOCHOPT": 5,
    "MOLOO": 4,
    "CARGO": 4,
    "VOYAGE": 4,
    "VC": 3,
    "LOAD RATE": 5,
    "DISCHARGE RATE": 5,
    "COM :": 3,
    "COMM:": 3,
    "TTL": 3,
    "PCT TTL": 4,
    "OFFER FIRM": 5,
    "FIRM CARGO": 6,
    "FULY FIRM": 5,
    "POL:": 6,
    "POD:": 6,
    "LP:": 5,
    "DP:": 5,
    "IRON SLAG": 4,
    "UREA": 4,
    "HRC": 4,
    "STEEL": 3,
    "GRAIN": 3,
    "COAL": 3,
    "CLINKER": 3,
    "FERTILIZER": 3,
    "BULK": 2,
    "IN BULK": 3,
    "CQD": 4,
    "FHINC": 4,
}

CARGO_TC_KEYWORDS: Dict[str, int] = {
    # Strong signals
    "DELIVERY": 6,
    "DELY": 6,
    "REDELIVERY": 7,
    "REDEL": 7,
    "DURATION": 6,
    "TCT": 7,
    "1 TCT": 7,
    "TIME CHARTER": 7,
    "T/C": 5,
    "TC": 3,
    "DAYS WOG": 5,
    "MONTHS WOG": 5,
    "WOG": 4,
    "ADDCOM": 5,
    "ADDOM": 5,
    "ADDCOM PUS": 6,
    "SMX": 4,
    "UMX": 4,
    "SUPRA": 4,
    "ULTRA": 3,
    "PANAMAX": 3,
    "HANDYMAX": 3,
    "HANDYSIZE": 3,
    "LC ": 4,
    "LAYCAN": 3,
    "PERIOD": 3,
    "SHORT PERIOD": 4,
    "1-3 YEARS": 4,
    "INDEX": 3,
    "FLAT OR INDEX": 4,
    "ACC ": 4,
    "A/C ": 5,
    "WORLDWIDE": 3,
    "SEASIA": 3,
    "NOPAC": 3,
    "CHINA / NOPAC": 5,
    "DELIVERY TM": 5,
    "DELY WW": 5,
    "DELY TO": 5,
    "REDEL:": 6,
    "REDEL ": 5,
}


def score_text(text: str, keywords: Dict[str, int]) -> int:
    """Sum weights of all keywords found in text."""
    upper_text = text.upper()
    score = 0
    for kw, weight in keywords.items():
        if kw.upper() in upper_text:
            score += weight
    return score


def classify(text: str) -> Tuple[str, float]:
    """
    Classify email text into one of three categories.

    Returns:
        (category, confidence) where category is one of:
        'TONNAGE', 'CARGO_VC', 'CARGO_TC'
        and confidence is a float 0-1
    """
    tonnage_score = score_text(text, TONNAGE_KEYWORDS)
    vc_score = score_text(text, CARGO_VC_KEYWORDS)
    tc_score = score_text(text, CARGO_TC_KEYWORDS)

    scores = {
        "TONNAGE": tonnage_score,
        "CARGO_VC": vc_score,
        "CARGO_TC": tc_score,
    }

    total = sum(scores.values())
    if total == 0:
        return "TONNAGE", 0.33  # default fallback

    best_category = max(scores, key=scores.get)
    confidence = scores[best_category] / total

    return best_category, round(confidence, 4)


def get_all_scores(text: str) -> Dict[str, int]:
    """Return raw scores for all categories (useful for debugging)."""
    return {
        "TONNAGE": score_text(text, TONNAGE_KEYWORDS),
        "CARGO_VC": score_text(text, CARGO_VC_KEYWORDS),
        "CARGO_TC": score_text(text, CARGO_TC_KEYWORDS),
    }
