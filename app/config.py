"""Configuration settings for Global Ban API."""

import os
import uuid
from pathlib import Path


class Settings:
    """Application settings — loaded from environment variables with defaults."""

    HOST: str = os.environ.get("PARADOX_HOST", "0.0.0.0")
    PORT: int = int(os.environ.get("PARADOX_PORT", "8090"))
    DEBUG: bool = os.environ.get("PARADOX_DEBUG", "false").lower() == "true"

    # Database
    DB_PATH: str = os.environ.get(
        "PARADOX_DB_PATH",
        str(Path(__file__).parent.parent / "data" / "global_bans.db"),
    )

    # Admin master key (for server registration and dashboard)
    ADMIN_KEY: str = os.environ.get("PARADOX_ADMIN_KEY", "")

    # Auto-generate if not set
    def __init__(self):
        if not self.ADMIN_KEY:
            key_file = Path(__file__).parent.parent / "data" / ".admin_key"
            key_file.parent.mkdir(parents=True, exist_ok=True)
            if key_file.exists():
                self.ADMIN_KEY = key_file.read_text().strip()
            else:
                self.ADMIN_KEY = str(uuid.uuid4())
                key_file.write_text(self.ADMIN_KEY)

    @property
    def data_dir(self) -> Path:
        p = Path(self.DB_PATH).parent
        p.mkdir(parents=True, exist_ok=True)
        return p


settings = Settings()
