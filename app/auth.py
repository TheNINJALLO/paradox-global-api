"""API key authentication middleware."""

import hashlib
from fastapi import Request, HTTPException, Depends
from fastapi.security import APIKeyHeader
from app.config import settings
from app.database import db

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def hash_key(key: str) -> str:
    """SHA-256 hash an API key."""
    return hashlib.sha256(key.encode()).hexdigest()


async def verify_api_key(api_key: str = Depends(api_key_header)) -> dict:
    """Verify the API key belongs to a registered server or is the admin key."""
    if not api_key:
        raise HTTPException(status_code=401, detail="Missing X-API-Key header")

    # Check if it's the admin master key
    if api_key == settings.ADMIN_KEY:
        return {"type": "admin", "server_id": None, "server_name": "admin"}

    # Check if it's a registered server key
    key_hash = hash_key(api_key)
    server = db.get_server_by_key_hash(key_hash)
    if not server:
        raise HTTPException(status_code=403, detail="Invalid API key")

    # Touch last_seen
    db.touch_server(server["id"])
    return {"type": "server", "server_id": server["id"], "server_name": server["name"]}


async def verify_admin_key(api_key: str = Depends(api_key_header)) -> dict:
    """Verify the caller is using the admin master key."""
    if not api_key:
        raise HTTPException(status_code=401, detail="Missing X-API-Key header")
    if api_key != settings.ADMIN_KEY:
        raise HTTPException(status_code=403, detail="Admin access required")
    return {"type": "admin", "server_id": None, "server_name": "admin"}
