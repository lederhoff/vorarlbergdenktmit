import pytest
from django.core.management import call_command

from adhocracy4.comments.models import Comment
from adhocracy4.projects.models import Project
from apps.documents.models import Paragraph
from apps.ideas.models import Idea
from apps.organisations.models import Organisation
from apps.users.models import User


@pytest.mark.django_db
def test_create_demo_content_is_idempotent():
    call_command("create_demo_content")
    call_command("create_demo_content")

    assert Organisation.objects.count() == 2
    assert Project.objects.filter(is_draft=False).count() == 2
    assert Idea.objects.count() == 4
    assert Paragraph.objects.count() == 4
    assert Comment.objects.count() == 7


@pytest.mark.django_db
def test_demo_users_cannot_log_in():
    call_command("create_demo_content")

    demo_users = User.objects.filter(email__endswith="@example.org")
    assert demo_users.count() == 4
    assert not any(user.has_usable_password() for user in demo_users)


@pytest.mark.django_db
def test_demo_projects_are_publicly_visible(client):
    call_command("create_demo_content")

    for project in Project.objects.all():
        response = client.get(project.get_absolute_url())
        assert response.status_code == 200
        for module in project.modules:
            assert client.get(module.get_absolute_url()).status_code == 200
