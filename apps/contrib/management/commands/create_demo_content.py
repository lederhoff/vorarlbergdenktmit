from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from django.utils import translation

from adhocracy4.comments.models import Comment
from adhocracy4.modules.models import Module
from adhocracy4.phases.models import Phase
from adhocracy4.projects.enums import Access
from adhocracy4.projects.models import Project
from apps.documents.models import Chapter
from apps.documents.models import Paragraph
from apps.documents.phases import CommentPhase
from apps.ideas.models import Idea
from apps.ideas.phases import CollectPhase
from apps.organisations.models import Organisation
from apps.users.models import User

# All demo content is fictional and marked as an example ("Beispiel").
DEMO_USERS = ["Anna_B", "Markus_K", "Sabine_L", "Elif_Y"]

STRATEGY_PARAGRAPHS = [
    (
        "1. Leitbild",
        "<p>Beteiligung soll in Vorarlberg selbstverständlich sein: früh, "
        "verständlich und für alle zugänglich. Wer von einem Vorhaben "
        "betroffen ist, soll mitreden können, bevor Entscheidungen fallen.</p>",
        [
            (
                "Anna_B",
                "Der Satz „bevor Entscheidungen fallen“ ist mir wichtig. "
                "Bitte auch festhalten, wie früh „früh“ ist.",
            ),
        ],
    ),
    (
        "2. Ziele bis 2030",
        "<p>Bis 2030 sollen alle größeren Vorhaben des Landes ein "
        "Beteiligungsangebot haben. Online- und Vor-Ort-Formate ergänzen "
        "einander. Ergebnisse werden innerhalb von acht Wochen "
        "veröffentlicht.</p>",
        [
            (
                "Markus_K",
                "Acht Wochen sind ein guter Richtwert. Was passiert, wenn die "
                "Frist nicht hält?",
            ),
            (
                "Elif_Y",
                "Bitte „größere Vorhaben“ genauer beschreiben, sonst bleibt "
                "das Ziel unverbindlich.",
            ),
        ],
    ),
    (
        "3. Maßnahmen",
        "<p>Geplant sind eine gemeinsame Plattform für Land, Gemeinden und "
        "Regionen, Schulungen für Mitarbeitende sowie einfache Leitfäden für "
        "die Planung von Beteiligungsprozessen.</p>",
        [
            (
                "Sabine_L",
                "Kleine Gemeinden brauchen vor allem Unterstützung bei der "
                "Moderation. Ist das mitgedacht?",
            ),
        ],
    ),
    (
        "4. Rückmeldung und Wirkung",
        "<p>Zu jedem Beteiligungsprozess gibt es eine Rückmeldung: Was wurde "
        "übernommen, was nicht und warum? So wird nachvollziehbar, welche "
        "Wirkung die Beiträge hatten.</p>",
        [],
    ),
]

IDEAS = [
    (
        "Anna_B",
        "Mehr Schatten durch Bäume",
        "<p>Im Sommer ist der Dorfplatz kaum nutzbar. Drei bis vier große "
        "Bäume mit Sitzbänken darunter würden viel verändern.</p>",
        [("Markus_K", "Sehr dafür. Bitte heimische Arten wählen.")],
    ),
    (
        "Markus_K",
        "Trinkbrunnen am Platz",
        "<p>Ein öffentlicher Trinkbrunnen wäre für Kinder, Radfahrende und "
        "Marktbesucher praktisch.</p>",
        [],
    ),
    (
        "Sabine_L",
        "Wochenmarkt am Freitagnachmittag",
        "<p>Ein kleiner Markt mit regionalen Produkten würde den Platz "
        "beleben. Dafür braucht es Stromanschlüsse und eine freie Fläche.</p>",
        [
            ("Elif_Y", "Gute Idee, am Freitag haben auch Berufstätige Zeit."),
            ("Anna_B", "Bitte an Abstellplätze für Fahrräder denken."),
        ],
    ),
    (
        "Elif_Y",
        "Spielbereich für kleine Kinder",
        "<p>Ein kleiner, eingezäunter Bereich mit Sand und Wasserspiel in "
        "Sichtweite der Sitzbänke.</p>",
        [],
    ),
]


class Command(BaseCommand):
    help = (
        "Create fictional demo content for test instances: two organisations "
        "with one published project each (text review and brainstorming). "
        "The command is idempotent; existing demo projects are left untouched."
    )

    @transaction.atomic
    def handle(self, *args, **options):
        users = {name: self._get_user(name) for name in DEMO_USERS}

        state = self._get_organisation(
            slug="land-vorarlberg-beispiel",
            name="Land Vorarlberg (Beispiel)",
            accent_color="",
            slogan="Beteiligung auf Landesebene",
            description="Beispielbereich für Vorhaben des Landes.",
        )
        municipality = self._get_organisation(
            slug="gemeinde-musterdorf",
            name="Gemeinde Musterdorf",
            accent_color="#3C7D23",
            slogan="Gemeinsam für Musterdorf",
            description="Beispielbereich einer Gemeinde mit eigener Akzentfarbe.",
        )

        self._create_strategy_project(state, users)
        self._create_ideas_project(municipality, users)

    def _get_user(self, username):
        user, created = User.objects.get_or_create(
            username=username,
            defaults={"email": f"{username.lower()}@example.org"},
        )
        if created:
            # demo authors must not be able to log in
            user.set_unusable_password()
            user.save()
        return user

    def _get_organisation(self, slug, name, accent_color, slogan, description):
        organisation, created = Organisation.objects.get_or_create(
            slug=slug,
            defaults={"name": name, "title": name, "accent_color": accent_color},
        )
        if created:
            organisation.set_current_language("de")
            organisation.slogan = slogan
            organisation.description = description
            organisation.save()
            self.stdout.write(f"created organisation {slug}")
        return organisation

    def _create_project(self, organisation, slug, name, description, information):
        if Project.objects.filter(slug=slug).exists():
            self.stdout.write(f"project {slug} already exists, skipping")
            return None
        return Project.objects.create(
            slug=slug,
            name=name,
            organisation=organisation,
            description=description,
            information=information,
            access=Access.PUBLIC,
            is_draft=False,
        )

    def _create_module(self, project, name, description, blueprint_type, phase):
        module = Module.objects.create(
            name=name,
            description=description,
            weight=1,
            project=project,
            is_draft=False,
            blueprint_type=blueprint_type,
        )
        now = timezone.now()
        # phase texts are stored in the database, so resolve them in German
        with translation.override("de"):
            phase_name = str(phase.name)
            phase_description = str(phase.description)
        Phase.objects.create(
            type=phase.identifier,
            name=phase_name,
            description=phase_description,
            weight=0,
            module=module,
            start_date=now - timedelta(days=7),
            end_date=now + timedelta(days=30),
        )
        return module

    def _add_comments(self, target, project, comments, users):
        for username, text in comments:
            Comment.objects.create(
                content_object=target,
                project=project,
                creator=users[username],
                comment=text,
            )

    def _create_strategy_project(self, organisation, users):
        project = self._create_project(
            organisation,
            slug="beteiligungsstrategie-2030-beispiel",
            name="Beteiligungsstrategie 2030 (Beispiel)",
            description=(
                "Ihr Feedback zum Entwurf: Kommentieren Sie die Strategie "
                "Absatz für Absatz."
            ),
            information=(
                "<p>Dies ist ein frei erfundenes Beispielprojekt. Es zeigt, wie "
                "ein Strategieentwurf absatzweise kommentiert werden kann.</p>"
            ),
        )
        if not project:
            return
        module = self._create_module(
            project,
            name="Entwurf kommentieren",
            description="Lesen Sie den Entwurf und kommentieren Sie einzelne Absätze.",
            blueprint_type="TR",
            phase=CommentPhase(),
        )
        chapter = Chapter.objects.create(
            name="Entwurf der Beteiligungsstrategie",
            module=module,
            creator=users["Anna_B"],
            weight=0,
        )
        for weight, (name, text, comments) in enumerate(STRATEGY_PARAGRAPHS):
            paragraph = Paragraph.objects.create(
                name=name, text=text, weight=weight, chapter=chapter
            )
            self._add_comments(paragraph, project, comments, users)
        self.stdout.write(f"created project {project.slug}")

    def _create_ideas_project(self, organisation, users):
        project = self._create_project(
            organisation,
            slug="ideen-fuer-den-dorfplatz-beispiel",
            name="Ideen für den Dorfplatz (Beispiel)",
            description=(
                "Der Dorfplatz wird neu gestaltet. Bringen Sie Ihre Ideen ein "
                "und diskutieren Sie die Vorschläge anderer."
            ),
            information=(
                "<p>Dies ist ein frei erfundenes Beispielprojekt. Es zeigt eine "
                "offene Ideensammlung auf Gemeindeebene.</p>"
            ),
        )
        if not project:
            return
        module = self._create_module(
            project,
            name="Ideen sammeln",
            description="Reichen Sie eigene Ideen ein und kommentieren Sie andere.",
            blueprint_type="BS",
            phase=CollectPhase(),
        )
        for username, name, description, comments in IDEAS:
            idea = Idea.objects.create(
                module=module,
                creator=users[username],
                name=name,
                description=description,
            )
            self._add_comments(idea, project, comments, users)
        self.stdout.write(f"created project {project.slug}")
