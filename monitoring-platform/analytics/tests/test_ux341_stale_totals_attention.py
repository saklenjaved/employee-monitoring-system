"""UX-341: old usage totals are a "Needs attention" row, so the Admin dashboard never says "All clear" beside them."""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from analytics.models import SummaryRun
from analytics.services import live_status

ROW = "Usage totals are out of date"


class StaleTotalsAttentionTests(TestCase):
    def setUp(self):
        self.admin = make_user("a@a.test", Role.ADMIN, make_org("Org A"))
        self.client.force_login(self.admin)

    def built(self, minutes_ago):
        moment = timezone.now() - timedelta(minutes=minutes_ago)
        SummaryRun.objects.update_or_create(pk=1, defaults={"started_at": moment})

    def texts(self):
        return [self.client.get(reverse(name)).content.decode() for name in ("dashboard_organization", "dashboard_live")]

    def check_stale(self):
        for text in self.texts():
            self.assertIn(ROW, text)
            self.assertNotIn("All clear", text)
            self.assertNotIn("Nothing needs your attention", text)

    def test_never_built_is_not_all_clear_on_the_page_and_the_refresh(self):
        self.check_stale()

    def test_old_totals_are_not_all_clear(self):
        self.built(3)
        self.check_stale()

    def test_fresh_totals_add_no_row_and_no_count(self):
        self.built(0)
        for text in self.texts():
            self.assertNotIn(ROW, text)

    def test_the_row_adds_exactly_one_to_the_count(self):
        self.built(0)
        fresh = live_status(self.admin)["attention_count"]
        self.built(3)
        self.assertEqual(live_status(self.admin)["attention_count"], fresh + 1)
