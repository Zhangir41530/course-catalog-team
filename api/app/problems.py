"""Problem Details (RFC 9457) for every REST error (API-01).

Services raise ServiceError subclasses (errors.py) with a short code; this
module turns them into application/problem+json. The type is https://example.com/problems/<code>.
"""

import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError, OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.errors import Invalid, RateLimited, ServiceError, Unauthorized

log = logging.getLogger("catalog")

PROBLEM_BASE = "https://example.com/problems/"
PROBLEM_TYPE = "application/problem+json"


_KIND_STATUS = {
    "not_found": 404,
    "conflict": 409,
    "invalid": 422,
    "unauthorized": 401,
    "forbidden": 403,
    "rate_limited": 429,
    "too_large": 413,
    "unsupported_type": 415,
    "bad_gateway": 502,
    "unavailable": 503,
}


def problem_response(
    request: Request,
    status: int,
    code: str,
    detail: str,
    *,
    headers: dict[str, str] | None = None,
    extra: dict | None = None,
) -> JSONResponse:
    body = {
        "type": PROBLEM_BASE + code,
        "title": HTTPStatus(status).phrase,
        "status": status,
        "detail": detail,
        "instance": request.url.path,
    }
    if extra:
        body.update(extra)
    if status in (401, 403, 429):
        # SEC-12: refusals go to the log with the user number (never a token)
        user_id = getattr(request.state, "user_id", None)
        log.warning(
            "refused status=%s code=%s path=%s user=%s",
            status,
            code,
            request.url.path,
            user_id if user_id is not None else "-",
        )
    return JSONResponse(body, status_code=status, headers=headers, media_type=PROBLEM_TYPE)


def _field_name(loc: tuple) -> str:
    # ("body", "email") -> "email"; ("query", "page_size") -> "page_size"
    parts = [str(p) for p in loc if p not in ("body", "query", "path", "header")]
    return ".".join(parts) or "body"


_STATUS_CODES = {
    400: "bad-request",
    404: "not-found",
    405: "method-not-allowed",
    413: "payload-too-large",
    415: "unsupported-media-type",
}


def install_problem_handlers(app: FastAPI) -> None:
    @app.exception_handler(ServiceError)
    async def service_error(request: Request, exc: ServiceError) -> JSONResponse:
        status = _KIND_STATUS.get(exc.kind, 400)
        headers: dict[str, str] = {}
        extra = None
        if isinstance(exc, Unauthorized):
            headers["WWW-Authenticate"] = "Bearer"
        if isinstance(exc, RateLimited):
            headers["Retry-After"] = str(exc.retry_after)
        if isinstance(exc, Invalid):
            extra = {"errors": [{"field": exc.field, "message": exc.detail}]}
        return problem_response(request, status, exc.code, exc.detail, headers=headers, extra=extra)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {"field": _field_name(tuple(e.get("loc", ()))), "message": e.get("msg", "Invalid value")}
            for e in exc.errors()
        ]
        return problem_response(
            request,
            422,
            "validation-error",
            "The request contains invalid data",
            extra={"errors": errors},
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _STATUS_CODES.get(exc.status_code, "http-error")
        detail = exc.detail if isinstance(exc.detail, str) else HTTPStatus(exc.status_code).phrase
        if exc.status_code == 404:
            detail = "There is no such address in the API"
        return problem_response(request, exc.status_code, code, detail, headers=getattr(exc, "headers", None))

    @app.exception_handler(OperationalError)
    async def db_down(request: Request, exc: OperationalError) -> JSONResponse:
        # SEC-12: no SQL, no connection string, no traceback in the response or the log
        log.error("database unavailable path=%s", request.url.path)
        return problem_response(request, 503, "service-unavailable", "The service is temporarily unavailable")

    @app.exception_handler(DBAPIError)
    async def db_error(request: Request, exc: DBAPIError) -> JSONResponse:
        if exc.connection_invalidated:
            log.error("database connection lost path=%s", request.url.path)
            return problem_response(request, 503, "service-unavailable", "The service is temporarily unavailable")
        log.error("database error path=%s kind=%s", request.url.path, type(exc.orig).__name__)
        return problem_response(request, 500, "internal-error", "Something went wrong on the server")

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception) -> JSONResponse:
        log.error("unexpected error path=%s kind=%s", request.url.path, type(exc).__name__)
        return problem_response(request, 500, "internal-error", "Something went wrong on the server")
