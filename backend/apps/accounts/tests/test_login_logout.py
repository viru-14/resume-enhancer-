import pytest

from conftest import EXISTING_USER_PASSWORD

LOGIN_URL = "/api/v1/auth/login/"
REFRESH_URL = "/api/v1/auth/refresh/"
LOGOUT_URL = "/api/v1/auth/logout/"


def login(api_client, user, password=EXISTING_USER_PASSWORD):
    return api_client.post(LOGIN_URL, {"email": user.email, "password": password})


@pytest.mark.django_db
def test_login_returns_user_and_tokens(api_client, user):
    response = login(api_client, user)

    assert response.status_code == 200
    assert response.data["user"]["email"] == user.email
    assert response.data["tokens"]["access"]
    assert response.data["tokens"]["refresh"]


@pytest.mark.django_db
def test_login_with_wrong_password_rejected_with_envelope(api_client, user):
    response = login(api_client, user, password="wrong-password-1")

    assert response.status_code == 401
    assert response.data["code"] == "no_active_account"
    assert response.data["message"]


@pytest.mark.django_db
def test_login_with_unknown_email_rejected(api_client):
    response = api_client.post(
        LOGIN_URL, {"email": "ghost@example.com", "password": "whatever-123"}
    )

    assert response.status_code == 401
    assert response.data["code"] == "no_active_account"


@pytest.mark.django_db
def test_login_with_inactive_account_rejected(api_client, user):
    user.is_active = False
    user.save(update_fields=["is_active"])

    response = login(api_client, user)

    assert response.status_code == 401


@pytest.mark.django_db
def test_refresh_rotates_tokens_and_blacklists_the_old_one(api_client, user):
    tokens = login(api_client, user).data["tokens"]

    first = api_client.post(REFRESH_URL, {"refresh": tokens["refresh"]})
    assert first.status_code == 200
    assert first.data["access"]
    assert first.data["refresh"] != tokens["refresh"]  # rotation

    replay = api_client.post(REFRESH_URL, {"refresh": tokens["refresh"]})
    assert replay.status_code == 401  # old token blacklisted
    assert replay.data["code"] == "token_not_valid"


@pytest.mark.django_db
def test_logout_blacklists_refresh_token(api_client, user):
    tokens = login(api_client, user).data["tokens"]

    response = api_client.post(LOGOUT_URL, {"refresh": tokens["refresh"]})
    assert response.status_code == 204

    reuse = api_client.post(REFRESH_URL, {"refresh": tokens["refresh"]})
    assert reuse.status_code == 401
    assert reuse.data["code"] == "token_not_valid"


@pytest.mark.django_db
def test_logout_is_idempotent(api_client):
    assert api_client.post(LOGOUT_URL, {"refresh": "garbage"}).status_code == 204
    assert api_client.post(LOGOUT_URL, {}).status_code == 204
