"""Sync endpoint — servers pull updates since a timestamp."""

from fastapi import APIRouter, Depends, Query
from app.auth import verify_api_key
from app.database import db

router = APIRouter(prefix="/api/sync", tags=["sync"])


@router.get("")
async def sync(
    since: float = Query(0.0, description="Unix timestamp — get all bans/flags added after this time"),
    auth: dict = Depends(verify_api_key),
):
    """Pull all bans and flags updated since the given timestamp."""
    updates = db.get_updates_since(since)
    count = len(updates.get("bans", []))

    # Log the sync
    server_id = auth.get("server_id", "admin")
    if server_id:
        db.log_sync(server_id, count)

    return updates
