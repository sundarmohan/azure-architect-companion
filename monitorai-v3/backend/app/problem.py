from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException


PROBLEM_ROOT = "https://docs.monitorai.example/problems"


class ProblemDetails(BaseModel):
    type: str
    title: str
    status: int
    code: str
    detail: str
    instance: str
    correlation_id: str
    retryable: bool = False


def correlation_id(request: Request) -> str:
    return str(getattr(request.state, "correlation_id", "unavailable"))


def problem_response(
    request: Request,
    *,
    status: int,
    code: str,
    title: str,
    detail: str,
    retryable: bool = False,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ProblemDetails(
        type=f"{PROBLEM_ROOT}/{code.replace('.', '-')}",
        title=title,
        status=status,
        code=code,
        detail=detail,
        instance=request.url.path,
        correlation_id=correlation_id(request),
        retryable=retryable,
    )
    return JSONResponse(
        status_code=status,
        content=body.model_dump(),
        media_type="application/problem+json",
        headers={**(headers or {}), "X-Request-ID": body.correlation_id},
    )


def install_problem_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_problem(request: Request, error: HTTPException) -> JSONResponse:
        safe_detail = error.detail if isinstance(error.detail, str) else "The request could not be completed."
        titles = {401: "Authentication required", 403: "Permission denied", 404: "Resource not found"}
        codes = {401: "auth.required", 403: "auth.permission_denied", 404: "resource.not_found"}
        return problem_response(
            request,
            status=error.status_code,
            code=codes.get(error.status_code, "request.rejected"),
            title=titles.get(error.status_code, "Request rejected"),
            detail=safe_detail,
            headers=error.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_problem(request: Request, _error: RequestValidationError) -> JSONResponse:
        return problem_response(
            request,
            status=422,
            code="request.validation_failed",
            title="Request validation failed",
            detail="One or more request fields are invalid.",
        )

    @app.exception_handler(Exception)
    async def internal_problem(request: Request, _error: Exception) -> JSONResponse:
        # Provider/driver exception text is deliberately not returned to the caller.
        return problem_response(
            request,
            status=500,
            code="platform.internal_error",
            title="Internal server error",
            detail="The request could not be completed.",
            retryable=False,
        )

