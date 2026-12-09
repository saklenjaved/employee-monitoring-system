"""UX-288: the "Monitoring active" tile has one link. PCs waiting to start are reached from Needs attention only.

Hand-worked from the ticket: the tile's second link opened the same list as the Needs attention row.
"""
import re

from django.urls import reverse

from devices.tests.test_ready_to_start_attacks import LINK, ready
from devices.tests.test_ux140_adversarial import Ux140Base


class OneDoorTests(Ux140Base):
    def tile(self, html):
        return next(a for a in re.findall(r"<article class=\"kpi.*?</article>", html, re.S) if "Monitoring active" in a)

    def test_the_tile_has_one_link_even_when_pcs_wait(self):
        ready(self.signed_in("Rita Ready"), "R1")
        ready(self.signed_in("Ravi Ready"), "R2")
        for name in ("dashboard_organization", "dashboard_live"):
            html = self.page(reverse(name)).content.decode()
            tile = self.tile(html)
            self.assertEqual(len(re.findall(r"<a\b", tile)), 1, name)
            self.assertNotIn("ready_to_start", tile, name)

    def test_the_attention_row_is_the_one_door_and_still_counts_both(self):
        ready(self.signed_in("Rita Ready"), "R1")
        ready(self.signed_in("Ravi Ready"), "R2")
        html = self.page(reverse("dashboard_organization")).content.decode()
        self.assertEqual(html.count(LINK), 1)
        self.assertIn("2 PCs installed, waiting for monitoring to start.", html)
        self.assertIn('id="attn-go-ready"', html)

    def test_no_pcs_waiting_means_no_ready_link_anywhere(self):
        html = self.page(reverse("dashboard_organization")).content.decode()
        self.assertNotIn("ready_to_start", html)
