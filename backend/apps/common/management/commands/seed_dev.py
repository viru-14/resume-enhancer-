"""Seed deterministic development fixtures: one admin, one demo student.

Idempotent — running it twice never duplicates rows. Refuses to run against a
non-DEBUG environment unless --force is given, so it can never seed production
by accident. Later milestones extend this command with their own fixtures
(templates in M1, portfolio items in M3, ...).
"""

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

DEFAULT_PASSWORD = "NxtWave#Dev2026"

SEED_ADMIN = {"email": "admin@example.com", "full_name": "Dev Admin"}
SEED_STUDENT = {"email": "student@example.com", "full_name": "Demo Student"}


class Command(BaseCommand):
    help = "Seed development data: a demo student and an admin account (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--password",
            default=DEFAULT_PASSWORD,
            help="Password for the seeded accounts (default: %(default)s)",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Allow seeding when DEBUG is off (tests, throwaway environments).",
        )

    def handle(self, *args, **options):
        if not settings.DEBUG and not options["force"]:
            raise CommandError(
                "Refusing to seed a non-DEBUG environment (pass --force to override)."
            )

        user_model = get_user_model()
        password = options["password"]

        if user_model.objects.filter(email=SEED_ADMIN["email"]).exists():
            self.stdout.write(f"admin exists:   {SEED_ADMIN['email']}")
        else:
            user_model.objects.create_superuser(password=password, **SEED_ADMIN)
            self.stdout.write(self.style.SUCCESS(f"admin created:  {SEED_ADMIN['email']}"))

        if user_model.objects.filter(email=SEED_STUDENT["email"]).exists():
            self.stdout.write(f"student exists: {SEED_STUDENT['email']}")
        else:
            user_model.objects.create_user(password=password, **SEED_STUDENT)
            self.stdout.write(self.style.SUCCESS(f"student created: {SEED_STUDENT['email']}"))

        self.stdout.write(
            self.style.SUCCESS(f"Seed complete. Password for both accounts: {password}")
        )
