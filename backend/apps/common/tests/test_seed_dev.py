from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError


def run_seed(*args: str) -> str:
    out = StringIO()
    call_command("seed_dev", *args, stdout=out)
    return out.getvalue()


@pytest.mark.django_db
def test_seed_creates_admin_and_student():
    run_seed("--force")
    user_model = get_user_model()

    admin = user_model.objects.get(email="admin@example.com")
    student = user_model.objects.get(email="student@example.com")

    assert admin.is_staff and admin.is_superuser
    assert not student.is_staff and not student.is_superuser
    assert student.check_password("NxtWave#Dev2026")


@pytest.mark.django_db
def test_seed_is_idempotent():
    run_seed("--force")
    run_seed("--force")

    user_model = get_user_model()
    assert user_model.objects.filter(email="admin@example.com").count() == 1
    assert user_model.objects.filter(email="student@example.com").count() == 1


@pytest.mark.django_db
def test_seed_refuses_non_debug_without_force():
    """Test settings run with DEBUG=False, so the guard must trip."""
    with pytest.raises(CommandError, match="Refusing to seed"):
        run_seed()
