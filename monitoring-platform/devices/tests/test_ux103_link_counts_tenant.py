"""UX-103 adversarial tests: the Admin dashboard "no connected PC" count, its "Show employees" link and the
Deployment list it opens must agree, and each Admin must see only their own organization's people.

Hand-worked fixture (online window = DEVICE_ONLINE_SECONDS, 900 s):
  Northwind (admin@northwind.demo), active employees and their PCs:
    Ann NeverSeen   one PC, last_seen never set           -> not connected
    Ben NoPc        no PC at all                          -> not connected
    Cal Offline     one PC, last seen 1500 s ago          -> not connected
    Dee Revoked     one PC, revoked (is_active False)     -> not connected
    Kit Just        one PC, last seen 960 s ago (outside) -> not connected
    Eli Connected   one PC, seen now                      -> connected
    Fay Multi       old PC and a recent PC                -> connected
    Jo Edge         one PC, last seen 840 s ago (inside)  -> connected
    Gus Inactive    inactive user, no PC                  -> not listed anywhere
  Expected not connected: Ann, Ben, Cal, Dee, Kit = 5. Expected active employees: 8.
  Contoso (admin@contoso.demo): Hal NoPc (no PC) and Ivy Connected (seen now).
  Expected not connected: Hal = 1.
"""
import secrets
from datetime import timedelta

from django.conf import settings
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_user
from devices.models import Device

ONLINE = settings.DEVICE_ONLINE_SECONDS


def make_pc(user, last_seen, active=True):
    return Device.objects.create(
        organization=user.organization,
        user=user,
        name="Test PC",
        os_version="Windows 11",
        agent_version="0.1.0",
        credential_hash=secrets.token_hex(32),
        credential_expires_at=timezone.now() + timedelta(days=30),
        last_seen_at=last_seen,
        is_active=active,
    )


def seconds_ago(seconds):
    return timezone.now() - timedelta(seconds=seconds)


class Ux103FixtureMixin:
    @classmethod
    def setUpTestData(cls):
        cls.northwind = make_org("Northwind")
        cls.contoso = make_org("Contoso")
        cls.nw_admin = make_user("admin@northwind.demo", Role.ADMIN, cls.northwind)
        cls.ct_admin = make_user("admin@contoso.demo", Role.ADMIN, cls.contoso)
        cls.manager = make_user("manager@northwind.demo", Role.MANAGER, cls.northwind)
        cls.employee = make_user("ann@northwind.demo", Role.EMPLOYEE, cls.northwind, "Ann NeverSeen")
        cls.nw = {}
        for name, email in [
            ("Ben NoPc", "ben@northwind.demo"),
            ("Cal Offline", "cal@northwind.demo"),
            ("Dee Revoked", "dee@northwind.demo"),
            ("Kit Just", "kit@northwind.demo"),
            ("Eli Connected", "eli@northwind.demo"),
            ("Fay Multi", "fay@northwind.demo"),
            ("Jo Edge", "jo@northwind.demo"),
            ("Gus Inactive", "gus@northwind.demo"),
        ]:
            cls.nw[name] = make_user(email, Role.EMPLOYEE, cls.northwind, name)
        cls.nw["Ann NeverSeen"] = cls.employee
        make_pc(cls.employee, None)
        make_pc(cls.nw["Cal Offline"], seconds_ago(ONLINE + 600))
        make_pc(cls.nw["Dee Revoked"], seconds_ago(5), active=False)
        make_pc(cls.nw["Kit Just"], seconds_ago(ONLINE + 60))
        make_pc(cls.nw["Eli Connected"], seconds_ago(0))
        make_pc(cls.nw["Fay Multi"], seconds_ago(ONLINE + 600))
        make_pc(cls.nw["Fay Multi"], seconds_ago(30))
        make_pc(cls.nw["Jo Edge"], seconds_ago(ONLINE - 60))
        User.objects.filter(pk=cls.nw["Gus Inactive"].pk).update(is_active=False)

        cls.hal = make_user("hal@contoso.demo", Role.EMPLOYEE, cls.contoso, "Hal NoPc")
        cls.ivy = make_user("ivy@contoso.demo", Role.EMPLOYEE, cls.contoso, "Ivy Connected")
        make_pc(cls.ivy, seconds_ago(0))

    def login(self, user):
        self.client.force_login(user)

    def deployment_rows(self, user, query=""):
        # "Not connected now" is a filter on the People list, the same list the dashboard link opens.
        self.login(user)
        response = self.client.get(reverse("person_list") + query)
        self.assertEqual(response.status_code, 200)
        return [
            {"name": person.full_name, "pk": person.pk, "email": person.email}
            for person in response.context["listing"]["page"]
        ]

    def dashboard_count(self, user):
        self.login(user)
        response = self.client.get(reverse("dashboard_organization"))
        self.assertEqual(response.status_code, 200)
        return response.context["to_connect"]["count"], response


class Ux103CountMatchesListTests(Ux103FixtureMixin, TestCase):
    def test_northwind_dashboard_counts_the_five_people_without_a_recent_pc(self):
        count, _ = self.dashboard_count(self.nw_admin)
        self.assertEqual(count, 5)

    def test_northwind_filter_lists_exactly_the_five_people_the_count_includes(self):
        rows = self.deployment_rows(self.nw_admin, "?connection=not_connected")
        names = {row["name"] for row in rows}
        self.assertEqual(names, {"Ann NeverSeen", "Ben NoPc", "Cal Offline", "Dee Revoked", "Kit Just"})

    def test_filter_row_count_equals_dashboard_count(self):
        count, _ = self.dashboard_count(self.nw_admin)
        rows = self.deployment_rows(self.nw_admin, "?connection=not_connected")
        self.assertEqual(len(rows), count)

    def test_people_with_a_recent_pc_are_not_in_the_filter(self):
        rows = self.deployment_rows(self.nw_admin, "?connection=not_connected")
        pks = {row["pk"] for row in rows}
        self.assertNotIn(self.nw["Eli Connected"].pk, pks)
        self.assertNotIn(self.nw["Fay Multi"].pk, pks)
        self.assertNotIn(self.nw["Jo Edge"].pk, pks)

    def test_a_pc_seen_just_inside_the_window_counts_as_connected(self):
        rows = self.deployment_rows(self.nw_admin, "?connection=not_connected")
        self.assertNotIn(self.nw["Jo Edge"].pk, {row["pk"] for row in rows})

    def test_a_pc_seen_just_outside_the_window_counts_as_not_connected(self):
        rows = self.deployment_rows(self.nw_admin, "?connection=not_connected")
        self.assertIn(self.nw["Kit Just"].pk, {row["pk"] for row in rows})

    def test_an_inactive_employee_is_never_counted_or_listed(self):
        count, _ = self.dashboard_count(self.nw_admin)
        rows = self.deployment_rows(self.nw_admin, "?connection=not_connected")
        self.assertNotIn(self.nw["Gus Inactive"].pk, {row["pk"] for row in rows})
        self.assertEqual(count, 5)

    def test_a_revoked_pc_does_not_count_as_connected(self):
        rows = self.deployment_rows(self.nw_admin, "?connection=not_connected")
        self.assertIn(self.nw["Dee Revoked"].pk, {row["pk"] for row in rows})

    def test_the_unfiltered_list_still_shows_every_active_employee(self):
        rows = self.deployment_rows(self.nw_admin, "?role=employee&status=active")
        self.assertEqual(len(rows), 8)
        self.assertNotIn(self.nw["Gus Inactive"].pk, {row["pk"] for row in rows})

    def test_the_filter_combines_with_search_and_keeps_the_count_rule(self):
        rows = self.deployment_rows(self.nw_admin, "?connection=not_connected&q=cal")
        self.assertEqual([row["name"] for row in rows], ["Cal Offline"])


class Ux103TenantIsolationTests(Ux103FixtureMixin, TestCase):
    def test_contoso_dashboard_counts_only_contoso_people(self):
        count, _ = self.dashboard_count(self.ct_admin)
        self.assertEqual(count, 1)

    def test_contoso_filter_lists_only_hal(self):
        rows = self.deployment_rows(self.ct_admin, "?connection=not_connected")
        self.assertEqual({row["name"] for row in rows}, {"Hal NoPc"})

    def test_northwind_filter_never_lists_contoso_people(self):
        rows = self.deployment_rows(self.nw_admin, "?connection=not_connected")
        self.assertNotIn(self.hal.pk, {row["pk"] for row in rows})
        self.assertNotIn(self.ivy.pk, {row["pk"] for row in rows})

    def test_contoso_filter_never_lists_northwind_people(self):
        rows = self.deployment_rows(self.ct_admin, "?connection=not_connected")
        pks = {row["pk"] for row in rows}
        for name in ("Ben NoPc", "Cal Offline", "Dee Revoked", "Kit Just", "Ann NeverSeen"):
            self.assertNotIn(self.nw[name].pk, pks)

    def test_an_organization_id_in_the_query_cannot_switch_scope(self):
        rows = self.deployment_rows(
            self.ct_admin,
            f"?connection=not_connected&organization={self.northwind.pk}&organization_id={self.northwind.pk}",
        )
        self.assertEqual({row["name"] for row in rows}, {"Hal NoPc"})

    def test_a_manager_cannot_open_the_filter_and_sees_no_names(self):
        self.login(self.manager)
        response = self.client.get(reverse("person_list") + "?connection=not_connected")
        self.assertNotEqual(response.status_code, 200)
        self.assertNotContains(response, "Ben NoPc", status_code=response.status_code)
        self.assertNotContains(response, "Ann NeverSeen", status_code=response.status_code)

    def test_an_employee_cannot_open_the_filter_and_sees_no_names(self):
        self.login(self.employee)
        response = self.client.get(reverse("person_list") + "?connection=not_connected")
        self.assertNotEqual(response.status_code, 200)
        self.assertNotContains(response, "Ben NoPc", status_code=response.status_code)

    def test_an_anonymous_visitor_gets_no_names(self):
        response = self.client.get(reverse("person_list") + "?connection=not_connected")
        self.assertNotEqual(response.status_code, 200)
        self.assertNotContains(response, "Ben NoPc", status_code=response.status_code)
        self.assertNotContains(response, "Hal NoPc", status_code=response.status_code)


class Ux103DashboardLinkTests(Ux103FixtureMixin, TestCase):
    def test_the_show_employees_link_opens_the_not_connected_filter(self):
        _, response = self.dashboard_count(self.nw_admin)
        self.assertContains(response, 'href="' + reverse("person_list") + '?connection=not_connected"')

    def test_the_old_install_waiting_link_is_gone(self):
        _, response = self.dashboard_count(self.nw_admin)
        self.assertNotContains(response, "?install=waiting#employees")

    def test_the_count_sentence_and_the_link_are_inside_the_needs_attention_box(self):
        _, response = self.dashboard_count(self.nw_admin)
        page = response.content.decode()
        box_open = page.index('<details class="attn-details" open>')
        box_close = page.index("</details>", box_open)
        sentence = page.index("5 active employees with no connected PC.")
        link = page.index('?connection=not_connected">Show people', box_open)  # UX-59: two rows say "Show people"
        self.assertLess(box_open, sentence)
        self.assertLess(sentence, link)
        self.assertLess(link, box_close)

    def test_the_link_opens_the_people_list_with_the_filter_selected(self):
        self.login(self.nw_admin)
        rows_page = self.client.get(reverse("person_list") + "?connection=not_connected")
        self.assertContains(rows_page, '<option value="not_connected" selected>')

    def test_no_link_and_no_sentence_when_every_active_employee_has_a_recent_pc(self):
        solo_org = make_org("Solo")
        solo_admin = make_user("admin@solo.demo", Role.ADMIN, solo_org)
        person = make_user("solo@solo.demo", Role.EMPLOYEE, solo_org, "Solo Person")
        make_pc(person, seconds_ago(0))
        count, response = self.dashboard_count(solo_admin)
        self.assertEqual(count, 0)
        self.assertNotContains(response, "?connection=not_connected")  # UX-59: "Show people" is on two rows
        self.assertNotContains(response, "with no connected PC")

    def test_the_filter_for_an_org_with_nobody_waiting_shows_the_empty_message(self):
        solo_org = make_org("Solo2")
        solo_admin = make_user("admin@solo2.demo", Role.ADMIN, solo_org)
        person = make_user("solo2@solo2.demo", Role.EMPLOYEE, solo_org, "Solo Two")
        make_pc(person, seconds_ago(0))
        rows = self.deployment_rows(solo_admin, "?connection=not_connected")
        self.assertEqual(rows, [])
