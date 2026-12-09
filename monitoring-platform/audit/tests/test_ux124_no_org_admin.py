from types import SimpleNamespace

from django.test import SimpleTestCase

from accounts.models import Role
from audit.views import target_names


class AdminWithoutOrganizationTests(SimpleTestCase):
    def test_admin_without_organization_gets_no_names(self):
        viewer = SimpleNamespace(role=Role.ADMIN, organization=None, organization_id=None)
        entry = SimpleNamespace(target_type="accounts.User", target_id="1")
        self.assertEqual(target_names([entry], viewer), {})
