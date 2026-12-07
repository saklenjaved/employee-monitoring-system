"""UX-88 attacks: the employee index is gone, People is the Admin's one list, and a Manager reaches an
employee's monitoring only through their own teams.

Intent, taken from the ticket and the rules (not from the code):
- docs/todo.md UX-88 and ui-ux-standard §0 (one home per object): the index URL, its view, its template
  and its links are removed. No page links to them.
- The Admin's employee breadcrumbs point at People (person_list).
- rbac-permissions: a Manager sees only employees of their own teams. People is Admin only, so a Manager
  has no People link and a request for it is forbidden.
- tenant-isolation: another organization's Admin gets "not found" and no data.
- Denied access returns 403 or 404 and never the data.
"""
import os
import re
from pathlib import Path

from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from workforce.models import Team, UserTeam

APP_DIR = Path(__file__).resolve().parents[2]  # monitoring-platform/
CRUMBS = re.compile(r'<nav class="crumbs"[^>]*>(.*?)</nav>', re.S)
# The removed index path, followed by a quote, a query string or a space. Employee pages
# (/dashboard/employees/<pk>/) do not match, because a digit follows the slash.
INDEX_LINK = re.compile(r"/dashboard/employees/(?=[\"'?\s>])")


def crumbs_of(response):
    """The breadcrumb trail of a page as HTML. Empty when the page has none."""
    match = CRUMBS.search(response.content.decode())
    return match.group(1) if match else ""


class Ux88Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org_a = make_org("Org A")
        cls.org_b = make_org("Org B")
        cls.admin_a = make_user("admin@a.test", Role.ADMIN, cls.org_a, "Admin Alpha")
        cls.manager_a = make_user("manager@a.test", Role.MANAGER, cls.org_a, "Manager Alpha")
        cls.ayesha = make_user("ayesha@a.test", Role.EMPLOYEE, cls.org_a, "Ayesha Khan")
        cls.coworker = make_user("coworker@a.test", Role.EMPLOYEE, cls.org_a, "Coworker Same Team")
        cls.rahul = make_user("rahul@a.test", Role.EMPLOYEE, cls.org_a, "Rahul Mehta")
        cls.unassigned = make_user("zoya@a.test", Role.EMPLOYEE, cls.org_a, "Zoya Unassigned")
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.org_b, "Admin Beta")
        cls.outsider = make_user("outsider@b.test", Role.EMPLOYEE, cls.org_b, "Outsider Other Org")
        cls.support = Team.objects.create(organization=cls.org_a, name="Support")
        cls.sales = Team.objects.create(organization=cls.org_a, name="Sales")
        cls.other_team = Team.objects.create(organization=cls.org_b, name="Other")
        for user in (cls.manager_a, cls.ayesha, cls.coworker):
            UserTeam.objects.create(organization=cls.org_a, team=cls.support, user=user)
        UserTeam.objects.create(organization=cls.org_a, team=cls.sales, user=cls.rahul)
        UserTeam.objects.create(organization=cls.org_b, team=cls.other_team, user=cls.outsider)


class RemovedIndexTests(Ux88Base):
    def test_index_path_is_not_found_for_the_admin(self):
        self.client.force_login(self.admin_a)
        self.assertEqual(self.client.get("/dashboard/employees/").status_code, 404)

    def test_index_path_with_a_search_is_not_found_and_shows_no_names(self):
        self.client.force_login(self.admin_a)
        response = self.client.get("/dashboard/employees/", {"q": "Rahul"})
        self.assertNotContains(response, "Rahul Mehta", status_code=404)

    def test_index_path_is_not_found_for_the_manager(self):
        self.client.force_login(self.manager_a)
        response = self.client.get("/dashboard/employees/")
        self.assertNotContains(response, "Ayesha Khan", status_code=404)

    def test_index_path_is_not_found_for_an_employee(self):
        self.client.force_login(self.ayesha)
        self.assertEqual(self.client.get("/dashboard/employees/").status_code, 404)

    def test_index_path_for_an_anonymous_visitor_is_a_redirect_or_not_found_never_a_list(self):
        response = self.client.get("/dashboard/employees/")
        self.assertIn(response.status_code, (302, 404))
        self.assertNotContains(response, "Ayesha Khan", status_code=response.status_code)

    def test_no_view_template_or_script_still_names_the_removed_index(self):
        needles = [
            re.compile(r"dashboard_employees\b"),
            re.compile(r"employee_index"),
            re.compile(r"""path\(\s*["']employees/["']"""),
            INDEX_LINK,
        ]
        offenders = []
        for folder, subfolders, files in os.walk(APP_DIR):
            subfolders[:] = [name for name in subfolders if name not in {"tests", ".venv", "__pycache__", "node_modules"}]
            for name in files:
                if not name.endswith((".py", ".html", ".js")):
                    continue
                path = Path(folder) / name
                text = path.read_text(encoding="utf-8", errors="ignore")
                for needle in needles:
                    if needle.search(text):
                        offenders.append(f"{path.relative_to(APP_DIR)} matches {needle.pattern}")
        self.assertEqual(offenders, [])

    def test_the_removed_index_template_file_is_gone(self):
        self.assertFalse((APP_DIR / "templates" / "analytics" / "employee_index.html").exists())

    def test_the_admin_home_has_no_link_to_the_removed_index(self):
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("dashboard"), follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertNotRegex(response.content.decode(), INDEX_LINK)
        self.assertNotContains(response, "View an employee")

    def test_the_manager_home_has_no_link_to_the_removed_index(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("dashboard"), follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertNotRegex(response.content.decode(), INDEX_LINK)

    def test_the_employee_home_has_no_link_to_the_removed_index(self):
        self.client.force_login(self.ayesha)
        response = self.client.get(reverse("dashboard_me"))
        self.assertEqual(response.status_code, 200)
        self.assertNotRegex(response.content.decode(), INDEX_LINK)


class ManagerMonitoringScopeTests(Ux88Base):
    def test_manager_opens_a_member_of_an_own_team(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("dashboard_employee", args=[self.ayesha.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ayesha Khan")

    def test_manager_gets_not_found_for_an_employee_of_another_team(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("dashboard_employee", args=[self.rahul.pk]))
        self.assertNotContains(response, "Rahul Mehta", status_code=404)

    def test_manager_gets_not_found_for_an_employee_in_no_team(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("dashboard_employee", args=[self.unassigned.pk]))
        self.assertNotContains(response, "Zoya Unassigned", status_code=404)

    def test_manager_gets_not_found_for_another_organizations_employee(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("dashboard_employee", args=[self.outsider.pk]))
        self.assertNotContains(response, "Outsider Other Org", status_code=404)

    def test_manager_gets_not_found_for_an_admin_account_and_for_their_own_account(self):
        self.client.force_login(self.manager_a)
        self.assertEqual(self.client.get(reverse("dashboard_employee", args=[self.admin_a.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("dashboard_employee", args=[self.manager_a.pk])).status_code, 404)

    def test_manager_loses_access_when_removed_from_the_team(self):
        UserTeam.objects.filter(user=self.manager_a, team=self.support).delete()
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("dashboard_employee", args=[self.ayesha.pk]))
        self.assertNotContains(response, "Ayesha Khan", status_code=404)

    def test_manager_live_panel_for_an_employee_of_another_team_is_not_found(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("dashboard_employee_live", args=[self.rahul.pk]))
        self.assertEqual(response.status_code, 404)


class EmployeeMonitoringTests(Ux88Base):
    def test_employee_cannot_open_a_coworker_monitoring_page(self):
        self.client.force_login(self.coworker)
        response = self.client.get(reverse("dashboard_employee", args=[self.ayesha.pk]))
        self.assertNotContains(response, "Ayesha Khan", status_code=403)

    def test_employee_cannot_open_their_own_monitoring_page(self):
        self.client.force_login(self.ayesha)
        response = self.client.get(reverse("dashboard_employee", args=[self.ayesha.pk]))
        self.assertEqual(response.status_code, 403)

    def test_employee_cannot_open_a_coworker_live_panel(self):
        self.client.force_login(self.coworker)
        response = self.client.get(reverse("dashboard_employee_live", args=[self.ayesha.pk]))
        self.assertEqual(response.status_code, 403)


class PeopleLinkTests(Ux88Base):
    def test_manager_monitoring_page_has_no_people_breadcrumb(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("dashboard_employee", args=[self.ayesha.pk]))
        self.assertNotIn(reverse("person_list"), crumbs_of(response))

    def test_manager_monitoring_page_has_no_people_link_anywhere(self):
        # The exact href with its closing quote. A bare "/workforce/people/" also matches a person's
        # profile URL (/workforce/people/3/), which is a different link.
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("dashboard_employee", args=[self.ayesha.pk]))
        self.assertNotContains(response, 'href="%s"' % reverse("person_list"))

    def test_manager_screenshot_page_for_a_team_member_has_no_people_breadcrumb(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("screenshot_list"), {"employee": self.ayesha.pk})
        self.assertEqual(response.status_code, 200)
        self.assertIn("Ayesha Khan", crumbs_of(response))
        self.assertNotIn(reverse("person_list"), crumbs_of(response))

    def test_manager_gets_forbidden_for_the_people_list(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("person_list"))
        self.assertNotContains(response, "Ayesha Khan", status_code=403)

    def test_manager_gets_forbidden_for_a_profile_opened_from_monitoring(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("person_detail", args=[self.ayesha.pk]), {"from": "monitoring"})
        self.assertNotContains(response, "Ayesha Khan", status_code=403)

    def test_employee_gets_forbidden_for_the_people_list(self):
        self.client.force_login(self.ayesha)
        response = self.client.get(reverse("person_list"))
        self.assertNotContains(response, "Coworker Same Team", status_code=403)

    def test_employee_home_has_no_people_link(self):
        self.client.force_login(self.ayesha)
        response = self.client.get(reverse("dashboard_me"))
        self.assertNotContains(response, 'href="%s"' % reverse("person_list"))

    def test_manager_monitoring_page_does_not_offer_a_profile_button_it_cannot_open(self):
        # Found by UX-88 attacks: the Profile button is shown to Managers, but its page is Admin only.
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("dashboard_employee", args=[self.ayesha.pk]))
        self.assertNotContains(response, reverse("person_detail", args=[self.ayesha.pk]))


class AdminBreadcrumbTests(Ux88Base):
    def people_crumb(self):
        return '<a href="%s">People</a>' % reverse("person_list")

    def test_admin_monitoring_page_breadcrumb_links_to_people(self):
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("dashboard_employee", args=[self.ayesha.pk]))
        self.assertIn(self.people_crumb(), crumbs_of(response))
        self.assertNotIn("Employees", crumbs_of(response))

    def test_admin_screenshot_page_breadcrumb_links_to_people(self):
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("screenshot_list"), {"employee": self.ayesha.pk})
        self.assertIn(self.people_crumb(), crumbs_of(response))

    def test_admin_profile_opened_from_monitoring_links_to_people_and_back_to_the_employee(self):
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("person_detail", args=[self.ayesha.pk]), {"from": "monitoring"})
        crumbs = crumbs_of(response)
        self.assertIn(self.people_crumb(), crumbs)
        self.assertIn(reverse("dashboard_employee", args=[self.ayesha.pk]), crumbs)

    def test_admin_profile_opened_from_the_people_list_names_its_crumb_People(self):
        # Found by UX-88 attacks: this crumb still says "Employees" (person_detail.html, the else branch).
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("person_detail", args=[self.ayesha.pk]))
        self.assertIn(self.people_crumb(), crumbs_of(response))


class TeamPageTests(Ux88Base):
    def test_manager_team_page_lists_only_own_team_members(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("dashboard_team", args=[self.support.pk]))
        self.assertContains(response, "Ayesha Khan")
        self.assertNotContains(response, "Rahul Mehta")

    def test_manager_team_page_links_only_to_own_team_members(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("dashboard_team", args=[self.support.pk]))
        linked = set(re.findall(r"/dashboard/employees/(\d+)/", response.content.decode()))
        self.assertTrue(linked, "the roster should link to its members")
        self.assertLessEqual(linked, {str(self.ayesha.pk), str(self.coworker.pk)})
        self.assertNotIn(str(self.rahul.pk), linked)

    def test_manager_gets_not_found_for_another_teams_page(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("dashboard_team", args=[self.sales.pk]))
        self.assertNotContains(response, "Rahul Mehta", status_code=404)


class CrossOrganizationTests(Ux88Base):
    def test_admin_of_another_org_gets_not_found_for_an_employee_monitoring_page(self):
        self.client.force_login(self.admin_b)
        response = self.client.get(reverse("dashboard_employee", args=[self.ayesha.pk]))
        self.assertNotContains(response, "Ayesha Khan", status_code=404)

    def test_admin_of_another_org_gets_not_found_for_a_person_profile(self):
        self.client.force_login(self.admin_b)
        response = self.client.get(reverse("person_detail", args=[self.ayesha.pk]))
        self.assertNotContains(response, "Ayesha Khan", status_code=404)

    def test_admin_of_another_org_people_list_shows_no_names_of_this_org(self):
        self.client.force_login(self.admin_b)
        response = self.client.get(reverse("person_list"))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Ayesha Khan")
        self.assertContains(response, "Outsider Other Org")

    def test_admin_of_another_org_screenshot_filter_shows_no_employee_of_this_org(self):
        self.client.force_login(self.admin_b)
        response = self.client.get(reverse("screenshot_list"), {"employee": self.ayesha.pk})
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Ayesha Khan")
        self.assertEqual(crumbs_of(response), "")

    def test_manager_screenshot_filter_shows_no_employee_of_another_org(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("screenshot_list"), {"employee": self.outsider.pk})
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Outsider Other Org")
        self.assertEqual(crumbs_of(response), "")
