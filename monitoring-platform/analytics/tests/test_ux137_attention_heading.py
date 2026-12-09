"""UX-137: "Needs attention" is a real heading, so heading navigation reaches it.

Hand-worked from ui-ux-standard section 6 (structure: headings in order, one h1 per page).
The title is an h2 inside the summary. The count pill and the "Details" toggle stay outside the heading,
so the heading's name is only "Needs attention".
"""
import re

from analytics.tests.test_ux59_attention_links_adversarial import EveryRowBase


class AttentionHeadingTests(EveryRowBase):
    def page(self):
        return self.dashboard().content.decode()

    def test_the_title_is_an_h2_with_exactly_the_title_text(self):
        headings = re.findall(r"<h2[^>]*>(.*?)</h2>", self.page(), flags=re.DOTALL)
        self.assertIn("Needs attention", [h.strip() for h in headings])

    def test_the_heading_is_inside_the_focusable_summary(self):
        summary = re.search(r"<summary[^>]*id=\"attention-title\"[^>]*>(.*?)</summary>", self.page(), flags=re.DOTALL)
        self.assertIsNotNone(summary)
        self.assertRegex(summary.group(1), r"<h2[^>]*>\s*Needs attention\s*</h2>")

    def test_the_count_and_toggle_are_outside_the_heading(self):
        heading = re.search(r"<h2 class=\"attn-title\">(.*?)</h2>", self.page(), flags=re.DOTALL).group(1)
        self.assertNotIn("attn-count", heading)
        self.assertNotIn("Details", heading)
        self.assertNotRegex(heading, r"\d")

    def test_the_page_has_one_h1_and_no_h3_before_the_first_h2(self):
        html = self.page()
        self.assertEqual(len(re.findall(r"<h1\b", html)), 1)
        first_h2 = html.find("<h2")
        self.assertEqual(html.find("<h3", 0, first_h2), -1)

    def test_the_heading_comes_before_the_monitoring_overview_in_the_outline(self):
        html = self.page()
        self.assertLess(html.index(">Needs attention</h2>"), html.index("<h2>Monitoring overview</h2>"))
