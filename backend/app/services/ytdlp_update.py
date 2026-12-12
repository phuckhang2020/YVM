"""Keep yt-dlp current: YouTube changes often and old yt-dlp versions stop working.

The worker checks PyPI once a day at night (03:00-05:00 in the Settings time zone) or when a
parent presses "Update now". A newer version is installed with pip into data/pyext, a folder
both containers share and put in front of the image's own packages (see app/run.py). The worker
then exits so Docker restarts it with the new version; the API notices the new version and
restarts itself too.
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import sys
import urllib.request
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.settings import (
    YTDLP_AUTO_UPDATE,
    YTDLP_LAST_CHECK,
    YTDLP_LAST_RESULT,
    YTDLP_LATEST,
    YTDLP_UPDATE_REQUESTED,
)
from app.services import app_settings, screen_time

log = logging.getLogger("yvm.ytdlp")

PYPI_URL = "https://pypi.org/pypi/yt-dlp/json"
MARKER = "YVM_YTDLP_VERSION"
NIGHT_START, NIGHT_END = 3, 5
MIN_INTERVAL = timedelta(hours=20)


def pyext_dir() -> Path:
    return get_settings().data_dir / "pyext"


def loaded_version() -> str | None:
    try:
        from yt_dlp.version import __version__

        return __version__
    except Exception:  # noqa: BLE001
        return None


def installed_marker() -> str | None:
    """Version installed in data/pyext by the updater (None if never updated)."""
    path = pyext_dir() / MARKER
    return path.read_text().strip() if path.is_file() else None


def parse_version(v: str) -> tuple[int, ...]:
    parts = []
    for p in v.replace("-", ".").split("."):
        digits = "".join(ch for ch in p if ch.isdigit())
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def fetch_latest() -> str:
    with urllib.request.urlopen(PYPI_URL, timeout=20) as resp:  # noqa: S310 - fixed https URL
        return json.load(resp)["info"]["version"]


def ejs_requirement(version: str) -> str:
    """yt-dlp pins the yt-dlp-ejs version it needs (its "default" extra); install exactly that."""
    with urllib.request.urlopen(f"https://pypi.org/pypi/yt-dlp/{version}/json", timeout=20) as resp:  # noqa: S310
        requires = json.load(resp)["info"].get("requires_dist") or []
    for req in requires:
        name = req.split(";")[0].strip()
        if name.replace("_", "-").lower().startswith("yt-dlp-ejs"):
            return name.replace(" ", "")
    return "yt-dlp-ejs"


def pip_install(version: str) -> None:
    """Install yt-dlp==version (+ the matching yt-dlp-ejs) into a fresh folder, then swap it in for data/pyext.

    Only these two pure-Python packages go there (no compiled files on the Windows folder); the
    other yt-dlp dependencies come from the image.
    """
    target = pyext_dir()
    new = target.with_name("pyext.new")
    old = target.with_name("pyext.old")
    for folder in (new, old):
        shutil.rmtree(folder, ignore_errors=True)
    cmd = [
        sys.executable, "-m", "pip", "install", "--no-cache-dir", "--disable-pip-version-check",
        "--no-deps", "--target", str(new), f"yt-dlp=={version}", ejs_requirement(version),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=900)  # noqa: S603 - fixed arguments
    if result.returncode != 0:
        shutil.rmtree(new, ignore_errors=True)
        raise RuntimeError((result.stderr or result.stdout).strip()[-800:] or f"pip exited {result.returncode}")
    (new / MARKER).write_text(version)
    if target.exists():
        target.rename(old)
    new.rename(target)
    shutil.rmtree(old, ignore_errors=True)


def auto_update_enabled(session: Session) -> bool:
    return app_settings.get_value(session, YTDLP_AUTO_UPDATE) != "0"


def is_due(session: Session, now_utc: datetime) -> bool:
    if app_settings.get_value(session, YTDLP_UPDATE_REQUESTED) == "1":
        return True
    if not auto_update_enabled(session):
        return False
    local = screen_time.now_local(session, now_utc)
    if not NIGHT_START <= local.hour < NIGHT_END:
        return False
    last = app_settings.get_value(session, YTDLP_LAST_CHECK)
    if last:
        try:
            if now_utc - datetime.fromisoformat(last) < MIN_INTERVAL:
                return False
        except ValueError:
            pass
    return True


def run(
    session: Session,
    now_utc: datetime,
    fetch: Callable[[], str] = fetch_latest,
    install: Callable[[str], None] = pip_install,
    current: str | None = None,
) -> bool:
    """Check and update. Returns True when a new version was installed (the caller should restart)."""
    current = current or installed_marker() or loaded_version() or "0"
    app_settings.set_value(session, YTDLP_UPDATE_REQUESTED, "0")
    app_settings.set_value(session, YTDLP_LAST_CHECK, now_utc.isoformat())
    updated = False
    try:
        latest = fetch()
        app_settings.set_value(session, YTDLP_LATEST, latest)
        if parse_version(latest) > parse_version(current):
            log.info("Updating yt-dlp %s -> %s", current, latest)
            install(latest)
            result = f"updated:{latest}"
            updated = True
        else:
            result = "up_to_date"
    except Exception as exc:  # noqa: BLE001 - an update problem must never stop downloads
        log.warning("yt-dlp update failed: %s", exc)
        result = f"failed:{exc}"[:1000]
    app_settings.set_value(session, YTDLP_LAST_RESULT, result)
    session.commit()
    return updated
