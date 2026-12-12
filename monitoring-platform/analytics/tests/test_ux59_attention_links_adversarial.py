"""UX-59 adversarial tests: every "Needs attention" link opens the list its row names.

Acceptance: "link each row to the list it names, with the same label as its target"
(ui-ux-standard 8 and 0.2). Every expected value is hand-worked from the fixture below.
"""
import html
import re
from datetime import timedelta
from urllib.parse import parse_qs, urlsplit

from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from devices.models import MonitoringStart, PairingRequest
from devices.tests.test_error_pc_list_attacks import Base, pc, table_body  # table_body: the Deployment table
from monitoring.models import MonitoringPolicy

from analytics.models import ItemUsageDaily
from analytics.tests.helpers import with_fresh_totals

HOUR = timedelta(hours=1)


def attention_rows(response):
    """[(sentence, href, link label)] for every row of the Needs attention list."""
    page = response.content.decode()
    block = re.search(r'<ul class="attn-list">(.*?)</ul>', page, flags=re.DOTALL)
    if not block:
        return []
    found = re.findall(
        r'<li[^>]*><span>(.*?)</span><a [^>]*class="go" href="([^"]+)">([^<]+)</a></li>', block.group(1), flags=re.DOTALL
    )
    return [(text.strip(), html.unescape(href), label.strip()) for text, href, label in found]


def row_with(rows, words):
    matches = [row for row in rows if words in row[0]]
    assert len(matches) == 1, f"expected one row containing {words!r}, got {matches}"
    return matches[0]


def heading(page, tag):
    found = re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", page, flags=re.DOTALL)
    return found.group(1).strip()


class EveryRowBase(Base):
    """Org A has something in every row. Org B has its own, which must never show up for Org A."""

    def setUp(self):
        now = timezone.now()
        for organization, tag in ((self.org_a, "A"), (self.org_b, "B")):
            ready = self.person(f"Rita Ready {tag}", organization=organization)
            self.signed_in(ready)
            pc(ready, f"{tag}-READY", error="")

            late = self.person(f"Tom Timeout {tag}", organization=organization)
            self.signed_in(late)
            device = pc(late, f"{tag}-TIMEOUT", error="")
            MonitoringStart.objects.create(
                organization=organization, user=late, device=device,
                status=MonitoringStart.Status.PENDING, expires_at=now - HOUR,
            )

            off = self.person(f"Ollie Offline {tag}", organization=organization)
            self.signed_in(off)
            pc(off, f"{tag}-OFF-1", error="", seen_ago=HOUR)
            pc(off, f"{tag}-OFF-2", error="", seen_ago=None)

            broken = self.person(f"Bree Broken {tag}", organization=organization)
            self.signed_in(broken)
            pc(broken, f"{tag}-BROKEN", error="sync_failed")

            self.person(f"Nora Never {tag}", organization=organization)  # active, never signed in, no PC

            PairingRequest.objects.create(
                poll_token_hash=tag.lower() * 64, device_name=f"{tag}-WAITING", os_version="11",
                agent_version="1", organization=organization, expires_at=now + HOUR,
            )
            ItemUsageDaily.objects.create(
                organization=organization, user=ready, date=now.date() - timedelta(days=1),
                item_type="app", name=f"mystery-{tag}.exe", seconds=600,
            )
            MonitoringPolicy.objects.update_or_create(organization=organization, defaults={"enabled": False})

    def signed_in(self, user):
        User.objects.filter(pk=user.pk).update(last_login=timezone.now())

    def rows(self):
        return attention_rows(self.dashboard())

    def open(self, href):
        self.client.force_login(self.admin_a)
        return self.client.get(href)


@with_fresh_totals
class EveryLinkTests(EveryRowBase):
    def test_every_row_is_present_and_no_link_just_jumps_inside_the_dashboard(self):
        rows = self.rows()
        self.assertEqual(len(rows), 9, rows)
        for text, href, label in rows:
            with self.subTest(row=text):
                self.assertFalse(href.startswith("#"), href)
                self.assertNotEqual(urlsplit(href).path, reverse("dashboard_organization"))
                self.assertNotIn(label, ("Investigate", "Show employees"))

    def test_every_link_opens_and_its_anchor_exists_on_the_target(self):
        for text, href, label in self.rows():
            with self.subTest(row=text):
                response = self.open(href)
                self.assertEqual(response.status_code, 200)
                anchor = urlsplit(href).fragment
                if anchor:
                    self.assertContains(response, f'id="{anchor}"')

    def test_no_attention_link_carries_a_name_email_or_record_id(self):
        for text, href, label in self.rows():
            with self.subTest(row=text):
                self.assertLessEqual(set(parse_qs(urlsplit(href).query)), {"connection", "sign_in"})
                self.assertNotRegex(href, r"\d|@")

    def test_each_show_pcs_row_count_equals_the_rows_of_the_list_it_opens(self):
        # The link names the set it opens (UX-240, UX-261, UX-260, UX-327): no two links share a name.
        expected = {
            "waiting for a person to approve": (["A-WAITING"], "Show PCs waiting for approval"),
            "with status Start timed out": (["A-TIMEOUT"], "Show Start timed out"),
            "waiting for monitoring to start": (["A-READY"], "Show PCs ready to start"),
            "with status Device offline": (["A-OFF-1", "A-OFF-2"], "Show Device offline"),
            "with status Connection failed": (["A-BROKEN"], "Show Connection failed"),
        }
        rows = self.rows()
        for words, (names, link_label) in expected.items():
            with self.subTest(row=words):
                text, href, label = row_with(rows, words)
                self.assertEqual(label, link_label)
                self.assertEqual(int(text.split()[0]), len(names))
                target = self.open(href)
                self.assertEqual(self.names(target), names)
                section = target.content.decode().split('id="employees"', 1)[1]
                self.assertEqual(heading(section, "h2"), "PCs")

    def test_people_and_settings_labels_match_the_heading_of_the_page_they_open(self):
        rows = self.rows()
        for words, label, title in (
            ("no PC set up", "Show people with no PC", "People"),
            ("turned off", "Open Monitoring settings", "Monitoring settings"),
            ("need", "Show Unclassified", "Unclassified"),
        ):
            with self.subTest(row=words):
                _, href, found = row_with(rows, words)
                self.assertEqual(found, label)
                self.assertEqual(heading(self.open(href).content.decode(), "h1"), title)

    def test_unclassified_link_uses_the_page_name_and_no_fourth_name(self):
        # UX-293: one name per place. The page is called "Unclassified" in the sidebar, title and breadcrumb.
        dashboard = self.dashboard()
        _, href, label = row_with(attention_rows(dashboard), "need")
        page_name = heading(self.open(href).content.decode(), "h1")
        self.assertEqual(label, "Show " + page_name)
        self.assertNotIn("unclassified items", dashboard.content.decode().lower())


class NotSignedInRowTests(EveryRowBase):
    """The row "n employees activated ... but have never signed in" names a list of those employees."""

    def link(self):
        return row_with(self.rows(), "never signed in")

    def test_the_label_names_the_page_it_opens(self):
        text, href, label = self.link()
        title = heading(self.open(href).content.decode(), "h1")
        self.assertIn(title.lower(), label.lower(), f"link says {label!r} but opens the page {title!r}")

    def test_the_list_it_opens_leaves_out_employees_who_have_signed_in(self):
        text, href, label = self.link()
        page = self.open(href).content.decode()
        listed = re.search(r'<table class="data-table">(.*?)</table>', page, flags=re.DOTALL).group(1)
        self.assertIn("Nora Never A", listed)
        self.assertNotIn("Rita Ready A", listed)


@with_fresh_totals
class OfflineListAttackTests(Base):
    def offline(self, user=None, **params):
        self.client.force_login(user or self.admin_a)
        return self.client.get(reverse("deployment"), {"connection": "offline", **params})

    def off(self, user, name, **fields):
        return pc(user, name, error="", seen_ago=HOUR, **fields)

    def test_every_link_in_the_offline_rows_opens_for_the_admin(self):
        self.off(self.person("Max Manager", Role.MANAGER), "MGR-PC")
        self.off(self.admin_a, "ADMIN-PC")
        gone = self.person("Gina Gone")
        self.off(gone, "GONE-PC")
        User.objects.filter(pk=gone.pk).update(is_active=False)
        self.off(self.person("Eve Employee"), "EMP-PC")
        links = re.findall(r'<a href="([^"]+)"', table_body(self.offline()))
        self.assertTrue(links)
        for href in links:
            with self.subTest(href=href):
                self.client.force_login(self.admin_a)
                self.assertEqual(self.client.get(href).status_code, 200)

    def test_an_admins_own_offline_pc_has_no_link_to_a_page_that_refuses(self):
        self.off(self.admin_a, "ADMIN-PC")
        body = table_body(self.offline())
        self.assertIn("ADMIN-PC", body)
        self.assertNotIn("<a ", body)

    def test_searching_for_another_organizations_person_finds_nothing(self):
        theirs = self.person("Zed Theirs", organization=self.org_b)
        self.off(theirs, "B-PC")
        for needle in ("Zed", theirs.email):
            with self.subTest(q=needle):
                response = self.offline(q=needle)
                self.assertEqual(self.names(response), [])
                self.assertNotIn("B-PC", table_body(response))

    def test_a_pc_filed_under_my_organization_only_by_a_url_value_is_ignored(self):
        self.off(self.person("Zed Theirs", organization=self.org_b), "B-PC")
        self.off(self.person("Amy Mine"), "A-PC")
        response = self.offline(organization=self.org_b.pk, organization_id=self.org_b.pk)
        self.assertEqual(self.names(response), ["A-PC"])

    def test_hostile_filter_values_never_show_another_organization(self):
        self.off(self.person("Zed Theirs", organization=self.org_b), "B-PC")
        for value in ("OFFLINE", "offline ", "offline'--", "<script>alert(1)</script>", "x" * 5000):
            with self.subTest(value=value[:20]):
                self.client.force_login(self.admin_a)
                response = self.client.get(reverse("deployment"), {"connection": value})
                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, "B-PC")
                self.assertNotContains(response, "<script>alert(1)</script>")

    def test_anonymous_visitor_is_sent_to_sign_in_and_sees_no_pc(self):
        self.off(self.person("Vera Victim"), "VICTIM-PC")
        response = self.client.get(reverse("deployment"), {"connection": "offline"})
        self.assertEqual(response.status_code, 302)
        self.assertNotIn(b"VICTIM-PC", response.content)

    def test_a_deactivated_admin_cannot_open_the_list(self):
        self.off(self.person("Vera Victim"), "VICTIM-PC")
        self.client.force_login(self.admin_a)
        User.objects.filter(pk=self.admin_a.pk).update(is_active=False)
        response = self.client.get(reverse("deployment"), {"connection": "offline"})
        self.assertIn(response.status_code, (302, 403))
        self.assertNotIn(b"VICTIM-PC", response.content)

    def test_only_a_managers_pc_offline_is_still_not_all_clear(self):
        self.off(self.person("Max Manager", Role.MANAGER), "MGR-PC")
        response = self.dashboard()
        self.assertNotContains(response, "Nothing needs your attention")
        text, href, label = row_with(attention_rows(response), "with status Device offline")
        self.assertEqual(text, "1 device with status Device offline.")
        self.client.force_login(self.admin_a)
        self.assertEqual(self.names(self.client.get(href)), ["MGR-PC"])
