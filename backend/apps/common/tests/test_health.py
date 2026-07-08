import pytest


@pytest.mark.django_db
def test_health_reports_ok_with_all_dependencies_up(api_client):
    """Postgres and Redis are both wired: the readiness probe must pass."""
    response = api_client.get("/api/v1/health/")

    assert response.status_code == 200
    assert response.data == {"status": "ok", "checks": {"database": True, "redis": True}}


@pytest.mark.django_db
def test_health_requires_no_authentication(api_client):
    response = api_client.get("/api/v1/health/")
    assert response.status_code != 401
