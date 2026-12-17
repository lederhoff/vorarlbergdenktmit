from django.conf import settings


def test_system_notice(request):
    """Expose whether this instance is a test system (see settings/testserver.py)."""
    return {"TEST_SYSTEM_NOTICE": getattr(settings, "TEST_SYSTEM_NOTICE", False)}
