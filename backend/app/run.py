"""Container entry point.

    python -m app.run api      # move old DB if needed, migrate, then serve on port 8080
    python -m app.run worker   # download worker
"""

import sys
from pathlib import Path

from app.config import get_settings
from app.logging_setup import setup_logging

BACKEND_DIR = Path(__file__).resolve().parents[1]


def migrate() -> None:
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    command.upgrade(cfg, "head")


def main(argv: list[str]) -> None:
    role = argv[1] if len(argv) > 1 else "api"
    settings = get_settings()
    settings.ensure_dirs()
    setup_logging(role)
    if role == "api":
        from app.maintenance import move_legacy_database

        move_legacy_database(settings)
        migrate()
        import uvicorn

        uvicorn.run("app.main:app", host="0.0.0.0", port=8080, proxy_headers=True, forwarded_allow_ips="*")
    elif role == "worker":
        from app.worker import run_forever

        run_forever()
    else:
        raise SystemExit(f"Unknown role: {role} (use api or worker)")


if __name__ == "__main__":
    main(sys.argv)
