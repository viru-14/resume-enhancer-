import pytest
from django.contrib.auth import get_user_model

REGISTER_URL = "/api/v1/auth/register/"

VALID_PAYLOAD = {
    "email": "new.student@example.com",
    "full_name": "New Student",
    "password": "Str0ng-Pass-2026",
}


@pytest.mark.django_db
def test_register_creates_account_and_returns_tokens(api_client):
    response = api_client.post(REGISTER_URL, VALID_PAYLOAD)

    assert response.status_code == 201
    assert response.data["user"]["email"] == VALID_PAYLOAD["email"]
    assert response.data["user"]["full_name"] == VALID_PAYLOAD["full_name"]
    assert "password" not in response.data["user"]
    assert response.data["tokens"]["access"]
    assert response.data["tokens"]["refresh"]

    created = get_user_model().objects.get(email=VALID_PAYLOAD["email"])
    assert created.check_password(VALID_PAYLOAD["password"])  # hashed, not stored raw


@pytest.mark.django_db
def test_register_lowercases_email(api_client):
    response = api_client.post(REGISTER_URL, {**VALID_PAYLOAD, "email": "MiXeD@Example.COM"})

    assert response.status_code == 201
    assert response.data["user"]["email"] == "mixed@example.com"


@pytest.mark.django_db
def test_duplicate_registration_rejected_with_field_error(api_client):
    api_client.post(REGISTER_URL, VALID_PAYLOAD)
    response = api_client.post(REGISTER_URL, VALID_PAYLOAD)

    assert response.status_code == 400
    assert response.data["code"] == "validation_error"
    assert "email" in response.data["details"]


@pytest.mark.django_db
def test_duplicate_registration_is_case_insensitive(api_client):
    api_client.post(REGISTER_URL, VALID_PAYLOAD)
    response = api_client.post(
        REGISTER_URL, {**VALID_PAYLOAD, "email": VALID_PAYLOAD["email"].upper()}
    )

    assert response.status_code == 400
    assert "email" in response.data["details"]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "bad_password",
    [
        "short7!",  # < 8 chars
        "password",  # in the common-password list
        "3141592653",  # entirely numeric
    ],
)
def test_password_rules_enforced(api_client, bad_password):
    response = api_client.post(REGISTER_URL, {**VALID_PAYLOAD, "password": bad_password})

    assert response.status_code == 400
    assert response.data["code"] == "validation_error"
    assert "password" in response.data["details"]


@pytest.mark.django_db
def test_missing_fields_rejected(api_client):
    response = api_client.post(REGISTER_URL, {"email": "x@example.com"})

    assert response.status_code == 400
    assert response.data["code"] == "validation_error"
    assert {"full_name", "password"} <= set(response.data["details"].keys())
