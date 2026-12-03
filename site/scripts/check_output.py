#!/usr/bin/env python3
"""Verify the Pages output, search index, and navigation."""

import json
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlsplit

from prepare_content import LANDING_PAGES, PAGES, SITE

OUTPUT = SITE / "public"
SITE_URL = "https://karma-git.github.io/quiet-llama/"


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = set()
        self.links = []
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs["href"])


expected = {path.with_suffix("").as_posix() for path in (*LANDING_PAGES, *PAGES.values())}
index = json.loads((OUTPUT / "static/contentIndex.json").read_text(encoding="utf-8"))
if set(index) != expected:
    raise SystemExit(f"Unexpected search index pages: {set(index) ^ expected}")

pages = {path: Page(path) for path in OUTPUT.rglob("*.html")}
actual = {path.relative_to(OUTPUT).with_suffix("").as_posix() for path in pages}
if actual != expected | {"404"}:
    raise SystemExit(f"Unexpected HTML pages: {actual ^ (expected | {'404'})}")

for path, page in pages.items():
    relative = path.relative_to(OUTPUT).as_posix()
    for href in page.links:
        url = urlsplit(urljoin(SITE_URL + relative, href))
        if url.netloc != "karma-git.github.io" or not url.path.startswith("/quiet-llama/"):
            continue
        target = OUTPUT / unquote(url.path.removeprefix("/quiet-llama/"))
        if target.is_dir():
            target /= "index.html"
        elif not target.suffix:
            target = target.with_suffix(".html")
        if not target.is_file():
            raise SystemExit(f"Broken documentation link in {relative}: {href}")
        if url.fragment and target in pages and unquote(url.fragment) not in pages[target].ids:
            raise SystemExit(f"Broken heading link in {relative}: {href}")

print(f"Verified {len(expected)} pages, the search index, and all internal links.")
