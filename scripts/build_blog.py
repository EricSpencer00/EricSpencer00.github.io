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
# The first site image in a post's body is its listing photo.
LEAD_IMAGE = re.compile(r"!\[([^\]]*)\]\((/assets/[^)\s]+)\)")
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

    return Post(
        slug,
        fields["title"],
        fields["date"],
        fields["description"],
        match.group(2).strip(),
    )


def load_posts() -> list[Post]:
    if not SOURCE.exists():
        return []
    posts = [post for path in sorted(SOURCE.glob("*.md")) if (post := parse_front_matter(path))]
    return sorted(posts, key=lambda post: post.date, reverse=True)


def image_size(src: str) -> str:
    """width/height attributes for a site image, so it does not shift the page.

    Reads the header directly: the deploy runs without an imaging library.
    """
    path = ROOT / src.lstrip("/")
    if not src.startswith("/assets/") or not path.is_file():
        return ""
    size = None
    data = path.read_bytes()
    if path.suffix == ".svg":
        box = re.search(rb'viewBox="[\d.-]+ [\d.-]+ ([\d.]+) ([\d.]+)"', data)
        size = tuple(round(float(value)) for value in box.groups()) if box else None
    elif path.suffix == ".png" and data[:4] == b"\x89PNG":
        size = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    elif data[8:16] == b"WEBPVP8 ":
        size = tuple(int.from_bytes(data[at:at + 2], "little") & 0x3FFF for at in (26, 28))
    elif data[8:16] == b"WEBPVP8X":
        size = tuple(int.from_bytes(data[at:at + 3], "little") + 1 for at in (24, 27))
    return f' width="{size[0]}" height="{size[1]}"' if size else ""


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
            f'alt="{html.escape(match.group(1), quote=True)}"{image_size(match.group(2))}>'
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
.thread{--sent:#0a7cff;--received:#e9e9eb;--screen:#fff;display:flex;flex-direction:column;margin:32px 0 0;padding:14px 18px 24px;background:var(--screen);border-radius:18px;box-shadow:0 0 0 1px var(--rule);font:17px/1.3 -apple-system,BlinkMacSystemFont,"SF Pro Text","Helvetica Neue",Helvetica,Arial,sans-serif;letter-spacing:-0.01em}
.thread .stamp{align-self:center;margin:10px 0 8px;font-size:12px;letter-spacing:0;color:#6e6e73}
.thread .stamp b{font-weight:600}
.thread .msg{position:relative;max-width:75%;margin:2px 0 0;padding:7px 13px 8px;border-radius:18px;overflow-wrap:anywhere}
.thread .first{margin-top:10px}
.thread .stamp+.first{margin-top:0}
.thread .received{align-self:flex-start;background:var(--received);color:#000}
.thread .sent{align-self:flex-end;background:var(--sent);color:#fff}
.thread .sent a{color:inherit;text-decoration:underline}
/* The tail is a curved foot in the bubble's color with a screen-colored curve
   cut out of it. Only the last bubble of a run has one. */
.thread .tail::before,.thread .tail::after{content:"";position:absolute;bottom:0;height:20px}
.thread .tail::before{width:20px}
.thread .tail::after{width:12px;background:var(--screen)}
.thread .received.tail::before{left:-6px;background:var(--received);border-bottom-right-radius:16px 14px}
.thread .received.tail::after{left:-12px;border-bottom-right-radius:10px}
.thread .sent.tail::before{right:-6px;background:var(--sent);border-bottom-left-radius:16px 14px}
.thread .sent.tail::after{right:-12px;border-bottom-left-radius:10px}
.thread .tail>span{position:relative;z-index:1}
.thread .photo{display:block;width:min(75%,340px);padding:0;background:none;cursor:zoom-in}
.portfolio-page .thread .photo img{display:block;width:100%;height:auto;margin:0;border:0;border-radius:18px;box-shadow:none}
.thread .photo:focus-visible{outline:3px solid var(--sent);outline-offset:2px}
.photo-view{width:100vw;height:100vh;height:100dvh;max-width:none;max-height:none;margin:0;padding:0;border:0;background:rgba(0,0,0,.92);cursor:zoom-out}
.photo-view[open]{display:grid;place-items:center}
.portfolio-page .photo-view img{max-width:96vw!important;max-height:88vh;width:auto;height:auto;margin:0;border:0;border-radius:4px;box-shadow:none}
.photo-view button{position:fixed;top:12px;right:12px;width:44px;height:44px;border:0;border-radius:50%;background:rgba(255,255,255,.16);color:#fff;font:24px/1 -apple-system,sans-serif;cursor:pointer}
@media(max-width:560px){.thread{margin-left:-6px;margin-right:-6px;padding:10px 14px 20px}.thread .msg{max-width:80%}}
</style>"""

# Without the script, or on a modified click, a photo is a plain link to its file.
PHOTO_SCRIPT = """<script>
document.querySelectorAll('.thread .photo').forEach(function(link){
  link.addEventListener('click',function(event){
    if(event.metaKey||event.ctrlKey||event.shiftKey||!window.HTMLDialogElement)return;
    event.preventDefault();
    var photo=link.querySelector('img'),view=document.createElement('dialog'),full=new Image(),close=document.createElement('button');
    view.className='photo-view';view.setAttribute('aria-label','Photo');
    full.src=link.href;full.alt=photo.alt;
    close.type='button';close.setAttribute('aria-label','Close');close.textContent='\u00d7';
    view.append(full,close);document.body.append(view);
    view.addEventListener('click',function(){view.close()});
    view.addEventListener('close',function(){view.remove()});
    view.showModal();
  });
});
</script>"""


def bubble_markup(kind: str, body: str, first: bool, last: bool) -> str:
    """One bubble. `first` and `last` are its place in a run from one sender."""
    classes = f"msg {kind}" + (" first" if first else "")
    photo = re.fullmatch(r'<img src="([^"]*)" [^>]*>', body)
    if photo:
        # A photo is its own bubble, edge to edge, with no tail.
        return f'<a class="{classes} photo" href="{photo.group(1)}">{body}</a>'
    if last:
        classes += " tail"
    return f'<div class="{classes}"><span>{body}</span></div>'


def render_texts(block: str) -> str:
    """Render a text thread from a {{texts}} block: `@ <time>` is a timestamp,
    `< <text>` a received bubble, `> <text>` a sent bubble."""
    kinds = {"< ": "received", "> ": "sent"}
    lines = [line for raw in block.splitlines() if (line := raw.strip())]
    marks = [line[:2] for line in lines]
    nodes: list[str] = []
    for at, line in enumerate(lines):
        mark, text = line[:2], line[2:].strip()
        if mark == "@ ":
            day, _, time = html.escape(text).partition(" ")
            nodes.append(f'<div class="stamp"><b>{day}</b> {time}</div>')
        elif mark in kinds:
            first = at == 0 or marks[at - 1] != mark
            last = at == len(lines) - 1 or marks[at + 1] != mark
            nodes.append(bubble_markup(kinds[mark], inline_markdown(text), first, last))
        else:
            raise ValueError(f"texts: line must start with '@ ', '< ' or '> ': {line!r}")
    return "\n".join([
        THREAD_STYLE,
        '<section class="thread" aria-label="Text messages">',
        *nodes,
        "</section>",
        PHOTO_SCRIPT,
    ])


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
    row_parts = []
    for post in posts:
        photo = ""
        lead = LEAD_IMAGE.search(post.body)
        if lead:
            alt = html.escape(lead.group(1) or post.title, quote=True)
            src = html.escape(lead.group(2), quote=True)
            # The first photo is the listing's largest element; do not defer it.
            loading = ' loading="lazy"' if row_parts else ' fetchpriority="high"'
            photo = (
                f'<a class="post-photo" href="/blog/{post.slug}/">'
                f'<img src="{src}" alt="{alt}"{image_size(lead.group(2))}{loading} decoding="async"></a>'
            )
        row_parts.append(
            f'<div class="post-row"><span class="post-d">{post.date}</span>'
            f'<div class="post-body"><div class="post-title"><a href="/blog/{post.slug}/">'
            f'{html.escape(post.title)}</a></div><p class="post-desc">'
            f'{html.escape(post.description)}</p>{photo}</div></div>'
        )
    rows = "\n".join(row_parts) or '<p style="color:var(--dim);font-size:14px;font-style:italic">No posts yet.</p>'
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
