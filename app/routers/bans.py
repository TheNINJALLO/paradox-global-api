"""Ban management endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query
from app.auth import verify_api_key, verify_admin_key
from app.database import db
from app.models import BanCreateRequest, BanResponse, PlayerCheckResponse

router = APIRouter(prefix="/api/bans", tags=["bans"])


@router.get("", response_model=list[BanResponse])
async def list_bans(
    category: str = Query(None, description="Filter by category: ban, high_risk, flagged"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    auth: dict = Depends(verify_api_key),
):
    """List all active bans, optionally filtered by category."""
    bans = db.get_bans(active_only=True, category=category, limit=limit, offset=offset)
    return bans


@router.get("/check/{player}", response_model=PlayerCheckResponse)
async def check_player(player: str, auth: dict = Depends(verify_api_key)):
    """Check if a player is banned, flagged, or high-risk."""
    entries = db.check_player(player)
    return PlayerCheckResponse(
        player_name=player,
        is_banned=any(e["category"] == "ban" for e in entries),
        is_high_risk=any(e["category"] == "high_risk" for e in entries),
        is_flagged=any(e["category"] == "flagged" for e in entries),
        entries=entries,
    )


@router.post("", response_model=dict)
async def create_ban(req: BanCreateRequest, auth: dict = Depends(verify_api_key)):
    """Add a new ban entry."""
    source = auth.get("server_name", "admin")
    ban_id = db.add_ban(
        player_name=req.player_name,
        player_xuid=req.player_xuid,
        reason=req.reason,
        source_server=source,
        banned_by=req.banned_by,
        expires_at=req.expires_at,
        category=req.category,
        evidence=req.evidence,
    )
    return {"id": ban_id, "message": f"Ban #{ban_id} created for {req.player_name}."}


@router.delete("/{ban_id}")
async def remove_ban(ban_id: int, auth: dict = Depends(verify_admin_key)):
    """Deactivate a ban entry."""
    ban = db.get_ban_by_id(ban_id)
    if not ban:
        raise HTTPException(status_code=404, detail="Ban not found")
    db.remove_ban(ban_id)
    return {"message": f"Ban #{ban_id} deactivated."}
