"""Pydantic models for request/response schemas."""

from pydantic import BaseModel, Field
from typing import Optional


# ── Server Registration ─────────────────────────────────────

class ServerRegisterRequest(BaseModel):
    name: str = Field(..., description="Server display name")

class ServerRegisterResponse(BaseModel):
    server_id: str
    api_key: str
    message: str = "Server registered. Save your API key — it cannot be retrieved later."

class SelfRegisterRequest(BaseModel):
    name: str = Field(..., description="Server display name")

class ServerInfo(BaseModel):
    id: str
    name: str
    registered_at: float
    last_seen: Optional[float] = None
    ip: str = ""


# ── Bans ─────────────────────────────────────────────────────

class BanCreateRequest(BaseModel):
    player_name: str
    player_xuid: str = ""
    reason: str = ""
    banned_by: str = ""
    expires_at: Optional[float] = None
    category: str = "ban"  # ban, high_risk, flagged
    evidence: dict = Field(default_factory=dict)

class BanResponse(BaseModel):
    id: int
    player_name: str
    player_xuid: str = ""
    reason: str = ""
    source_server: str = ""
    banned_by: str = ""
    banned_at: float
    expires_at: Optional[float] = None
    category: str = "ban"
    evidence: dict = Field(default_factory=dict)
    active: int = 1

class PlayerCheckResponse(BaseModel):
    player_name: str
    is_banned: bool = False
    is_high_risk: bool = False
    is_flagged: bool = False
    entries: list[dict] = Field(default_factory=list)


# ── Reports ──────────────────────────────────────────────────

class ReportCreateRequest(BaseModel):
    player_name: str
    player_xuid: str = ""
    module: str
    severity: int = 3
    evidence: dict = Field(default_factory=dict)

class ReportResponse(BaseModel):
    id: int
    player_name: str
    player_xuid: str = ""
    module: str
    severity: int
    evidence: dict = Field(default_factory=dict)
    source_server: str = ""
    reported_at: float


# ── Sync ─────────────────────────────────────────────────────

class SyncResponse(BaseModel):
    bans: list[dict] = Field(default_factory=list)
    server_time: float


# ── Stats ────────────────────────────────────────────────────

class StatsResponse(BaseModel):
    total_bans: int = 0
    total_flags: int = 0
    total_high_risk: int = 0
    total_reports: int = 0
    total_servers: int = 0
    recent_bans: list[dict] = Field(default_factory=list)
    recent_reports: list[dict] = Field(default_factory=list)
