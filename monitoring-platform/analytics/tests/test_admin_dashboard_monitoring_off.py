"""UX-104: with monitoring switched off, "Needs attention" says so and never says "All clear"."""
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from analytics import services
from analytics.tests.test_dashboards import DashboardTestCase
from monitoring.models import MonitoringPolicy
from analytics.tests.helpers import with_fresh_totals

MESSAGE = "Monitoring is turned off, so nothing is being collected."


@with_fresh_totals
class MonitoringOffAttentionTests(DashboardTestCase):
    def set_enabled(self, organization, enabled):
        MonitoringPolicy.objects.update_or_create(organization=organization, defaults={"enabled": enabled})

    def count(self):
        return services.live_status(self.admin_a)["attention_count"]

    def page(self):
        return self.get(self.admin_a, "dashboard_organization")

    def test_off_is_listed_counted_once_and_linked_to_monitoring_settings(self):
        self.set_enabled(self.org_a, True)
        before = self.count()
        self.set_enabled(self.org_a, False)
        self.assertEqual(self.count(), before + 1)
        page = self.page()
        self.assertContains(page, MESSAGE, count=1)
        self.assertContains(page, f'href="{reverse("policy_settings")}">Open Monitoring settings</a>')

    def test_an_otherwise_quiet_organization_is_not_called_all_clear(self):
        organization = make_org("Quiet Org")
        admin = make_user("admin@quiet.test", Role.ADMIN, organization)
        admin.last_login = admin.date_joined
        admin.save()
        self.set_enabled(organization, False)
        page = self.get(admin, "dashboard_organization")
        self.assertContains(page, MESSAGE)
        self.assertContains(page, '<p class="kpi-context">problem to fix</p>')
        self.assertNotContains(page, "All clear")
        self.assertNotContains(page, "Nothing needs your attention")

    def test_on_is_not_a_problem(self):
        self.set_enabled(self.org_a, True)
        self.assertNotContains(self.page(), MESSAGE)

    def test_no_policy_row_means_on_and_none_is_created(self):
        MonitoringPolicy.objects.filter(organization=self.org_a).delete()
        self.assertNotContains(self.page(), MESSAGE)
        self.assertFalse(MonitoringPolicy.objects.filter(organization=self.org_a).exists())

    def test_another_organization_being_off_is_not_shown_or_counted(self):
        before = self.count()
        self.set_enabled(self.org_b, False)
        self.assertEqual(self.count(), before)
        self.assertNotContains(self.page(), MESSAGE)

    def test_the_refreshing_tiles_count_it_too(self):
        self.set_enabled(self.org_a, False)
        tiles = self.get(self.admin_a, "dashboard_live")
        self.assertTrue(tiles.context["live"]["monitoring_off"])
        self.assertEqual(tiles.context["live"]["attention_count"], self.count())

    def test_the_row_is_first_and_marked_as_a_problem(self):
        self.set_enabled(self.org_a, False)
        html = self.page().content.decode()
        first_row = html.split('<ul class="attn-list">', 1)[1].split("</li>", 1)[0]
        self.assertIn('class="bad"', first_row)
        self.assertIn(MESSAGE, first_row)

    def test_the_tile_shows_the_count_and_says_settings_are_included(self):
        self.set_enabled(self.org_a, False)
        tiles = self.get(self.admin_a, "dashboard_live")
        self.assertContains(tiles, f'<p class="kpi-value">{self.count()}</p>')
        # The tile's context line now names every kind of row the count includes (UX-56 review, minor 3).
        self.assertContains(tiles, "problems to fix")
