"""CORS between the React dev server (localhost:5173) and Django."""

import pytest

ALLOWED_ORIGIN = "http://localhost:5173"  # pinned in config.settings.test


@pytest.mark.django_db
def test_allowed_origin_gets_cors_headers(api_client):
    response = api_client.get("/api/v1/health/", HTTP_ORIGIN=ALLOWED_ORIGIN)

    assert response["Access-Control-Allow-Origin"] == ALLOWED_ORIGIN


@pytest.mark.django_db
def test_preflight_request_is_answered(api_client):
    response = api_client.options(
        "/api/v1/auth/login/",
        HTTP_ORIGIN=ALLOWED_ORIGIN,
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
        HTTP_ACCESS_CONTROL_REQUEST_HEADERS="content-type,authorization",
    )

    assert response.status_code == 200
    assert response["Access-Control-Allow-Origin"] == ALLOWED_ORIGIN
    assert "POST" in response["Access-Control-Allow-Methods"]


@pytest.mark.django_db
def test_disallowed_origin_gets_no_cors_headers(api_client):
    response = api_client.get("/api/v1/health/", HTTP_ORIGIN="http://evil.example.com")

    assert "Access-Control-Allow-Origin" not in response
