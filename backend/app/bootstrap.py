"""First-start setup: store the admin password and default settings.

Runs on API startup. It never overwrites values that already exist, so changing
YVM_ADMIN_PASSWORD_INITIAL later has no effect (change the password in Settings instead).

Can also be run by hand:  python -m app.bootstrap
"""

import logging

from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import current_revision, session_factory
from app.models import AppSetting
from app.models.settings import ADMIN_PASSWORD_HASH, ADMIN_PASSWORD_LENGTH, DEFAULT_QUALITY, MIN_FREE_GB
from app.services.security import hash_secret

log = logging.getLogger("yvm.bootstrap")


def _set_if_missing(session: Session, key: str, value: str) -> bool:
    if session.get(AppSetting, key) is not None:
        return False
    session.add(AppSetting(key=key, value=value))
    return True


def run_bootstrap(settings: Settings | None = None) -> dict[str, bool]:
    """Returns which keys were created. Does nothing if migrations have not run yet."""
    settings = settings or get_settings()
    settings.ensure_dirs()

    if current_revision() is None:
        log.warning("Database has no schema yet. Run: alembic upgrade head")
        return {}

    created: dict[str, bool] = {}
    with session_factory()() as session:
        created[DEFAULT_QUALITY] = _set_if_missing(session, DEFAULT_QUALITY, str(settings.default_quality))
        created[MIN_FREE_GB] = _set_if_missing(session, MIN_FREE_GB, str(settings.min_free_gb))
        if settings.admin_password_initial:
            created[ADMIN_PASSWORD_HASH] = _set_if_missing(
                session, ADMIN_PASSWORD_HASH, hash_secret(settings.admin_password_initial)
            )
            if created[ADMIN_PASSWORD_HASH]:
                _set_if_missing(session, ADMIN_PASSWORD_LENGTH, str(len(settings.admin_password_initial)))
        elif session.get(AppSetting, ADMIN_PASSWORD_HASH) is None:
            log.warning("No admin password yet. Set YVM_ADMIN_PASSWORD_INITIAL and restart.")
        session.commit()
    return created


if __name__ == "__main__":
    from app.logging_setup import setup_logging

    setup_logging("bootstrap")
    print(run_bootstrap())
