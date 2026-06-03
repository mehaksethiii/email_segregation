"""
Pydantic schemas for API request/response validation.
"""

from typing import Optional, List, Any, Dict
from pydantic import BaseModel, field_validator
from datetime import datetime


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class EmailInput(BaseModel):
    subject: Optional[str] = ""
    body: str

    @field_validator("body")
    @classmethod
    def body_must_not_be_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Email body must not be empty")
        return v

    model_config = {
        "json_schema_extra": {
            "example": {
                "subject": "OUR DIRECT OWS OPEN AS FOLLOWS",
                "body": "MV SHENG AN HAI DWT 56564 OPEN XIAMEN, CHINA O/A 2ND JUNE 2026"
            }
        }
    }


class BatchEmailInput(BaseModel):
    emails: List[EmailInput]


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class ClassificationResult(BaseModel):
    category: str
    confidence: float
    raw_scores: Dict[str, int]
    method: str
    extracted: Dict[str, Any]
    saved_ids: Optional[List[int]] = None


class TonnageOut(BaseModel):
    id: int
    vessel_name: Optional[str] = None
    account_name: Optional[str] = None
    open_port: Optional[str] = None
    open_date: Optional[str] = None
    vessel_type: Optional[str] = None
    vessel_size_dwt: Optional[int] = None
    built_year: Optional[int] = None
    flag: Optional[str] = None
    grain_capacity: Optional[int] = None
    speed_ballast: Optional[str] = None
    speed_laden: Optional[str] = None
    confidence: Optional[float] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class CargoVCOut(BaseModel):
    id: int
    account_name: Optional[str] = None
    cargo_name: Optional[str] = None
    loading_port: Optional[str] = None
    discharge_port: Optional[str] = None
    laycan: Optional[str] = None
    cargo_type: Optional[str] = None
    quantity: Optional[str] = None
    load_rate: Optional[str] = None
    discharge_rate: Optional[str] = None
    confidence: Optional[float] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class CargoTCOut(BaseModel):
    id: int
    account_name: Optional[str] = None
    cargo_name: Optional[str] = None
    delivery_port: Optional[str] = None
    redelivery_port: Optional[str] = None
    duration: Optional[str] = None
    laycan: Optional[str] = None
    cargo_type: Optional[str] = None
    confidence: Optional[float] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class StatsOut(BaseModel):
    total_tonnage: int
    total_cargo_vc: int
    total_cargo_tc: int


class DeleteResponse(BaseModel):
    success: bool
    message: str
