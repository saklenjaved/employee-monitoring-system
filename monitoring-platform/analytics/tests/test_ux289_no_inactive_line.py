"""UX-289: the "Total employees" tile has no "n inactive" line and counts active people only.

Hand-worked: Ann and Bob are active, Gil is deactivated, Org B's Eve must never count. The tile must read 2,
and the list its link opens must show the same two people with the same footer total.
"""
import re

from django.urls import reverse

from accounts.models import Role, User
from accounts.tests.factories import make_user
from analytics.tests.test_ux57_adversarial import ARTICLE, FOOTER_TOTAL, Ux57TestCase


class NoInactiveLineTests(Ux57TestCase):
    def tile(self, html):
        return next(a for a in ARTICLE.findall(html) if "Total employees" in a)

    def deactivate(self, user):
        User.objects.filter(pk=user.pk).update(is_active=False)

    def test_no_inactive_wording_on_the_page_or_the_live_refresh(self):
        self.deactivate(make_user("gil@a.test", Role.EMPLOYEE, self.org_a, "Gil Gone"))
        for name in ("dashboard_organization", "dashboard_live"):
            tile = self.tile(self.page(reverse(name)))
            self.assertNotIn("inactive", tile.lower(), name)
            self.assertNotIn("kpi-context", tile, name)

    def test_deactivated_people_are_not_in_the_number(self):
        self.deactivate(make_user("gil@a.test", Role.EMPLOYEE, self.org_a, "Gil Gone"))
        self.assertEqual(self.numbers()["Total employees"], 2)

    def test_the_link_opens_exactly_the_counted_people(self):
        self.deactivate(make_user("gil@a.test", Role.EMPLOYEE, self.org_a, "Gil Gone"))
        url = self.link("kpi-employees-link")
        self.assertEqual(self.people(url), ["Ann One", "Bob Two"])
        self.assertEqual(int(FOOTER_TOTAL.search(self.page(url)).group(1)), self.numbers()["Total employees"])

    def test_another_organizations_people_never_count(self):
        make_user("eve2@b.test", Role.EMPLOYEE, self.org_b, "Eve Two")
        self.assertEqual(self.numbers()["Total employees"], 2)
        self.assertNotIn("Eve", " ".join(self.people(self.link("kpi-employees-link"))))

    def test_the_tile_never_counts_managers_or_the_admin(self):
        make_user("mia@a.test", Role.MANAGER, self.org_a, "Mia Manager")
        self.assertEqual(self.numbers()["Total employees"], 2)
        self.assertRegex(self.link("kpi-employees-link"), r"role=employee")

    def test_reactivating_a_person_raises_the_number_back(self):
        gil = make_user("gil@a.test", Role.EMPLOYEE, self.org_a, "Gil Gone")
        self.deactivate(gil)
        self.assertEqual(self.numbers()["Total employees"], 2)
        User.objects.filter(pk=gil.pk).update(is_active=True)
        self.assertEqual(self.numbers()["Total employees"], 3)
