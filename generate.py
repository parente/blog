#!/usr/bin/env python
"""Renders my blog."""

import argparse
import contextlib
import functools
import glob
import http.server
import os
import re
import shutil
import threading
import traceback
import webbrowser
from datetime import datetime
from os.path import join
from typing import Any, NotRequired, TypedDict, cast

import mako.lookup
import mako.template
import markdown

# Default to my blog configuration, but let env vars override
SITE_AUTHOR = os.environ.get("SITE_AUTHOR", "Peter Parente")
SITE_NAME = os.environ.get("SITE_NAME", "parente.dev")
SITE_ROOT = os.environ.get("SITE_ROOT", "")
SITE_DOMAIN = os.environ.get("SITE_DOMAIN", "blog.parente.dev")

# Constants
STATIC_DIR = "static"
TEMPLATES_DIR = "templates"
PAGES_DIR = "pages"
OUT_DIR = "_output"

# Configure mako to look in the templates directory
TMPL_LOOKUP = mako.lookup.TemplateLookup(
    directories=[join(".", TEMPLATES_DIR)],
    output_encoding="utf-8",
    encoding_errors="replace",
)


class Page(TypedDict):
    """A page on the site.

    Reminder: All types are parsed as strings by python-markdown.
    """

    # Allow comments on the page
    allow_comments: NotRequired[str | bool]
    # Author of the page, if different from SITE_AUTHOR
    author: NotRequired[str]
    # Brief introductory comment above the start of a page *in HTML*
    author_comment: NotRequired[str]
    # Understated right-aligned aside for the Blog section on the home page
    blog_lead: NotRequired[str]
    # YYYY-MM-DD date of the page (parsed to datetime by org_pages)
    date: NotRequired[str | datetime]
    # A brief summary of the page
    excerpt: str
    # The rendered HTML of the page
    html: NotRequired[str]
    # Short intro line for the home page *in HTML*
    intro: NotRequired[str]
    # Understated right-aligned aside for the Lately section on the home page
    lately_lead: NotRequired[str]
    # The next page in chronological series of pages
    next: Page
    # Flag to skip rendering the page
    skip: NotRequired[str | bool]
    # The URL slug of the page
    slug: str
    # The path containing the source document of the page
    src: str
    # The template to use to render the page
    template: NotRequired[str]
    # The title of the page
    title: str


def copyinto(src: str, dst: str, symlinks=False, ignore=None):
    """
    Copy files and subdirectories from src into dst.

    http://stackoverflow.com/questions/1868714/how-do-i-copy-an-entire-directory-of-files-into-an-existing-directory-using-pyth
    """
    for item in os.listdir(src):
        s = os.path.join(src, item)
        d = os.path.join(dst, item)
        if os.path.isdir(s):
            shutil.copytree(s, d, symlinks, ignore)
        else:
            shutil.copy2(s, d)


def save_rss(pages: list[Page]):
    """Save a RSS document listing all of the pages."""
    rss_tmpl = TMPL_LOOKUP.get_template("rss.mako")
    xml = rss_tmpl.render(
        site_domain=f"https://{SITE_DOMAIN}",
        site_name=SITE_NAME,
        site_root=SITE_ROOT,
        latest_pages=[page for page in pages[:10] if "date" in page],
    )
    os.mkdir(join(OUT_DIR, "feed"))
    with open(join(OUT_DIR, "feed", "index.xml"), "wb") as f:
        f.write(xml)


def save_atom(pages: list[Page]):
    """Save an Atom document listing of all of the pages."""
    atom_tmpl = TMPL_LOOKUP.get_template("atom.mako")
    xml = atom_tmpl.render(
        site_author=SITE_AUTHOR,
        site_domain=f"https://{SITE_DOMAIN}",
        site_name=SITE_NAME,
        site_root=SITE_ROOT,
        latest_pages=[page for page in pages[:10] if "date" in page],
    )
    os.makedirs(join(OUT_DIR, "feed", "atom"))
    with open(join(OUT_DIR, "feed", "atom", "index.xml"), "wb") as f:
        f.write(xml)


def save_archive(pages: list[Page]):
    """Save an HTML document listing all of the pages."""
    archive_tmpl = TMPL_LOOKUP.get_template("archive.mako")
    html = archive_tmpl.render(
        site_name=SITE_NAME,
        site_root="..",
        all_pages=pages,
        active_nav="posts",
    )
    os.makedirs(join(OUT_DIR, "posts"))
    with open(join(OUT_DIR, "posts", "index.html"), "wb") as f:
        f.write(html)


def save_home(pages: list[Page]):
    """Save the home page as index.html."""
    home_src = join(PAGES_DIR, "home")
    page: dict[str, Any] = {}
    MarkdownParser().execute(home_src, page)
    if "html" not in page:
        raise RuntimeError("Nothing rendered HTML for " + home_src)

    home_tmpl = TMPL_LOOKUP.get_template("home.mako")
    recent_posts = [p for p in pages if "date" in p][:5]
    html = home_tmpl.render(
        site_name=SITE_NAME,
        site_root=".",
        page=cast(Page, page),
        recent_posts=recent_posts,
        all_pages=pages,
        active_nav="home",
    )
    print("Saving", home_src, "as home")
    copyinto(home_src, OUT_DIR)
    os.remove(join(OUT_DIR, "index.md"))
    with open(join(OUT_DIR, "index.html"), "wb") as f:
        f.write(html)


def save_html(pages: list[Page]):
    """Save every page as an HTML document."""
    for page in pages:
        in_tree = page["src"]
        out_tree = join(OUT_DIR, page["slug"])
        print("Saving", out_tree)

        tmpl_name = page.get("template", "page.mako")
        page_tmpl = TMPL_LOOKUP.get_template(tmpl_name)
        active_nav = "posts" if "date" in page else page["slug"]
        html = page_tmpl.render(
            site_name=SITE_NAME,
            site_root="..",
            page=page,
            all_pages=pages,
            active_nav=active_nav,
        )
        shutil.copytree(in_tree, out_tree)
        with open(join(out_tree, "index.html"), "wb") as f:
            f.write(html)


def org_pages(pages: list[Page]):
    """Sort pages from newest to oldest.

    Use the `date` key for sorting. Add a `next` key to link one page to the next.
    """
    for page in pages:
        date = page.get("date")
        if isinstance(date, str):
            page["date"] = datetime.strptime(date, "%Y-%m-%d")

    def page_date(page: Page) -> datetime:
        date = page.get("date")
        return date if isinstance(date, datetime) else datetime(1900, 1, 1)

    pages.sort(key=page_date, reverse=True)
    for i, page in enumerate(pages):
        with contextlib.suppress(IndexError):
            page["next"] = pages[i + 1]


class MarkdownParser:
    def __init__(self):
        self.md = markdown.Markdown(
            extensions=[
                "meta",
                "fenced_code",
                "codehilite",
                "footnotes",
                "sane_lists",
            ],
            output_format="html",
        )

    def execute(self, path: str, page: dict[str, Any]):
        """Parse an md file in the path and update the page with its HTML rendered content and
        metadata."""
        # Don't leave conversion state across pages (e.g., footnotes)
        self.md.reset()

        fn = join(path, "index.md")
        if not os.path.isfile(fn):
            return
        with open(fn) as f:
            print("Processing", path, "as Markdown")
            text = f.read()
        html = self.md.convert(text)
        meta: dict[str, list[str]] = getattr(self.md, "Meta", {})
        for key, value in meta.items():
            page[key] = " ".join(value)

        # Populate fields expected by the templates
        if "author" not in page:
            page["author"] = SITE_AUTHOR
        if "excerpt" not in page:
            page["excerpt"] = self._build_excerpt(text)
        if "allow_comments" not in page:
            page["allow_comments"] = True
        elif isinstance(page["allow_comments"], str):
            page["allow_comments"] = page["allow_comments"].lower() in (
                "true",
                "yes",
                "1",
            )
        page["src"] = path
        page["slug"] = self._build_page_slug(page)
        page["html"] = html

    def _build_page_slug(self, page: dict[str, Any]):
        """Build a slug for the page using the non-date portion of the subdirector."""
        slug = os.path.basename(page["src"])
        return m.group(1) if (m := re.match(r"\d{8}-(.*)", slug)) is not None else slug

    def _build_excerpt(self, text: str):
        """Build an excerpt from the first non-blank line after the first blank line separating the
        metadata from the content of the doc."""
        lines = []
        prior = None

        for line in text.split("\n"):
            line = line.strip()
            if line != prior or line != "":
                lines.append(line)
            prior = line
        start = lines.index("")
        try:
            end = lines.index("", start + 1)
        except ValueError:
            end = None
        return self.md.convert("\n".join(lines[start + 1 : end]))


def load_pages() -> list[Page]:
    """Parse data and metadata for all pages.

    Iterate over the page directories. Pass the page source document and in-memory page
    representation to all parsers. Raise a RuntimeError if no parser emits HTML for the page.
    """
    pages: list[Page] = []
    handlers = [MarkdownParser()]
    for path in glob.glob(join(PAGES_DIR, "*")):
        if os.path.basename(path) == "home":
            continue
        page: dict[str, Any] = {}
        for handler in handlers:
            handler.execute(path, page)
        if "skip" in page:
            continue
        elif "html" not in page:
            raise RuntimeError("Nothing rendered HTML for " + path)
        pages.append(cast(Page, page))
    return pages


def save_static():
    """Duplicate the static directory in the output directory."""
    shutil.copytree(STATIC_DIR, join(OUT_DIR, STATIC_DIR))
    shutil.copy2(join(STATIC_DIR, "favicon.ico"), join(OUT_DIR, "favicon.ico"))


def clean():
    """Remove the output directory."""
    shutil.rmtree(OUT_DIR, True)


def main():
    """Clean and build the blog site in the output directory."""
    clean()
    save_static()
    pages = load_pages()
    org_pages(pages)
    save_html(pages)
    save_home(pages)
    save_archive(pages)
    save_rss(pages)
    save_atom(pages)


def _snapshot_sources() -> dict[str, int]:
    """Return a mapping of source file paths to their modification times (ns)."""
    snapshot: dict[str, int] = {}
    for root_dir in (PAGES_DIR, TEMPLATES_DIR, STATIC_DIR):
        for dirpath, _, filenames in os.walk(root_dir):
            for name in filenames:
                path = join(dirpath, name)
                with contextlib.suppress(OSError):
                    snapshot[path] = os.stat(path).st_mtime_ns
    return snapshot


class _ReusableThreadingHTTPServer(http.server.ThreadingHTTPServer):
    allow_reuse_address = True


def serve(port: int = 8000, open_browser: bool = False):
    """Build the site, serve it over HTTP, and rebuild when source files change."""
    build_lock = threading.Lock()
    stop_event = threading.Event()

    with build_lock:
        main()

    def watch():
        last = _snapshot_sources()
        while not stop_event.wait(0.3):
            current = _snapshot_sources()
            if current != last:
                last = current
                print("\nChanges detected, rebuilding...")
                with build_lock:
                    try:
                        main()
                        print("Rebuild complete.")
                    except Exception:
                        traceback.print_exc()

    class _Handler(http.server.SimpleHTTPRequestHandler):
        def do_GET(self):
            with build_lock:
                super().do_GET()

        def do_HEAD(self):
            with build_lock:
                super().do_HEAD()

    watcher = threading.Thread(target=watch, daemon=True)
    watcher.start()

    handler = functools.partial(_Handler, directory=OUT_DIR)
    url = f"http://localhost:{port}/"
    with _ReusableThreadingHTTPServer(("127.0.0.1", port), handler) as server:
        print(
            f"\nServing {OUT_DIR}/ at {url} "
            f"(watching {PAGES_DIR}/, {TEMPLATES_DIR}/, {STATIC_DIR}/)"
        )
        if open_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nStopping server.")
        finally:
            stop_event.set()


def cli():
    """Parse CLI arguments and run either a one-shot build or the live-rebuild server."""
    parser = argparse.ArgumentParser(description="Build or serve the blog.")
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Serve the built site locally and rebuild on source file changes.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port for the local dev server (default: 8000).",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Open the local dev server URL in the default browser.",
    )
    args = parser.parse_args()
    if args.serve:
        serve(port=args.port, open_browser=args.open)
    else:
        main()


if __name__ == "__main__":
    cli()
