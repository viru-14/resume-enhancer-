"""Project package. Importing the Celery app here ensures `@shared_task`
decorators bind to it whenever Django starts."""

from config.celery import app as celery_app

__all__ = ("celery_app",)
