import pytest
from dateutil.parser import parse
from django.urls import reverse


@pytest.mark.django_db
def test_hero_shows_signup_and_formats_buttons_for_guests(client):
    response = client.get(reverse("landing_page"))

    assert response.status_code == 200
    content = response.content.decode()
    assert "lp-hero-buttons" in content
    assert "lp-hero-btn--account" in content
    assert reverse("account_signup") in content
    assert 'href="#participation-formats"' in content
    assert 'id="participation-formats"' in content


@pytest.mark.django_db
def test_hero_hides_signup_button_for_authenticated_users(client, user):
    client.login(username=user.email, password="password")
    response = client.get(reverse("landing_page"))

    assert response.status_code == 200
    content = response.content.decode()
    assert "lp-hero-btn--account" not in content
    assert 'href="#participation-formats"' in content


@pytest.mark.django_db
def test_landing_page_has_no_upstream_marketing_sections(client):
    response = client.get(reverse("landing_page"))

    content = response.content.decode()
    assert "lp-people-powered" not in content
    assert "Why adhocracy+?" not in content


@pytest.mark.django_db
def test_landing_page_lists_running_public_projects(client, phase_factory):
    phase = phase_factory(
        start_date=parse("2020-01-01 00:00:00 UTC"),
        end_date=parse("2999-01-01 00:00:00 UTC"),
    )
    project = phase.module.project
    draft = phase_factory(
        start_date=parse("2020-01-01 00:00:00 UTC"),
        end_date=parse("2999-01-01 00:00:00 UTC"),
        module__project__is_draft=True,
    ).module.project

    response = client.get(reverse("landing_page"))

    content = response.content.decode()
    assert 'id="current-projects"' in content
    assert project.name in content
    assert draft.name not in content
    assert 'href="#current-projects"' in content


@pytest.mark.django_db
def test_landing_page_hides_project_section_without_projects(client):
    response = client.get(reverse("landing_page"))

    assert 'id="current-projects"' not in response.content.decode()
