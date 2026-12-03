#!/usr/bin/env python3
"""Stage public guides for Quartz from their canonical Markdown files."""

import json
import posixpath
import re
import shutil
from pathlib import Path
from urllib.parse import quote, urlsplit

SITE = Path(__file__).resolve().parents[1]
REPO = SITE.parent
ISTIO = REPO / "notes/istio"
LANDING_PAGES = (Path("index.md"), Path("headlamp/index.md"))
GITHUB = "https://github.com/karma-git/quiet-llama/blob/main/"
PAGES = {
    REPO / "charts/extra/README.md": Path("helm-extra.md"),
    ISTIO / "README.md": Path("istio/index.md"),
    ISTIO / "labs/1-istio-k3d/README.md": Path("istio/k3d.md"),
    REPO / "headlamp/node-overview/README.md": Path("headlamp/node-overview.md"),
    REPO / "headlamp/traefik/README.md": Path("headlamp/traefik.md"),
    **{
        chapter: Path("istio") / chapter.name
        for chapter in sorted((ISTIO / "notes").glob("[0-9][0-9]-*.md"))
    },
}
MARKDOWN_LINK = re.compile(r"(\]\()([^\s)]+)(\))")
FENCE = re.compile(r"^\s*(`{3,}|~{3,})")


def rewrite_links(source, destination, body):
    def replace(match):
        opening, link, closing = match.groups()
        url = urlsplit(link)
        if url.scheme or url.netloc or not url.path:
            return match.group()
        target = (source.parent / url.path).resolve()
        if target in PAGES:
            path = posixpath.relpath(PAGES[target], destination.parent)
        else:
            if not target.is_file() or not target.is_relative_to(REPO):
                raise ValueError(f"{source.relative_to(REPO)}: unresolved link {link}")
            path = GITHUB + quote(target.relative_to(REPO).as_posix())
        fragment = f"#{url.fragment}" if url.fragment else ""
        return f"{opening}{path}{fragment}{closing}"

    lines = []
    fence = None
    for line in body.splitlines(keepends=True):
        marker = FENCE.match(line)
        if marker:
            delimiter = marker[1]
            if fence is None:
                fence = delimiter
            elif delimiter.startswith(fence) and line.strip() == delimiter:
                fence = None
            lines.append(line)
        else:
            lines.append(line if fence else MARKDOWN_LINK.sub(replace, line))
    return "".join(lines)


def main():
    staging = SITE / ".content"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir()
    for destination in LANDING_PAGES:
        target = staging / destination
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(SITE / "content" / destination, target)

    for source, destination in PAGES.items():
        heading, _, body = source.read_text(encoding="utf-8").partition("\n")
        if not heading.startswith("# "):
            raise ValueError(f"{source.relative_to(REPO)}: expected a level-one heading")
        title = json.dumps(heading.removeprefix("# "), ensure_ascii=False)
        path = staging / destination
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f"---\ntitle: {title}\n---\n\n{rewrite_links(source, destination, body.lstrip())}",
            encoding="utf-8",
        )
    print(f"Staged {len(PAGES) + len(LANDING_PAGES)} public documentation pages.")


if __name__ == "__main__":
    main()
