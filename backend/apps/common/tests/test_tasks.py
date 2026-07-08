"""Celery wiring: tasks are discovered and round-trip (eagerly in tests; the
real Redis broker round-trip is part of the dev E2E checklist)."""

from apps.common.tasks import add, ping
from config import celery_app


def test_demo_tasks_are_registered_with_the_project_app():
    assert "apps.common.tasks.ping" in celery_app.tasks
    assert "apps.common.tasks.add" in celery_app.tasks


def test_ping_round_trips():
    result = ping.delay()

    payload = result.get(timeout=5)
    assert payload["pong"] is True
    assert "at" in payload


def test_add_round_trips():
    assert add.delay(2, 3).get(timeout=5) == 5
