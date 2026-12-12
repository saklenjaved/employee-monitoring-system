"""Adversarial tests for A26: delete a rule, team rules from Unclassified, bulk classify."""
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_super_admin, make_user
from audit.models import AuditLog
from productivity.models import ClassificationRule
from workforce.models import Team


class ClassifyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org, cls.other_org = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.manager = make_user("m@a.test", Role.MANAGER, cls.org)
        cls.emp = make_user("e@a.test", Role.EMPLOYEE, cls.org)
        cls.team = Team.objects.create(organization=cls.org, name="Alpha")
        cls.foreign_team = Team.objects.create(organization=cls.other_org, name="Foreign team")

    def setUp(self):
        cache.clear()
        self.client.force_login(self.admin)

    def bulk(self, items, category="productive", team="", **extra):
        data = {"item": items, "category": category, "team": team, **extra}
        return self.client.post(reverse("unclassified_classify_many"), data, follow=True)

    def one(self, team):
        return self.client.post(
            reverse("unclassified_classify"),
            {"item_type": "app", "name": "code.exe", "category": "productive", "team": team},
        )

    def rules(self):
        return set(ClassificationRule.objects.values_list("organization_id", "item_type", "pattern", "category", "team_id"))

    def test_a_team_rule_can_be_made_from_unclassified(self):
        self.one(self.team.pk)
        self.assertEqual(self.rules(), {(self.org.pk, "app", "code.exe", "productive", self.team.pk)})

    def test_another_organizations_team_makes_no_rule_at_all(self):
        self.one(self.foreign_team.pk)
        self.bulk(["app|a.exe"], team=self.foreign_team.pk)
        self.assertEqual(self.rules(), set())

    def test_junk_team_values_make_no_rule(self):
        for value in ("abc", "999999", "-1"):
            self.assertEqual(self.bulk(["app|a.exe"], team=value).status_code, 200)
        self.assertEqual(self.rules(), set())

    def test_bulk_creates_one_audited_rule_per_item_in_this_organization_only(self):
        self.bulk(["app|a.exe", "website|example.com"], team=self.team.pk, organization_id=self.other_org.pk)
        self.assertEqual(
            self.rules(),
            {
                (self.org.pk, "app", "a.exe", "productive", self.team.pk),
                (self.org.pk, "website", "example.com", "productive", self.team.pk),
            },
        )
        entries = AuditLog.objects.filter(action="classification_rule.created")
        self.assertEqual([e.organization for e in entries], [self.org, self.org])

    def test_bulk_repeated_post_creates_no_duplicates(self):
        self.bulk(["app|a.exe", "app|a.exe"])
        response = self.bulk(["app|a.exe", "app|b.exe"])
        self.assertContains(response, "1 item classified.")
        self.assertContains(response, "1 could not be classified.")
        self.assertEqual(ClassificationRule.objects.count(), 2)
        self.assertEqual(AuditLog.objects.filter(action="classification_rule.created").count(), 2)

    def test_malformed_items_and_categories_are_refused_without_a_crash(self):
        for items, category in (
            (["a.exe"], "productive"),
            (["|a.exe"], "productive"),
            (["app|"], "productive"),
            (["app|C:\\Users\\x\\a.exe"], "productive"),
            (["file|a.exe"], "productive"),
            (["app|a.exe"], "unclassified"),
            (["app|a.exe"], ""),
        ):
            with self.subTest(items=items, category=category):
                self.assertEqual(self.bulk(items, category=category).status_code, 200)
        self.assertEqual(self.rules(), set())

    def test_nothing_ticked_creates_nothing_and_says_so(self):
        self.assertContains(self.bulk([]), "Tick the items to classify first.")
        self.assertEqual(self.rules(), set())

    def test_only_an_admin_can_bulk_classify(self):
        for user in (self.manager, self.emp, make_super_admin()):
            self.client.force_login(user)
            self.assertEqual(self.bulk(["app|a.exe"]).status_code, 403, user.role)
        self.assertEqual(self.rules(), set())

    def test_get_cannot_bulk_classify(self):
        response = self.client.get(reverse("unclassified_classify_many"), {"item": "app|a.exe", "category": "neutral"})
        self.assertEqual(response.status_code, 405)
        self.assertEqual(self.rules(), set())

    def test_unclassified_page_offers_only_own_teams(self):
        response = self.client.get(reverse("unclassified_list"))
        self.assertEqual([t.name for t in response.context["teams"]], ["Alpha"])
        self.assertNotContains(response, "Foreign team")

    def make_rule(self, org, name):
        return ClassificationRule.objects.create(organization=org, item_type="app", pattern=name, category="neutral")

    def test_the_rules_page_has_a_delete_button_for_own_rules_only(self):
        mine = self.make_rule(self.org, "a.exe")
        theirs = self.make_rule(self.other_org, "b.exe")
        response = self.client.get(reverse("rule_list"))
        self.assertContains(response, f'action="{reverse("rule_delete", args=[mine.pk])}"')
        self.assertNotContains(response, reverse("rule_delete", args=[theirs.pk]))

    def test_another_organizations_rule_and_a_manager_cannot_delete(self):
        mine = self.make_rule(self.org, "a.exe")
        theirs = self.make_rule(self.other_org, "b.exe")
        self.assertEqual(self.client.post(reverse("rule_delete", args=[theirs.pk])).status_code, 404)
        self.client.force_login(self.manager)
        self.assertEqual(self.client.post(reverse("rule_delete", args=[mine.pk])).status_code, 403)
        self.assertEqual(ClassificationRule.objects.count(), 2)
        self.assertFalse(AuditLog.objects.filter(action="classification_rule.deleted").exists())
