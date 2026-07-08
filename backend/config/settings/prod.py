"""Production settings: strict configuration, TLS hardening.

Deployment tooling (Docker images, environment docs, staging) arrives in
Milestone 11; this module defines the contract it must satisfy. Every value
below without a default is REQUIRED in the environment — production fails
loudly rather than running on development defaults.
"""

from .base import *  # noqa: F403
from .base import DATABASES, env

DEBUG = False

SECRET_KEY = env.str("DJANGO_SECRET_KEY")  # required
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS")  # required
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS")  # required
CELERY_BROKER_URL = env.str("CELERY_BROKER_URL")  # required
CELERY_RESULT_BACKEND = env.str("CELERY_RESULT_BACKEND")  # required

DATABASES["default"]["CONN_MAX_AGE"] = env.int("DJANGO_CONN_MAX_AGE", default=60)

# TLS terminates at the reverse proxy; Django still enforces https semantics.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = env.int("DJANGO_HSTS_SECONDS", default=2_592_000)  # 30 days
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = False
SECURE_REFERRER_POLICY = "same-origin"
