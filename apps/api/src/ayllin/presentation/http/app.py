"""FastAPI composition and same-origin React distribution."""

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from ayllin.bootstrap import Services, build_services
from ayllin.domain.errors import ApplicationError
from ayllin.infrastructure.config import browser_origins, password
from ayllin.infrastructure.rate_limit import LoginRateLimiter
from ayllin.infrastructure.store import initialize
from ayllin.presentation.http.routes import router


@asynccontextmanager
async def lifespan(app):
    initialize()
    password()
    browser_origins()
    app.state.login_limiter = LoginRateLimiter()
    yield


def create_app(web_dist: Path | None = None, services: Services | None = None) -> FastAPI:
    app = FastAPI(
        title="Ayllin", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None
    )
    app.state.login_limiter = LoginRateLimiter()
    app.state.services = services or build_services()
    app.include_router(router)

    @app.exception_handler(ApplicationError)
    async def expected_error(request: Request, exc: ApplicationError):
        return JSONResponse({"detail": str(exc)}, status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, exc: RequestValidationError):
        # Never reflect tokens, passwords or webhook URLs in validation responses.
        errors = [{"loc": list(e["loc"]), "msg": e["msg"], "type": e["type"]} for e in exc.errors()]
        return JSONResponse({"detail": errors}, status_code=422)

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; media-src 'self' blob:; frame-ancestors 'none'"
        )
        return response

    distribution = web_dist or Path(os.environ.get("AYLLIN_WEB_DIST", "apps/web/dist"))
    if (distribution / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=distribution / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str):
        if path.startswith(("api/", "assets/", "healthz")) or path not in (
            "",
            "login",
            "connections",
            "job-emails",
            "voice",
        ):
            raise HTTPException(404)
        index = distribution / "index.html"
        if not index.is_file():
            raise HTTPException(503, "Build the React dashboard with npm run build in apps/web.")
        return FileResponse(index)

    return app


app = create_app()
