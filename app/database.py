"""SQLite WAL database for Global Ban API."""

import sqlite3
import time
import json
from pathlib import Path
from app.config import settings


SCHEMA = """
-- Registered servers
CREATE TABLE IF NOT EXISTS servers (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    api_key_hash TEXT NOT NULL UNIQUE,
    registered_at REAL NOT NULL,
    last_seen REAL,
    ip TEXT DEFAULT ''
);

-- Global ban/flag list
CREATE TABLE IF NOT EXISTS bans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    player_name TEXT NOT NULL,
    player_xuid TEXT DEFAULT '',
    reason TEXT DEFAULT '',
    source_server TEXT DEFAULT '',
    banned_by TEXT DEFAULT '',
    banned_at REAL NOT NULL,
    expires_at REAL,
    category TEXT DEFAULT 'ban',
    evidence TEXT DEFAULT '{}',
    active INTEGER DEFAULT 1
);

-- Violation reports aggregated from all servers
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    player_name TEXT NOT NULL,
    player_xuid TEXT DEFAULT '',
    module TEXT NOT NULL,
    severity INTEGER DEFAULT 3,
    evidence TEXT DEFAULT '{}',
    source_server TEXT DEFAULT '',
    reported_at REAL NOT NULL
);

-- Sync tracking per server
CREATE TABLE IF NOT EXISTS sync_log (
    server_id TEXT NOT NULL,
    last_sync REAL NOT NULL,
    records_sent INTEGER DEFAULT 0
);

-- Rate-limit tracking for self-registration
CREATE TABLE IF NOT EXISTS registration_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ip TEXT NOT NULL,
    attempted_at REAL NOT NULL
);

-- Indexes for fast lookups
CREATE INDEX IF NOT EXISTS idx_bans_player ON bans(player_name);
CREATE INDEX IF NOT EXISTS idx_bans_xuid ON bans(player_xuid);
CREATE INDEX IF NOT EXISTS idx_bans_category ON bans(category);
CREATE INDEX IF NOT EXISTS idx_bans_active ON bans(active);
CREATE INDEX IF NOT EXISTS idx_bans_banned_at ON bans(banned_at);
CREATE INDEX IF NOT EXISTS idx_reports_player ON reports(player_name);
CREATE INDEX IF NOT EXISTS idx_reports_module ON reports(module);
CREATE INDEX IF NOT EXISTS idx_reports_reported_at ON reports(reported_at);
CREATE INDEX IF NOT EXISTS idx_reg_attempts_ip ON registration_attempts(ip);
CREATE INDEX IF NOT EXISTS idx_reg_attempts_at ON registration_attempts(attempted_at);
"""


class Database:
    """SQLite WAL database with connection pooling."""

    def __init__(self, db_path: str = None):
        self._path = db_path or settings.DB_PATH
        Path(self._path).parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._path, timeout=10)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        conn = self._connect()
        try:
            conn.executescript(SCHEMA)
            conn.commit()
        finally:
            conn.close()

    # ── Servers ──────────────────────────────────────────────

    def register_server(self, server_id: str, name: str, api_key_hash: str, ip: str = ""):
        conn = self._connect()
        try:
            conn.execute(
                "INSERT INTO servers (id, name, api_key_hash, registered_at, last_seen, ip) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (server_id, name, api_key_hash, time.time(), time.time(), ip),
            )
            conn.commit()
        finally:
            conn.close()

    def get_server_by_key_hash(self, api_key_hash: str) -> dict | None:
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT * FROM servers WHERE api_key_hash = ?", (api_key_hash,)
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    def touch_server(self, server_id: str):
        conn = self._connect()
        try:
            conn.execute(
                "UPDATE servers SET last_seen = ? WHERE id = ?",
                (time.time(), server_id),
            )
            conn.commit()
        finally:
            conn.close()

    def list_servers(self) -> list[dict]:
        conn = self._connect()
        try:
            rows = conn.execute("SELECT * FROM servers ORDER BY last_seen DESC").fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def delete_server(self, server_id: str):
        conn = self._connect()
        try:
            conn.execute("DELETE FROM servers WHERE id = ?", (server_id,))
            conn.commit()
        finally:
            conn.close()

    # ── Bans ─────────────────────────────────────────────────

    def add_ban(self, player_name: str, player_xuid: str = "", reason: str = "",
                source_server: str = "", banned_by: str = "", expires_at: float = None,
                category: str = "ban", evidence: dict = None) -> int:
        conn = self._connect()
        try:
            cur = conn.execute(
                "INSERT INTO bans (player_name, player_xuid, reason, source_server, "
                "banned_by, banned_at, expires_at, category, evidence, active) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1)",
                (player_name, player_xuid, reason, source_server, banned_by,
                 time.time(), expires_at, category, json.dumps(evidence or {})),
            )
            conn.commit()
            return cur.lastrowid
        finally:
            conn.close()

    def get_bans(self, active_only: bool = True, category: str = None,
                 limit: int = 100, offset: int = 0) -> list[dict]:
        conn = self._connect()
        try:
            query = "SELECT * FROM bans WHERE 1=1"
            params = []
            if active_only:
                query += " AND active = 1"
            if category:
                query += " AND category = ?"
                params.append(category)
            query += " ORDER BY banned_at DESC LIMIT ? OFFSET ?"
            params.extend([limit, offset])
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def check_player(self, player_name: str) -> list[dict]:
        conn = self._connect()
        try:
            rows = conn.execute(
                "SELECT * FROM bans WHERE (player_name = ? OR player_xuid = ?) AND active = 1",
                (player_name, player_name),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    def remove_ban(self, ban_id: int):
        conn = self._connect()
        try:
            conn.execute("UPDATE bans SET active = 0 WHERE id = ?", (ban_id,))
            conn.commit()
        finally:
            conn.close()

    def get_ban_by_id(self, ban_id: int) -> dict | None:
        conn = self._connect()
        try:
            row = conn.execute("SELECT * FROM bans WHERE id = ?", (ban_id,)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()

    # ── Reports ──────────────────────────────────────────────

    def add_report(self, player_name: str, module: str, severity: int = 3,
                   evidence: dict = None, source_server: str = "",
                   player_xuid: str = "") -> int:
        conn = self._connect()
        try:
            cur = conn.execute(
                "INSERT INTO reports (player_name, player_xuid, module, severity, "
                "evidence, source_server, reported_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (player_name, player_xuid, module, severity,
                 json.dumps(evidence or {}), source_server, time.time()),
            )
            conn.commit()
            return cur.lastrowid
        finally:
            conn.close()

    def get_reports(self, player_name: str = None, limit: int = 50) -> list[dict]:
        conn = self._connect()
        try:
            if player_name:
                rows = conn.execute(
                    "SELECT * FROM reports WHERE player_name = ? OR player_xuid = ? "
                    "ORDER BY reported_at DESC LIMIT ?",
                    (player_name, player_name, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM reports ORDER BY reported_at DESC LIMIT ?", (limit,)
                ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    # ── Sync ─────────────────────────────────────────────────

    def get_updates_since(self, since: float) -> dict:
        """Get all bans and flags updated since a timestamp."""
        conn = self._connect()
        try:
            bans = conn.execute(
                "SELECT * FROM bans WHERE banned_at > ? AND active = 1 ORDER BY banned_at",
                (since,),
            ).fetchall()
            return {
                "bans": [dict(r) for r in bans],
                "server_time": time.time(),
            }
        finally:
            conn.close()

    def log_sync(self, server_id: str, records_sent: int):
        conn = self._connect()
        try:
            conn.execute(
                "INSERT INTO sync_log (server_id, last_sync, records_sent) VALUES (?, ?, ?)",
                (server_id, time.time(), records_sent),
            )
            conn.commit()
        finally:
            conn.close()

    # ── Stats ────────────────────────────────────────────────

    def get_stats(self) -> dict:
        conn = self._connect()
        try:
            total_bans = conn.execute("SELECT COUNT(*) FROM bans WHERE active = 1").fetchone()[0]
            total_flags = conn.execute(
                "SELECT COUNT(*) FROM bans WHERE active = 1 AND category = 'flagged'"
            ).fetchone()[0]
            total_high_risk = conn.execute(
                "SELECT COUNT(*) FROM bans WHERE active = 1 AND category = 'high_risk'"
            ).fetchone()[0]
            total_reports = conn.execute("SELECT COUNT(*) FROM reports").fetchone()[0]
            total_servers = conn.execute("SELECT COUNT(*) FROM servers").fetchone()[0]
            recent_bans = conn.execute(
                "SELECT * FROM bans WHERE active = 1 ORDER BY banned_at DESC LIMIT 10"
            ).fetchall()
            recent_reports = conn.execute(
                "SELECT * FROM reports ORDER BY reported_at DESC LIMIT 10"
            ).fetchall()
            return {
                "total_bans": total_bans,
                "total_flags": total_flags,
                "total_high_risk": total_high_risk,
                "total_reports": total_reports,
                "total_servers": total_servers,
                "recent_bans": [dict(r) for r in recent_bans],
                "recent_reports": [dict(r) for r in recent_reports],
            }
        finally:
            conn.close()

    # ── Rate Limiting ─────────────────────────────────────────

    def count_recent_registrations(self, ip: str, window_seconds: int = 3600) -> int:
        """Count registration attempts from an IP within the time window."""
        conn = self._connect()
        try:
            cutoff = time.time() - window_seconds
            row = conn.execute(
                "SELECT COUNT(*) FROM registration_attempts WHERE ip = ? AND attempted_at > ?",
                (ip, cutoff),
            ).fetchone()
            return row[0] if row else 0
        finally:
            conn.close()

    def log_registration_attempt(self, ip: str):
        """Log a registration attempt for rate limiting."""
        conn = self._connect()
        try:
            conn.execute(
                "INSERT INTO registration_attempts (ip, attempted_at) VALUES (?, ?)",
                (ip, time.time()),
            )
            conn.commit()
        finally:
            conn.close()


# Singleton instance
db = Database()
