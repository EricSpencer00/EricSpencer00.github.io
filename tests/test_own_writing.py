"""Retired AI-written pages stay out of search, and the blog stays in it."""

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from build_blog import image_size, load_posts, render_texts  # noqa: E402
from build_legacy_redirects import RETIRED_MARKER, retired_pages  # noqa: E402


class OwnWritingTests(unittest.TestCase):
    def setUp(self):
        self.sitemap = (ROOT / "sitemap.xml").read_text(encoding="utf-8")

    def test_retired_pages_are_noindex_redirects_and_off_the_sitemap(self):
        self.assertTrue(retired_pages())
        for slug, _, destination in retired_pages():
            page = (ROOT / "projects" / slug / "index.html").read_text(encoding="utf-8")
            self.assertIn(RETIRED_MARKER, page, slug)
            self.assertIn('name="robots" content="noindex, follow"', page, slug)
            self.assertIn(f"url={destination}", page, slug)
            self.assertNotIn(f"/projects/{slug}/<", self.sitemap, slug)

    def test_published_posts_are_on_the_sitemap(self):
        for post in load_posts():
            self.assertIn(f"/blog/{post.slug}/</loc>", self.sitemap)

    def test_blog_images_reserve_their_space(self):
        for post in load_posts():
            page = (ROOT / "blog" / post.slug / "index.html").read_text(encoding="utf-8")
            for tag in re.findall(r"<img [^>]*>", page):
                self.assertRegex(tag, r'width="\d+" height="\d+"', post.slug)

    def test_only_the_last_bubble_of_a_run_has_a_tail(self):
        page = render_texts("@ Today 10:34 AM\n< one\n< two\n> three\n< four\n< ![x](https://example.com/a.png)\n")
        bubbles = re.findall(r'<(?:div|a) class="(msg [^"]*)"', page)
        self.assertEqual(bubbles, [
            "msg received first", "msg received tail", "msg sent first tail",
            "msg received first", "msg received photo",
        ])
        self.assertIn('href="https://example.com/a.png"', page)

    def test_image_size_reads_svg_and_webp(self):
        self.assertEqual(image_size("/assets/articles/formal-verification/validation-gap.svg"),
                         ' width="640" height="420"')
        self.assertEqual(image_size("/assets/blog/text-thread/people-talk.webp"),
                         ' width="1010" height="673"')
        self.assertEqual(image_size("https://example.com/a.png"), "")


if __name__ == "__main__":
    unittest.main()
