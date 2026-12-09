"""UX-70: the Admin dashboard activity feed shows a Super Admin by name only, never by email."""
from django.test import TestCase

from accounts.models import Role
from accounts.tests.factories import make_org, make_super_admin, make_user
from analytics.services import recent_activity_feed
from audit.services import record_event

SECRET = "feed-secret@platform.test"


class FeedSuperAdminEmailTests(TestCase):
    def feed_text(self, org):
        return " | ".join(row["text"] for row in recent_activity_feed(org).object_list)

    def test_a_named_super_admin_shows_by_name(self):
        org = make_org("Org A")
        sa = make_super_admin(SECRET)
        sa.full_name = "Priya Platform"
        sa.save()
        record_event(sa, "monitoring_policy.changed", organization=org)
        text = self.feed_text(org)
        self.assertIn("Priya Platform changed monitoring settings", text)
        self.assertNotIn(SECRET, text)

    def test_a_nameless_super_admin_shows_a_generic_label_not_the_email(self):
        org = make_org("Org A")
        sa = make_super_admin(SECRET)
        sa.full_name = "  "
        sa.save()
        record_event(sa, "team.created", organization=org)
        text = self.feed_text(org)
        self.assertIn("Platform administrator created a team", text)
        self.assertNotIn(SECRET, text)

    def test_an_admin_still_shows_by_name_or_email(self):
        org = make_org("Org A")
        admin = make_user("admin@a.test", Role.ADMIN, org)
        admin.full_name = ""
        admin.save()
        record_event(admin, "team.created", organization=org)
        self.assertIn("admin@a.test created a team", self.feed_text(org))

    def test_no_actor_shows_system(self):
        org = make_org("Org A")
        record_event(None, "team.created", organization=org)
        self.assertIn("System created a team", self.feed_text(org))

    def test_a_deleted_account_shows_former_user_not_system(self):
        from accounts.models import User

        org = make_org("Org A")
        sa = make_super_admin(SECRET)
        record_event(sa, "team.created", organization=org)
        User.objects.filter(pk=sa.pk).delete()
        text = self.feed_text(org)
        self.assertIn("Former user created a team", text)
        self.assertNotIn(SECRET, text)
