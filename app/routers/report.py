"""Violation report submission and retrieval."""

from fastapi import APIRouter, Depends, Query
from app.auth import verify_api_key
from app.database import db
from app.models import ReportCreateRequest

router = APIRouter(prefix="/api", tags=["reports"])


@router.post("/report")
async def submit_report(req: ReportCreateRequest, auth: dict = Depends(verify_api_key)):
    """Push a violation report from a server."""
    source = auth.get("server_name", "admin")
    report_id = db.add_report(
        player_name=req.player_name,
        player_xuid=req.player_xuid,
        module=req.module,
        severity=req.severity,
        evidence=req.evidence,
        source_server=source,
    )
    return {"id": report_id, "message": "Report submitted."}


@router.post("/report/batch")
async def submit_batch(reports: list[ReportCreateRequest], auth: dict = Depends(verify_api_key)):
    """Push multiple violation reports at once."""
    source = auth.get("server_name", "admin")
    ids = []
    for req in reports:
        rid = db.add_report(
            player_name=req.player_name,
            player_xuid=req.player_xuid,
            module=req.module,
            severity=req.severity,
            evidence=req.evidence,
            source_server=source,
        )
        ids.append(rid)
    return {"ids": ids, "count": len(ids), "message": f"{len(ids)} reports submitted."}


@router.get("/reports/{player}")
async def get_player_reports(
    player: str,
    limit: int = Query(50, ge=1, le=200),
    auth: dict = Depends(verify_api_key),
):
    """Get violation history for a player across all servers."""
    reports = db.get_reports(player_name=player, limit=limit)
    return {"player_name": player, "reports": reports, "count": len(reports)}
