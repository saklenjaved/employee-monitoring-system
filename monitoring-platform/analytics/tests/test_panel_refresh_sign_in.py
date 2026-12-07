"""UX-111: a background refresh of an Admin dashboard panel must never put the sign-in page inside the panel.

When the session has ended, the server answers a refresh with an HX-Redirect header, so the browser
loads the sign-in page in full. A normal page visit still gets a plain redirect.
"""
from html.parser import HTMLParser
from pathlib import Path

from django.conf import settings
from django.urls import reverse

from accounts.models import Membership
from accounts.tests.factories import make_super_admin
from analytics.tests.test_dashboards import DashboardTestCase

HX = {"HTTP_HX_REQUEST": "true"}
VOID_TAGS = {"br", "hr", "img", "input", "meta", "link"}


def direct_children_classes(fragment):
    """The class attribute of every element at the top level of a piece of HTML."""

    class Children(HTMLParser):
        depth = 0
        found = []

        def handle_starttag(self, tag, attrs):
            if self.depth == 0:
                self.found.append(dict(attrs).get("class", ""))
            if tag not in VOID_TAGS:
                self.depth += 1

        def handle_endtag(self, tag):
            if tag not in VOID_TAGS:
                self.depth -= 1

    parser = Children()
    parser.found = []
    parser.feed(fragment)
    return parser.found


class SignedOutRefreshTests(DashboardTestCase):
    def live_url(self):
        return reverse("dashboard_live")

    def test_signed_out_refresh_gets_hx_redirect_and_no_sign_in_page(self):
        response = self.client.get(self.live_url(), **HX)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["HX-Redirect"].startswith(reverse("login")))
        self.assertEqual(response.content, b"")

    def test_signed_out_full_page_visit_is_still_a_normal_redirect(self):
        response = self.client.get(self.live_url())
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))
        self.assertNotIn("HX-Redirect", response)

    def test_refresh_after_organization_is_deactivated_signs_out_with_hx_redirect(self):
        self.client.force_login(self.admin_a)
        self.org_a.is_active = False
        self.org_a.save()
        response = self.client.get(self.live_url(), **HX)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["HX-Redirect"].startswith(reverse("login")))
        self.assertEqual(response.content, b"")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_refresh_after_membership_is_removed_signs_out_with_hx_redirect(self):
        self.client.force_login(self.admin_a)
        Membership.objects.filter(user=self.admin_a).delete()
        response = self.client.get(self.live_url(), **HX)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["HX-Redirect"], reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_membership_removed_full_page_visit_is_still_a_normal_redirect(self):
        self.client.force_login(self.admin_a)
        Membership.objects.filter(user=self.admin_a).delete()
        response = self.client.get(reverse("dashboard_organization"))
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("HX-Redirect", response)

    def test_wrong_role_refresh_is_still_forbidden_not_redirected(self):
        # A signed-in Manager must get a 403, never a sign-in redirect: the role check is not a sign-out.
        self.client.force_login(self.manager1)
        response = self.client.get(self.live_url(), **HX)
        self.assertEqual(response.status_code, 403)
        self.assertNotIn("HX-Redirect", response)
        self.assertIn("_auth_user_id", self.client.session)


class RefreshFailureNoticeTests(DashboardTestCase):
    """The browser script shows a note inside a live panel when its refresh fails. No browser runs here,
    so these tests check the shipped script and styles name the events and the classes the note needs."""

    def read(self, relative):
        return (Path(settings.BASE_DIR) / relative).read_text(encoding="utf-8")

    def test_script_listens_for_failed_refreshes_and_only_marks_polling_panels(self):
        js = self.read("static/js/app.js")
        self.assertIn('"htmx:responseError"', js)
        self.assertIn('"htmx:sendError"', js)
        self.assertIn('[hx-trigger*="every"]', js)
        self.assertIn("refresh-note", js)

    def test_the_note_does_not_blame_the_connection(self):
        # The same note shows for a 403 or a 500, so it must not name the network as the cause.
        js = self.read("static/js/app.js")
        self.assertIn("Live updates are not working", js)
        self.assertNotIn("Check your connection", js)

    def test_the_live_line_is_hidden_while_the_note_shows(self):
        css = self.read("templates/base.html")
        self.assertIn(".refresh-note ~ .live-note, .refresh-note ~ .org-fig-foot { display: none; }", css)

    def test_each_live_line_is_a_direct_child_after_the_place_the_note_goes(self):
        # The CSS rule only works if the line is a later sibling of the note, which is put first in the panel.
        self.client.force_login(self.admin_a)
        figures = self.client.get(reverse("dashboard_live")).content.decode()
        self.assertEqual(direct_children_classes(figures).count("muted live-note"), 1)
        self.client.force_login(make_super_admin("ux111-super@platform.test"))
        organization = self.client.get(reverse("organization_figures", args=[self.org_a.pk])).content.decode()
        inside = organization[organization.index(">", organization.index("<section")) + 1:organization.rindex("</section>")]
        self.assertIn("org-fig-foot", direct_children_classes(inside))

    def test_the_note_style_is_in_the_shared_stylesheet(self):
        self.assertIn(".refresh-note", self.read("templates/base.html"))

    def test_a_polling_panel_on_the_admin_dashboard_is_the_kind_the_script_marks(self):
        page = self.get(self.admin_a, "dashboard_organization")
        self.assertContains(page, 'hx-trigger="every 10s"')
        self.assertContains(page, 'hx-trigger="every 30s"')
