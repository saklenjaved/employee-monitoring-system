"""UX-338: after the builder was stopped for longer than its window, nothing received meanwhile is lost."""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from analytics.models import ActivityDaily, SummaryRun
from analytics.summaries import rebuild_recent
from analytics.tests.helpers import make_device
from monitoring.models import MonitoringEvent


class CatchUpTests(TestCase):
    def received(self, days_ago):
        """One 10 second active sample that reached the server `days_ago` days ago."""
        org = make_org("Org A")
        user = make_user("e@a.test", Role.EMPLOYEE, org)
        moment = timezone.now() - timedelta(days=days_ago)
        event = MonitoringEvent.objects.create(
            organization=org, user=user, device=make_device(user), event_id="22222222-2222-2222-2222-222222222222",
            event_type="activity_sample", captured_at=moment,
            payload={"state": "active", "sample_interval_seconds": 10},
        )
        MonitoringEvent.objects.filter(pk=event.pk).update(received_at=moment)

    def last_pass(self, days_ago):
        SummaryRun.objects.create(pk=1, started_at=timezone.now() - timedelta(days=days_ago))

    def test_events_received_during_a_long_stop_are_counted(self):
        self.received(days_ago=4)
        self.last_pass(days_ago=5)
        rebuild_recent()
        self.assertEqual([row.active_seconds for row in ActivityDaily.objects.all()], [10.0])

    def test_a_short_manual_window_does_not_skip_events_since_the_last_pass(self):
        self.received(days_ago=1)
        self.last_pass(days_ago=2)
        rebuild_recent(since_hours=1)
        self.assertEqual(ActivityDaily.objects.count(), 1)

    def test_events_already_covered_by_a_recent_pass_are_not_looked_for_again(self):
        self.received(days_ago=10)
        self.last_pass(days_ago=0)
        self.assertEqual(rebuild_recent(), 0)
