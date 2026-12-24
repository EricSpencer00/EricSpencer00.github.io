#!/usr/bin/env python3
"""
build.py — reads content/*.txt and content/blog/*.md, writes index.html.
Run by GitHub Actions on every push; do not edit index.html directly.
"""

from pathlib import Path
import html as htmllib
import json
import re

from build_blog import load_posts
from apply_portfolio_theme import FONT_STYLESHEET

ROOT = Path(__file__).parent.parent
CONTENT = ROOT / "content"

# ── helpers ──────────────────────────────────────────────────────────────────

def lines(filename):
    """Yield non-empty, non-comment lines from a content .txt file."""
    path = CONTENT / filename
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            yield line

def parse(line, n):
    """Split a pipe-delimited line into exactly n fields (padding with '')."""
    parts = line.split("|", n - 1)
    return parts + [""] * (n - len(parts))


def project_link_map():
    """Resolve legacy homepage URLs returned by the GitHub API without a redirect."""
    routes = {}
    for line in lines("project-pages.txt"):
        canonical, aliases, _ = parse(line, 3)
        for alias in aliases.split(","):
            if alias:
                routes["/" + alias.lstrip("/")] = canonical
    return routes

# ── section builders ──────────────────────────────────────────────────────────

def arxiv_entries(listed_urls):
    """arXiv papers from content/arxiv.json (scripts/arxiv_feed.py), minus any already in news.txt."""
    path = CONTENT / "arxiv.json"
    if not path.exists():
        return []
    listed = {re.sub(r"v\d+$", "", u.rstrip("/").rsplit("/", 1)[-1]) for u in listed_urls if "arxiv.org" in u}
    out = []
    for paper in json.loads(path.read_text(encoding="utf-8")):
        if paper["id"] in listed:
            continue
        out.append({
            "date": paper["date"],
            "html": f"<b>{htmllib.escape(paper['title'])}</b>",
            "url": paper["url"],
            "label": "[paper]",
        })
    return out


HOME_NEWS_LIMIT = 5


def build_news():
    news = [parse(line, 4) for line in lines("news.txt")]
    entries = [{"date": d, "html": t, "url": u, "label": l} for d, t, u, l in news]
    entries += arxiv_entries([u for _, _, u, _ in news])
    entries.sort(key=lambda entry: entry["date"], reverse=True)
    rows = []
    for entry in entries[:HOME_NEWS_LIMIT]:
        url, label = entry["url"], entry["label"] or "[link]"
        pill = f' <a href="{htmllib.escape(url, quote=True)}" target="_blank" rel="noopener" class="pill">{label}</a>' if url else ""
        rows.append(f'<div class="news"><span class="d">{entry["date"]}</span><span class="t">{entry["html"]}{pill}</span></div>')
    rows.append('<p class="small"><a href="/news/">see all news</a></p>')
    return "\n".join(rows)


def news_history():
    history = json.loads((CONTENT / "news-history.json").read_text(encoding="utf-8"))
    entries = []
    news = [parse(line, 4) for line in lines("news.txt")]
    for date, text, url, label in news:
        entry = {"date": date, "html": text, "url": url}
        entry.update(history["updates"].get(url, {}))
        entries.append(entry)
    entries.extend(history["entries"])
    entries.extend({"date": e["date"], "html": e["html"], "url": e["url"]} for e in arxiv_entries([u for _, _, u, _ in news]))
    return sorted(entries, key=lambda entry: entry["date"])


def news_attachment(attachment):
    escape = htmllib.escape
    image = attachment["image"]
    if not (ROOT / image.lstrip("/")).is_file():
        raise ValueError(f"Missing news preview: {image}")
    return (
        f'<a class="news-attachment" href="{escape(attachment["url"], quote=True)}" '
        f'target="_blank" rel="noopener" aria-label="Open {escape(attachment["title"], quote=True)} PDF">'
        f'<img src="{escape(image, quote=True)}" '
        f'alt="First-page preview of {escape(attachment["title"], quote=True)}" '
        f'width="{int(attachment["width"])}" height="{int(attachment["height"])}" '
        'loading="lazy" decoding="async">'
        f'<span class="attachment-caption">{escape(Path(image).stem)}.pdf</span></a>'
    )


def build_news_page():
    rows = []
    for entry in news_history():
        date, text, url = entry["date"], entry["html"], entry["url"]
        visible_url = "https://ericspencer.us" + url if url.startswith("/") else url
        link = (f'<br><a href="{htmllib.escape(url, quote=True)}" target="_blank" '
                f'rel="noopener">{htmllib.escape(visible_url)}</a>') if url else ""
        attachment = news_attachment(entry["attachment"]) if entry.get("attachment") else ""
        rows.append(
            f'<div class="messages-title"><time datetime="{htmllib.escape(date)}">{htmllib.escape(date)}</time></div>'
            '<div class="message message-received message-tail"><div class="message-content">'
            f'{attachment}<div class="message-bubble"><div class="message-text">{text}{link}'
            '</div></div></div></div>'
        )
    return '''<!doctype html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>News · Eric Spencer</title>
<script src="/assets/js/news-scroll.js" defer></script>
<meta name="description" content="Research, papers, and project updates from Eric Spencer.">
<meta name="robots" content="index, follow">
<link rel="canonical" href="https://ericspencer.us/news/">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/assets/vendor/framework7/messages.css">
<link rel="stylesheet" href="/assets/css/void-news.css">
<link rel="stylesheet" href="/assets/css/portfolio.css?v=20260922">
''' + FONT_STYLESHEET + '''
</head><body class="news-surface">
<div class="wrap">
<p class="name-hero">Eric Spencer</p>
<p class="sub">news</p>
<nav class="top" aria-label="Primary"><a href="/">index</a> &middot; <a href="/research/">publications</a> &middot; <a href="/blog/">blog</a> &middot; <a href="/projects/">projects</a> &middot; <a href="/cv/">cv</a></nav>
<hr>
<main class="news-page">
<h1 class="page-title">News</h1>
<a class="news-back" href="/#news">← back to index</a>
<section class="void-board ios" aria-label="News"><div class="messages">
''' + "\n".join(rows) + '\n</div></section></main>\n<footer>© 2026 <a href="/">Eric Spencer</a> · Chicago, IL · <a href="mailto:eric@ericspencer.us">eric@ericspencer.us</a></footer>\n</div></body></html>\n'

def build_about():
    text = (CONTENT / "about.txt").read_text(encoding="utf-8")
    paras = [p.strip() for p in text.split("\n\n") if p.strip() and not p.strip().startswith("#")]
    return "\n".join(f'<p class="lead">{p}</p>' if i == 0 else f"<p>{p}</p>" for i, p in enumerate(paras))

def build_selected():
    rows = []
    for line in lines("homepage-selected.txt"):
        name, url, desc = parse(line, 3)
        rows.append(f'<div class="proj"><a class="nm" href="{url}">{name}</a><span class="dt"></span><span class="ds">{desc}</span></div>')
    visible = "\n".join(rows[:3])
    rest = "\n".join(rows[3:])
    if not rest:
        return visible
    count = len(rows) - 3
    return (
        f'{visible}\n'
        f'<div class="gh-rest" id="selected-rest" hidden>\n{rest}\n</div>\n'
        f'<button class="gh-more" type="button" aria-expanded="false" '
        f'aria-controls="selected-rest" data-count="{count}">Show {count} more</button>'
    )

def build_blog():
    """The whole Blog section, or nothing at all when nothing is published.

    An empty section advertised a blog and then showed "No posts yet.", so the
    heading and the "all posts" link are part of what gets gated, not just the
    list. Publishing any post in content/blog/ brings the section back.
    """
    posts = load_posts()
    if not posts:
        return ""
    rows = []
    for post in posts:
        rows.append(
            f'<div class="post-row">'
            f'<span class="post-d">{post.date}</span>'
            f'<div class="post-body">'
            f'<div class="post-title"><a href="/blog/{post.slug}/">{htmllib.escape(post.title)}</a></div>'
            f'<p class="post-desc">{htmllib.escape(post.description)}</p>'
            f'</div></div>'
        )
    return (
        '<h2 id="blog">Blog</h2>\n'
        + "\n".join(rows)
        + '\n<p class="small" style="margin-top:6px"><a href="/blog/">&rarr; all posts</a></p>'
    )

def build_experience():
    rows = []
    for line in lines("experience.txt"):
        role, org, org_url, start, end, logo, note = parse(line, 7)
        end_str = "present" if end.lower() == "present" else end
        date_str = f"{start} &mdash; {end_str}"
        if logo:
            logo_html = (
                f'<div class="cv-logo">'
                f'<img src="/assets/logos/{logo}" alt="{htmllib.escape(org)}" '
                f'width="36" height="36" loading="lazy" decoding="async" '
                f'style="border-radius:6px;object-fit:contain;background:#faf7f2{";transform:scale(.84);transform-origin:50% 100%" if logo.startswith("hornesci.svg") else ""}">'
                f'</div>'
            )
        else:
            words = org.split()
            if len(words) > 1:
                initials = "".join(w[0] for w in words[:2]).upper()
            else:
                # Single-word orgs used to render one lonely letter. Prefer the
                # word's own capitals ("HorneSci" -> "HS"), else its first two.
                caps = [c for c in words[0] if c.isupper()]
                initials = ("".join(caps[:2]) if len(caps) > 1 else words[0][:2]).upper()
            logo_html = (
                f'<div class="cv-logo">'
                f'<svg width="36" height="36" viewBox="0 0 36 36"><rect width="36" height="36" rx="6" fill="#ddd"/>'
                f'<text x="18" y="24" font-family="Plus Jakarta Sans,sans-serif" font-size="11" font-weight="700" fill="#555" text-anchor="middle">{initials}</text></svg>'
                f'</div>'
            )
        org_link = f'<a href="{org_url}" target="_blank" rel="noopener">{org}</a>' if org_url else org
        note_html = f'<div class="cv-note">{note}</div>' if note else ""
        rows.append(
            f'<div class="cv-row">'
            f'{logo_html}'
            f'<div class="cv-body">'
            f'<div class="cv-role">{role}</div>'
            f'<div class="cv-org">{org_link}</div>'
            f'<div class="cv-when">{date_str}</div>'
            f'{note_html}'
            f'</div></div>'
        )
    return "\n".join(rows)

# ── full page template ────────────────────────────────────────────────────────

def build_page(news, about, selected, blog, experience):
    return f"""<!doctype html><html lang="en"><head>
<meta charset="utf-8">
<meta http-equiv="X-UA-Compatible" content="IE=edge">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Eric Spencer — Formal Methods &amp; LLM Researcher, Chicago</title>
<meta name="description" content="Founding engineer at HorneSci, formal methods researcher at Loyola (AI4FM), and incoming UIUC MCS student. ChatTLA+ models and TLA+ spec generation.">
<meta name="author" content="Eric Spencer">
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
<link rel="canonical" href="https://ericspencer.us/">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon.ico" sizes="32x32">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta name="theme-color" content="#faf7f2">
<meta property="og:type" content="profile">
<meta property="og:title" content="Eric Spencer — Formal Methods &amp; LLM Researcher, Chicago">
<meta property="og:description" content="Founding engineer at HorneSci and formal methods researcher at Loyola University Chicago (AI4FM).">
<meta property="og:url" content="https://ericspencer.us/">
<meta property="og:site_name" content="Eric Spencer">
<meta property="og:image" content="https://ericspencer.us/assets/og/home.jpg">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Eric Spencer &mdash; ericspencer.us">
<meta property="og:locale" content="en_US">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="Eric Spencer — Formal Methods &amp; LLM Researcher, Chicago">
<meta name="twitter:description" content="Founding engineer at HorneSci and formal methods researcher at Loyola University Chicago (AI4FM).">
<meta name="twitter:image" content="https://ericspencer.us/assets/og/home.jpg">
<script type="application/ld+json">
{{"@context":"https://schema.org","@graph":[
{{"@type":"WebSite","@id":"https://ericspencer.us/#site","url":"https://ericspencer.us/","name":"Eric Spencer","inLanguage":"en-US","publisher":{{"@id":"https://ericspencer.us/#eric"}}}},
{{"@type":"ProfilePage","@id":"https://ericspencer.us/#page","url":"https://ericspencer.us/","name":"Eric Spencer — Formal Methods & LLM Researcher, Chicago","isPartOf":{{"@id":"https://ericspencer.us/#site"}},"primaryImageOfPage":{{"@id":"https://ericspencer.us/#pfp"}},"mainEntity":{{"@id":"https://ericspencer.us/#eric"}}}},
{{"@type":"ImageObject","@id":"https://ericspencer.us/#pfp","url":"https://ericspencer.us/assets/img/eric-spencer.jpg","contentUrl":"https://ericspencer.us/assets/img/eric-spencer.jpg","width":352,"height":352,"caption":"Eric Spencer"}},
{{"@type":"Person","@id":"https://ericspencer.us/#eric","name":"Eric Spencer","alternateName":"EricSpencer00","url":"https://ericspencer.us/","image":{{"@id":"https://ericspencer.us/#pfp"}},"sameAs":["https://github.com/EricSpencer00","https://huggingface.co/EricSpencer00","https://www.linkedin.com/in/ericspencer00/","https://dblp.org/pid/439/8284.html","https://scholar.google.com/citations?user=-7jEJJYAAAAJ","https://orcid.org/0009-0003-2592-8075"],"owns":[{{"@id":"https://sideswing.tech/#app"}},{{"@id":"https://picai.us/#app"}},{{"@id":"https://vocal.best/#app"}},{{"@id":"https://stemacle.com/#app"}},{{"@id":"https://stockgenie.app/#app"}},{{"@id":"https://ipaidforthisshirt.com/#site"}},{{"@id":"https://famousmoji.com/#site"}}],"jobTitle":["Founding Engineer","Formal Methods Researcher"],"alumniOf":{{"@type":"CollegeOrUniversity","name":"Loyola University Chicago","url":"https://luc.edu"}},"knowsAbout":["Formal methods","TLA+","Large language models","Model checking","Systems programming","Compilers"],"affiliation":{{"@type":"CollegeOrUniversity","name":"Loyola University Chicago","url":"https://luc.edu"}},"worksFor":[{{"@type":"Organization","name":"HorneSci","url":"https://hornesci.com"}},{{"@type":"Organization","name":"FROM AMERICA LLC","url":"https://fromamerica-llc.com"}}],"address":{{"@type":"PostalAddress","addressLocality":"Chicago","addressRegion":"IL","addressCountry":"US"}}}},
{{"@type":"MobileApplication","@id":"https://sideswing.tech/#app","name":"SideSwing","url":"https://sideswing.tech/","applicationCategory":"GameApplication","operatingSystem":"iOS","author":{{"@id":"https://ericspencer.us/#eric"}}}},
{{"@type":"WebApplication","@id":"https://picai.us/#app","name":"Picaius","url":"https://picai.us/","applicationCategory":"MultimediaApplication","operatingSystem":"Web, iOS","author":{{"@id":"https://ericspencer.us/#eric"}}}},
{{"@type":"MobileApplication","@id":"https://vocal.best/#app","name":"VoCal","url":"https://vocal.best/","applicationCategory":"HealthApplication","operatingSystem":"iOS","author":{{"@id":"https://ericspencer.us/#eric"}}}},
{{"@type":"SoftwareApplication","@id":"https://stemacle.com/#app","name":"Stemacle","url":"https://stemacle.com/","applicationCategory":"MultimediaApplication","operatingSystem":"macOS, Web","author":{{"@id":"https://ericspencer.us/#eric"}}}},
{{"@type":"MobileApplication","@id":"https://stockgenie.app/#app","name":"StockGenie","url":"https://stockgenie.app/","applicationCategory":"FinanceApplication","operatingSystem":"iOS","author":{{"@id":"https://ericspencer.us/#eric"}}}},
{{"@type":"WebSite","@id":"https://ipaidforthisshirt.com/#site","name":"I Paid For This Shirt","url":"https://ipaidforthisshirt.com/","author":{{"@id":"https://ericspencer.us/#eric"}}}},
{{"@type":"WebSite","@id":"https://famousmoji.com/#site","name":"Famous Moji","url":"https://famousmoji.com/","author":{{"@id":"https://ericspencer.us/#eric"}}}}
]}}
</script>
{FONT_STYLESHEET}
<style>
:root{{--paper:#faf7f2;--ink:#080401;--accent:#5f000b;--dim:#6d6863;--rule:#d6d4d1}}
/* A custom property holds any value, so a hex fallback in the same block is
   overwritten, not skipped. @supports is what keeps oklch off browsers that
   cannot read it: Chrome <=110, Safari <=15.3, Firefox <=112. */
@supports (color:oklch(0 0 0)){{:root{{--paper:oklch(0.978 0.006 80);--ink:oklch(0.11 0.015 60);--accent:oklch(0.30 0.13 22);--dim:oklch(0.52 0.01 70);--rule:oklch(0.87 0.005 80)}}}}
*{{box-sizing:border-box}}html{{scroll-behavior:smooth}}
body{{margin:0;background:var(--paper);color:var(--ink);font-family:"Plus Jakarta Sans",-apple-system,BlinkMacSystemFont,sans-serif;font-size:16px;line-height:1.7;-webkit-font-smoothing:antialiased;-moz-osx-font-smoothing:grayscale}}
.wrap{{max-width:720px;margin:0 auto;padding:56px 24px 100px}}
.name-hero{{font-size:clamp(34px,5.5vw,52px);font-weight:700;letter-spacing:-0.025em;line-height:1.05;margin:0 0 10px}}
nav.top{{font-family:"Plus Jakarta Sans",sans-serif;font-size:14px;font-weight:500;color:var(--dim);margin:16px 0 0}}
nav.top a{{color:inherit;text-decoration:none;border:0;padding:0 2px}}
nav.top a:hover{{color:var(--ink)}}
nav.top a.active{{color:var(--accent);font-weight:600}}
hr{{border:0;border-top:1px solid var(--rule);margin:28px 0}}
a{{color:var(--accent);text-decoration:none;border:0}}
a:hover{{text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:3px}}
a:focus-visible,button:focus-visible{{outline:2px solid var(--accent);outline-offset:3px}}
p a,.news .t a,.cv-note a,.cv-org a{{text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:3px}}
.skip-link{{position:absolute;left:18px;top:12px;z-index:10;padding:8px 12px;background:var(--paper);transform:translateY(-200%)}}
.skip-link:focus{{transform:translateY(0)}}
code,kbd,.mono,pre{{font-family:"IBM Plex Mono",ui-monospace,monospace}}
h2{{font-family:"Plus Jakarta Sans",sans-serif;font-size:12px;font-weight:600;text-transform:uppercase;letter-spacing:0.07em;color:var(--dim);margin:48px 0 14px;scroll-margin-top:20px}}
h2 .pill{{font-family:"IBM Plex Mono",monospace;font-size:10px;text-transform:none;letter-spacing:0;font-weight:400;vertical-align:middle;margin-left:6px}}
h3{{font-size:18px;font-weight:600;letter-spacing:-0.01em;margin:20px 0 4px}}
p{{margin:12px 0}}
.bio{{display:flex;gap:20px;align-items:flex-start;margin:20px 0 0}}
.bio img{{flex:0 0 120px;width:120px;height:120px;border-radius:6px}}
.bio p:first-child{{margin-top:0}}
.lead{{font-size:17px;line-height:1.65;letter-spacing:-0.01em}}
.proj{{font-family:"Plus Jakarta Sans",sans-serif;font-size:14px;line-height:1.8;display:flex;gap:10px;align-items:baseline;padding:2px 0;white-space:nowrap;overflow:hidden}}
.proj a.nm{{flex:0 0 auto;font-weight:600;color:var(--ink);border:0}}
.proj a.nm:hover{{color:var(--accent);text-decoration:none}}
.proj .dt{{flex:1;border-bottom:1px dotted var(--rule);transform:translateY(-3px);min-width:14px}}
.proj .ds{{flex:0 1 auto;color:var(--dim);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:13px}}
.news{{font-family:"Plus Jakarta Sans",sans-serif;font-size:14px;display:flex;gap:16px;align-items:baseline;padding:4px 0}}
.news .d{{flex:0 0 88px;font-family:"IBM Plex Mono",monospace;font-size:12px;color:var(--dim);font-variant-numeric:tabular-nums}}
.news .t{{flex:1;font-size:15px;color:var(--ink)}}
.pill{{font-family:"IBM Plex Mono",monospace;font-size:11px;color:var(--dim)}}
.linkrow{{font-family:"Plus Jakarta Sans",sans-serif;font-size:14px;font-weight:500;margin:12px 0 0}}
.linkrow a{{margin-right:6px;color:var(--dim);border:0}}
.linkrow a:hover{{color:var(--ink);text-decoration:none}}
.socials{{display:flex;flex-wrap:wrap;gap:10px 20px;margin:28px 0 0;font-family:"Plus Jakarta Sans",sans-serif;font-size:14px;font-weight:500}}
.socials a{{display:inline-flex;align-items:center;gap:8px;color:var(--ink);border:0}}
.socials a:hover{{color:var(--accent);text-decoration:none}}
.socials .ic{{flex:0 0 28px;width:28px;height:28px;border-radius:6px;background:#ebe8e3;background:oklch(0.93 0.005 80);display:grid;place-items:center}}
.socials svg{{width:16px;height:16px;fill:var(--dim)}}
.socials a:hover svg{{fill:var(--accent)}}
.socials img{{width:16px;height:16px;filter:grayscale(1)}}
.ml span:nth-child(2),.ml span:nth-child(4){{color:var(--dim)}}
.post-row{{display:flex;gap:20px;align-items:baseline;padding:10px 0;border-bottom:1px solid var(--rule)}}
.post-row:last-child{{border-bottom:0}}
.post-d{{flex:0 0 88px;font-family:"IBM Plex Mono",monospace;font-size:12px;color:var(--dim);font-variant-numeric:tabular-nums}}
.post-body{{flex:1}}
.post-title{{font-size:16px;font-weight:600;letter-spacing:-0.01em;margin:0 0 2px}}
.post-title a{{color:var(--ink);border:0}}
.post-title a:hover{{color:var(--accent);text-decoration:none}}
.post-desc{{font-size:14px;color:var(--dim);margin:0}}
.dim-note{{font-size:14px;color:var(--dim);font-style:italic}}
.cv-row{{display:flex;gap:14px;align-items:flex-start;margin:14px 0}}
.cv-logo{{flex:0 0 36px}}
.cv-body{{flex:1}}
.cv-role{{font-size:15px;font-weight:600;letter-spacing:-0.01em;margin:0 0 2px}}
.cv-org{{font-size:14px;color:var(--ink)}}
.cv-when{{font-family:"IBM Plex Mono",monospace;font-size:12px;color:var(--dim);margin:2px 0 0}}
.cv-note{{font-size:14px;color:var(--dim);margin:3px 0 0}}
.small{{font-size:13px;color:var(--dim)}}
code{{background:#edebe7;background:oklch(0.94 0.005 80);padding:1px 5px;border-radius:4px;font-size:13px}}
.tag{{display:inline-block;font-family:"IBM Plex Mono",monospace;font-size:10px;border:1px solid var(--rule);border-radius:3px;padding:0 5px;color:var(--dim);background:transparent;margin-left:4px}}
footer{{margin-top:60px;border-top:1px solid var(--rule);padding-top:16px;font-family:"Plus Jakarta Sans",sans-serif;font-size:13px;color:var(--dim);display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px}}
/* GitHub repos dynamic section */
#gh-repos .gh-cat{{margin:48px 0 0}}
#gh-repos .gh-cat h2{{margin-bottom:14px}}
#gh-repos .repo-row{{font-family:"Plus Jakarta Sans",sans-serif;font-size:14px;line-height:1.8;display:flex;gap:10px;align-items:baseline;padding:2px 0;white-space:nowrap;overflow:hidden}}
#gh-repos .repo-row a{{flex:0 0 auto;font-weight:600;color:var(--ink);border:0;text-decoration:none}}
#gh-repos .repo-row a:hover{{color:var(--accent)}}
#gh-repos .repo-row .dt{{flex:1;border-bottom:1px dotted var(--rule);transform:translateY(-3px);min-width:14px}}
#gh-repos .repo-row .ds{{flex:0 1 auto;color:var(--dim);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:13px}}
#gh-repos .repo-row .stars{{flex:0 0 auto;font-family:"IBM Plex Mono",monospace;font-size:12px;color:var(--dim)}}
#gh-repos .loading{{font-size:14px;color:var(--dim);font-style:italic;margin:8px 0}}
/* Hugging Face section reuses the repo-row layout */
#hf-list .gh-cat{{margin:48px 0 0}}
#hf-list .gh-cat h2{{margin-bottom:14px}}
#hf-list .repo-row{{font-family:"Plus Jakarta Sans",sans-serif;font-size:14px;line-height:1.8;display:flex;gap:10px;align-items:baseline;padding:2px 0;white-space:nowrap;overflow:hidden}}
#hf-list .repo-row a{{flex:0 0 auto;font-weight:600;color:var(--ink);border:0;text-decoration:none}}
#hf-list .repo-row a:hover{{color:var(--accent)}}
#hf-list .repo-row .dt{{flex:1;border-bottom:1px dotted var(--rule);transform:translateY(-3px);min-width:14px}}
#hf-list .repo-row .ds{{flex:0 1 auto;color:var(--dim);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:13px}}
#hf-list .repo-row .stars{{flex:0 0 auto;font-family:"IBM Plex Mono",monospace;font-size:12px;color:var(--dim)}}
#hf-list .loading{{font-size:14px;color:var(--dim);font-style:italic;margin:8px 0}}
/* "Show more" disclosure: rows past the third are hidden until asked for */
.gh-rest[hidden]{{display:none}}
.gh-more{{font-family:"Plus Jakarta Sans",sans-serif;font-size:13px;color:var(--dim);background:none;border:0;border-bottom:1px dotted var(--rule);padding:2px 0;margin-top:6px;cursor:pointer}}
.gh-more:hover{{color:var(--accent);border-bottom-color:var(--accent)}}
.cat-note{{font-size:14px;color:var(--dim);margin:-4px 0 10px;font-variant-numeric:tabular-nums}}
.cat-note b{{color:var(--ink);font-weight:600}}
@media(max-width:560px){{.wrap{{padding:36px 18px 80px}}.bio{{display:block}}.bio img{{margin-bottom:12px}}.proj .dt,.proj .ds{{display:none}}.post-d{{display:none}}#gh-repos .repo-row .dt,#gh-repos .repo-row .ds{{display:none}}#hf-list .repo-row .dt,#hf-list .repo-row .ds{{display:none}}}}
/* Tap targets. A finger needs 24x24 (WCAG 2.2 2.5.8); the desktop rows and the
   [link] markers are about 18px and 14px tall. Grow the box, not the text: the
   links that sit on a line of their own get min-height, and the markers inside
   a sentence get a size bump as well. */
@media(max-width:560px){{
nav.top a,.linkrow a,a.pill,.cv-org a,.post-title a,.small a,footer a{{display:inline-block;min-width:24px;min-height:24px;line-height:24px;text-align:center}}
.proj a.nm,#gh-repos .repo-row a,#hf-list .repo-row a,.gh-more{{min-height:24px}}
.linkrow{{line-height:2}}
a.pill{{font-size:12px}}
.tag{{font-size:12px;padding:1px 6px}}
#gh-repos .repo-row,#hf-list .repo-row{{flex-wrap:wrap;white-space:normal;overflow:visible;gap:0 10px;padding:4px 0}}
#gh-repos .repo-row a,#hf-list .repo-row a{{max-width:100%;overflow-wrap:anywhere}}
#gh-repos .repo-row .stars,#hf-list .repo-row .stars{{max-width:100%;white-space:normal}}
}}
@media(prefers-reduced-motion:reduce){{html{{scroll-behavior:auto}}*,*::before,*::after{{animation-duration:0.001ms!important;animation-iteration-count:1!important;transition-duration:0.001ms!important}}}}
</style></head><body>
<a class="skip-link" href="#main">Skip to content</a>
<div class="wrap">
<header>
<h1 class="name-hero">Eric Spencer</h1>
<nav class="top" aria-label="Primary"><a href="/" class="active" aria-current="page">index</a> &nbsp;&middot;&nbsp; <a href="/research/">publications</a> &nbsp;&middot;&nbsp; <a href="/projects/">projects</a> &nbsp;&middot;&nbsp; <a href="/blog/">blog</a> &nbsp;&middot;&nbsp; <a href="/cv/">cv</a></nav>
<hr>
</header>
<main id="main" tabindex="-1">

<h2 id="news">News</h2>
{news}

<h2 id="about">About</h2>
<div class="socials">
<a href="https://github.com/EricSpencer00" target="_blank" rel="me noopener"><span class="ic"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12"/></svg></span>github</a>
<a href="https://www.linkedin.com/in/ericspencer00/" target="_blank" rel="me noopener"><span class="ic"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M20.45 20.45h-3.55v-5.57c0-1.33-.03-3.04-1.85-3.04-1.85 0-2.14 1.45-2.14 2.94v5.67H9.35V9h3.41v1.56h.05c.48-.9 1.64-1.85 3.37-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28zM5.34 7.43a2.06 2.06 0 1 1 0-4.13 2.06 2.06 0 0 1 0 4.13zM7.12 20.45H3.56V9h3.56v11.45zM22.22 0H1.77C.79 0 0 .77 0 1.73v20.54C0 23.23.79 24 1.77 24h20.45c.98 0 1.78-.77 1.78-1.73V1.73C24 .77 23.2 0 22.22 0z"/></svg></span>linkedin</a>
<a href="https://huggingface.co/EricSpencer00" target="_blank" rel="me noopener"><span class="ic"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12.025 1.13c-5.77 0-10.449 4.647-10.449 10.378 0 1.112.178 2.181.503 3.185.064-.222.203-.444.416-.577a.96.96 0 0 1 .524-.15c.293 0 .584.124.84.284.278.173.48.408.71.694.226.282.458.611.684.951v-.014c.017-.324.106-.622.264-.874s.403-.487.762-.543c.3-.047.596.06.787.203s.31.313.4.467c.15.257.212.468.233.542.01.026.653 1.552 1.657 2.54.616.605 1.01 1.223 1.082 1.912.055.537-.096 1.059-.38 1.572.637.121 1.294.187 1.967.187.657 0 1.298-.063 1.921-.178-.287-.517-.44-1.041-.384-1.581.07-.69.465-1.307 1.081-1.913 1.004-.987 1.647-2.513 1.657-2.539.021-.074.083-.285.233-.542.09-.154.208-.323.4-.467a1.08 1.08 0 0 1 .787-.203c.359.056.604.29.762.543s.247.55.265.874v.015c.225-.34.457-.67.683-.952.23-.286.432-.52.71-.694.257-.16.547-.284.84-.285a.97.97 0 0 1 .524.151c.228.143.373.388.43.625l.006.04a10.3 10.3 0 0 0 .534-3.273c0-5.731-4.678-10.378-10.449-10.378M8.327 6.583a1.5 1.5 0 0 1 .713.174 1.487 1.487 0 0 1 .617 2.013c-.183.343-.762-.214-1.102-.094-.38.134-.532.914-.917.71a1.487 1.487 0 0 1 .69-2.803m7.486 0a1.487 1.487 0 0 1 .689 2.803c-.385.204-.536-.576-.916-.71-.34-.12-.92.437-1.103.094a1.487 1.487 0 0 1 .617-2.013 1.5 1.5 0 0 1 .713-.174m-10.68 1.55a.96.96 0 1 1 0 1.921.96.96 0 0 1 0-1.92m13.838 0a.96.96 0 1 1 0 1.92.96.96 0 0 1 0-1.92M8.489 11.458c.588.01 1.965 1.157 3.572 1.164 1.607-.007 2.984-1.155 3.572-1.164.196-.003.305.12.305.454 0 .886-.424 2.328-1.563 3.202-.22-.756-1.396-1.366-1.63-1.32q-.011.001-.02.006l-.044.026-.01.008-.03.024q-.018.017-.035.036l-.032.04a1 1 0 0 0-.058.09l-.014.025q-.049.088-.11.19a1 1 0 0 1-.083.116 1.2 1.2 0 0 1-.173.18q-.035.029-.075.058a1.3 1.3 0 0 1-.251-.243 1 1 0 0 1-.076-.107c-.124-.193-.177-.363-.337-.444-.034-.016-.104-.008-.2.022q-.094.03-.216.087-.06.028-.125.063l-.13.074q-.067.04-.136.086a3 3 0 0 0-.135.096 3 3 0 0 0-.26.219 2 2 0 0 0-.12.121 2 2 0 0 0-.106.128l-.002.002a2 2 0 0 0-.09.132l-.001.001a1.2 1.2 0 0 0-.105.212q-.013.036-.024.073c-1.139-.875-1.563-2.317-1.563-3.203 0-.334.109-.457.305-.454m.836 10.354c.824-1.19.766-2.082-.365-3.194-1.13-1.112-1.789-2.738-1.789-2.738s-.246-.945-.806-.858-.97 1.499.202 2.362c1.173.864-.233 1.45-.685.64-.45-.812-1.683-2.896-2.322-3.295s-1.089-.175-.938.647 2.822 2.813 2.562 3.244-1.176-.506-1.176-.506-2.866-2.567-3.49-1.898.473 1.23 2.037 2.16c1.564.932 1.686 1.178 1.464 1.53s-3.675-2.511-4-1.297c-.323 1.214 3.524 1.567 3.287 2.405-.238.839-2.71-1.587-3.216-.642-.506.946 3.49 2.056 3.522 2.064 1.29.33 4.568 1.028 5.713-.624m5.349 0c-.824-1.19-.766-2.082.365-3.194 1.13-1.112 1.789-2.738 1.789-2.738s.246-.945.806-.858.97 1.499-.202 2.362c-1.173.864.233 1.45.685.64.451-.812 1.683-2.896 2.322-3.295s1.089-.175.938.647-2.822 2.813-2.562 3.244 1.176-.506 1.176-.506 2.866-2.567 3.49-1.898-.473 1.23-2.037 2.16c-1.564.932-1.686 1.178-1.464 1.53s3.675-2.511 4-1.297c.323 1.214-3.524 1.567-3.287 2.405.238.839 2.71-1.587 3.216-.642.506.946-3.49 2.056-3.522 2.064-1.29.33-4.568 1.028-5.713-.624"/></svg></span>huggingface</a>
<a href="https://scholar.google.com/citations?user=-7jEJJYAAAAJ" target="_blank" rel="me noopener"><span class="ic"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M5.242 13.769L0 9.5 12 0l12 9.5-5.242 4.269C17.548 11.249 14.978 9.5 12 9.5c-2.977 0-5.548 1.748-6.758 4.269zM12 10a7 7 0 1 0 0 14 7 7 0 0 0 0-14z"/></svg></span>google scholar</a>
<a href="https://dblp.org/pid/439/8284.html" target="_blank" rel="me noopener"><span class="ic"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M3.075.002c-.096.013-.154.092-.094.31L4.97 7.73 3.1 8.6s-.56.26-.4.85l2.45 9.159s.16.59.72.33l6.169-2.869 1.3-.61s.52-.24.42-.79l-.01-.06-1.13-4.22-.658-2.45-.672-2.49v-.04s-.16-.59-.84-1L3.5.141s-.265-.16-.425-.139zM18.324 5.03a.724.724 0 0 0-.193.06l-5.602 2.6.862 3.2 1.09 4.08.01.06c.05.47-.411.79-.411.79l-1.88.87.5 1.89.04.1c.07.17.28.6.81.91l6.95 4.269s.68.41.52-.17l-1.981-7.4 1.861-.86s.56-.26.4-.85L18.85 5.42s-.116-.452-.526-.39z"/></svg></span>dblp</a>
</div>
<div class="bio">
<img src="/assets/img/eric-spencer.jpg?v=20261224" width="352" height="352" alt="Eric Spencer" decoding="async">
<div>
{about}
</div>
</div>
<div class="socials">
<a href="https://illinois.edu" target="_blank" rel="noopener"><span class="ic"><img src="/assets/logos/uiuc.svg" width="14" height="18" alt="" loading="lazy"></span>UIUC</a>
<a href="https://luc.edu" target="_blank" rel="noopener"><span class="ic"><img src="/assets/logos/loyola-72.webp" width="18" height="18" alt="" loading="lazy"></span>Loyola Chicago</a>
<a href="https://ai4fm.cs.luc.edu/" target="_blank" rel="noopener"><span class="ic"><img src="/assets/logos/ai4fm-mono-64.webp" width="16" height="16" alt="" loading="lazy"></span>AI4FM</a>
<a href="https://hornesci.com" target="_blank" rel="noopener"><span class="ic"><img src="/assets/logos/hornesci.svg" width="18" height="18" alt="" loading="lazy"></span>HorneSci</a>
<a href="/assets/resume.pdf" target="_blank" rel="noopener"><span class="ic"><svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M6 2h8.5L20 7.5V22H6V2zm2 2v16h10V8.5L13.5 4H8zm2 6h6v1.5h-6V10zm0 3h6v1.5h-6V13zm0 3h4v1.5h-4V16z"/></svg></span>r&eacute;sum&eacute;</a>
</div>
<div class="linkrow">
<span class="ml"><span>eric</span><span>@</span><span>ericspencer</span><span>.</span><span>us</span></span>
</div>

<h2 id="research">Research</h2>
<div class="proj"><a class="nm" href="/research/">TLA+ specification generation</a><span class="dt"></span><span class="ds">Language models and formal verification</span></div>
<div class="proj"><a class="nm" href="https://github.com/EricSpencer00/chattla-dataset-anon">ChatTLA+ dataset</a><span class="dt"></span><span class="ds">Training data for TLA+ generation</span></div>
<div class="proj"><a class="nm" href="/Resilient/">Resilient</a><span class="dt"></span><span class="ds">Programming language with Z3-verified contracts</span></div>
<p class="small"><a href="/research/">Papers, models, and datasets</a></p>

<h2 id="selected">Selected Work</h2>
{selected}

{blog}

<div id="gh-repos">
<p class="loading" id="gh-loading">Loading repos&hellip;</p>
</div>

<div id="hf-list">
<p class="loading" id="hf-loading">Loading Hugging Face models&hellip;</p>
</div>

<!-- The two lists above are written in at build time by
     scripts/prerender_open_source.mjs and refreshed from the GitHub and Hugging
     Face APIs at view time. If the build could not reach an API, crawlers that
     do not run scripts would see nothing there, so the headline artifacts are
     also stated in plain HTML. -->
<noscript>
<h2>Open Source</h2>
<div class="proj"><a class="nm" href="https://huggingface.co/EricSpencer00/chattla-20b" target="_blank" rel="noopener">chattla-20b</a><span class="dt"></span><span class="ds">gpt-oss-20b fine-tuned to write verifiable TLA+ specifications.</span></div>
<div class="proj"><a class="nm" href="https://huggingface.co/EricSpencer00" target="_blank" rel="noopener">huggingface.co/EricSpencer00</a><span class="dt"></span><span class="ds">The ChatTLA+ models and the datasets they were trained on.</span></div>
<div class="proj"><a class="nm" href="https://github.com/EricSpencer00" target="_blank" rel="noopener">github.com/EricSpencer00</a><span class="dt"></span><span class="ds">Formal methods, LLM tooling, compilers, macOS and iOS apps.</span></div>
<div class="proj"><a class="nm" href="/projects/">All projects</a><span class="dt"></span><span class="ds">Every public repository and writeup, by category.</span></div>
</noscript>

<h2 id="cv">Experience</h2>
{experience}
</main>

<footer>
<span>&copy; 2026 Eric Spencer &middot; Chicago, IL</span>
<span><span class="ml"><span>eric</span><span>@</span><span>ericspencer</span><span>.</span><span>us</span></span></span>
</footer>
</div>

<script>
(function() {{
  // GitHub org/user repos to fetch
  const SOURCES = [
    {{ type: 'user', name: 'EricSpencer00', label: null }},
    {{ type: 'org',  name: 'LUC-AI4FM',    label: 'LUC-AI4FM' }},
  ];

  // Repos to skip entirely (noise, profile READMEs, this site's own repo)
  const SKIP = new Set([
    'EricSpencer00.github.io', 'dev.EricSpencer00.github.io',
    'EricSpencer00',          // profile README
    'Hello-World',            // first-ever GitHub repo
    'scala-hello-world',      // trivial starter
    'echotest-scala',         // trivial starter
    'shapes-oo-scala',        // trivial starter
    'copilot-cli-test',       // sandbox, no content
    'argon-design-system-angular', // upstream fork, unrelated
  ]);

  // Prefer org-canonical repos over personal forks of the same name.
  // After fetching, we deduplicate by repo name keeping the org version.
  function dedup(all) {{
    const byName = new Map();
    for (const r of all) {{
      const key = r.name.toLowerCase();
      if (!byName.has(key)) {{ byName.set(key, r); continue; }}
      const existing = byName.get(key);
      // prefer non-fork over fork; prefer org over personal
      const existingIsOrg = existing._source != null;
      const rIsOrg = r._source != null;
      if (!existing.fork && r.fork) continue;          // keep existing non-fork
      if (existing.fork && !r.fork) {{ byName.set(key, r); continue; }} // swap to non-fork
      if (rIsOrg && !existingIsOrg) {{ byName.set(key, r); }}          // prefer org
    }}
    return [...byName.values()];
  }}

  // AI topics that are specific enough to override the name-based check
  const AI_TOPICS = new Set(['llm','machine-learning','deep-learning','artificial-intelligence',
    'natural-language-processing','nlp','reinforcement-learning','pytorch','tensorflow',
    'huggingface','fine-tuning','rag','transformers','gpt','openai']);

  // Categories: [ [heading, match_fn], ... ]
  // Repos matched earlier are excluded from later categories.
  const CATEGORIES = [
    ['Formal Methods & Verification', r =>
      /tla|formal|coq|rocq|alloy|resilient|goldbach|fm-cb|TLAJVM|ralph-tla|FormaLLM/i.test(r.name) ||
      (r.topics||[]).some(t => /^(tla|tla-plus|formal-methods|coq|alloy|model-checking)$/i.test(t))
    ],
    ['AI, LLMs & Machine Learning', r =>
      /\b(llm|gpt|ollama|picai|sign-language|rvc-|reelforge|rl-agent|als-sig|yeat-llm|ITS-RAG|llmjammer|terminalgpt|ai-os|ascii-llm|glucopilot|comp388-llm|connect-4)\b/i.test(r.name) ||
      (r.topics||[]).some(t => AI_TOPICS.has(t.toLowerCase()))
    ],
    ['macOS, iOS & Desktop', r =>
      /mac|ios|swift|tunes2tube|dexcom|ChessStats|youtube-dl|soundboard|apple-music|ReserveLibrary|tdx|DexVal|T-square|ripcord/i.test(r.name)
    ],
    ['Systems, Languages & Tools', r =>
      /UDP-server|itch-parser|xoroshiro|mc-carspot|palindrome|grade-public|roman-numeral|etl-demo|fg-scrape|EmailExtract|scala|gitkey|flatten-repo|notify-agent|reverse-xoro|auto-decode|tlakit/i.test(r.name)
    ],
    ['Web & Front-End', r =>
      /github[.]io$|[-]web$|front|fb-clone|design-skill|caterpillar|gcf-de|margaux|DailyTask|bio-ops|sneaker-run|slot-machine|spa-web|cone-site|uzz|pitch|archaic-radio|stockgenie-web|FreeLock-web|splithound-web|chambr-web|from-america[.]|webpage/i.test(r.name) ||
      (r.homepage||'').includes('github.io')
    ],
    ['Hackathons & Coursework', r =>
      /hack|Serenity|LoyolaHACK|comp[0-9]|COMP[0-9]|cs50|csapp|HealthUp|AoC|march-mad|MovieRec|BlackJack|AnagramSolver|Chat(?!TLA)|BrightBet|claude-architect-exam/i.test(r.name)
    ],
  ];

  // The first three rows of each category are the ones worth leading with, so
  // they are named here rather than left to whatever GitHub sorted most recent.
  // `repo` pins an existing repo (optionally relabelled); `url` alone adds a
  // site that has no public repo behind it. Anything not listed keeps its
  // normal position after the pins, hidden behind "Show more".
  const PINNED = {{
    'Formal Methods & Verification': [
      {{ repo: 'ralph-tla' }},
      {{ repo: 'interactive-microwave-tla' }},
      {{ repo: 'FormaLLM' }},
    ],
    'AI, LLMs & Machine Learning': [
      {{ repo: 'TerminalGPT' }},
      {{ repo: 'yeat-llm' }},
      {{ repo: 'usage-badge' }},
    ],
    // T-square sits fourth on purpose: visible only after "Show more".
    'macOS, iOS & Desktop': [
      {{ repo: 'ripcord' }},
      {{ repo: 'tunes2tube-mac' }},
      {{ repo: 'iOS-soundboard' }},
      {{ repo: 'T-square' }},
    ],
    'Systems, Languages & Tools': [
      {{ repo: 'tlakit' }},
      {{ repo: 'reverse-xoroshiro128plusplus' }},
      {{ repo: 'grade-public-commits' }},
    ],
    'Web & Front-End': [
      {{ name: 'fromamerica-llc.com', url: 'https://fromamerica-llc.com',
        desc: 'FROM AMERICA LLC: independent software studio.' }},
      {{ repo: 'gcf-de', url: 'https://ericspencer.us/gcf-de/' }},
      {{ name: 'stockgenie.app', url: '/apps/stockgenie/',
        desc: 'AI-ranked market analysis for iPhone; informational only, not financial advice.' }},
    ],
    'Hackathons & Coursework': [
      {{ name: 'sideswing.tech', url: '/apps/sideswing/',
        desc: 'Phone-as-club golf swing tracker.' }},
      {{ repo: 'VoCal', name: 'vocal.best', url: '/apps/vocal/' }},
      {{ name: 'brightbet.tech', url: '/apps/brightbet/',
        desc: 'Sports betting model and dashboard.' }},
    ],
    'Other': [
      {{ repo: 'ddia' }},
      {{ repo: 'Claude-architect-quiz' }},
      {{ repo: 'pm-whale-tracker' }},
    ],
  }};

  // The account is past 100 repos, so a single page silently drops the tail
  // (and with it any pinned repo that happens to live there). Walk the pages.
  const PER_PAGE = 100;
  const MAX_PAGES = 5;

  async function fetchAll(source) {{
    const root = source.type === 'user'
      ? `https://api.github.com/users/${{source.name}}/repos?type=all&`
      : `https://api.github.com/orgs/${{source.name}}/repos?`;
    const out = [];
    for (let page = 1; page <= MAX_PAGES; page++) {{
      const res = await fetch(
        `${{root}}per_page=${{PER_PAGE}}&sort=updated&page=${{page}}`,
        {{ headers: {{ Accept: 'application/vnd.github+json' }} }});
      if (!res.ok) break;
      const data = await res.json();
      if (!Array.isArray(data) || !data.length) break;
      out.push(...data.map(r => ({{ ...r, _source: source.label }})));
      if (data.length < PER_PAGE) break;
    }}
    return out;
  }}

  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g,
    c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c]));

  const PROJECT_ROUTES = {json.dumps(project_link_map(), ensure_ascii=True)};
  function canonicalProjectUrl(url) {{
    try {{
      const parsed = new URL(url, location.origin);
      const local = parsed.origin === location.origin ||
        ['ericspencer.us', 'www.ericspencer.us', 'ericspencer00.github.io'].includes(parsed.hostname);
      const canonical = local && PROJECT_ROUTES[parsed.pathname];
      return canonical ? canonical + parsed.search + parsed.hash : url;
    }} catch (_) {{ return url; }}
  }}

  // One row, whether it came from a repo, a pin, or Hugging Face.
  function row({{ url, name, desc, count, tags }}) {{
    const tagHtml = (tags || []).map(t => `<span class="tag">${{esc(t)}}</span>`).join('');
    const countHtml = count ? `<span class="stars">${{count}}</span>` : '';
    return `<div class="repo-row">
      <a href="${{esc(canonicalProjectUrl(url))}}" target="_blank" rel="noopener">${{esc(name)}}</a>
      <span class="dt"></span>
      <span class="ds">${{esc(desc)}}${{tagHtml}}</span>
      ${{countHtml}}
    </div>`;
  }}

  // ── attention, not applause ────────────────────────────────────────────────
  // Stars are a lifetime total that never decays, so a repo starred once years
  // ago outranked everything anyone is actually reading -- and only 17 repos
  // here have any stars at all, against 54 with real traffic. Views come from
  // /traffic/views, which needs push access, so a nightly job publishes them to
  // signals.json and this just reads the file. If the file is missing or stale
  // the rows fall back to stars rather than losing their count entirely.
  let SIGNALS = {{}};

  async function loadSignals() {{
    try {{
      const res = await fetch('/assets/data/signals.json', {{ cache: 'no-cache' }});
      if (!res.ok) return;
      const data = await res.json();
      SIGNALS = data.repos || {{}};
    }} catch (e) {{ /* stars remain the fallback */ }}
  }}

  const numf = n => n.toLocaleString('en-US');

  function signalFor(repo) {{
    const s = SIGNALS[repo.full_name] || SIGNALS[`${{repo.owner && repo.owner.login}}/${{repo.name}}`];
    // Unique visitors is the number that survives scrutiny: raw views count a
    // reload, and one person refreshing their own repo should not read as reach.
    if (s && s.d90u > 0) {{
      const total = `&#8599; ${{numf(s.d90u)}} reader${{s.d90u === 1 ? '' : 's'}}`;
      // The 14-day figure is only worth a second number once there is older
      // history to contrast it with; until then it just repeats the total.
      const recent = s.d14u > 0 && s.d14u < s.d90u ? `${{numf(s.d14u)}} this fortnight` : '';
      return [total, recent].filter(Boolean).join(' &middot; ');
    }}
    return repo.stargazers_count > 0 ? `&#9733; ${{repo.stargazers_count}}` : '';
  }}

  function repoRow(repo, override) {{
    const o = override || {{}};
    return row({{
      url: o.url || repo.homepage || repo.html_url,
      name: o.name || repo.name,
      desc: o.desc || repo.description || '',
      count: signalFor(repo),
      tags: [repo.fork ? 'fork' : null, repo._source].filter(Boolean),
    }});
  }}

  // A category renders its first three rows, then tucks the rest behind a
  // button. Categories of three or fewer get no button at all.
  const VISIBLE = 3;
  let catSeq = 0;

  function renderCat(heading, rows, note) {{
    if (!rows.length) return '';
    const id = `gh-rest-${{++catSeq}}`;
    const head = rows.slice(0, VISIBLE).join('\\n');
    const rest = rows.slice(VISIBLE);
    const restHtml = rest.length
      ? `<div class="gh-rest" id="${{id}}" hidden>${{rest.join('\\n')}}</div>
         <button class="gh-more" type="button" aria-expanded="false" aria-controls="${{id}}"
                 data-count="${{rest.length}}">Show ${{rest.length}} more</button>`
      : '';
    const noteHtml = note ? `<p class="cat-note">${{note}}</p>` : '';
    return `<div class="gh-cat">
      <h2>${{esc(heading)}} <span class="pill">(${{rows.length}})</span></h2>
      ${{noteHtml}}
      ${{head}}
      ${{restHtml}}
    </div>`;
  }}

  function wireDisclosures(container) {{
    container.querySelectorAll('.gh-more').forEach(btn => {{
      btn.addEventListener('click', () => {{
        const panel = document.getElementById(btn.getAttribute('aria-controls'));
        const open = !panel.hidden;
        panel.hidden = open;
        btn.setAttribute('aria-expanded', String(!open));
        btn.textContent = open ? `Show ${{btn.dataset.count}} more` : 'Show less';
      }});
    }});
  }}

  async function render() {{
    const container = document.getElementById('gh-repos');
    const loading = document.getElementById('gh-loading');
    try {{
      const [raw] = await Promise.all([
        Promise.all(SOURCES.map(fetchAll)).then(xs => xs.flat()),
        loadSignals(),
      ]);
      const repos = dedup(raw).filter(r => !SKIP.has(r.name));
      const byName = new Map(repos.map(r => [r.name.toLowerCase(), r]));

      // A pin claims its repo for its own category, so the regexes below never
      // steal it into an earlier one.
      const claimed = new Set();
      for (const pins of Object.values(PINNED)) {{
        for (const p of pins) {{
          const hit = p.repo && byName.get(p.repo.toLowerCase());
          if (hit) claimed.add(hit.id);
        }}
      }}

      function pinnedRows(heading) {{
        return (PINNED[heading] || []).map(p => {{
          const hit = p.repo && byName.get(p.repo.toLowerCase());
          if (hit) return repoRow(hit, p);
          // No repo behind it (private, or another org): a plain link, but only
          // if the pin carries its own URL.
          return p.url ? row({{ url: p.url, name: p.name || p.repo, desc: p.desc || '' }}) : '';
        }}).filter(Boolean);
      }}

      const placed = new Set();
      let html = '';

      for (const [heading, matchFn] of CATEGORIES) {{
        const bucket = repos.filter(r =>
          !placed.has(r.id) && !claimed.has(r.id) && matchFn(r));
        bucket.forEach(r => placed.add(r.id));
        html += renderCat(heading, [...pinnedRows(heading), ...bucket.map(r => repoRow(r))]);
      }}

      const rest = repos.filter(r => !placed.has(r.id) && !claimed.has(r.id));
      html += renderCat('Other', [...pinnedRows('Other'), ...rest.map(r => repoRow(r))]);

      container.innerHTML = html;
      wireDisclosures(container);
    }} catch(e) {{
      if (loading) loading.textContent = 'Could not load repos.';
    }}
  }}

  // ── Hugging Face ───────────────────────────────────────────────────────────
  // Same layout as the repo list, sorted by downloads so the models that get
  // used lead. The default listing only carries `downloads`, which is the
  // last-30-days figure -- the lifetime count needs an explicit expand, so both
  // numbers are asked for and both are shown.
  // `pipeline_tag` is a models-only field: asking for it on /api/datasets is a
  // 400, which would silently empty the datasets list.
  const HF_USER = 'EricSpencer00';
  const HF_FIELDS = {{
    models:   ['downloads', 'downloadsAllTime', 'likes', 'pipeline_tag', 'tags'],
    datasets: ['downloads', 'downloadsAllTime', 'likes', 'tags'],
  }};

  async function fetchHF(kind) {{
    const fields = HF_FIELDS[kind].map(f => `expand[]=${{f}}`).join('&');
    const res = await fetch(
      `https://huggingface.co/api/${{kind}}?author=${{HF_USER}}&limit=100&${{fields}}`,
      {{ headers: {{ Accept: 'application/json' }} }});
    if (!res.ok) return [];
    const data = await res.json();
    return Array.isArray(data) ? data : [];
  }}

  const allTime = x => x.downloadsAllTime || 0;
  const monthly = x => x.downloads || 0;
  const num = n => n.toLocaleString('en-US');

  function hfRow(item, kind) {{
    const short = item.id.includes('/') ? item.id.split('/')[1] : item.id;
    const tags = (item.tags || [])
      .filter(t => !t.includes(':') && !/^(region|license|arxiv)/.test(t))
      .slice(0, 2);
    const parts = [];
    if (allTime(item) > 0) parts.push(`&#8595; ${{num(allTime(item))}}`);
    if (monthly(item) > 0) parts.push(`${{num(monthly(item))}}/mo`);
    return row({{
      url: `https://huggingface.co/${{kind === 'datasets' ? 'datasets/' : ''}}${{item.id}}`,
      name: short,
      desc: item.pipeline_tag || tags.join(', ') || '',
      count: parts.join(' &middot; '),
      tags: item.likes > 0 ? [`${{item.likes}} like${{item.likes === 1 ? '' : 's'}}`] : [],
    }});
  }}

  async function renderHF() {{
    const container = document.getElementById('hf-list');
    const loading = document.getElementById('hf-loading');
    try {{
      const [models, datasets] = await Promise.all([fetchHF('models'), fetchHF('datasets')]);
      const all = [...models, ...datasets];
      const sum = (xs, f) => xs.reduce((n, x) => n + f(x), 0);
      const bydl = (a, b) => allTime(b) - allTime(a) || monthly(b) - monthly(a);

      // The ChatTLA+ family is what the downloads are actually for, so it gets
      // its own line rather than being left implicit in the per-row numbers.
      const chattla = all.filter(x => /chattla|tla-/i.test(x.id));
      const note = chattla.length
        ? `ChatTLA+ models and datasets: <b>${{num(sum(chattla, allTime))}}</b> downloads all-time,
           ${{num(sum(chattla, monthly))}} in the last 30 days.`
        : '';

      let html = '';
      html += renderCat('Hugging Face Models',
        models.sort(bydl).map(m => hfRow(m, 'models')), note);
      html += renderCat('Hugging Face Datasets',
        datasets.sort(bydl).map(d => hfRow(d, 'datasets')));
      if (!html) {{ loading.textContent = 'No Hugging Face artifacts found.'; return; }}
      container.innerHTML = html;
      wireDisclosures(container);
    }} catch(e) {{
      if (loading) loading.textContent = 'Could not load Hugging Face models.';
    }}
  }}

  wireDisclosures(document);
  // The build already wrote both lists into the page, so the live refresh is a
  // background update: run it once the page has settled instead of competing
  // with first paint. Without a prerender (placeholders still present) load now.
  const refresh = () => {{ render(); renderHF(); }};
  const prerendered = !document.getElementById('gh-loading') && !document.getElementById('hf-loading');
  const later = fn => 'requestIdleCallback' in window
    ? requestIdleCallback(fn, {{ timeout: 3000 }}) : setTimeout(fn, 1500);
  if (!prerendered) refresh();
  else if (document.readyState === 'complete') later(refresh);
  else addEventListener('load', () => later(refresh));
}})();
</script>
</body></html>
"""

# ── main ──────────────────────────────────────────────────────────────────────

def main():
    news       = build_news()
    about      = build_about()
    selected   = build_selected()
    blog       = build_blog()
    experience = build_experience()

    page = build_page(news, about, selected, blog, experience)
    out  = ROOT / "index.html"
    out.write_text(page, encoding="utf-8")
    print(f"Built {out} ({len(page):,} bytes)")
    news_out = ROOT / "news" / "index.html"
    news_out.parent.mkdir(exist_ok=True)
    news_out.write_text(build_news_page(), encoding="utf-8")
    print(f"Built {news_out}")

if __name__ == "__main__":
    main()
