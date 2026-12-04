"""Give someone credits, e.g. pilot testers: python manage.py grant_credits a@b.c 100 "Pilot"."""

import uuid

from django.core.management.base import BaseCommand, CommandError

from accounts.models import User
from billing.ledger import grant
from billing.models import balance


class Command(BaseCommand):
    help = "Add credits to someone's balance (recorded in the ledger)."

    def add_arguments(self, parser):
        parser.add_argument("email")
        parser.add_argument("credits", type=int)
        parser.add_argument("reason")

    def handle(self, *args, email, credits, reason, **opts):
        user = User.objects.filter(email__iexact=email).first()
        if user is None:
            raise CommandError(f"No account with the email {email}.")
        if credits <= 0:
            raise CommandError("Give a positive number of credits.")
        grant(user, credits, reason, key=f"grant:{uuid.uuid4()}")
        self.stdout.write(self.style.SUCCESS(f"{email} now has {balance(user)} credits."))
