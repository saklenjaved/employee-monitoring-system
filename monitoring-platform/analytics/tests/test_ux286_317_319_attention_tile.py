"""UX-286, UX-317, UX-319: one name and one figure for "Needs attention"; the tile says All clear at 0."""
import re

from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from analytics.tests.test_ux57_adversarial import Ux57TestCase
from monitoring.models import MonitoringPolicy
from analytics.tests.helpers import with_fresh_totals


def squash(html):
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def bar(html):
    """The text of the bar (the summary line of the Needs attention panel)."""
    return squash(re.search(r'<summary[^>]*id="attention-title"[^>]*>(.*?)</summary>', html, flags=re.DOTALL).group(1))


def tile(html):
    return squash(next(a for a in re.findall(r"<article.*?</article>", html, flags=re.S) if "Needs attention" in a))


class OneNameOneFigureTests(Ux57TestCase):
    def test_the_tile_and_the_bar_use_the_same_name(self):
        self.client.force_login(self.admin)
        html = self.client.get(reverse("dashboard_organization")).content.decode()
        self.assertIn("Needs attention", tile(html))
        self.assertTrue(bar(html).startswith("Needs attention"))
        self.assertNotIn("Attention required", html)

    def test_with_open_rows_the_number_is_only_in_the_tile(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("dashboard_organization"))
        count = response.context["live"]["attention_count"]
        self.assertGreaterEqual(count, 1)
        html = response.content.decode()
        self.assertNotRegex(bar(html), r"\d")
        self.assertNotIn("open", bar(html).replace("Details", ""))
        self.assertIn(f"Needs attention {count} problem", tile(html))

    def test_the_live_refresh_gives_an_empty_bar_slot_while_rows_are_open(self):
        self.client.force_login(self.admin)
        live = self.client.get(reverse("dashboard_live")).content.decode()
        slot = re.search(r'<span id="attn-state"[^>]*>(.*?)</span>', live, flags=re.S).group(1)
        self.assertEqual(slot.strip(), "")

    def test_the_tile_says_problems_to_fix_not_the_old_line(self):
        self.client.force_login(self.admin)
        html = self.client.get(reverse("dashboard_organization")).content.decode()
        self.assertNotIn("kinds of issue", html)
        self.assertNotIn("not people or PCs", html)


@with_fresh_totals
class AllClearTileTests(Ux57TestCase):
    def quiet_admin(self):
        organization = make_org("Calm Org")
        return make_user("admin@calm.test", Role.ADMIN, organization, "Calm Admin")

    def test_zero_rows_say_all_clear_in_tile_and_bar_and_the_tile_has_no_link(self):
        self.client.force_login(self.quiet_admin())
        html = self.client.get(reverse("dashboard_organization")).content.decode()
        self.assertIn("Needs attention 0 All clear", tile(html))
        self.assertEqual(bar(html).count("All clear"), 1)
        self.assertNotIn("kpi-attention-link", tile(html))
        self.assertNotIn("Show the list", html)

    def test_the_live_refresh_also_drops_the_link_at_zero(self):
        self.client.force_login(self.quiet_admin())
        live = self.client.get(reverse("dashboard_live")).content.decode()
        self.assertNotIn("kpi-attention-link", live)
        self.assertIn("All clear", live)

    def test_one_problem_reads_singular_and_keeps_the_link(self):
        admin = self.quiet_admin()
        MonitoringPolicy.objects.update_or_create(organization=admin.organization, defaults={"enabled": False})
        self.client.force_login(admin)
        html = self.client.get(reverse("dashboard_organization")).content.decode()
        self.assertIn("Needs attention 1 problem to fix Show the list", tile(html))
        self.assertNotIn("All clear", bar(html))
