import io

import pytest
from allauth.account.models import EmailAddress
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings
from django.urls import reverse

from adhocracy4.projects.models import Project
from apps.users.models import User


def _create(monkeypatch, password, **kwargs):
    monkeypatch.setattr("sys.stdin", io.StringIO(password + "\n"))
    call_command("create_verified_user", password_stdin=True, **kwargs)


@pytest.mark.django_db
def test_create_verified_user_can_log_in(client, monkeypatch):
    _create(
        monkeypatch,
        "a-long-Test-passphrase-42",
        email="Tester@Example.org",
        username="tester",
    )

    user = User.objects.get(username="tester")
    assert user.email == "tester@example.org"
    assert not user.is_superuser
    assert EmailAddress.objects.get(user=user).verified
    assert client.login(
        username="tester@example.org", password="a-long-Test-passphrase-42"
    )


@pytest.mark.django_db
def test_create_verified_superuser(monkeypatch):
    _create(
        monkeypatch,
        "a-long-Test-passphrase-42",
        email="admin@example.org",
        username="admin",
        superuser=True,
    )
    assert User.objects.get(username="admin").is_superuser


@pytest.mark.django_db
def test_create_verified_user_rejects_weak_password_and_duplicates(monkeypatch):
    with pytest.raises(CommandError):
        _create(monkeypatch, "123", email="weak@example.org", username="weak")
    assert not User.objects.filter(username="weak").exists()

    _create(
        monkeypatch,
        "a-long-Test-passphrase-42",
        email="one@example.org",
        username="one",
    )
    with pytest.raises(CommandError):
        _create(
            monkeypatch,
            "a-long-Test-passphrase-42",
            email="ONE@example.org",
            username="two",
        )


@pytest.mark.django_db
def test_setup_test_instance_sets_domain_and_demo_content():
    call_command("setup_test_instance", domain="test.example.org")
    call_command("setup_test_instance", domain="test.example.org")

    assert Site.objects.get(pk=1).domain == "test.example.org"
    assert Project.objects.count() == 2


@pytest.mark.django_db
def test_test_system_notice_only_shown_when_enabled(client):
    response = client.get(reverse("landing_page"))
    assert "test-system-notice" not in response.content.decode()

    with override_settings(TEST_SYSTEM_NOTICE=True):
        response = client.get(reverse("landing_page"))
    assert "test-system-notice" in response.content.decode()
