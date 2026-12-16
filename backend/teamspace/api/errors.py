import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic.alias_generators import to_camel
from starlette.exceptions import HTTPException

from ..contracts.serialize import to_jsonable
from ..domain.errors import DomainError

logger = logging.getLogger("teamspace")

STATUS_CODES = {401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED", 429: "TOO_MANY_REQUESTS"}


def error_body(code: str, message: str, details: list | None = None, extra: dict | None = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details, **to_jsonable(extra or {})}}


def _field(location: tuple) -> str:
    parts = [str(part) for part in location if part not in ("body", "query", "path", "header")]
    return ".".join(to_camel(part) for part in parts) or "body"


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def domain_error(_: Request, exc: DomainError) -> JSONResponse:
        headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after else None
        return JSONResponse(error_body(exc.code, exc.message, exc.details, exc.extra), exc.status, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        details = [{"field": _field(tuple(err["loc"])), "issue": err["msg"]} for err in exc.errors()]
        return JSONResponse(error_body("VALIDATION_ERROR", "Request is not valid.", details), 400)

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException) -> JSONResponse:
        code = STATUS_CODES.get(exc.status_code, "VALIDATION_ERROR" if exc.status_code < 500 else "INTERNAL_ERROR")
        return JSONResponse(error_body(code, str(exc.detail)), exc.status_code)

    @app.exception_handler(Exception)
    async def internal_error(request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled error in %s %s", request.method, request.url.path, exc_info=exc)
        return JSONResponse(error_body("INTERNAL_ERROR", "Something went wrong."), 500)
