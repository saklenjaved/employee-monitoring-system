"""UX-107 attacks: the "Which PCs have these settings" table says why a PC takes no screenshots, in plain words,
and a failed upload never shows a raw error code."""
from datetime import timedelta

from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from analytics.tests.helpers import make_device
from screenshots import services
from screenshots.models import Screenshot, ScreenshotPolicy, ScreenshotStatus
from screenshots.tests.test_pages import SETTINGS, ScreenshotPageTestCase, make_shot

KNOWN_CODES = ["upload_failed", "upload_rejected", "upload_expired", "upload_url_not_https"]


class Ux107TestCase(ScreenshotPageTestCase):
    def setUp(self):
        super().setUp()
        self.url = reverse("screenshot_settings")
        self.client.force_login(self.admin_a)

    def rows(self):
        return {r["name"]: r for r in self.client.get(self.url).context["device_rows"]}

    def body(self):
        return self.client.get(self.url).content.decode()


class OffStateWordsTests(Ux107TestCase):
    def test_organization_switch_off_says_screenshots_off_for_every_pc(self):
        services.update_policy(self.admin_a, self.org_a, {"enabled": False})
        for row in self.rows().values():
            self.assertEqual(row["state"], "Screenshots off")

    def test_excluded_person_says_excluded_while_others_stay_normal(self):
        services.add_exclusion(self.admin_a, self.org_a, user=self.e2)
        rows = self.rows()
        self.assertEqual(rows["Eli Two"]["state"], "Excluded")
        self.assertNotEqual(rows["Erin One"]["state"], "Excluded")
        self.assertNotEqual(rows["Eve Three"]["state"], "Excluded")

    def test_excluded_team_member_says_excluded(self):
        services.add_exclusion(self.admin_a, self.org_a, team=self.team1)
        self.assertEqual(self.rows()["Erin One"]["state"], "Excluded")

    def test_mixed_states_org_off_wins_over_exclusion_label(self):
        # Excluded AND org switched off: the organization-wide reason is the one to name.
        services.add_exclusion(self.admin_a, self.org_a, user=self.e2)
        services.update_policy(self.admin_a, self.org_a, {"enabled": False})
        rows = self.rows()
        self.assertEqual(rows["Eli Two"]["state"], "Screenshots off")
        self.assertEqual(rows["Erin One"]["state"], "Screenshots off")

    def test_missing_policy_row_says_setup_not_finished(self):
        from screenshots.views import _device_rows

        ScreenshotPolicy.objects.filter(organization=self.org_a).delete()
        states = {r["name"]: r["state"] for r in _device_rows(self.org_a)}
        self.assertEqual(set(states.values()), {"Setup not finished"})

    def test_policy_never_configured_says_setup_not_finished_not_screenshots_off(self):
        # A new organization: the page itself creates the empty policy row (nothing chosen yet).
        ScreenshotPolicy.objects.filter(organization=self.org_a).delete()
        body = self.body()
        self.assertTrue(ScreenshotPolicy.objects.filter(organization=self.org_a).exists())
        self.assertIn("Setup not finished", body)
        self.assertNotIn("Screenshots off", body)

    def test_enabled_but_interval_missing_is_setup_not_finished(self):
        ScreenshotPolicy.objects.filter(organization=self.org_a).update(enabled=True, interval_seconds=None)
        self.assertEqual(self.rows()["Erin One"]["state"], "Setup not finished")

    def test_no_page_text_says_monitoring_disabled(self):
        services.update_policy(self.admin_a, self.org_a, {"enabled": False})
        services.add_exclusion(self.admin_a, self.org_a, user=self.e2)
        self.assertNotIn("Monitoring disabled", self.body())

    def test_off_state_label_is_rendered_in_the_table(self):
        services.update_policy(self.admin_a, self.org_a, {"enabled": False})
        self.assertIn("<td>Screenshots off</td>", self.body())

    def test_turning_back_on_clears_the_off_wording(self):
        services.update_policy(self.admin_a, self.org_a, {"enabled": False})
        services.update_policy(self.admin_a, self.org_a, SETTINGS)
        for row in self.rows().values():
            self.assertNotIn(row["state"], ("Screenshots off", "Excluded", "Setup not finished"))


class ErrorWordsTests(Ux107TestCase):
    def fail_with(self, code, offset=40):
        return make_shot(self.e3, self.d3, self.day + timedelta(days=offset), ScreenshotStatus.FAILED, code)

    def test_every_known_code_is_replaced_by_words(self):
        for code in KNOWN_CODES:
            Screenshot.objects.filter(device=self.d3).delete()
            self.fail_with(code)
            row = self.rows()["Eve Three"]
            self.assertNotIn(code, self.body(), code)
            self.assertTrue(row["upload_error"], code)
            self.assertNotIn("_", row["upload_error"], code)
            self.assertIn(row["upload_error"], self.body())

    def test_known_codes_have_distinct_reasons(self):
        seen = set()
        for code in KNOWN_CODES:
            Screenshot.objects.filter(device=self.d3).delete()
            self.fail_with(code)
            seen.add(self.rows()["Eve Three"]["upload_error"])
        self.assertEqual(len(seen), len(KNOWN_CODES))

    def test_unknown_code_gets_general_words_and_is_not_echoed(self):
        self.fail_with("zzz_secret_internal_42")
        body = self.body()
        self.assertNotIn("zzz_secret_internal_42", body)
        self.assertIn("Upload failed", body)

    def test_code_with_different_case_or_padding_is_not_echoed(self):
        for code in ("UPLOAD_REJECTED", " upload_rejected", "upload_rejected "):
            Screenshot.objects.filter(device=self.d3).delete()
            self.fail_with(code)
            body = self.body()
            self.assertNotRegex(body, r"(?i)upload_rejected")

    def test_html_in_error_code_is_escaped_and_not_echoed(self):
        self.fail_with("<script>alert(1)</script>")
        body = self.body()
        self.assertNotIn("<script>alert(1)</script>", body)
        self.assertNotIn("alert(1)", body)

    def test_unicode_and_emoji_code_do_not_crash_or_leak(self):
        self.fail_with("üpload_\U0001F4A5")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("\U0001F4A5", response.content.decode())

    def test_very_long_code_does_not_crash_or_leak(self):
        code = "x" * 64
        self.fail_with(code)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(code, response.content.decode())

    def test_failed_with_empty_code_shows_status_without_empty_brackets(self):
        self.fail_with("")
        row = self.rows()["Eve Three"]
        self.assertEqual(row["upload_error"], "")
        self.assertNotRegex(self.body(), r"Failed\s*\(\s*\)")

    def test_uploaded_shot_with_stale_error_code_still_hides_the_code(self):
        make_shot(self.e3, self.d3, self.day + timedelta(days=40), ScreenshotStatus.UPLOADED, "upload_rejected")
        self.assertNotIn("upload_rejected", self.body())

    def test_pc_with_no_screenshots_has_no_error_words(self):
        for row in self.rows().values():
            if row["last"] is None:
                self.assertEqual(row["upload_error"], "")
        Screenshot.objects.filter(device=self.d3).delete()
        self.assertEqual(self.rows()["Eve Three"]["upload_error"], "")

    def test_error_words_follow_the_latest_shot_not_an_older_failure(self):
        self.fail_with("upload_rejected", offset=40)
        make_shot(self.e3, self.d3, self.day + timedelta(days=41), ScreenshotStatus.UPLOADED)
        self.assertEqual(self.rows()["Eve Three"]["upload_error"], "")

    def test_failure_words_show_on_the_failed_row_in_the_table(self):
        self.fail_with("upload_expired")
        body = self.body()
        self.assertIn("Upload link expired", body)

    def test_seeded_failed_shot_for_erin_never_shows_raw_code(self):
        # The shared fixture holds a failed "upload_rejected" shot for Erin, not the newest, so nothing shown.
        self.assertNotIn("upload_rejected", self.body())


class TenantAndRoleTests(Ux107TestCase):
    def test_other_organizations_failed_code_and_names_never_appear(self):
        make_shot(self.e_b, self.d_b, self.day + timedelta(days=40), ScreenshotStatus.FAILED, "upload_rejected")
        body = self.body()
        self.assertNotIn("Bea Secret", body)
        self.assertNotIn("PC-3", body)
        self.assertNotIn("Upload refused by storage", body)

    def test_other_org_off_state_does_not_leak_into_this_orgs_rows(self):
        services.update_policy(self.admin_b, self.org_b, {"enabled": False})
        rows = self.rows()
        self.assertNotIn("Bea Secret", rows)
        self.assertNotEqual(rows["Erin One"]["state"], "Screenshots off")

    def test_this_org_off_does_not_change_other_orgs_page(self):
        services.update_policy(self.admin_a, self.org_a, {"enabled": False})
        self.client.force_login(self.admin_b)
        rows = {r["name"]: r for r in self.client.get(self.url).context["device_rows"]}
        self.assertEqual(set(rows), {"Bea Secret"})
        self.assertNotEqual(rows["Bea Secret"]["state"], "Screenshots off")

    def test_org_without_policy_row_is_independent_of_org_with_one(self):
        from screenshots.views import _device_rows

        org_c = make_org("Org C")
        user_c = make_user("e@c.test", Role.EMPLOYEE, org_c, "Cy Three")
        make_device(user_c, "PC-C")
        states = {r["name"]: r["state"] for r in _device_rows(org_c)}
        self.assertEqual(states, {"Cy Three": "Setup not finished"})
        self.assertNotIn("Setup not finished", {r["state"] for r in _device_rows(self.org_a)})

    def test_deactivated_device_is_not_listed(self):
        self.d3.is_active = False
        self.d3.save()
        self.assertNotIn("Eve Three", self.rows())

    def test_non_admin_roles_and_anonymous_are_refused(self):
        make_shot(self.e1, self.d1, self.day + timedelta(days=40), ScreenshotStatus.FAILED, "upload_rejected")
        for user in (self.manager1, self.e1, self.super_admin):
            self.client.force_login(user)
            response = self.client.get(self.url)
            self.assertIn(response.status_code, (302, 403, 404), user.email)
            self.assertNotIn("Upload refused", response.content.decode(), user.email)
        self.client.logout()
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("Eve Three", response.content.decode())
