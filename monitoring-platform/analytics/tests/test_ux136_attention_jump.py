"""UX-136: the jump to the "Needs attention" list lands clear of the sticky bar and moves focus.

Hand-worked from ui-ux-standard section 6 (focus not hidden, WCAG 2.2 2.4.11).
The top bar is 60 px high. A browser focuses a focusable element that a #fragment link targets, and a <summary>
is focusable, so the id must sit on the summary and not on a plain <span> inside it.
"""
import re

from analytics.tests.test_ux59_attention_links_adversarial import EveryRowBase

TOP_BAR_PX = 60


class AttentionJumpTests(EveryRowBase):
    def page(self):
        return self.dashboard().content.decode()

    def test_the_jump_target_is_the_focusable_summary(self):
        tag = re.search(r"<(\w+)[^>]*\bid=\"attention-title\"[^>]*>", self.page())
        self.assertIsNotNone(tag)
        self.assertEqual(tag.group(1), "summary")
        self.assertEqual(self.page().count('id="attention-title"'), 1)

    def test_the_target_clears_the_sticky_bar_by_more_than_its_height(self):
        rule = re.search(r"\.attn-summary \{([^}]*)\}", self.page()).group(1)
        margin = re.search(r"scroll-margin-top:\s*(\d+)px", rule)
        self.assertIsNotNone(margin, "the summary has no scroll-margin-top")
        self.assertGreater(int(margin.group(1)), TOP_BAR_PX)
