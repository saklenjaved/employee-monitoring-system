"""Attacks on the paged timeline and screenshot list of one employee's page: other people's data, ties,
day edges, hostile page numbers, and what listing must not write or reveal."""
from datetime import timedelta

from django.core.paginator import Paginator
from django.template.loader import render_to_string
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from analytics.services import activity_timeline
from analytics.tests.test_employee_detail import at_local, today_in_display_zone
from analytics.tests.test_employee_live import add_sample
from audit.models import AuditLog
from devices.tests.test_setup import make_device
from screenshots.models import ScreenshotPolicy
from screenshots.tests.test_pages import make_shot
from workforce.models import Team, UserTeam


class TimelineAttackTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org, cls.org_b = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org, "Admin A")
        cls.emp = make_user("e@a.test", Role.EMPLOYEE, cls.org, "Employee A")
        cls.colleague = make_user("c@a.test", Role.EMPLOYEE, cls.org, "Colleague")
        cls.stranger = make_user("s@b.test", Role.EMPLOYEE, cls.org_b, "Stranger")
        cls.device = make_device(cls.emp)
        cls.colleague_device = make_device(cls.colleague)
        cls.stranger_device = make_device(cls.stranger)
        cls.today = today_in_display_zone()

    def rows(self, page=1, per_page=200):
        return list(activity_timeline(self.emp, self.today, self.today, page, per_page))

    def page(self, query="", user=None):
        self.client.force_login(user or self.admin)
        return self.client.get(reverse("dashboard_employee", args=[self.emp.pk]) + query)

    def test_other_peoples_samples_at_the_same_instant_never_colour_or_join_the_rows(self):
        moment = at_local(self.today, 10, 0)
        add_sample(self.device, "mine.exe", "active", moment)
        add_sample(self.colleague_device, "colleague.exe", "idle", moment)
        add_sample(self.stranger_device, "stranger.exe", "idle", moment)
        self.assertEqual([(r["app"], r["state"]) for r in self.rows()], [("mine.exe", "active")])

    def test_changes_at_one_instant_are_split_over_pages_without_loss_or_repeat(self):
        moment = at_local(self.today, 10, 0)
        for number in range(5):
            add_sample(self.device, f"app{number}", "active", moment)
        apps = [row["app"] for page in (1, 2, 3) for row in self.rows(page, per_page=2)]
        self.assertEqual(sorted(apps), ["app0", "app1", "app2", "app3", "app4"])

    def test_only_the_chosen_ist_day_is_counted_and_listed(self):
        before = at_local(self.today - timedelta(days=1), 23, 59) + timedelta(seconds=59)
        add_sample(self.device, "yesterday.exe", "active", before)
        add_sample(self.device, "first.exe", "active", at_local(self.today, 0, 0))
        add_sample(self.device, "last.exe", "active", at_local(self.today, 23, 59) + timedelta(seconds=59))
        add_sample(self.device, "tomorrow.exe", "active", at_local(self.today + timedelta(days=1), 0, 0))
        result = activity_timeline(self.emp, self.today, self.today)
        self.assertEqual([row["app"] for row in result], ["last.exe", "first.exe"])
        self.assertEqual(result.paginator.count, 2)

    def test_hostile_page_numbers_still_show_the_page(self):
        add_sample(self.device, "only.exe", "active", at_local(self.today, 10, 0))
        for value in ("9" * 5000, "1.5", "-5", "%C2%B2", "1e3", "nan", "2&timeline_page=x"):
            for name in ("timeline_page", "screenshot_page"):
                response = self.page(f"?{name}={value}")
                self.assertContains(response, "only.exe", msg_prefix=f"{name}={value[:20]}")

    def test_a_manager_of_another_team_gets_404_on_any_page(self):
        manager = make_user("m@a.test", Role.MANAGER, self.org, "Manager")
        team = Team.objects.create(organization=self.org, name="Other")
        for person in (manager, self.colleague):
            UserTeam.objects.create(organization=self.org, team=team, user=person)
        add_sample(self.device, "hidden.exe", "active", at_local(self.today, 10, 0))
        self.assertEqual(self.page("?timeline_page=2&screenshot_page=2", manager).status_code, 404)

    def test_an_employee_cannot_page_through_a_colleague(self):
        add_sample(self.device, "hidden.exe", "active", at_local(self.today, 10, 0))
        response = self.page("?timeline_page=1", self.colleague)
        self.assertIn(response.status_code, (403, 404))
        self.assertNotIn("hidden.exe", response.content.decode())

    def test_listing_screenshots_writes_no_audit_entry_and_reveals_no_object_key(self):
        shot = make_shot(self.emp, self.device, at_local(self.today, 10, 0))
        audits = AuditLog.objects.count()
        response = self.page("?screenshot_page=1")
        self.assertContains(response, reverse("screenshot_detail", args=[shot.pk]))
        self.assertNotContains(response, shot.object_key)
        self.assertEqual(AuditLog.objects.count(), audits)

    def test_the_screenshot_count_leaves_out_other_people(self):
        make_shot(self.emp, self.device, at_local(self.today, 10, 0))
        make_shot(self.colleague, self.colleague_device, at_local(self.today, 10, 1))
        make_shot(self.stranger, self.stranger_device, at_local(self.today, 10, 2))
        self.assertContains(self.page(), 'id="live-count-screenshots" data-live>1<')

    def test_a_manager_who_may_not_view_screenshots_sees_a_count_of_zero(self):
        manager = make_user("m@a.test", Role.MANAGER, self.org, "Manager")
        team = Team.objects.create(organization=self.org, name="Mine")
        for person in (manager, self.emp):
            UserTeam.objects.create(organization=self.org, team=team, user=person)
        ScreenshotPolicy.objects.create(organization=self.org, managers_can_view=False)
        make_shot(self.emp, self.device, at_local(self.today, 10, 0))
        self.assertContains(self.page(user=manager), 'id="live-count-screenshots" data-live>0<')


class SharedPagerTests(TestCase):
    """The footer is shared by every list page. The tab options must not change the other lists."""

    def footer(self, **extra):
        listing = {"page": Paginator(range(60), 25).get_page(2), "querystring": "q=a"}
        return render_to_string("includes/_list_footer.html", {"listing": listing, **extra})

    def test_a_list_page_keeps_its_page_parameter_and_in_place_navigation(self):
        html = self.footer()
        self.assertIn('href="?q=a&amp;page=1"', html)
        self.assertIn('href="?q=a&amp;page=3"', html)
        self.assertIn('hx-boost="true"', html)
        self.assertNotIn('#"', html)
        self.assertNotIn("page=1#", html)

    def test_a_tab_pager_uses_its_own_parameter_and_full_page_loads(self):
        html = self.footer(page_param="timeline_page", anchor="timeline")
        self.assertIn('href="?q=a&amp;timeline_page=3#timeline"', html)
        self.assertNotIn("hx-boost", html)
