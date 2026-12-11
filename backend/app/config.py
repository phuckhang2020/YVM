"""Application settings, read from environment variables (prefix YVM_) or a .env file."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SECRET = "change-me"
REPO_WEB_DIST = Path(__file__).resolve().parents[2] / "web" / "dist"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="YVM_", env_file=".env", extra="ignore")

    data_dir: Path = Path("./data")
    # Folder for yvm.db. Empty: same as data_dir. In Docker this is a Docker volume, because
    # SQLite WAL is not reliable on a Windows folder shared into Linux containers.
    db_dir: Path | None = None
    media_dir: Path = Path("./media")
    secret_key: str = DEFAULT_SECRET
    admin_password_initial: str | None = None
    default_quality: int = 720
    min_free_gb: int = 30
    # Built web app (npm run build in web/). Served at / when the folder exists.
    web_dir: Path = REPO_WEB_DIST

    @property
    def database_path(self) -> Path:
        return (self.db_dir or self.data_dir) / "yvm.db"

    @property
    def backups_dir(self) -> Path:
        return self.data_dir / "backups"

    @property
    def database_url(self) -> str:
        return f"sqlite:///{self.database_path.resolve().as_posix()}"

    @property
    def videos_dir(self) -> Path:
        return self.media_dir / "videos"

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if self.db_dir:
            self.db_dir.mkdir(parents=True, exist_ok=True)
        self.videos_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
