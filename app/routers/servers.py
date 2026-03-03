"""Server registration and management endpoints."""

import uuid
from fastapi import APIRouter, Depends, HTTPException, Request
from app.auth import verify_admin_key, hash_key
from app.database import db
from app.models import (
    ServerRegisterRequest, ServerRegisterResponse,
    SelfRegisterRequest, ServerInfo,
)

router = APIRouter(prefix="/api/servers", tags=["servers"])

# ── Max self-registrations per IP per hour ───────────────
SELF_REGISTER_LIMIT = 5
SELF_REGISTER_WINDOW = 3600  # seconds


@router.post("/self-register", response_model=ServerRegisterResponse)
async def self_register_server(req: SelfRegisterRequest, request: Request):
    """Public self-registration — no admin key needed.

    Any Paradox server can call this to automatically register itself.
    Rate-limited to 5 registrations per IP per hour.
    """
    client_ip = request.client.host if request.client else "unknown"

    # Rate limit check
    recent = db.count_recent_registrations(client_ip, SELF_REGISTER_WINDOW)
    if recent >= SELF_REGISTER_LIMIT:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded. Max {SELF_REGISTER_LIMIT} registrations per hour.",
        )

    server_id = str(uuid.uuid4())
    api_key = str(uuid.uuid4())
    key_hash = hash_key(api_key)

    try:
        db.register_server(server_id, req.name, key_hash, ip=client_ip)
        db.log_registration_attempt(client_ip)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Registration failed: {e}")

    return ServerRegisterResponse(
        server_id=server_id,
        api_key=api_key,
    )


@router.post("/register", response_model=ServerRegisterResponse)
async def register_server(req: ServerRegisterRequest, auth: dict = Depends(verify_admin_key)):
    """Register a new server and return its API key (admin only)."""
    server_id = str(uuid.uuid4())
    api_key = str(uuid.uuid4())
    key_hash = hash_key(api_key)

    try:
        db.register_server(server_id, req.name, key_hash)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Registration failed: {e}")

    return ServerRegisterResponse(
        server_id=server_id,
        api_key=api_key,
    )


@router.get("/list", response_model=list[ServerInfo])
async def list_servers(auth: dict = Depends(verify_admin_key)):
    """List all registered servers (admin only)."""
    servers = db.list_servers()
    return [ServerInfo(**s) for s in servers]


@router.delete("/{server_id}")
async def delete_server(server_id: str, auth: dict = Depends(verify_admin_key)):
    """Remove a registered server."""
    db.delete_server(server_id)
    return {"message": f"Server {server_id} removed."}
