"""UX-339, UX-359: one "totals updated" line above every card it covers, replaced by the refresh."""
import re

from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from analytics.summaries import rebuild_recent


class TotalsLineTests(TestCase):
    def setUp(self):
        self.admin = make_user("a@a.test", Role.ADMIN, make_org("Org A"))
        self.client.force_login(self.admin)

    def page(self):
        return self.client.get(reverse("dashboard_organization")).content.decode()

    def check_line(self, words):
        page = self.page()
        self.assertEqual(page.count(words), 1)
        self.assertEqual(page.count('id="totals-freshness"'), 1)
        line = page.index(words)
        for later in ("<h2>Monitoring overview</h2>", "<h2>Team performance</h2>", "<h2>Top applications</h2>", 'id="employees-title"'):
            self.assertLess(line, page.index(later), later)
        return page

    def test_the_warning_comes_before_every_card_it_covers(self):
        page = self.check_line("Totals may be out of date")
        self.assertIn('data-built=""', page)

    def test_fresh_totals_have_one_time_and_a_build_stamp(self):
        rebuild_recent()
        page = self.check_line("Totals updated")
        self.assertRegex(page, r'id="totals-freshness" data-built="\d+"')

    def test_the_30_second_refresh_replaces_the_line(self):
        oob = re.search(r'hx-select-oob="([^"]*)"', self.page()).group(1)
        self.assertIn("#totals-freshness", oob.split(","))
