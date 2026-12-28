#!/usr/bin/env python3
"""Build a bilingual GitHub Wiki. No network, templates or third-party packages."""

import argparse
import hashlib
import re
import subprocess
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from catalog import LANGS, ROOT, SECTIONS, TOPICS

REPO = "https://github.com/karma-git/quiet-llama"
WIKI = REPO + "/wiki/"
MARK = "<!-- quiet-llama/wiki "
LINK = re.compile(r"(`+).*?\1|\]\(([^\s)]+)\)")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
WIKI_LINK = re.compile(r"\]\(" + re.escape(WIKI) + r"([^)#?]+)")
LANG_NAMES = ("English", "Русский")


def slug(lang, topic):
    return f"{lang.upper()}-{topic}"


def link(label, name):
    return f"[{label}]({WIKI}{name})"


def nav(lang, section, topic):
    switch = " · ".join(
        f"**{label}**" if code == lang else link(label, slug(code, topic))
        for code, label in zip(LANGS, LANG_NAMES)
    )
    home = link("Quiet Llama", "Home")
    if section != topic:
        home += " / " + link(SECTIONS[section][LANGS.index(lang)], slug(lang, section))
    return f"{home} · {switch}"


def landing():
    rows = ["| English | Русский |", "| --- | --- |"]
    for section, (en, ru) in SECTIONS.items():
        rows.append(f"| {link(en, slug('en', section))} | {link(ru, slug('ru', section))} |")
    table = "\n".join(rows)
    home = f"""# Quiet Llama

Install a plugin, work on the code or try Istio in a disposable cluster. Choose a guide in your language.

Установите плагин, внесите изменения в код или попробуйте Istio в одноразовом кластере. Выберите раздел на своём языке.

{table}

## Quick links · Быстрые ссылки

| Project · Проект | English | Русский |
| --- | --- | --- |"""
    for name, title in [
        ("Node-Overview", "Headlamp · Node Overview"),
        ("Traefik", "Headlamp · Traefik"),
        ("Helm-Extra", "Helm Extra"),
        ("Vicinae", "Vicinae · Freefall"),
        ("Freefall", "Freefall Agent Skill"),
        ("Istio-k3d", "Istio · k3d"),
    ]:
        home += f"\n| {title} | {link('Open', slug('en', name))} | {link('Открыть', slug('ru', name))} |"
    home += f"\n\n[GitHub]({REPO}) · [Releases]({REPO}/releases) · [Issues]({REPO}/issues)"
    sidebar = [link("**Quiet Llama**", "Home")]
    for i, lang in enumerate(LANGS):
        sidebar.append(f"\n**{LANG_NAMES[i]}**\n")
        sidebar.extend(
            f"- {link(labels[i], slug(lang, name))}" for name, labels in SECTIONS.items()
        )
    return {"Home": home, "_Sidebar": "\n".join(sidebar)}


def sources():
    paths = {}
    names = set()
    for section, topics in TOPICS.items():
        for topic, files in topics.items():
            if not re.fullmatch(r"[a-zA-Z0-9-]+", topic) or topic.lower() in names:
                raise ValueError(f"Invalid or duplicate wiki name: {topic}")
            names.add(topic.lower())
            for lang, file in zip(LANGS, files, strict=True):
                path = ROOT / file
                if (
                    path in paths
                    or not path.is_file()
                    or path.resolve() != path
                    or not path.is_relative_to(ROOT)
                ):
                    raise ValueError(f"Missing, duplicate or unsafe {lang} source: {file}")
                paths[path] = (lang, section, topic)
    for folder in ("docs/en", "docs/ru", "notes/istio/notes"):
        for path in (ROOT / folder).rglob("*.md"):
            if path not in paths:
                raise ValueError(
                    f"Unpaired page outside the wiki catalog: {path.relative_to(ROOT)}"
                )
    return paths


def rewrite(body, source, paths):
    lang = paths[source][0]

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
            # The public destination may be the other language's source.
            if target in paths:
                _, section, topic = paths[target]
                target = ROOT / TOPICS[section][topic][LANGS.index(lang)]
            check_anchor(target, unquote(url.fragment))
        if not url.path:
            return match[0]
        if target in paths:
            output = WIKI + slug(lang, paths[target][2])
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
    pages = landing()
    paths = sources()
    for path, (lang, section, topic) in paths.items():
        body = path.read_text(encoding="utf-8").strip()
        if not body.startswith("# ") or "\n" not in body:
            raise ValueError(f"{path}: expected a title and body")
        heading, _, content = body.partition("\n")
        label = "Source" if lang == "en" else "Исходник"
        origin = f"[{label}]({REPO}/blob/main/{quote(path.relative_to(ROOT).as_posix())})"
        header = nav(lang, section, topic)
        if topic.startswith("Freefall-"):
            context = (
                "Run helper commands from" if lang == "en" else "Запускайте команды помощника из"
            )
            content = f"{context} `skills/freefall/`.\n\n{content.lstrip()}"
        if topic == "Istio-k3d":
            warning = (
                "Use only an isolated local cluster. Anyone who can reach the lab UI gets cluster-admin access."
                if lang == "en"
                else "Используйте только изолированный локальный кластер. Каждый, кто откроет интерфейс, получит права cluster-admin."
            )
            content = f"> **{warning}**\n\n{content.lstrip()}"
        content = rewrite(content.lstrip(), path, paths)
        footer = []
        if section == "Learn" and topic != "Learn":
            topics = list(TOPICS[section])
            i = topics.index(topic)
            footer.append(
                link("← Previous" if lang == "en" else "← Назад", slug(lang, topics[i - 1]))
            )
            if i + 1 < len(topics):
                footer.append(
                    link("Next →" if lang == "en" else "Далее →", slug(lang, topics[i + 1]))
                )
        footer.append(origin)
        pages[slug(lang, topic)] = f"{header}\n\n{heading}\n\n{content}\n\n---\n\n" + " · ".join(
            footer
        )
    validate(pages)
    return {f"{name}.md": stamp(text.rstrip() + "\n") for name, text in pages.items()}


def validate(pages):
    links = {name: set(WIKI_LINK.findall(body)) for name, body in pages.items()}
    for name, targets in links.items():
        if missing := targets - pages.keys() - {"_new"}:
            raise ValueError(f"{name}: unknown wiki pages {sorted(missing)}")
    for lang in LANGS:
        # A missing entry in a localized index must not hide behind its translation.
        prefix = lang.upper() + "-"
        todo = ["Home"]
        seen = set()
        while todo:
            current = todo.pop()
            seen.add(current)
            todo.extend(x for x in links[current] - seen if x.startswith(prefix))
        if orphaned := {x for x in pages.keys() - seen if x.startswith(prefix)}:
            raise ValueError(f"Unreachable {lang} pages: {sorted(orphaned)}")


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


def translation_warnings(changed):
    for topics in TOPICS.values():
        for en, ru in topics.values():
            if (en in changed) != (ru in changed):
                other = ru if en in changed else en
                print(
                    f"::warning file={other}::Only one language changed. Check the translation in {other}."
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="preview directory or clean .wiki.git checkout")
    parser.add_argument("--base", help="base commit for translation review warnings")
    args = parser.parse_args()
    pages = build()
    if args.base and args.base != "0" * 40:
        if not re.fullmatch("[0-9a-f]{40}", args.base):
            parser.error("--base requires a full commit SHA")
        changed = subprocess.check_output(
            ["git", "diff", "--name-only", args.base, "HEAD", "--"], cwd=ROOT, text=True
        )
        # A first import deliberately pairs new translations with existing READMEs.
        first_import = subprocess.run(
            ["git", "cat-file", "-e", f"{args.base}:docs/catalog.py"],
            cwd=ROOT,
            stderr=subprocess.DEVNULL,
            check=False,
        ).returncode
        if not first_import:
            translation_warnings(set(changed.splitlines()))
    if args.output:
        write(args.output, pages)
        print(f"Output: {args.output}")
    print(f"Verified {len(pages) - 2} localized pages, Home and sidebar.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        raise SystemExit(f"Wiki sync stopped: {exc}") from exc
