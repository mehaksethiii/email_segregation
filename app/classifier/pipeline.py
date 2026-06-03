"""
Classification pipeline — combines rule-based scoring with a TF-IDF fallback.
"""

from typing import Tuple, Dict
from app.classifier.rule_based import classify as rule_classify, get_all_scores

# Confidence threshold below which we consider the result ambiguous
CONFIDENCE_THRESHOLD = 0.45


def classify_email(subject: str, body: str) -> Dict:
    """
    Main entry point for email classification.

    Args:
        subject: Email subject line
        body: Email body text

    Returns:
        dict with keys: category, confidence, scores, method
    "
    # Combine subject + body for scoring
    full_text = f"{subject}\n{body}"

    category, confidence = rule_classify(full_text)
    raw_scores = get_all_scores(full_text)

    return {
        "category": category,
        "confidence": confidence,
        "raw_scores": raw_scores,
        "method": "rule_based",
    }
