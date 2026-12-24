import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from apply_nav import NAV_RE, pages  # noqa: E402


class NavTests(unittest.TestCase):
    def test_every_page_has_the_same_menu(self):
        """Pages may differ only in which item is marked as current."""
        menus = {}
        for path in pages():
            match = NAV_RE.search(path.read_text(encoding="utf-8", errors="replace"))
            if match:
                menu = re.sub(r' class="active" aria-current="page"', "", match.group(0))
                menus.setdefault(menu, []).append(str(path.relative_to(ROOT)))
        self.assertEqual(len(menus), 1, menus)

    def test_not_found_page_marks_no_section_as_current(self):
        page = (ROOT / "404.html").read_text(encoding="utf-8")
        self.assertNotIn('aria-current="page"', page)


if __name__ == "__main__":
    unittest.main()
