#!/usr/bin/env python3
"""Head hygiene that every published page needs and no generator owns.

Applied to every page that is not an archive:

  favicon       Google draws the site's icon next to its result. Without a
                <link rel="icon"> and a file behind it there is a blank square.
  robots        The default snippet and image-preview limits are conservative;
                max-image-preview:large is what turns the link card into a
                readable preview in search.
  schema image  The Person/Article `image` used to point at
                /ericspencer-site-backup/, a path this repo does not build.
                Each page is pointed at its own link-preview card instead.
  author        Project pages name Eric Spencer as author. Tying that to the
                homepage's Person @id tells Google it is one person, and a
                breadcrumb places the page under /projects/.

Idempotent: run it after the generators and after apply_og_tags.py.

    python3 scripts/seo_tags.py
    python3 scripts/seo_tags.py --check   # report, change nothing
"""

import argparse
import html
import json
import re
import sys
from pathlib import Path

from build_og_images import SITE, published_pages

ROOT = Path(__file__).resolve().parent.parent
DEAD_IMAGE = f"{SITE}/ericspencer-site-backup/images/avatar.jpeg"
FALLBACK_IMAGE = f"{SITE}/assets/og/home.jpg"
PERSON = f"{SITE}/#eric"
JSON_LD = re.compile(r'<script type="application/ld\+json">\s*(.*?)\s*</script>', re.S)

ICONS = (
    '<link rel="icon" href="/favicon.svg" type="image/svg+xml">\n'
    '<link rel="icon" href="/favicon.ico" sizes="32x32">\n'
    '<link rel="apple-touch-icon" href="/apple-touch-icon.png">\n'
    '<meta name="theme-color" content="#faf7f2">\n'
)
ICON_MARKER = 'rel="icon" href="/favicon.svg"'

ROBOTS = '<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">'
REFERRER = '<meta name="referrer" content="strict-origin-when-cross-origin">'
# GitHub Pages cannot set HTTP response headers. This document policy still
# limits code, styles, and network requests in browsers; a header-capable edge
# can add transport-level controls such as HSTS separately.
CSP = (
    '<meta http-equiv="Content-Security-Policy" content="default-src \'self\'; '
    "script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval' https://esm.run https://www.googletagmanager.com; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
    "font-src 'self' https://fonts.gstatic.com; img-src 'self' data: https:; "
    "connect-src 'self' https://api.github.com https://huggingface.co "
    "https://www.googletagmanager.com https://*.google-analytics.com https://*.google.com; "
    "object-src 'self'; base-uri 'self'; form-action 'self'\">"
)
KEYWORDS = re.compile(
    r'^[ \t]*<meta\s+name=["\']keywords["\'][^>]*>\n?', re.IGNORECASE | re.MULTILINE
)


def og_image(head):
    m = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', head)
    return m.group(1) if m else None


def meta_value(head, key):
    m = re.search(
        rf'<meta[^>]+(?:property|name)="{re.escape(key)}"[^>]+content="([^"]*)"',
        head,
        re.IGNORECASE,
    )
    return html.unescape(m.group(1)) if m else None


def canonical_url(head):
    m = re.search(r'<link rel="canonical" href="([^"]+)"', head, re.IGNORECASE)
    return m.group(1) if m else None


def first_title(head):
    m = re.search(r"<title>(.*?)</title>", head, re.IGNORECASE | re.DOTALL)
    return html.unescape(re.sub(r"\s+", " ", m.group(1)).strip()) if m else None


def fallback_schema(head):
    """Add a valid generic WebPage object when a page has no schema of its own."""
    if 'type="application/ld+json"' in head.lower():
        return ""

    title = meta_value(head, "og:title") or first_title(head)
    description = meta_value(head, "og:description") or meta_value(head, "description")
    canonical = canonical_url(head)
    if not title or not canonical:
        return ""

    data = {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": title,
        "url": canonical,
        "isPartOf": {
            "@type": "WebSite",
            "@id": f"{SITE}/#site",
            "name": "Eric Spencer",
            "url": f"{SITE}/",
        },
        "author": {"@type": "Person", "@id": PERSON, "name": "Eric Spencer", "url": f"{SITE}/"},
        "inLanguage": "en-US",
    }
    if description:
        data["description"] = description
    image = og_image(head)
    if image:
        data["image"] = image

    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return f'<script type="application/ld+json">\n{payload}\n</script>\n'


def link_article(match):
    """Point a project Article at the homepage's Person and add breadcrumbs."""
    try:
        data = json.loads(match.group(1))
    except json.JSONDecodeError:
        return match.group(0)  # check_site.py reports invalid JSON-LD
    if not isinstance(data, dict) or data.get("@type") != "Article":
        return match.group(0)
    person = {"@type": "Person", "@id": PERSON, "name": "Eric Spencer", "url": f"{SITE}/"}
    context = data.pop("@context")
    data["author"] = data["publisher"] = person
    crumbs = {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Eric Spencer", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": "Projects", "item": f"{SITE}/projects/"},
            {"@type": "ListItem", "position": 3, "name": data["headline"]},
        ],
    }
    payload = json.dumps(
        {"@context": context, "@graph": [data, crumbs]},
        ensure_ascii=False, separators=(",", ":"),
    )
    return f'<script type="application/ld+json">\n{payload}\n</script>'


def apply(path, write=True):
    text = path.read_text(encoding="utf-8", errors="replace")
    head, sep, body = text.partition("</head>")
    if not sep:
        return "no-head"
    original = text

    # Meta keywords have no search value and often preserve stale, repetitive
    # labels from the old site. Remove them at the same post-build boundary
    # that owns the rest of the page-wide SEO hygiene.
    head = KEYWORDS.sub("", head)

    # The structured-data image should be the page's own card when it has one.
    if DEAD_IMAGE in head:
        head = head.replace(DEAD_IMAGE, og_image(head) or FALLBACK_IMAGE)

    if ICON_MARKER not in head:
        anchor = re.search(r'^[ \t]*<link rel="canonical"[^>]*>\n', head, re.M)
        if anchor:
            at = anchor.end()
            head = head[:at] + ICONS + head[at:]
        else:
            m = re.search(r"</title>\n", head)
            at = m.end() if m else len(head)
            head = head[:at] + ICONS + head[at:]

    # Only widen the previews on pages that already opt into indexing. A page
    # carrying noindex is meant to stay out, and this must not undo that.
    head = re.sub(
        r'<meta name="robots" content="index,\s*follow">', ROBOTS, head
    )
    if 'name="robots"' not in head:
        anchor = re.search(r'^[ \t]*<meta name="description"[^>]*>\n', head, re.M)
        at = anchor.end() if anchor else len(head)
        head = head[:at] + ROBOTS + "\n" + head[at:]

    if 'name="referrer"' not in head:
        head += "\n" + REFERRER
    # Replace prior generated policies too. In particular, `object-src 'none'`
    # broke the embedded CV PDFs, and WebLLM needs WebAssembly compilation.
    head = re.sub(
        r'<meta http-equiv="Content-Security-Policy" content="[^"]*">', CSP, head
    )
    if 'http-equiv="Content-Security-Policy"' not in head:
        head += "\n" + CSP

    head = JSON_LD.sub(link_article, head)

    schema = fallback_schema(head)
    if schema:
        anchor = re.search(
            r'^[ \t]*<meta[^>]+property="og:url"[^>]*>\n',
            head,
            re.IGNORECASE | re.MULTILINE,
        )
        if not anchor:
            anchor = re.search(
                r'^[ \t]*<link rel="canonical"[^>]*>\n',
                head,
                re.IGNORECASE | re.MULTILINE,
            )
        if anchor:
            at = anchor.end()
            head = head[:at] + schema + head[at:]
        else:
            head += "\n" + schema

    updated = head + sep + body
    if updated == original:
        return "same"
    if not write:
        return "would-write"
    path.write_text(updated, encoding="utf-8")
    return "wrote"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    counts = {}
    for pages in published_pages().values():
        for path in pages:
            result = apply(path, write=not args.check)
            counts[result] = counts.get(result, 0) + 1
    print(", ".join(f"{v} {k}" for k, v in sorted(counts.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
