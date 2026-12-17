from .dev import *

A4_ORGANISATION_FACTORY = "tests.factories.OrganisationFactory"
A4_USER_FACTORY = "tests.factories.UserFactory"

ACCOUNT_EMAIL_VERIFICATION = "optional"

SITE_ID = 1

# The platform default is German; the test suite asserts English messages.
LANGUAGE_CODE = "en"

WAGTAILADMIN_BASE_URL = "http://localhost:8004"

try:
    from .polygons import *
except ImportError:
    pass
