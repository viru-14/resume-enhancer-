"""Operational endpoints. Unauthenticated by design: uptime checks and CI
probe these before any user exists."""

import logging

import redis
from django.conf import settings
from django.db import connections
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)


class HealthView(APIView):
    """Readiness probe verifying the two hard dependencies: Postgres and Redis.

    200 when both answer; 503 with per-check detail when either is down.
    """

    permission_classes = (AllowAny,)
    throttle_classes = ()

    def get(self, request: Request) -> Response:
        checks = {"database": self._database_ok(), "redis": self._redis_ok()}
        healthy = all(checks.values())
        return Response(
            {"status": "ok" if healthy else "degraded", "checks": checks},
            status=status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    @staticmethod
    def _database_ok() -> bool:
        try:
            with connections["default"].cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            return True
        except Exception:
            logger.exception("Health check: database unreachable")
            return False

    @staticmethod
    def _redis_ok() -> bool:
        client = None
        try:
            client = redis.Redis.from_url(
                settings.REDIS_URL, socket_connect_timeout=2, socket_timeout=2
            )
            return bool(client.ping())
        except Exception:
            logger.exception("Health check: redis unreachable")
            return False
        finally:
            if client is not None:
                client.close()
