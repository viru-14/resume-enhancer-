import pytest

ME_URL = "/api/v1/auth/me/"


@pytest.mark.django_db
def test_me_returns_own_profile(auth_client, user):
    response = auth_client.get(ME_URL)

    assert response.status_code == 200
    assert response.data == {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "date_joined": response.data["date_joined"],  # ISO timestamp, value asserted present
    }
    assert response.data["date_joined"]


@pytest.mark.django_db
def test_me_requires_authentication(api_client):
    response = api_client.get(ME_URL)

    assert response.status_code == 401
    assert response.data["code"] == "not_authenticated"
