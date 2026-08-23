from __future__ import annotations

from fastapi import HTTPException

from app.services.ambee_client import AmbeeError
from app.services.llm_service import LLMNotConfiguredError, LLMRequestError


def error_body(code: str, message: str) -> dict:
    return {"success": False, "error": {"code": code, "message": message}}


def ambee_error_to_http(exc: AmbeeError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=error_body(exc.code, exc.message))


def llm_error_to_http(exc: Exception) -> HTTPException:
    if isinstance(exc, LLMNotConfiguredError):
        return HTTPException(status_code=503, detail=error_body("LLM_NOT_CONFIGURED", str(exc)))
    if isinstance(exc, LLMRequestError):
        return HTTPException(status_code=502, detail=error_body("LLM_REQUEST_ERROR", str(exc)))
    return HTTPException(status_code=500, detail=error_body("INTERNAL_ERROR", str(exc)))
