#!/usr/bin/env python3
"""Pull arXiv papers by Eric Spencer into content/arxiv.json and arxiv.xml (RSS 2.0).

The site's News section and /news/ page read content/arxiv.json; arxiv.xml is
served at /arxiv.xml so a feed reader can subscribe to the same list.
"""
import json
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
OUT_JSON = ROOT / "content" / "arxiv.json"
OUT_XML = ROOT / "arxiv.xml"
QUERY = 'au:"Eric Spencer"'
SITE = "https://ericspencer.us"
ATOM = "{http://www.w3.org/2005/Atom}"


def fetch():
    params = urllib.parse.urlencode({
        "search_query": QUERY,
        "sortBy": "submittedDate",
        "sortOrder": "descending",
        "max_results": 50,
    })
    req = urllib.request.Request(
        "https://export.arxiv.org/api/query?" + params,
        headers={"User-Agent": "ericspencer-site-feed/1.0"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def base_id(arxiv_id):
    return re.sub(r"v\d+$", "", arxiv_id.rsplit("/", 1)[-1])


def parse(feed_bytes):
    root = ET.fromstring(feed_bytes)
    entries = []
    for e in root.findall(ATOM + "entry"):
        full_id = e.find(ATOM + "id").text.strip()
        entries.append({
            "id": base_id(full_id),
            "date": e.find(ATOM + "published").text[:10],
            "published": e.find(ATOM + "published").text.strip(),
            "title": " ".join(e.find(ATOM + "title").text.split()),
            "authors": [a.find(ATOM + "name").text.strip() for a in e.findall(ATOM + "author")],
            "url": "https://arxiv.org/abs/" + base_id(full_id),
        })
    return entries


def write_rss(entries):
    items = []
    for it in entries:
        pub = datetime.fromisoformat(it["published"].replace("Z", "+00:00"))
        if pub.tzinfo is None:
            pub = pub.replace(tzinfo=timezone.utc)
        items.append(
            "<item>"
            f"<title>{escape(it['title'])}</title>"
            f"<link>{escape(it['url'])}</link>"
            f"<guid isPermaLink=\"true\">{escape(it['url'])}</guid>"
            f"<pubDate>{format_datetime(pub)}</pubDate>"
            f"<description>{escape(', '.join(it['authors']))}</description>"
            "</item>"
        )
    OUT_XML.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0"><channel>'
        "<title>arXiv · Eric Spencer</title>"
        f"<link>{SITE}/news/</link>"
        "<description>arXiv papers by Eric Spencer</description>"
        f'<atom:link xmlns:atom="http://www.w3.org/2005/Atom" href="{SITE}/arxiv.xml" rel="self" type="application/rss+xml"/>'
        + "".join(items)
        + "</channel></rss>\n",
        encoding="utf-8",
    )


def main():
    entries = parse(fetch())
    if not entries:
        sys.exit("arXiv returned no entries; keeping existing files")
    body = json.dumps(entries, indent=2, ensure_ascii=False) + "\n"
    OUT_JSON.write_text(body, encoding="utf-8")
    write_rss(entries)
    print(f"{len(entries)} arXiv entries")


if __name__ == "__main__":
    main()
