"""Test settings: fast, deterministic, no network beyond Postgres/Redis.

Celery runs eagerly (the real broker round-trip is exercised in development
and by the health checks); throttling is off because tests fire rapid request
bursts on purpose.
"""

from .base import *  # noqa: F403
from .base import LOGGING, REST_FRAMEWORK

DEBUG = False

# ≥32 bytes so PyJWT's HMAC key-length check stays quiet; never used outside pytest.
SECRET_KEY = "test-only-secret-key-test-only-secret-key-test-only"

# Password hashing dominates user-fixture creation time; MD5 is fine for tests.
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

REST_FRAMEWORK = {**REST_FRAMEWORK, "DEFAULT_THROTTLE_CLASSES": ()}

# A known origin the CORS tests assert against.
CORS_ALLOWED_ORIGINS = ["http://localhost:5173"]

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

LOGGING["root"]["level"] = "WARNING"
