"""Shared pytest fixtures for the whole backend test suite."""

import pytest
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

EXISTING_USER_PASSWORD = "Str0ng-Pass-2026"


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def user(db, django_user_model):
    return django_user_model.objects.create_user(
        email="existing@example.com",
        full_name="Existing Student",
        password=EXISTING_USER_PASSWORD,
    )


@pytest.fixture
def auth_client(api_client, user) -> APIClient:
    access = RefreshToken.for_user(user).access_token
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    return api_client
