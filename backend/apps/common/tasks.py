"""Milestone 0 demo tasks proving the Celery ↔ Redis wiring end to end.
Real pipeline tasks arrive in M10 (app `pipeline`)."""

from celery import shared_task
from django.utils import timezone


@shared_task
def ping() -> dict:
    """Round-trip probe: the caller awaits this payload via the result backend."""
    return {"pong": True, "at": timezone.now().isoformat()}


@shared_task
def add(x: int, y: int) -> int:
    return x + y
