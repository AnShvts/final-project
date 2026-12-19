from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings
from app.db import make_database
from app.routers import auth
from app.schemas import HealthResponse
from app.services.auth import AuthService


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    engine, sessions = make_database(settings.database_url)

    app.state.auth = AuthService(sessions, settings)

    try:
        yield
    finally:
        await engine.dispose()


app = FastAPI(
    title="Meeting Room Booking API",
    lifespan=lifespan,
)

app.include_router(auth.router, prefix="/api/v1")


@app.get(
    "/api/v1/health",
    response_model=HealthResponse,
    tags=["system"],
    operation_id="healthCheck",
)
async def health():
    return HealthResponse()