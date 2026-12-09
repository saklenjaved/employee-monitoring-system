"""UX-68: a link that is the whole content of a table cell ("Edit") and the list bar's "Clear" link are 44 px on a phone."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase


class PhoneRowLinkTests(SimpleTestCase):
    def setUp(self):
        self.css = (Path(settings.BASE_DIR) / "templates" / "base.html").read_text(encoding="utf-8")
        start = self.css.index("@media (max-width: 640px)")
        self.phone = self.css[start : self.css.index("/* Messages (shown as toasts) */", start)]

    def rule(self, selector):
        found = re.findall(r"[^{}]*%s[^{}]*\{([^}]*)\}" % re.escape(selector), self.phone)
        self.assertTrue(found, selector)
        return found[-1]

    def test_cell_link_is_44_px_on_a_phone(self):
        self.assertRegex(self.rule(".data-table td > a"), r"min-height:\s*44px")

    def test_clear_link_is_44_px_on_a_phone(self):
        self.assertRegex(self.rule(".list-bar a"), r"min-height:\s*44px")

    def test_desktop_css_is_unchanged(self):
        desktop = self.css[: self.css.index("@media (max-width: 640px)")]
        self.assertNotRegex(desktop, r"td > a[^{]*\{[^}]*min-height")
        self.assertNotRegex(desktop, r"\.list-bar a[^{]*\{[^}]*min-height")
