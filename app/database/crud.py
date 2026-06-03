"""
Database CRUD operations.
"""

from typing import List, Optional
from sqlalchemy.orm import Session
from app.database.models import TonnageRecord, CargoVCRecord, CargoTCRecord


# ---------------------------------------------------------------------------
# Tonnage
# ---------------------------------------------------------------------------

def create_tonnage(db: Session, data: dict) -> TonnageRecord:
    record = TonnageRecord(**data)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_all_tonnage(db: Session, skip: int = 0, limit: int = 100) -> List[TonnageRecord]:
    return db.query(TonnageRecord).order_by(TonnageRecord.created_at.desc()).offset(skip).limit(limit).all()


def search_tonnage(db: Session, q: str) -> List[TonnageRecord]:
    q = f"%{q}%"
    return db.query(TonnageRecord).filter(
        TonnageRecord.vessel_name.ilike(q) |
        TonnageRecord.open_port.ilike(q) |
        TonnageRecord.account_name.ilike(q)
    ).all()


def delete_tonnage(db: Session, record_id: int) -> bool:
    record = db.query(TonnageRecord).filter(TonnageRecord.id == record_id).first()
    if record:
        db.delete(record)
        db.commit()
        return True
    return False


# ---------------------------------------------------------------------------
# Cargo VC
# ---------------------------------------------------------------------------

def create_cargo_vc(db: Session, data: dict) -> CargoVCRecord:
    record = CargoVCRecord(**data)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_all_cargo_vc(db: Session, skip: int = 0, limit: int = 100) -> List[CargoVCRecord]:
    return db.query(CargoVCRecord).order_by(CargoVCRecord.created_at.desc()).offset(skip).limit(limit).all()


def search_cargo_vc(db: Session, q: str) -> List[CargoVCRecord]:
    q = f"%{q}%"
    return db.query(CargoVCRecord).filter(
        CargoVCRecord.cargo_name.ilike(q) |
        CargoVCRecord.loading_port.ilike(q) |
        CargoVCRecord.discharge_port.ilike(q) |
        CargoVCRecord.account_name.ilike(q)
    ).all()


def delete_cargo_vc(db: Session, record_id: int) -> bool:
    record = db.query(CargoVCRecord).filter(CargoVCRecord.id == record_id).first()
    if record:
        db.delete(record)
        db.commit()
        return True
    return False


# ---------------------------------------------------------------------------
# Cargo TC
# ---------------------------------------------------------------------------

def create_cargo_tc(db: Session, data: dict) -> CargoTCRecord:
    record = CargoTCRecord(**data)
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def get_all_cargo_tc(db: Session, skip: int = 0, limit: int = 100) -> List[CargoTCRecord]:
    return db.query(CargoTCRecord).order_by(CargoTCRecord.created_at.desc()).offset(skip).limit(limit).all()


def search_cargo_tc(db: Session, q: str) -> List[CargoTCRecord]:
    q = f"%{q}%"
    return db.query(CargoTCRecord).filter(
        CargoTCRecord.cargo_name.ilike(q) |
        CargoTCRecord.delivery_port.ilike(q) |
        CargoTCRecord.redelivery_port.ilike(q) |
        CargoTCRecord.account_name.ilike(q)
    ).all()


def delete_cargo_tc(db: Session, record_id: int) -> bool:
    record = db.query(CargoTCRecord).filter(CargoTCRecord.id == record_id).first()
    if record:
        db.delete(record)
        db.commit()
        return True
    return False


# ---------------------------------------------------------------------------
# Stats
# ---------------------------------------------------------------------------

def get_stats(db: Session) -> dict:
    return {
        "total_tonnage": db.query(TonnageRecord).count(),
        "total_cargo_vc": db.query(CargoVCRecord).count(),
        "total_cargo_tc": db.query(CargoTCRecord).count(),
    }
