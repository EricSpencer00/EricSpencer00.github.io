#!/usr/bin/env python3
"""Keep known legacy URLs as noindex redirects to their existing pages.

GitHub Pages cannot emit a server-side redirect from a checked-in static file,
so these compatibility files use a meta refresh, an inline fallback, and an
ordinary link. The clean directory route owns the canonical metadata.
"""

from __future__ import annotations

import argparse
import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://ericspencer.us"
RETIRED = ROOT / "content" / "retired-pages.txt"
# Not the "redirect stub" marker: that one means "a copy of a page that still
# exists", and the sitemap lists the page a stub points at.
RETIRED_MARKER = "<!-- retired page -->"

HUBS = {
    ROOT / "projects.html": ("Projects | Eric Spencer", "/projects/"),
    ROOT / "research.html": ("Publications | Eric Spencer", "/research/"),
    # These seven exact roots were linked by the separately deployed Resilient
    # documentation. Their verified project routes retain the source content.
    ROOT / "certification/index.html": ('Certification and Safety Standards | Resilient', "/Resilient/certification"),
    ROOT / "failure-model/index.html": ('Failure Model | Resilient', "/Resilient/failure-model"),
    ROOT / "language-reference/index.html": ('Language Reference | Resilient', "/Resilient/language-reference"),
    ROOT / "memory-model/index.html": ('Memory Model | Resilient', "/Resilient/memory-model"),
    ROOT / "module-system/index.html": ('Module and Package System | Resilient', "/Resilient/module-system"),
    ROOT / "no-std/index.html": ('no_std Runtime | Resilient', "/Resilient/no-std"),
    ROOT / "stdlib-portability/index.html": ('Standard Library Portability | Resilient', "/Resilient/stdlib-portability"),
}


def redirect(title: str, path: str) -> str:
    safe_title = html.escape(title)
    safe_path = html.escape(path, quote=True)
    target = f"{SITE}{path}"
    safe_target = html.escape(target, quote=True)
    return f'''<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{safe_title}</title>
<meta name="robots" content="noindex, follow">
<link rel="canonical" href="{safe_target}">
<meta http-equiv="refresh" content="0; url={safe_path}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<!-- redirect stub -->
</head><body><main>
<p>This page lives at <a href="{safe_path}">{safe_path}</a>.</p>
<script>location.replace({target!r});</script>
</main></body></html>
'''


def retired_pages() -> list[tuple[str, str, str]]:
    """(slug, title, destination) for each writeup that was taken down."""
    pages = []
    for number, line in enumerate(RETIRED.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.startswith("#"):
            continue
        parts = [part.strip() for part in line.split("|")]
        if (len(parts) != 3 or not all(parts)
                or not parts[2].startswith(("/", "https://"))):
            raise ValueError(f"retired-pages.txt line {number} must be slug|title|destination")
        pages.append((parts[0], parts[1], parts[2]))
    return pages


def retired(slug: str, title: str, destination: str) -> str:
    """A noindex page at the old address that sends the visitor onward."""
    safe_title = html.escape(title)
    safe_destination = html.escape(destination, quote=True)
    return f'''<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{safe_title} | Eric Spencer</title>
<meta name="description" content="{safe_title} has moved.">
<meta name="robots" content="noindex, follow">
<link rel="canonical" href="{SITE}/projects/{slug}/">
<meta http-equiv="refresh" content="0; url={safe_destination}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
{RETIRED_MARKER}
</head><body><main>
<h1>{safe_title}</h1>
<p>This page has moved to <a href="{safe_destination}">{safe_destination}</a>.</p>
<script>location.replace({destination!r});</script>
</main></body></html>
'''


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    stale = []
    for path, (title, target) in HUBS.items():
        actual = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
        safe_target = html.escape(f"{SITE}{target}", quote=True)
        current = (
            "<!-- redirect stub -->" in actual
            and '<meta name="robots" content="noindex, follow">' in actual
            and f'<link rel="canonical" href="{safe_target}">' in actual
            and f'<meta http-equiv="refresh" content="0; url={target}">' in actual
        )
        if not current:
            stale.append(path)
            if not args.check:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(redirect(title, target), encoding="utf-8")
    for slug, title, destination in retired_pages():
        path = ROOT / "projects" / slug / "index.html"
        actual = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
        refresh = f'content="0; url={html.escape(destination, quote=True)}"'
        if RETIRED_MARKER in actual and refresh in actual:
            continue
        stale.append(path)
        if not args.check:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(retired(slug, title, destination), encoding="utf-8")
    if stale and args.check:
        print(
            "legacy hub redirects are stale:\n"
            + "\n".join(str(p.relative_to(ROOT)) for p in stale),
            file=sys.stderr,
        )
        return 1
    action = "need updating" if args.check else "updated"
    print(f"{len(stale)} legacy hub redirect(s) {action}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
