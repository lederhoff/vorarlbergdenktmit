from django.contrib.sites.models import Site
from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = (
        "Prepare a test instance: set the site domain used in links and "
        "e-mails and create the fictional demo content. Safe to run repeatedly."
    )

    def add_arguments(self, parser):
        parser.add_argument("--domain", required=True)

    def handle(self, *args, **options):
        Site.objects.update_or_create(
            pk=1,
            defaults={"domain": options["domain"], "name": "Vorarlberg mitdenken"},
        )
        self.stdout.write(f"site domain set to {options['domain']}")
        call_command("create_demo_content", stdout=self.stdout)
