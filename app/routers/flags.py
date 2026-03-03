"""High-risk and flagged player endpoints."""

from fastapi import APIRouter, Depends, Query
from app.auth import verify_api_key
from app.database import db
from app.models import BanCreateRequest

router = APIRouter(prefix="/api/flags", tags=["flags"])


@router.get("")
async def list_flagged(
    category: str = Query("flagged", description="flagged or high_risk"),
    limit: int = Query(100, ge=1, le=500),
    auth: dict = Depends(verify_api_key),
):
    """List flagged or high-risk players."""
    if category not in ("flagged", "high_risk"):
        category = "flagged"
    return db.get_bans(active_only=True, category=category, limit=limit)


@router.post("")
async def flag_player(req: BanCreateRequest, auth: dict = Depends(verify_api_key)):
    """Flag a player as high-risk or flagged (not a full ban)."""
    if req.category not in ("flagged", "high_risk"):
        req.category = "flagged"

    source = auth.get("server_name", "admin")
    ban_id = db.add_ban(
        player_name=req.player_name,
        player_xuid=req.player_xuid,
        reason=req.reason,
        source_server=source,
        banned_by=req.banned_by,
        category=req.category,
        evidence=req.evidence,
    )
    return {"id": ban_id, "message": f"Player {req.player_name} flagged as {req.category}."}


@router.get("/{player}")
async def check_flags(player: str, auth: dict = Depends(verify_api_key)):
    """Get risk status for a specific player."""
    entries = db.check_player(player)
    flags = [e for e in entries if e["category"] in ("flagged", "high_risk")]
    return {
        "player_name": player,
        "is_high_risk": any(e["category"] == "high_risk" for e in flags),
        "is_flagged": any(e["category"] == "flagged" for e in flags),
        "entries": flags,
    }
