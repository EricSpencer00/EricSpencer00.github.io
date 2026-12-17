#!/usr/bin/env python3
"""Build blog/<slug>/index.html and blog/index.html from content/blog/*.md."""

from __future__ import annotations

import html
import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "content" / "blog"
OUTPUT = ROOT / "blog"
SITE = "https://ericspencer.us"
PERSON_ID = f"{SITE}/#eric"
# The template itself is never a page: it stays noindex, and each post built
# from it is switched to indexable here.
TEMPLATE_ROBOTS = '<meta name="robots" content="noindex, nofollow">'
POST_ROBOTS = '<meta name="robots" content="index, follow">'


@dataclass(frozen=True)
class Post:
    slug: str
    title: str
    date: str
    description: str
    body: str


def parse_front_matter(path: Path) -> Post | None:
    raw = path.read_text(encoding="utf-8")
    match = re.match(r"\A---\s*\n(.*?)\n---\s*\n(.*)\Z", raw, re.DOTALL)
    if not match:
        raise ValueError(f"{path}: expected YAML front matter between --- lines")

    fields = {}
    for line in match.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, separator, value = line.partition(":")
        if not separator:
            raise ValueError(f"{path}: invalid front matter line: {line}")
        fields[key.strip()] = value.strip().strip("\"'")

    if fields.get("published", "true").lower() in {"false", "no", "draft"}:
        return None
    for field in ("title", "date", "description"):
        if not fields.get(field):
            raise ValueError(f"{path}: missing front matter field '{field}'")

    slug = fields.get("slug", path.stem)
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise ValueError(f"{path}: slug must contain lowercase letters, numbers, and hyphens")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", fields["date"]):
        raise ValueError(f"{path}: date must use YYYY-MM-DD")

    return Post(slug, fields["title"], fields["date"], fields["description"], match.group(2).strip())


def load_posts() -> list[Post]:
    if not SOURCE.exists():
        return []
    posts = [post for path in sorted(SOURCE.glob("*.md")) if (post := parse_front_matter(path))]
    return sorted(posts, key=lambda post: post.date, reverse=True)


def inline_markdown(value: str) -> str:
    escaped = html.escape(value, quote=False)
    placeholders: list[str] = []

    def protect(fragment: str) -> str:
        placeholders.append(fragment)
        return f"\x00{len(placeholders) - 1}\x00"

    escaped = re.sub(
        r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+['\"]([^'\"]*)['\"])?\)",
        lambda match: protect(
            f'<img src="{html.escape(match.group(2), quote=True)}" '
            f'alt="{html.escape(match.group(1), quote=True)}">'
        ),
        escaped,
    )
    escaped = re.sub(
        r"\[([^\]]+)\]\(([^)\s]+)\)",
        lambda match: protect(
            f'<a href="{html.escape(match.group(2), quote=True)}">{match.group(1)}</a>'
        ),
        escaped,
    )
    escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
    escaped = re.sub(r"\*\*(.+?)\*\*|__(.+?)__", lambda match: f"<strong>{match.group(1) or match.group(2)}</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)|(?<!_)_([^_]+)_(?!_)", lambda match: f"<em>{match.group(1) or match.group(2)}</em>", escaped)
    escaped = re.sub(
        r"(?<![\w\"=])(https?://[^\s<]+)",
        lambda match: protect(f'<a href="{match.group(1)}" target="_blank" rel="noopener">{match.group(1)}</a>'),
        escaped,
    )
    for index, fragment in enumerate(placeholders):
        escaped = escaped.replace(f"\x00{index}\x00", fragment)
    return escaped


TEXTS_BLOCK = re.compile(r"(?ms)^\{\{texts\}\}\s*\n(.*?)^\{\{/texts\}\}\s*$")

THREAD_STYLE = """<style>
.thread{--f7-message-sent-bg-color:#0a7cff;--f7-message-sent-text-color:#fff;--f7-message-received-bg-color:#e9e9eb;--f7-message-received-text-color:#000;margin:32px 0 0;font-size:16px;background:#fff;border-radius:18px;padding:12px 12px 22px;box-shadow:0 0 0 1px var(--rule)}
.thread .messages{padding:0;background:transparent}
.thread .message{max-width:78%}
.thread .message-text{overflow-wrap:anywhere;text-align:left}
.thread .message-sent .message-text{text-align:right}
.thread .message-received .message-text a{color:var(--accent)}
.thread .messages-title{margin:24px 0 8px;font-size:12px;color:var(--dim)}
.thread .choices{margin-top:22px;animation:thread-in .5s ease both}
.thread .choices .message{margin-top:8px}
.thread .choice{font:inherit;border:0;margin:0;cursor:pointer;text-align:right;transition:transform .15s ease,filter .15s ease}
.thread .choice:hover{filter:brightness(1.08)}
.thread .choice:active{transform:scale(.97)}
.thread .choice:focus-visible{outline:2px solid var(--accent);outline-offset:3px}
.thread .message-appear-from-bottom{animation:thread-in .35s ease both}
@keyframes thread-in{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
@media(max-width:560px){.thread .message{max-width:86%}}
@media(prefers-reduced-motion:reduce){.thread *{animation:none!important;transition:none!important}}
</style>"""

THREAD_SCRIPT = """<script>
(function () {
  var thread = document.querySelector('.thread');
  var choices = thread && thread.querySelector('.choices');
  if (!choices) return;
  var calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var wait = function (ms) { return calm ? Promise.resolve() : new Promise(function (done) { setTimeout(done, ms); }); };
  var parse = function (markup) { var box = document.createElement('div'); box.innerHTML = markup; return box; };
  var TYPING = '<div class="message message-received message-typing"><div class="message-content"><div class="message-bubble"><div class="message-typing-indicator"><div></div><div></div><div></div></div></div></div></div>';
  var SENT = '<div class="messages-title"><time></time></div><div class="message message-sent message-tail message-appear-from-bottom"><div class="message-content"><div class="message-bubble"><div class="message-text"></div></div></div></div>';
  var busy = false;

  var place = function (node) {
    thread.insertBefore(node, choices);
    choices.scrollIntoView({ block: 'end', behavior: calm ? 'auto' : 'smooth' });
  };

  var reveal = async function (source) {
    var nodes = Array.prototype.slice.call(source.content.children);
    for (var i = 0; i < nodes.length; i++) {
      var node = nodes[i];
      if (node.classList.contains('messages-title')) { place(node); continue; }
      var typing = parse(TYPING).firstElementChild;
      place(typing);
      await wait(700);
      typing.replaceWith(node);
      choices.scrollIntoView({ block: 'end', behavior: calm ? 'auto' : 'smooth' });
      await wait(250);
    }
  };

  choices.addEventListener('click', async function (event) {
    var button = event.target.closest('.choice');
    if (!button || busy) return;
    var source = thread.querySelector('template[data-choice="' + button.dataset.choice + '"]');
    if (!source) return;
    busy = true;
    try {
      var sent = parse(SENT);
      sent.querySelector('time').textContent = 'Today ' + new Date().toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
      sent.querySelector('.message-text').textContent = button.textContent.trim();
      button.closest('.message').remove();
      Array.prototype.slice.call(sent.children).forEach(place);
      await wait(250);
      await reveal(source);
      source.remove();
      if (!choices.querySelector('.choice')) choices.remove();
    } finally {
      busy = false;
    }
  });
})();
</script>"""


def bubble_markup(kind: str, body: str) -> str:
    return (
        f'<div class="message {kind} message-tail"><div class="message-content">'
        f'<div class="message-bubble"><div class="message-text">{body}</div></div></div></div>'
    )


def render_texts(block: str) -> str:
    """Render a text thread from a {{texts}} block.

    Lines before the first `?` are visible. `@ <time>` adds a timestamp, `< <text>`
    is a received bubble. Each `? <question>` is a tappable choice, and the lines
    under it stay out of the page until that choice is tapped.
    """
    visible: list[str] = []
    pieces: list[tuple[str, list[str]]] = []
    for raw in block.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("? "):
            pieces.append((line[2:].strip(), []))
            continue
        if line.startswith("@ "):
            node = f'<div class="messages-title"><time>{html.escape(line[2:].strip())}</time></div>'
        elif line.startswith("< "):
            node = bubble_markup("message-received", inline_markdown(line[2:].strip()))
        else:
            raise ValueError(f"texts: line must start with '@ ', '< ' or '? ': {line!r}")
        (pieces[-1][1] if pieces else visible).append(node)

    buttons: list[str] = []
    templates: list[str] = []
    for index, (question, nodes) in enumerate(pieces):
        buttons.append(
            '<div class="message message-sent message-tail"><div class="message-content">'
            f'<button type="button" class="message-bubble choice" data-choice="{index}">'
            f'<span class="message-text">{inline_markdown(question)}</span></button></div></div>'
        )
        templates.append(f'<template data-choice="{index}">\n' + "\n".join(nodes) + "\n</template>")

    parts = [
        '<link rel="stylesheet" href="/assets/vendor/framework7/messages.css">',
        THREAD_STYLE,
        '<section class="thread messages ios" aria-label="Text messages">',
        *visible,
    ]
    if buttons:
        parts += ['<div class="choices" role="group" aria-label="Questions">', *buttons, "</div>", *templates]
    parts += ["</section>", THREAD_SCRIPT]
    return "\n".join(parts)


def markdown_to_html(markdown: str) -> str:
    blocks: list[str] = []

    def take_block(match: re.Match[str]) -> str:
        blocks.append(render_texts(match.group(1)))
        return f"{{{{block:{len(blocks) - 1}}}}}"

    markdown = TEXTS_BLOCK.sub(take_block, markdown)
    output: list[str] = []
    paragraph: list[str] = []
    list_type: str | None = None
    in_code = False
    code_lines: list[str] = []
    code_lang = ""

    def flush_paragraph() -> None:
        if paragraph:
            output.append(f"<p>{inline_markdown(' '.join(paragraph))}</p>")
            paragraph.clear()

    def close_list() -> None:
        nonlocal list_type
        if list_type:
            output.append(f"</{list_type}>")
            list_type = None

    for line in markdown.splitlines():
        if line.startswith("```"):
            if in_code:
                cls = f' class="language-{code_lang}"' if code_lang else ""
                output.append(f"<pre><code{cls}>{html.escape(chr(10).join(code_lines))}</code></pre>")
                code_lines.clear()
            else:
                flush_paragraph()
                close_list()
                code_lang = line[3:].strip()
            in_code = not in_code
            continue
        if in_code:
            code_lines.append(line)
            continue

        stripped = line.strip()
        if not stripped:
            flush_paragraph()
            close_list()
            continue
        block = re.fullmatch(r"\{\{block:(\d+)\}\}", stripped)
        if block:
            flush_paragraph()
            close_list()
            output.append(blocks[int(block.group(1))])
            continue
        embed = re.fullmatch(r"\{\{embed:([a-z0-9-]+)\}\}", stripped)
        if embed:
            flush_paragraph()
            close_list()
            output.append((SOURCE / "embeds" / f"{embed.group(1)}.frag").read_text(encoding="utf-8").strip())
            continue
        heading = re.match(r"^(#{1,3})\s+(.+)$", stripped)
        if heading:
            flush_paragraph()
            close_list()
            level = len(heading.group(1)) + 1
            output.append(f"<h{level}>{inline_markdown(heading.group(2))}</h{level}>")
            continue
        if re.fullmatch(r"[-*_]{3,}", stripped):
            flush_paragraph()
            close_list()
            output.append("<hr>")
            continue
        quote = re.match(r"^>\s?(.*)$", stripped)
        if quote:
            flush_paragraph()
            close_list()
            output.append(f"<blockquote>{inline_markdown(quote.group(1))}</blockquote>")
            continue
        item = re.match(r"^([-*+] |\d+\. )(.+)$", stripped)
        if item:
            flush_paragraph()
            requested_type = "ol" if item.group(1)[0].isdigit() else "ul"
            if list_type != requested_type:
                close_list()
                output.append(f"<{requested_type}>")
                list_type = requested_type
            output.append(f"<li>{inline_markdown(item.group(2))}</li>")
            continue
        close_list()
        paragraph.append(stripped)

    if in_code:
        raise ValueError("unterminated fenced code block")
    flush_paragraph()
    close_list()
    return "\n".join(output)


def modified_date(post: Post) -> str:
    """Date of the last commit to the post's source, never before its publish date."""
    for path in sorted(SOURCE.glob("*.md")):
        if parse_front_matter_slug(path) != post.slug:
            continue
        try:
            stamp = subprocess.run(
                ["git", "log", "-1", "--format=%cs", "--", str(path)],
                cwd=ROOT, capture_output=True, text=True, check=True,
            ).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            stamp = ""
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", stamp) and stamp > post.date:
            return stamp
        break
    return post.date


def parse_front_matter_slug(path: Path) -> str | None:
    if not path.exists():
        return None
    match = re.search(r"^slug:\s*(\S+)\s*$", path.read_text(encoding="utf-8"), re.MULTILINE)
    return match.group(1).strip("\"'") if match else path.stem


def article_head(post: Post) -> str:
    """Article tags and BlogPosting structured data for one post."""
    url = f"{SITE}/blog/{post.slug}/"
    modified = modified_date(post)
    image = f"{SITE}/assets/og/blog-{post.slug}.jpg"
    data = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "@id": f"{url}#post",
        "headline": post.title,
        "description": post.description,
        "url": url,
        "mainEntityOfPage": url,
        "datePublished": post.date,
        "dateModified": modified,
        "author": {"@type": "Person", "@id": PERSON_ID, "name": "Eric Spencer", "url": f"{SITE}/"},
        "publisher": {"@type": "Person", "@id": PERSON_ID, "name": "Eric Spencer"},
        "inLanguage": "en-US",
        "isPartOf": {"@type": "Blog", "name": "Eric Spencer's blog", "url": f"{SITE}/blog/"},
    }
    if (ROOT / "assets" / "og" / f"blog-{post.slug}.jpg").exists():
        data["image"] = image
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return (
        f'<meta property="article:published_time" content="{post.date}">\n'
        f'<meta property="article:modified_time" content="{modified}">\n'
        f'<meta property="article:author" content="{SITE}/">\n'
        f'<script type="application/ld+json">\n{payload}\n</script>\n'
    )


def render_post(post: Post) -> str:
    template = (OUTPUT / "_template.html").read_text(encoding="utf-8")
    if TEMPLATE_ROBOTS not in template:
        raise ValueError("blog/_template.html: expected the noindex robots tag")
    template = template.replace(TEMPLATE_ROBOTS, POST_ROBOTS, 1)
    og_url = '<meta property="og:url" content="https://ericspencer.us/blog/YOUR-SLUG/">\n'
    if og_url not in template:
        raise ValueError("blog/_template.html: missing og:url line")
    template = template.replace(og_url, og_url + article_head(post), 1)
    replacements = {
        "POST TITLE": html.escape(post.title),
        "POST DESCRIPTION": html.escape(post.description, quote=True),
        "YOUR-SLUG": post.slug,
        "YYYY-MM-DD": post.date,
        "<!-- Write your post content here -->\n<p>...</p>": markdown_to_html(post.body),
    }
    for old, new in replacements.items():
        template = template.replace(old, new)
    return template


def render_index(posts: list[Post]) -> str:
    path = OUTPUT / "index.html"
    index = path.read_text(encoding="utf-8")
    rows = "\n".join(
        f'<div class="post-row"><span class="post-d">{post.date}</span>'
        f'<div class="post-body"><div class="post-title"><a href="/blog/{post.slug}/">'
        f"{html.escape(post.title)}</a></div><p class=\"post-desc\">"
        f"{html.escape(post.description)}</p></div></div>"
        for post in posts
    ) or '<p style="color:var(--dim);font-size:14px;font-style:italic">No posts yet.</p>'
    start = "<!-- POSTS_START -->"
    end = "<!-- POSTS_END -->"
    if start not in index or end not in index:
        raise ValueError("blog/index.html: missing POSTS_START/POSTS_END markers")
    before, remainder = index.split(start, 1)
    _, after = remainder.split(end, 1)
    return f"{before}{start}\n{rows}\n\n{end}{after}"


def prune_orphans(posts: list[Post]) -> list[str]:
    """Delete post pages whose source is gone or has gone back to draft.

    Flipping a post to `published: false` used to leave its HTML behind, so an
    unpublished draft stayed reachable by direct link and stayed in the sitemap.
    """
    keep = {post.slug for post in posts} | {"index.html", "_template.html"}
    removed = []
    for path in sorted(OUTPUT.glob("*.html")):
        if path.name not in keep:
            path.unlink()
            removed.append(path.name)
    for path in sorted(OUTPUT.iterdir() if OUTPUT.exists() else []):
        if not path.is_dir() or path.name in keep:
            continue
        page = path / "index.html"
        if page.exists() and page.is_file():
            page.unlink()
            path.rmdir()
            removed.append(f"{path.name}/")
    return removed


def main() -> None:
    posts = load_posts()
    OUTPUT.mkdir(exist_ok=True)
    for post in posts:
        post_dir = OUTPUT / post.slug
        post_dir.mkdir(parents=True, exist_ok=True)
        (post_dir / "index.html").write_text(render_post(post), encoding="utf-8")
    (OUTPUT / "index.html").write_text(render_index(posts), encoding="utf-8")
    removed = prune_orphans(posts)
    print(f"Built {len(posts)} blog post(s)"
          + (f"; removed {', '.join(removed)}" if removed else ""))


if __name__ == "__main__":
    main()
