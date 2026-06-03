"""
Vessel-to-Cargo matching API routes.

GET /api/match/vessel/{id}   — find cargoes matching a vessel
GET /api/match/cargo/{id}    — find vessels matching a VC cargo
GET /api/match/opportunities — top matches across all vessels + cargoes
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.models import get_db, TonnageRecord, CargoVCRecord
from app.database import crud
from app.matcher.engine import match_vessel_to_cargoes, match_cargo_to_vessels

match_router = APIRouter()


@match_router.get("/vessel/{vessel_id}", summary="Find cargo matches for a vessel")
def match_vessel(
    vessel_id: int,
    top_n: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """
    Given a tonnage record ID, score all VC and TC cargo requirements
    and return the best matches ranked by compatibility score.
    """
    vessel = db.query(TonnageRecord).filter(TonnageRecord.id == vessel_id).first()
    if not vessel:
        raise HTTPException(status_code=404, detail=f"Vessel ID {vessel_id} not found")

    vc_cargoes = crud.get_all_cargo_vc(db, limit=500)
    tc_cargoes = crud.get_all_cargo_tc(db, limit=500)

    matches = match_vessel_to_cargoes(vessel, vc_cargoes, tc_cargoes, top_n=top_n)

    return {
        "vessel_id": vessel_id,
        "vessel_name": vessel.vessel_name,
        "vessel_dwt": vessel.vessel_size_dwt,
        "open_port": vessel.open_port,
        "open_date": vessel.open_date,
        "total_matches": len(matches),
        "matches": matches,
    }


@match_router.get("/cargo/{cargo_id}", summary="Find vessel matches for a VC cargo")
def match_cargo(
    cargo_id: int,
    top_n: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """
    Given a Cargo VC record ID, score all available vessels
    and return the best matches ranked by compatibility score.
    """
    cargo = db.query(CargoVCRecord).filter(CargoVCRecord.id == cargo_id).first()
    if not cargo:
        raise HTTPException(status_code=404, detail=f"Cargo ID {cargo_id} not found")

    vessels = crud.get_all_tonnage(db, limit=500)
    matches = match_cargo_to_vessels(cargo, vessels, top_n=top_n)

    return {
        "cargo_id": cargo_id,
        "cargo_name": cargo.cargo_name,
        "loading_port": cargo.loading_port,
        "discharge_port": cargo.discharge_port,
        "laycan": cargo.laycan,
        "total_matches": len(matches),
        "matches": matches,
    }


@match_router.get("/opportunities", summary="Top match opportunities across all data")
def opportunities(
    min_score: int = Query(50, ge=0, le=100),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """
    Scan all vessels against all cargoes and return the highest-scoring
    opportunities. This is the 'market overview' endpoint.
    """
    vessels  = crud.get_all_tonnage(db, limit=200)
    vc_cargoes = crud.get_all_cargo_vc(db, limit=200)
    tc_cargoes = crud.get_all_cargo_tc(db, limit=200)

    all_opps = []
    for vessel in vessels:
        matches = match_vessel_to_cargoes(vessel, vc_cargoes, tc_cargoes, top_n=5)
        for m in matches:
            if m["score"] >= min_score:
                all_opps.append({
                    "vessel_id": vessel.id,
                    "vessel_name": vessel.vessel_name,
                    "vessel_dwt": vessel.vessel_size_dwt,
                    "vessel_port": vessel.open_port,
                    "vessel_date": vessel.open_date,
                    **m,
                })

    all_opps.sort(key=lambda x: x["score"], reverse=True)

    return {
        "total_opportunities": len(all_opps),
        "min_score_filter": min_score,
        "opportunities": all_opps[:limit],
    }
