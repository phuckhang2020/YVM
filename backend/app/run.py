"""Container entry point.

    python -m app.run api      # move old DB if needed, migrate, then serve on port 8080
    python -m app.run worker   # download worker
"""

import logging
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


def use_updated_packages(data_dir: Path) -> None:
    """yt-dlp updates are installed into data/pyext (shared by both containers): load them first."""
    pyext = data_dir / "pyext"
    if pyext.is_dir() and str(pyext) not in sys.path:
        sys.path.insert(0, str(pyext))


def watch_for_ytdlp_update() -> None:
    """API: when the worker installed a newer yt-dlp, restart (Docker brings the API back in seconds).

    Only inside Docker (YVM_SELF_RESTART=1), where a restart policy is guaranteed.
    """
    import os
    import signal
    import threading
    import time

    if os.environ.get("YVM_SELF_RESTART") != "1":
        return
    from app.services import ytdlp_update

    loaded = ytdlp_update.loaded_version()

    def loop() -> None:
        while True:
            time.sleep(300)
            marker = ytdlp_update.installed_marker()
            if marker and loaded and marker != loaded:
                logging.getLogger("yvm.api").info("yt-dlp %s installed (running %s): restarting", marker, loaded)
                os.kill(os.getpid(), signal.SIGTERM)
                return

    threading.Thread(target=loop, name="ytdlp-watch", daemon=True).start()


def main(argv: list[str]) -> None:
    role = argv[1] if len(argv) > 1 else "api"
    settings = get_settings()
    settings.ensure_dirs()
    use_updated_packages(settings.data_dir)
    setup_logging(role)
    if role == "api":
        from app.maintenance import move_legacy_database

        move_legacy_database(settings)
        migrate()
        import uvicorn

        watch_for_ytdlp_update()
        uvicorn.run(
            "app.main:app",
            host="0.0.0.0",
            port=8080,
            proxy_headers=True,
            forwarded_allow_ips="*",
            timeout_graceful_shutdown=10,
        )
    elif role == "worker":
        from app.worker import run_forever

        run_forever()
    else:
        raise SystemExit(f"Unknown role: {role} (use api or worker)")


if __name__ == "__main__":
    main(sys.argv)
