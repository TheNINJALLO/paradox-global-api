"""Paradox Global Ban API — FastAPI Application."""

import hashlib
import time
from pathlib import Path
from fastapi import FastAPI, Request, Form, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from app.config import settings
from app.database import db
from app.auth import verify_admin_key
from app.routers import servers, bans, flags, report, sync

app = FastAPI(
    title="Paradox Global Ban API",
    description="Centralized ban, flag, and violation sharing for Paradox AntiCheat servers.",
    version="1.0.0",
)

# Mount routers
app.include_router(servers.router)
app.include_router(bans.router)
app.include_router(flags.router)
app.include_router(report.router)
app.include_router(sync.router)

# Templates
templates_dir = Path(__file__).parent / "templates"
templates = Jinja2Templates(directory=str(templates_dir))

# Simple session token derived from the admin key
_session_token = hashlib.sha256(f"paradox-session:{settings.ADMIN_KEY}".encode()).hexdigest()


def _is_logged_in(request: Request) -> bool:
    """Check if the dashboard visitor has a valid session cookie."""
    return request.cookies.get("paradox_session") == _session_token


@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    """Admin login page for the dashboard."""
    if _is_logged_in(request):
        return RedirectResponse("/", status_code=302)
    return templates.TemplateResponse("login.html", {"request": request, "error": None})


@app.post("/login")
async def login_submit(request: Request, admin_key: str = Form(...)):
    """Validate admin key and set session cookie."""
    if admin_key.strip() != settings.ADMIN_KEY:
        return templates.TemplateResponse("login.html", {
            "request": request,
            "error": "Invalid admin key.",
        })
    response = RedirectResponse("/", status_code=302)
    response.set_cookie(
        "paradox_session", _session_token,
        httponly=True, samesite="lax", max_age=86400,  # 24 hours
    )
    return response


@app.get("/logout")
async def logout():
    """Clear session and redirect to login."""
    response = RedirectResponse("/login", status_code=302)
    response.delete_cookie("paradox_session")
    return response


@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    """Admin dashboard — requires login."""
    if not _is_logged_in(request):
        return RedirectResponse("/login", status_code=302)
    stats = db.get_stats()
    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "stats": stats,
        "now": time.time(),
    })


@app.get("/dashboard/search/{player}")
async def dashboard_search(player: str, request: Request):
    """Session-authenticated player search for the dashboard."""
    if not _is_logged_in(request):
        return RedirectResponse("/login", status_code=302)
    entries = db.check_player(player)
    return {
        "player_name": player,
        "is_banned": any(e["category"] == "ban" for e in entries),
        "is_high_risk": any(e["category"] == "high_risk" for e in entries),
        "is_flagged": any(e["category"] == "flagged" for e in entries),
        "entries": entries,
    }


@app.get("/api/stats")
async def api_stats(auth: dict = Depends(verify_admin_key)):
    """Get global statistics."""
    return db.get_stats()


@app.get("/api/health")
async def health():
    """Health check endpoint."""
    return {"status": "ok", "time": time.time(), "version": "1.0.0"}


@app.on_event("startup")
async def startup():
    """Log startup info."""
    print(f"\n  Paradox Global Ban API v1.0.0")
    print(f"  Dashboard: http://{settings.HOST}:{settings.PORT}/")
    print(f"  Database:  {settings.DB_PATH}")
    print(f"  Admin Key: {settings.ADMIN_KEY}")
    print()
