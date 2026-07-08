"""The global error envelope contract: every error is {code, message, details}."""

import pytest
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.test import APIRequestFactory

ENVELOPE_KEYS = {"code", "message", "details"}


def assert_envelope(payload: dict, code: str) -> None:
    assert set(payload.keys()) == ENVELOPE_KEYS
    assert payload["code"] == code
    assert isinstance(payload["message"], str) and payload["message"]
    assert isinstance(payload["details"], dict)


@pytest.mark.django_db
def test_unauthenticated_access_returns_401_envelope(api_client):
    response = api_client.get("/api/v1/auth/me/")

    assert response.status_code == 401
    assert_envelope(response.data, "not_authenticated")


@pytest.mark.django_db
def test_garbage_token_returns_401_envelope(api_client):
    api_client.credentials(HTTP_AUTHORIZATION="Bearer not-a-real-token")
    response = api_client.get("/api/v1/auth/me/")

    assert response.status_code == 401
    assert_envelope(response.data, "token_not_valid")


@pytest.mark.django_db
def test_unknown_route_returns_404_envelope(api_client):
    """Django-level 404 (no view matched) still speaks the envelope."""
    response = api_client.get("/api/v1/definitely-not-a-route/")

    assert response.status_code == 404
    assert_envelope(response.json(), "not_found")


@pytest.mark.django_db
def test_wrong_method_returns_405_envelope(api_client):
    response = api_client.get("/api/v1/auth/logout/")  # POST-only endpoint

    assert response.status_code == 405
    assert_envelope(response.data, "method_not_allowed")


@pytest.mark.django_db
def test_malformed_json_returns_parse_error_envelope(api_client):
    response = api_client.post(
        "/api/v1/auth/register/", data="{not-json", content_type="application/json"
    )

    assert response.status_code == 400
    assert_envelope(response.data, "parse_error")


def test_unhandled_exception_returns_500_envelope():
    """A crashing view (a bug) must still answer with the envelope, not HTML."""

    @api_view(["GET"])
    @permission_classes([AllowAny])  # get past secure-by-default to the crash itself
    def boom(request):
        raise RuntimeError("simulated bug")

    response = boom(APIRequestFactory().get("/boom/"))

    assert response.status_code == 500
    assert_envelope(response.data, "server_error")
