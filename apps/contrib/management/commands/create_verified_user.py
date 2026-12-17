import getpass
import sys

from allauth.account.models import EmailAddress
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand
from django.core.management.base import CommandError
from django.db import transaction

from apps.users.models import User

MIN_PASSWORD_LENGTH = 12


class Command(BaseCommand):
    help = (
        "Create a user whose e-mail address is already verified, so that the "
        "account can log in without a confirmation mail (test instances "
        "without outgoing mail). The password is prompted interactively or "
        "read from stdin with --password-stdin; it is never passed as an "
        "argument."
    )

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--username", required=True)
        parser.add_argument("--superuser", action="store_true")
        parser.add_argument("--password-stdin", action="store_true")

    def _read_password(self, from_stdin):
        if from_stdin:
            return sys.stdin.readline().rstrip("\n")
        password = getpass.getpass("Password: ")
        if password != getpass.getpass("Password (again): "):
            raise CommandError("The passwords do not match.")
        return password

    @transaction.atomic
    def handle(self, *args, **options):
        email = options["email"].strip().lower()
        username = options["username"].strip()
        if User.objects.filter(email__iexact=email).exists():
            raise CommandError(f"A user with the e-mail {email} already exists.")
        if User.objects.filter(username__iexact=username).exists():
            raise CommandError(f"The username {username} is already taken.")

        password = self._read_password(options["password_stdin"])
        # the project configures no password validators, so enforce a minimum here
        if len(password) < MIN_PASSWORD_LENGTH:
            raise CommandError(
                f"The password must have at least {MIN_PASSWORD_LENGTH} characters."
            )
        try:
            validate_password(password)
        except ValidationError as error:
            raise CommandError(" ".join(error.messages))

        create = (
            User.objects.create_superuser
            if options["superuser"]
            else User.objects.create_user
        )
        user = create(username=username, email=email, password=password)
        EmailAddress.objects.create(user=user, email=email, verified=True, primary=True)
        self.stdout.write(f"created user {username} <{email}>")
