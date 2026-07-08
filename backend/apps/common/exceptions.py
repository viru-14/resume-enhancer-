"""Global API error envelope.

Every error this API returns — DRF exceptions, Django-level http errors,
unhandled crashes — has one shape:

    {"code": "<machine_readable>", "message": "<human readable>", "details": {...}}

Clients and every future milestone rely on this contract; changing it is a
breaking API change.
"""

import logging
from typing import Any

from django.conf import settings
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)


def error_payload(code: str, message: str, details: dict[str, Any] | None = None) -> dict:
    """The one true error shape. Use this everywhere an error body is built."""
    return {"code": code, "message": message, "details": details or {}}


def api_exception_handler(exc: Exception, context: dict) -> Response | None:
    """DRF exception handler wrapping every API error in the envelope."""
    response = drf_exception_handler(exc, context)

    if response is None:
        # Not an APIException — a genuine bug. In DEBUG let Django render the
        # traceback page; otherwise log with stack and return the envelope so
        # clients never see raw HTML.
        if settings.DEBUG:
            return None
        logger.exception("Unhandled exception in %s", context.get("view"), exc_info=exc)
        return Response(
            error_payload("server_error", "An unexpected server error occurred."),
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    # Reuse the DRF response (status + auth headers preserved), reshape the body.
    response.data = _envelope_for(exc)
    return response


def _envelope_for(exc: exceptions.APIException) -> dict:
    if isinstance(exc, exceptions.ValidationError):
        return error_payload(
            "validation_error",
            "One or more fields are invalid.",
            _normalized_details(exc.detail),
        )
    if isinstance(exc, exceptions.Throttled):
        return error_payload("throttled", str(exc.detail), {"wait_seconds": exc.wait})
    details = exc.detail if isinstance(exc.detail, dict) else {}
    return error_payload(_extract_code(exc), _extract_message(exc.detail), details)


def _extract_code(exc: exceptions.APIException) -> str:
    """Best-effort machine code. Handles plain details and SimpleJWT's dict
    details ({"detail": ..., "code": "token_not_valid", ...})."""
    detail = exc.detail
    if isinstance(detail, dict):
        code = detail.get("code")
        return code if isinstance(code, str) else exc.default_code
    codes = exc.get_codes()
    return codes if isinstance(codes, str) else exc.default_code


def _extract_message(detail: Any) -> str:
    if isinstance(detail, dict):
        inner = detail.get("detail")
        return str(inner) if inner is not None else "Request failed."
    if isinstance(detail, list):
        return str(detail[0]) if detail else "Request failed."
    return str(detail)


def _normalized_details(detail: Any) -> dict:
    """Field-error map for validation failures; non-dict shapes normalize to
    non_field_errors so clients handle one structure."""
    if isinstance(detail, dict):
        return detail
    if isinstance(detail, list):
        return {"non_field_errors": detail}
    return {"non_field_errors": [detail]}
