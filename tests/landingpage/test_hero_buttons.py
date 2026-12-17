import pytest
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
