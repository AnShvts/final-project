from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException

from app.config import get_settings
from app.db import make_database
from app.errors import DomainError
from app.http_errors import (
    domain_handler,
    validation_handler,
    http_handler,
    internal_handler,
)
from app.routers import auth, resources
from app.schemas import HealthResponse
from app.services.auth import AuthService
from app.services.resources import ResourceService


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    engine, sessions = make_database(settings.database_url)

    app.state.auth = AuthService(sessions, settings)
    app.state.resources = ResourceService(sessions)

    try:
        yield
    finally:
        await engine.dispose()


app = FastAPI(
    title="Meeting Room Booking API",
    lifespan=lifespan,
)

app.add_exception_handler(DomainError, domain_handler)
app.add_exception_handler(
    RequestValidationError, validation_handler
)
app.add_exception_handler(HTTPException, http_handler)
app.add_exception_handler(Exception, internal_handler)


@app.middleware("http")
async def request_identifier(request: Request, call_next):
    request.state.request_id = f"req_{uuid4().hex}"

    response = await call_next(request)

    response.headers["X-Request-ID"] = request.state.request_id

    return response


app.include_router(auth.router, prefix="/api/v1")
app.include_router(resources.router, prefix="/api/v1")


@app.get(
    "/api/v1/health",
    response_model=HealthResponse,
    tags=["system"],
    operation_id="healthCheck",
)
async def health():
    return HealthResponse()