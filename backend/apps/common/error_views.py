"""Django-level error handlers (errors raised outside DRF views: unknown
routes, middleware failures, crashes). Wired via handler400/403/404/500 in
config.urls so even non-API paths answer with the JSON envelope."""

from django.http import HttpRequest, JsonResponse

from apps.common.exceptions import error_payload


def bad_request(request: HttpRequest, exception: Exception | None = None) -> JsonResponse:
    return JsonResponse(
        error_payload("bad_request", "The request could not be understood."), status=400
    )


def permission_denied(request: HttpRequest, exception: Exception | None = None) -> JsonResponse:
    return JsonResponse(
        error_payload("permission_denied", "You do not have permission to perform this action."),
        status=403,
    )


def not_found(request: HttpRequest, exception: Exception | None = None) -> JsonResponse:
    return JsonResponse(
        error_payload("not_found", "The requested resource was not found."), status=404
    )


def server_error(request: HttpRequest) -> JsonResponse:
    return JsonResponse(
        error_payload("server_error", "An unexpected server error occurred."), status=500
    )
