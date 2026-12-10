"""UX-281, UX-317, UX-319: the Needs attention tile counts problems to fix; with none it says All clear."""
import re

from django.urls import reverse

from analytics.tests.test_ux57_adversarial import Ux57TestCase
from analytics.tests.helpers import with_fresh_totals

ARTICLE = re.compile(r"<article.*?</article>", re.S)


class AttentionTileUnitTests(Ux57TestCase):
    def tile(self, url_name):
        html = self.page(reverse(url_name))
        return next(a for a in ARTICLE.findall(html) if "Needs attention" in a)

    def test_tile_names_the_unit_on_page_and_live_refresh(self):
        for name in ("dashboard_organization", "dashboard_live"):
            text = re.sub(r"<[^>]+>", " ", self.tile(name))
            self.assertRegex(text, r"problems? to fix", name)
            self.assertNotIn("Approvals, devices", text, name)

    def test_unit_is_singular_for_one_and_plural_otherwise(self):
        text = re.sub(r"<[^>]+>", " ", self.tile("dashboard_organization"))
        count = int(re.search(r"Needs attention\s+(\d+)", text).group(1))
        self.assertIn("problem to fix" if count == 1 else "problems to fix", text)


@with_fresh_totals
class AttentionTileCountAttacks(Ux57TestCase):
    def tile_text(self, url_name, admin=None):
        self.client.force_login(admin or self.admin)
        html = self.client.get(reverse(url_name)).content.decode()
        tile = next(a for a in ARTICLE.findall(html) if "Needs attention" in a)
        return " ".join(re.sub(r"<[^>]+>", " ", tile).split())

    def turn_monitoring_off(self, org):
        from monitoring.models import MonitoringPolicy
        MonitoringPolicy.objects.update_or_create(organization=org, defaults={"enabled": False})

    def test_zero_issues_says_all_clear_and_has_no_unit(self):
        from accounts.models import Role
        from accounts.tests.factories import make_org, make_user
        quiet = make_org("Quiet Org")
        admin = make_user("admin@quiet.test", Role.ADMIN, quiet, "Quiet Admin")
        for name in ("dashboard_organization", "dashboard_live"):
            text = self.tile_text(name, admin)
            self.assertIn("Needs attention 0 All clear", text, name)
            self.assertNotIn("to fix", text, name)
            self.assertNotIn("not people or PCs", text, name)

    def test_one_issue_reads_singular_kind(self):
        from accounts.models import Role
        from accounts.tests.factories import make_org, make_user
        solo = make_org("Solo Org")
        admin = make_user("admin@solo.test", Role.ADMIN, solo, "Solo Admin")
        self.turn_monitoring_off(solo)
        for name in ("dashboard_organization", "dashboard_live"):
            text = self.tile_text(name, admin)
            self.assertIn("Needs attention 1 problem to fix", text, name)
            self.assertNotIn("1 problems", text, name)
            self.assertNotIn("not people or PCs", text, name)

    def test_many_issues_read_plural_and_match_the_context_count(self):
        self.turn_monitoring_off(self.org_a)  # plus people without a connected PC in the fixture
        for name in ("dashboard_organization", "dashboard_live"):
            self.client.force_login(self.admin)
            response = self.client.get(reverse(name))
            count = response.context["live"]["attention_count"]
            self.assertGreaterEqual(count, 2)
            text = self.tile_text(name)
            self.assertIn(f"Needs attention {count} problems to fix", text, name)

    def test_other_organizations_count_does_not_change_this_tiles_unit(self):
        self.turn_monitoring_off(self.org_b)
        text = self.tile_text("dashboard_live")
        count = int(re.search(r"Needs attention (\d+)", text).group(1))
        self.assertIn("problem to fix" if count == 1 else "problems to fix", text)
        self.assertNotIn("Monitoring is turned off", text)

    def test_old_wording_is_gone_from_the_whole_page(self):
        self.client.force_login(self.admin)
        for name in ("dashboard_organization", "dashboard_live"):
            html = self.client.get(reverse(name)).content.decode()
            self.assertNotIn("Approvals, devices, sign-ins", html, name)

    def test_other_roles_do_not_get_the_admin_tile(self):
        self.client.force_login(self.ann)
        response = self.client.get(reverse("dashboard_live"))
        self.assertNotIn("to fix", response.content.decode())
