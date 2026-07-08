"""WSGI entry point. Defaults to production settings — deployments must set
real environment variables; development uses manage.py (which defaults to dev)."""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")

application = get_wsgi_application()
