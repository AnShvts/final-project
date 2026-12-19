import logging
from uuid import uuid4

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.errors import DomainError


logger = logging.getLogger(__name__)

CODES = {
    "UNAUTHORIZED": 401,
    "FORBIDDEN": 403,
    "NOT_FOUND": 404,
    "INVALID_REQUEST": 400,
    "VALIDATION_ERROR": 422,
    "NON_WORKING_DAY": 422,
    "SLOT_TAKEN": 409,
    "BOOKING_LIMIT_REACHED": 409,
    "RESOURCE_INACTIVE": 409,
    "IDEMPOTENCY_MISMATCH": 409,
    "INVALID_STATE": 409,
    "EQUIPMENT_EXISTS": 409,
}


def error_response(request, code, message, details, http_status):
    request_id = getattr(
        request.state,
        "request_id",
        f"req_{uuid4().hex}"
    )

    headers = {"X-Request-ID": request_id}

    if http_status == 401:
        headers["WWW-Authenticate"] = "Bearer"

    return JSONResponse(
        status_code=http_status,
        headers=headers,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": details,
                "request_id": request_id,
            }
        },
    )


async def domain_handler(request: Request, exc: DomainError):
    return error_response(
        request,
        exc.code,
        exc.message,
        exc.details,
        CODES[exc.code],
    )


async def validation_handler(
    request: Request,
    exc: RequestValidationError,
):
    details = []

    for item in exc.errors():
        parts = item.get("loc", ())[1:]
        field = ""

        for part in parts:
            if isinstance(part, int):
                field += f"[{part}]"
            else:
                field += ("." if field else "") + str(part)

        issue = {
            "missing": "required",
            "greater_than_equal": "minimum",
            "less_than_equal": "maximum",
            "enum": "enum",
            "string_too_short": "minimum",
            "string_too_long": "maximum",
        }.get(item["type"], "format")

        details.append({
            "field": field,
            "issue": issue,
            "message": item["msg"],
        })

    bad_json = any(
        item["type"] == "json_invalid"
        for item in exc.errors()
    )

    return error_response(
        request,
        "INVALID_REQUEST" if bad_json else "VALIDATION_ERROR",
        "Некорректные данные запроса",
        details,
        400 if bad_json else 422,
    )


async def http_handler(request: Request, exc: HTTPException):
    code = {
        400: "INVALID_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        405: "INVALID_REQUEST",
    }.get(exc.status_code, "INVALID_REQUEST")

    return error_response(
        request,
        code,
        "Запрос не может быть выполнен",
        [],
        exc.status_code,
    )


async def internal_handler(request: Request, exc: Exception):
    logger.error(
        "Unhandled error, request_id=%s",
        getattr(request.state, "request_id", ""),
        exc_info=exc,
    )

    return error_response(
        request,
        "INTERNAL_ERROR",
        "Внутренняя ошибка сервиса",
        [],
        500,
    )