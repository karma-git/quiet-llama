#!/usr/bin/env python3
"""Build the Quiet Llama GitHub Wiki. No network, templates or third-party packages."""

import argparse
import hashlib
import re
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from catalog import ROOT, SECTIONS, TOPICS

REPO = "https://github.com/karma-git/quiet-llama"
WIKI = REPO + "/wiki/"
MARK = "<!-- quiet-llama/wiki "
LINK = re.compile(r"(`+).*?\1|\]\(([^\s)]+)\)")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
WIKI_LINK = re.compile(r"\]\(" + re.escape(WIKI) + r"([^)#?]+)")


def link(label, name):
    return f"[{label}]({WIKI}{name})"


def sidebar():
    items = [link("**Quiet Llama**", "Home"), ""]
    items.extend(f"- {link(title, name)}" for name, title in SECTIONS.items())
    return "\n".join(items)


def sources():
    paths = {}
    names = set()
    for section, topics in [(None, {"Home": "docs/README.md"}), *TOPICS.items()]:
        for topic, file in topics.items():
            if not re.fullmatch(r"[a-zA-Z0-9-]+", topic) or topic.casefold() in names:
                raise ValueError(f"Invalid or duplicate wiki name: {topic}")
            names.add(topic.casefold())
            path = ROOT / file
            if (
                path in paths
                or not path.is_file()
                or path.resolve() != path
                or not path.is_relative_to(ROOT)
            ):
                raise ValueError(f"Missing, duplicate or unsafe source: {file}")
            paths[path] = (section, topic)
    for folder in ("docs", "notes/istio/notes"):
        for path in (ROOT / folder).rglob("*.md"):
            if path not in paths:
                raise ValueError(f"Page outside the wiki catalog: {path.relative_to(ROOT)}")
    return paths


def rewrite(body, source, paths):
    def replace(match):
        if not (href := match[2]):
            return match[0]  # Inline code
        url = urlsplit(href)
        if url.scheme in ("https", "http", "mailto"):
            return match[0]
        if url.netloc or url.scheme or url.path.startswith("/"):
            raise ValueError(f"{source}: unsupported link {href}")
        target = (source.parent / unquote(url.path)).resolve() if url.path else source
        if not target.is_relative_to(ROOT) or not target.exists():
            raise ValueError(f"{source}: unresolved link {href}")
        if url.fragment and target.suffix == ".md":
            check_anchor(target, unquote(url.fragment))
        if not url.path:
            return match[0]
        if target in paths:
            output = WIKI + paths[target][1]
        else:
            kind = "tree" if target.is_dir() else "blob"
            output = f"{REPO}/{kind}/main/{quote(target.relative_to(ROOT).as_posix())}"
        return "](" + output + href[len(url.path) :] + ")"

    lines = []
    fence = None
    for line in body.splitlines():
        if marker := FENCE.match(line):
            if not fence:
                fence = marker[1]
            elif marker[1].startswith(fence) and line.strip() == marker[1]:
                fence = None
            lines.append(line)
        elif fence:
            lines.append(line)
        else:
            lines.append(LINK.sub(replace, line))
    if fence:
        raise ValueError(f"{source}: unclosed code fence")
    return "\n".join(lines)


def check_anchor(path, anchor):
    headings = re.findall(r"^#{1,6}\s+(.+)$", path.read_text(encoding="utf-8"), re.MULTILINE)
    if anchor not in {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings}:
        raise ValueError(f"Missing heading {path}#{anchor}")


def build():
    pages = {"_Sidebar": sidebar()}
    paths = sources()
    for path, (section, topic) in paths.items():
        body = path.read_text(encoding="utf-8").strip()
        if not body.startswith("# ") or "\n" not in body:
            raise ValueError(f"{path}: expected a title and body")
        header = []
        if section:
            header.append(link("Quiet Llama", "Home"))
            if topic != section:
                header.append(link(SECTIONS[section], section))
        if topic.startswith("Freefall-"):
            heading, _, content = body.partition("\n")
            body = (
                f"{heading}\n\nRun helper commands from `skills/freefall/`.\n\n{content.lstrip()}"
            )
        footer = []
        if section == "Learn" and topic != "Learn":
            topics = list(TOPICS[section])
            i = topics.index(topic)
            footer.append(link("← Previous", topics[i - 1]))
            if i + 1 < len(topics):
                footer.append(link("Next →", topics[i + 1]))
        footer.append(f"[Source]({REPO}/blob/main/{quote(path.relative_to(ROOT).as_posix())})")
        parts = [" / ".join(header), rewrite(body, path, paths), "---", " · ".join(footer)]
        pages[topic] = "\n\n".join(part for part in parts if part)
    validate(pages)
    return {f"{name}.md": stamp(text.rstrip() + "\n") for name, text in pages.items()}


def validate(pages):
    links = {name: set(WIKI_LINK.findall(body)) for name, body in pages.items()}
    for name, targets in links.items():
        if missing := targets - pages.keys() - {"_new"}:
            raise ValueError(f"{name}: unknown wiki pages {sorted(missing)}")
    todo = ["Home"]
    seen = set()
    while todo:
        current = todo.pop()
        seen.add(current)
        todo.extend(links[current] - seen - {"_new", "_Sidebar"})
    if orphaned := pages.keys() - seen - {"_Sidebar"}:
        raise ValueError(f"Unreachable wiki pages: {sorted(orphaned)}")


def stamp(body):
    return f"{MARK}{hashlib.sha256(body.encode()).hexdigest()} -->\n\n{body}"


def write(target, pages):
    """Update owned files only, and refuse collisions before writing anything."""
    target.mkdir(parents=True, exist_ok=True)
    owned = set()
    reserved = {Path(key).stem.casefold() for key in pages}
    for file in target.iterdir():
        if file.name == ".git":
            continue
        if file.is_symlink():
            raise ValueError(f"Refusing a symlink in the wiki: {file.name}")
        if file.suffix.lower() not in (
            ".md",
            ".markdown",
            ".mdown",
            ".textile",
            ".rst",
            ".org",
            ".asciidoc",
            ".adoc",
        ):
            continue
        text = file.read_text(encoding="utf-8")
        if (
            file.suffix == ".md"
            and text.startswith(MARK)
            and stamp(text.partition("\n\n")[2]) == text
        ):
            owned.add(file.name)
        elif file.name == "Home.md" and text.strip() in {
            "Quiet Llama",
            "# Quiet Llama",
            "Welcome to the quiet-llama wiki!",
        }:
            continue
        elif text.startswith(MARK) or file.stem.replace(" ", "-").casefold() in reserved:
            raise ValueError(
                f"Unmanaged or edited page {file.name}. Preserve its edits before syncing."
            )
    for name in owned - pages.keys():
        (target / name).unlink()
    for name, content in pages.items():
        if not (target / name).is_file() or (target / name).read_text(encoding="utf-8") != content:
            (target / name).write_text(content, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="preview directory or clean .wiki.git checkout")
    args = parser.parse_args()
    pages = build()
    if args.output:
        write(args.output, pages)
        print(f"Output: {args.output}")
    print(f"Verified {len(pages) - 1} Wiki pages and the sidebar.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        raise SystemExit(f"Wiki sync stopped: {exc}") from exc
