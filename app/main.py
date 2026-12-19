import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from uuid import uuid4

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException

from app.config import get_settings
from app.db import make_database
from app.errors import DomainError
from app.http_errors import (
    domain_handler,
    http_handler,
    internal_handler,
    validation_handler,
)
from app.routers import auth, bookings, equipment, resources
from app.schemas import HealthResponse
from app.services.auth import AuthService
from app.services.bookings import BookingService
from app.services.calendar import CalendarService
from app.services.resources import ResourceService
from app.services.equipment import EquipmentService


logger = logging.getLogger(__name__)


async def expiration_worker(service, interval):
    while True:
        try:
            await service.expire()
        except Exception:
            logger.exception(
                "Не удалось отменить просроченные брони"
            )

        await asyncio.sleep(interval)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    engine, sessions = make_database(settings.database_url)

    timeout = httpx.Timeout(
        connect=settings.calendar_connect_timeout,
        read=settings.calendar_read_timeout,
        write=settings.calendar_read_timeout,
        pool=settings.calendar_connect_timeout,
    )

    async with httpx.AsyncClient(
        base_url=settings.calendar_base_url.rstrip("/") + "/",
        timeout=timeout,
        trust_env=False,
    ) as client:

        calendar = CalendarService(
            client,
            settings.calendar_attempts,
            settings.calendar_cache_size,
            settings.calendar_fallback_ttl,
        )

        app.state.auth = AuthService(sessions, settings)
        app.state.resources = ResourceService(sessions)
        app.state.equipment = EquipmentService(sessions)
        app.state.bookings = BookingService(
            sessions, calendar
        )

        worker = asyncio.create_task(
            expiration_worker(
                app.state.bookings,
                settings.expire_interval,
            )
        )

        try:
            yield
        finally:
            worker.cancel()

            with suppress(asyncio.CancelledError):
                await worker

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


for router in (
    auth.router,
    resources.router,
    bookings.router,
    equipment.router,
):
    app.include_router(router, prefix="/api/v1")


@app.get(
    "/api/v1/health",
    response_model=HealthResponse,
    tags=["system"],
    operation_id="healthCheck",
)
async def health():
    return HealthResponse()