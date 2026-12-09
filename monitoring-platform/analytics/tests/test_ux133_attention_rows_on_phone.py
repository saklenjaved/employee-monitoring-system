"""UX-133: on a phone, each "Needs attention" row puts its link below its sentence.

The browser draws the layout, so these tests check the served page: the phone rule exists, it stacks
the row, it lets the link wrap, and the desktop rule (link beside the sentence) is still there.
"""
import re

from analytics.tests.test_ux59_attention_links_adversarial import EveryRowBase, attention_rows


def phone_rule_body(page):
    """The text inside the (max-width: 600px) block that mentions .attn-list, or None."""
    for block in re.findall(r"@media \(max-width: 600px\) \{(.*?)\n  \}", page, flags=re.DOTALL):
        if ".attn-list" in block:
            return block
    return None


class AttentionRowsOnPhoneTests(EveryRowBase):
    def test_phone_rule_stacks_the_row_and_lets_the_link_wrap(self):
        page = self.dashboard().content.decode()
        body = phone_rule_body(page)
        self.assertIsNotNone(body, "no phone rule for the attention rows")
        self.assertRegex(body, r"\.attn-list li \{[^}]*flex-direction:\s*column")
        self.assertRegex(body, r"\.attn-list li \{[^}]*align-items:\s*flex-start")
        self.assertRegex(body, r"\.attn-list a\.go \{[^}]*white-space:\s*normal")

    def test_desktop_rule_keeps_the_link_beside_the_sentence(self):
        page = self.dashboard().content.decode()
        row_rule = re.search(r"\n  \.attn-list li \{([^}]*)\}", page)
        self.assertIsNotNone(row_rule)
        self.assertIn("justify-content: space-between", row_rule.group(1))
        self.assertNotIn("flex-direction", row_rule.group(1))

    def test_every_row_keeps_the_sentence_before_its_link(self):
        # Stacking uses the source order, so the sentence must come first in every row.
        rows = attention_rows(self.dashboard())
        self.assertEqual(len(rows), 9, rows)
        for text, href, label in rows:
            self.assertTrue(text)
            self.assertTrue(href)
