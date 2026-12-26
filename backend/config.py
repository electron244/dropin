"""Settings read from environment variables or backend/.env."""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    database_url: str = "sqlite:///./data/musicly.db"
    cors_origins: str = ""
    session_days: int = 14
    cookie_secure: bool = False
    auto_migrate: bool = True
    max_upload_mb: int = 20
    stations_file: str = ""
    rate_limits: bool = True
    max_failed_logins: int = 8
    lockout_minutes: int = 10

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def resolved_database_url(self) -> str:
        """Anchor relative SQLite paths to backend/, whatever the working directory."""
        prefix = "sqlite:///./"
        if self.database_url.startswith(prefix):
            return f"sqlite:///{(BACKEND_DIR / self.database_url[len(prefix):]).as_posix()}"
        return self.database_url

    @property
    def sqlite_path(self) -> Path | None:
        url = self.resolved_database_url
        if url.startswith("sqlite:///") and ":memory:" not in url:
            return Path(url[len("sqlite:///"):])
        return None

    @property
    def media_dir(self) -> Path:
        """Uploads live next to the database, so one folder holds everything to back up."""
        base = self.sqlite_path.parent if self.sqlite_path else BACKEND_DIR / "data"
        return base / "media"


LIBRARY_DIR = BACKEND_DIR / "library"
settings = Settings()
