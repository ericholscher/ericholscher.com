"""The site's own Sphinx hooks: trail pages, photo rows, the redirect stubs, and the data files.

conf.py is for settings only. Site data and copy live in their own files: _data/ for the
Adventures timeline, map, topics, and favorite posts, and redirects.yml at the repo root.
"""

import datetime
import os
import re
from pathlib import Path

import yaml
from sphinx.util import logging

from docutils import nodes
from docutils.parsers.rst import Directive

import topo_trails
import topo_trips

logger = logging.getLogger(__name__)


def topo_data_context(app, pagename, templatename, context, doctree):
    context.update(app.topo_data)


# The footer's build stamp: when the site was built and, on Read the Docs, from which commit.
def topo_build_stamp(app):
    commit = os.environ.get("READTHEDOCS_GIT_COMMIT_HASH", "")
    repo = os.environ.get("READTHEDOCS_GIT_CLONE_URL", "").removesuffix(".git")
    app.topo_data["topo_build"] = {
        "date": datetime.date.today(),
        "commit": commit[:7],
        "url": f"{repo}/commit/{commit}" if commit and repo.startswith("https://github.com/") else "",
    }


# Redirects live in redirects.yml at the repo root, synced to Read the Docs by a GitHub workflow.
# Until that sync has a token, each redirect also gets a meta-refresh page at its old URL, unless
# a real page is still there. Read the Docs only redirects URLs that 404, so drop these pages
# once the sync is running.
def topo_redirect_pages(app):
    redirects = yaml.safe_load((Path(app.confdir).parent / "redirects.yml").read_text())
    for r in redirects:
        old, new = (r[k].strip("/") for k in ("from_url", "to_url"))
        docs = app.env.found_docs
        if r["type"] == "page" and old not in docs and f"{old}/index" not in docs:
            if f"{new}/index" in docs:
                new = f"{new}/index"
            yield (old, {"redirect": new or app.config.root_doc}, "topo/redirect.html")


# Excerpts on the home page: a post's opening text, ended at the last full sentence that fits,
# so it doesn't stop mid-thought. A first sentence too long to fit falls back to a word break.
TOPO_SENTENCE_END = re.compile(r"[.!?][\"”’)]*(?=\s)")


def topo_excerpt(text, limit=220):
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    ends = [m.end() for m in TOPO_SENTENCE_END.finditer(text[: limit + 1])]
    if ends and ends[-1] >= limit // 3:
        return text[: ends[-1]]
    return text[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"


# The Adventures page is one list of trips by year, built from trips.json, hikes.json, and
# places.json by topo_trips.build (see that module for how entries land in trips). The world map
# and the long ones link into that list, so everything counts the same trips.
def topo_trip_log(app):
    data = app.topo_data
    trips, years, problems = topo_trips.build(data["topo_hikes"], data["topo_places"], data["topo_trips"])
    for problem in problems:
        logger.warning("trips.json: %s", problem)
    maps = Path(app.srcdir, "_static", "maps")
    for t in trips:
        if t["map"] and not (maps / f"{t['slug']}.svg").exists():
            logger.warning("No map for the trip %s: run scripts/trip_maps.py", t["slug"])
        # The topo maps from scripts/trip_topo.py: a card for the home page, and a wider one for the
        # Adventures page, where trip-map.js swaps in a live map, drawn from "geo", when it's opened.
        t["topo"] = bool(t["map"]) and (maps / f"{t['slug']}-topo.webp").exists() and (maps / f"{t['slug']}-card.webp").exists()
        if t["map"] and not t["topo"]:
            logger.warning("No topo map for the trip %s: run scripts/trip_topo.py", t["slug"])
        if t["map"]:
            t["geo"] = topo_trips.trip_geo(t, data["topo_trip_shapes"])
    data["topo_trip_list"] = trips
    data["topo_log"] = years


# Trail pages: one per long trail, from trails.json and the routes scripts/trail_routes.py traced
# (see topo_trails). A page holds a trail directive where its map, profile, and nights go.
TOPO_TRAIL_SLOT = re.compile(r'<div class="topo-trail-slot" data-trail="([a-z0-9-]+)"></div>')


class Trail(Directive):
    """A long trail's map, elevation profile, passes, and nights."""

    required_arguments = 1

    def run(self):
        return [nodes.raw("", f'<div class="topo-trail-slot" data-trail="{self.arguments[0]}"></div>', format="html")]


def topo_trail_views(app):
    data = app.topo_data
    views, problems = topo_trails.build(data["topo_trails"], data["topo_trail_routes"], data["topo_hikes"])
    for problem in problems:
        logger.warning("trails.json: %s", problem)
    for slug in views:
        if not Path(app.srcdir, "_static", "trails", f"{slug}-relief.webp").exists():
            logger.warning("No relief for the trail %s: run scripts/trail_routes.py", slug)
    data["topo_trail_views"] = views


def topo_trail_page(app, pagename, templatename, context, doctree):
    body = context.get("body", "")
    m = TOPO_TRAIL_SLOT.search(body)
    if not m:
        return
    trail = app.topo_data["topo_trail_views"].get(m.group(1))
    if not trail:
        logger.warning("%s: no trail %s in trails.json", pagename, m.group(1))
        return
    html = app.builder.templates.render("topo/trail.html", {**context, "trail": trail})
    context["body"] = body[: m.start()] + html + body[m.end():]


# Each press.yml entry names the post it covered: a docname here, or a URL elsewhere.
# Each hn.yml thread and mastodon.yml share names a post here.
def topo_check_press(app, env):
    for item in app.topo_data["topo_press"]:
        post = item["post"]
        if post.startswith("http"):
            if not item.get("post_title"):
                logger.warning(f"press.yml: {item['url']} links to {post} but has no post_title")
        elif post not in env.found_docs:
            logger.warning(f"press.yml: {item['url']} names {post}, which is not a page on this site")
    for item in app.topo_data["topo_hn"] + app.topo_data["topo_mastodon"]:
        if item["post"] not in env.found_docs:
            logger.warning(f"hn.yml/mastodon.yml: {item['url']} names {item['post']}, which is not a page on this site")


# Posts Eric wrote on the company blogs, from _data/elsewhere.yml (written by
# scripts/company_posts.py). The archive lists them by year beside his own posts, linking out:
# they aren't pages here, so they stay out of the feed, topics, and post counts.
def topo_with_elsewhere(archive, elsewhere):
    """The archive's years, newest first, as (year, collection, rows): rows are this site's posts
    and the posts elsewhere, newest first, each a (post, None) or (None, item) pair. A year with
    only posts elsewhere has no collection, since ABlog has no page for it."""
    years = {int(c.name): c for c in archive if c}
    items = {}
    for item in elsewhere or []:
        items.setdefault(item["date"].year, []).append(item)

    def when(row):
        post, item = row
        return post.date.date() if post else item["date"]

    for year in sorted(years.keys() | items.keys(), reverse=True):
        coll = years.get(year)
        rows = [(p, None) for p in coll or []] + [(None, i) for i in items.get(year, [])]
        yield year, coll, sorted(rows, key=when, reverse=True)


def topo_template_filters(app):
    if hasattr(app.builder, "templates"):
        filters = app.builder.templates.environment.filters
        filters["topo_excerpt"] = topo_excerpt
        filters["topo_with_elsewhere"] = topo_with_elsewhere


def topo_photo_rows(app, doctree, docname):
    """Size each photo in a topo-photos row by its aspect ratio, so the row shares one height uncropped."""
    import imagesize

    for row in doctree.findall(nodes.container):
        if "topo-photos" not in row["classes"]:
            continue
        figures = [f for f in row.children if isinstance(f, nodes.figure)]
        ratios = []
        for fig in figures:
            img = next(fig.findall(nodes.image), None)
            src = img and img.get("candidates", {}).get("*")
            w, h = imagesize.get(str(Path(app.srcdir, src))) if src else (-1, -1)
            ratios.append(w / h if w > 0 and h > 0 else None)
        if len(figures) < 2 or None in ratios:
            continue
        gaps = (len(figures) - 1) * 12  # matches the row's gap in topo.css
        for fig, r in zip(figures, ratios):
            fig["width"] = f"calc((100% - {gaps}px) * {r / sum(ratios):.4f})"


# Dark-mode code colors. Sphinx's own pygments_dark_style links its sheet for any dark device, print
# included, which turned printed code pale; this one is screen only, on the same terms as topo.css.
PYGMENTS_DARK = "zenburn"
DARK = "@media screen and (prefers-color-scheme: dark) {{ @supports (color: color-mix(in srgb, red, blue)) {{\n{}\n}} }}\n"


def topo_pygments_dark(app):
    if app.builder.format != "html":
        return
    from pygments.formatters import HtmlFormatter

    # Token colors only; the background and line spacing stay topo.css's.
    rules = HtmlFormatter(style=PYGMENTS_DARK).get_token_style_defs(".highlight")
    # zenburn's bold red for lexer errors shouts on old posts whose snippets don't parse.
    rules.append(".highlight .err { color: inherit; font-weight: inherit; }")
    # Written before the pages, so Sphinx can version its link for cache busting.
    static = Path(app.outdir, "_static")
    static.mkdir(parents=True, exist_ok=True)
    (static / "pygments-dark.css").write_text(DARK.format("\n".join(rules)))


def setup(app):
    # Each file in site/_data is exposed to templates as topo_<name>. YAML is a superset of JSON.
    app.topo_data = {f"topo_{f.stem}": yaml.safe_load(f.read_text()) for f in Path(app.srcdir, "_data").iterdir()}
    topo_build_stamp(app)
    app.connect("html-page-context", topo_data_context)
    app.connect("html-collect-pages", topo_redirect_pages)
    app.add_directive("trail", Trail)
    app.connect("html-page-context", topo_trail_page)
    app.connect("doctree-resolved", topo_photo_rows)
    app.connect("builder-inited", topo_template_filters)
    app.connect("builder-inited", topo_trip_log)
    app.connect("builder-inited", topo_trail_views)
    app.connect("env-check-consistency", topo_check_press)
    app.add_css_file("pygments-dark.css")
    app.connect("builder-inited", topo_pygments_dark)
    return {"parallel_read_safe": True, "parallel_write_safe": True}
