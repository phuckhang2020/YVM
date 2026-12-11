import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import __version__
from app.api.v1 import router as api_v1_router
from app.bootstrap import run_bootstrap
from app.config import DEFAULT_SECRET, get_settings

log = logging.getLogger("yvm")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    if settings.secret_key == DEFAULT_SECRET or len(settings.secret_key) < 32:
        log.warning("YVM_SECRET_KEY is the default or shorter than 32 characters. Set a long random value in .env.")
    run_bootstrap(settings)
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="YVM - Your Video Manager", version=__version__, lifespan=lifespan)
    app.include_router(api_v1_router)
    return app


app = create_app()
