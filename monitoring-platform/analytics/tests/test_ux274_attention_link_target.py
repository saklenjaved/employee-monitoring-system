"""UX-274: on a phone, the "Needs attention" links are touch targets at least 44 px high.

Hand-worked from ui-ux-standard section 6 (44 px on touch layouts). The tests read the served CSS.
"""
import re

from analytics.tests.test_ux133_attention_rows_on_phone import phone_rule_body
from analytics.tests.test_ux59_attention_links_adversarial import EveryRowBase


class AttentionLinkTargetTests(EveryRowBase):
    def link_rule(self):
        body = phone_rule_body(self.dashboard().content.decode())
        self.assertIsNotNone(body)
        # The captured text can start at an earlier one-line 600 px rule, so take the last link rule: the phone one.
        found = re.findall(r"\.attn-list a\.go \{([^}]*)\}", body)
        self.assertTrue(found, "no phone rule for the attention link")
        return found[-1]

    def test_phone_link_is_at_least_44_px_high(self):
        height = re.search(r"min-height:\s*(\d+)px", self.link_rule())
        self.assertIsNotNone(height, "no min-height on the phone link")
        self.assertGreaterEqual(int(height.group(1)), 44)

    def test_min_height_only_applies_on_a_phone(self):
        # A desktop link stays plain inline text: the min-height must not leak out of the media block.
        page = self.dashboard().content.decode()
        rules = list(re.finditer(r"\.attn-list a\.go \{([^}]*)\}", page))
        self.assertGreaterEqual(len(rules), 2, "expected a desktop rule and a phone rule")
        for rule in rules:
            if "min-height" in rule.group(1):
                last_media = page[: rule.start()].rsplit("@media", 1)[-1]
                self.assertTrue(last_media.startswith(" (max-width: 600px)"), last_media[:40])
            else:
                self.assertNotIn("inline-flex", rule.group(1))

    def test_the_link_text_is_centred_in_its_taller_box(self):
        # Without this the text sits at the top of a 44 px box and looks detached from its sentence.
        rule = self.link_rule()
        self.assertIn("inline-flex", rule)
        self.assertRegex(rule, r"align-items:\s*center")
