#!/usr/bin/env python3
"""
apply_nav.py — rewrite the <nav class="top"> block on every page from one
definition here.

The nav used to be hand-copied into each page, so it drifted: `cv` reached only
the homepage, and every page advertised a `blog` that had nothing published in
it. Runs after the generators (they rewrite whole pages), before the sitemap.
"""

from pathlib import Path
import re
import sys

from build_project_routes import LIVE_PROJECTS, is_live_project_source
from build_blog import load_posts

ROOT = Path(__file__).resolve().parent.parent

# Directories that are in git for reference but never published, plus the blog
# post template, which is a scaffold rather than a page.
SKIP_DIRS = {".git", ".claude", "ai4fm", "backup-site", "editor", "node_modules", "assets", "tests"}
SKIP_FILES = {ROOT / "blog" / "_template.html"}
NAV_RE = re.compile(r'<nav class="top"[^>]*>.*?</nav>', re.DOTALL)

# A page whose whole body is a redirect stub has no header to hang a nav on.
REDIRECT_RE = re.compile(r'location\.replace|This page has moved|This page lives at|<!-- redirect stub -->')

# Search-console verification files are a single line of text served as .html.
VERIFICATION_RE = re.compile(r"google-site-verification", re.IGNORECASE)

# key, label, href, and the path prefix that makes this item the active one.
ITEMS = [
    ("index",    "index",    "/",               ("index.html",)),
    ("research", "publications", "/research/",  ("research/",)),
    ("blog",     "blog",     "/blog/",          ("blog/",)),
    ("projects", "projects", "/projects/",  ("projects/",)),
    ("cv",       "cv",       "/cv/",            ("cv/", "resume/")),
]

SEP = "&nbsp;&middot;&nbsp;"


def active_key(rel: str) -> str:
    """Which nav item this page sits under, by longest matching prefix.

    Empty for a page outside the menu, such as the 404 page or the news log.
    """
    best, best_len = "", -1
    for key, _, _, prefixes in ITEMS:
        for prefix in prefixes:
            if rel.startswith(prefix) and len(prefix) > best_len:
                best, best_len = key, len(prefix)
    return best


def build_nav(current: str, keys: list[str]) -> str:
    """One nav block.

    The public pages share the landing page's quiet text navigation. Active
    state is a class, not a breadcrumb or terminal-style punctuation.
    """
    parts = []
    for key, label, href, _ in ITEMS:
        if key not in keys:
            continue
        if key == current:
            parts.append(f'<a href="{href}" class="active" aria-current="page">{label}</a>')
        else:
            parts.append(f'<a href="{href}">{label}</a>')
    links = f" {SEP} ".join(parts)
    return f'<nav class="top" aria-label="Primary">{links}</nav>'


def site_nav(rel: str) -> str:
    """The finished nav for one page, for generators that write it themselves."""
    return build_nav(active_key(rel), nav_keys())


def nav_keys() -> list[str]:
    """Items to show. With no posts, a `blog` tab would lead to an empty list."""
    return [key for key, *_ in ITEMS if key != "blog" or load_posts()]


def is_live_app(path: Path) -> bool:
    """A live build under projects/2026, or its top-level route mirror.

    Both copies get the same nav, so they stay byte-for-byte equal.
    """
    return is_live_project_source(path) or path.relative_to(ROOT).parts[0] in LIVE_PROJECTS


def pages():
    for path in sorted(ROOT.rglob("*.html")):
        relative = path.relative_to(ROOT)
        if any(part in SKIP_DIRS for part in relative.parts):
            continue
        if path in SKIP_FILES:
            continue
        yield path


def main() -> None:
    keys = nav_keys()

    changed = 0
    skipped_redirects = 0
    for path in pages():
        rel = str(path.relative_to(ROOT))
        html = path.read_text(encoding="utf-8")
        match = NAV_RE.search(html)
        if not match:
            if is_live_app(path):
                continue  # A full-screen app with no menu of its own.
            if REDIRECT_RE.search(html) or VERIFICATION_RE.search(html):
                skipped_redirects += 1
            else:
                print(f"warning: no <nav class=\"top\"> in {rel}", file=sys.stderr)
            continue

        old = match.group(0)
        current = "projects" if is_live_app(path) else active_key(rel)
        new = build_nav(current, keys)
        if new != old:
            path.write_text(html.replace(old, new, 1), encoding="utf-8")
            changed += 1

    print(f"apply_nav: rewrote {changed} page(s), "
          f"blog tab {'on' if 'blog' in keys else 'off'}, "
          f"skipped {skipped_redirects} redirect stub(s)")


if __name__ == "__main__":
    main()
