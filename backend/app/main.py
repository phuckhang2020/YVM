import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app import __version__
from app.api.v1 import router as api_v1_router
from app.bootstrap import run_bootstrap
from app.config import DEFAULT_SECRET, get_settings
from app.logging_setup import setup_logging
from app.web import mount_web

log = logging.getLogger("yvm")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    setup_logging("api")
    if settings.secret_key == DEFAULT_SECRET or len(settings.secret_key) < 32:
        log.warning("YVM_SECRET_KEY is the default or shorter than 32 characters. Set a long random value in .env.")
    run_bootstrap(settings)
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="YVM - Your Video Manager", version=__version__, lifespan=lifespan)
    app.include_router(api_v1_router)

    seen_clients: set[str] = set()

    @app.middleware("http")
    async def log_client_version(request: Request, call_next):
        """Apps send X-YVM-Client (e.g. "ios 1.1.0 (42)"): log each new one so we know which build a device runs."""
        client = request.headers.get("x-yvm-client")
        if client and request.url.path == "/api/v1/config":
            key = f"{client[:60]} from {request.client.host if request.client else '?'}"
            if key not in seen_clients:
                seen_clients.add(key)
                log.info("Client %s", key)
        return await call_next(request)

    @app.exception_handler(Exception)
    async def unhandled_error(request: Request, exc: Exception):
        log.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content={"detail": "internal_error"})

    # Must come last: its catch-all route would otherwise shadow the API.
    mount_web(app, get_settings().web_dir)
    return app


app = create_app()
