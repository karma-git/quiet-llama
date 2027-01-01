"""Regression tests for the publication boundary, routing and synchronization."""

import tempfile
import unittest
from itertools import pairwise
from pathlib import Path
from unittest.mock import patch

import wiki


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = wiki.build()
        cls.paths = wiki.sources()

    def test_inventory_and_sources(self):
        expected = {"_Sidebar.md"}
        for path, (section, topic) in self.paths.items():
            name = topic + ".md"
            expected.add(name)
            origin = f"{wiki.REPO}/blob/main/{path.relative_to(wiki.ROOT).as_posix()}"
            self.assertIn(f"[Source]({origin})", self.pages[name])
            if section:
                for index in ("Home.md", "_Sidebar.md"):
                    self.assertIn(wiki.WIKI + section + ")", self.pages[index])
        self.assertEqual(self.pages.keys(), expected)
        self.assertEqual(self.pages, wiki.build())

    def test_repository_navigation(self):
        readme = wiki.ROOT / "README.md"
        text = wiki.rewrite(readme.read_text(encoding="utf-8"), readme, self.paths)
        targets = set(wiki.WIKI_LINK.findall(text))
        self.assertTrue(wiki.SECTIONS.keys() <= targets)
        self.assertFalse(targets - {Path(page).stem for page in self.pages})

    def test_home_table_column_counts(self):
        tables = [block for block in self.pages["Home.md"].split("\n\n") if block.startswith("|")]
        self.assertEqual(len(tables), 2)
        for table in tables:
            header, divider, *rows = table.splitlines()
            width = header.count("|")
            self.assertEqual(divider, "|" + " --- |" * (width - 1))
            for row in rows:
                self.assertEqual(row.count("|"), width, row)

    def test_component_guides_and_chapters(self):
        for name in (
            "Users",
            "Developers",
            "Headlamp",
            "Node-Overview",
            "Traefik",
            "Helm-App",
            "Helm-Extra",
            "Develop-Helm-App",
            "Learn",
            "Istio",
            "Istio-k3d",
            "Freefall",
            "BWS-Secrets",
            "BWS-Secrets-Setup",
            "BWS-Secrets-Platforms",
            "Audio-Recorder",
            "Vicinae",
            "Releases",
            "Wiki",
        ):
            self.assertIn(name + ".md", self.pages)
        for chapter in range(1, 12):
            self.assertIn(f"Istio-{chapter:02}.md", self.pages)
        self.assertIn(wiki.WIKI + "Helm-Extra)", self.pages["Istio-k3d.md"])
        self.assertIn("cluster-admin", self.pages["Istio-k3d.md"])
        self.assertIn(
            "/blob/main/notes/istio/labs/1-istio-k3d/values/gateway.yaml",
            self.pages["Istio-k3d.md"],
        )
        self.assertIn("/tree/main/skills/freefall)", self.pages["Freefall.md"])
        self.assertIn("/tree/main/skills/bws-secrets)", self.pages["BWS-Secrets.md"])
        self.assertIn(wiki.WIKI + "Releases)", self.pages["Node-Overview.md"])

    def test_missing_or_duplicate_source_fails(self):
        for source in ("missing.md", "docs/README.md", "docs/users/index.md"):
            with (
                self.subTest(source=source),
                patch.dict(wiki.TOPICS["Users"], {"Extra": source}),
                self.assertRaisesRegex(ValueError, "Missing, duplicate or unsafe"),
            ):
                wiki.sources()

    def test_reserved_and_duplicate_names_fail(self):
        for name in ("home", "_Sidebar", "uSeRs", "../Escape"):
            with (
                self.subTest(name=name),
                patch.dict(wiki.TOPICS["Users"], {name: "README.md"}),
                self.assertRaisesRegex(ValueError, "Invalid or duplicate wiki name"),
            ):
                wiki.sources()

    def test_routing_and_anchors(self):
        source = wiki.ROOT / "docs/users/index.md"
        link = "[guide](../../headlamp/node-overview/README.md#standalone-app)"
        self.assertEqual(
            wiki.rewrite(link, source, self.paths),
            f"[guide]({wiki.WIKI}Node-Overview#standalone-app)",
        )
        external = "[external](https://example.org/a?q=x#anchor)"
        self.assertEqual(wiki.rewrite(external, source, self.paths), external)
        for destination in ("missing.md", "../../../../", "/etc/passwd", "#no-such-heading"):
            with self.subTest(destination=destination), self.assertRaises(ValueError):
                wiki.rewrite(f"[broken]({destination})", source, self.paths)

    def test_preserve_markdown_examples(self):
        source = wiki.ROOT / "docs/users/index.md"
        example = (
            "`[ignore](absent.md)`\n~~~md\n[x](absent.md)\n~~~\n````\n```\n[x](absent.md)\n````"
        )
        self.assertEqual(wiki.rewrite(example, source, self.paths), example)
        with self.assertRaisesRegex(ValueError, "unclosed"):
            wiki.rewrite("```sh\necho example", source, self.paths)

    def test_orphan_or_broken_target_fails(self):
        pages = {
            "Home": wiki.link("Guide", "Guide"),
            "_Sidebar": wiki.link("Other", "Other"),
            "Guide": wiki.link("Home", "Home"),
            "Other": "",
        }
        with self.assertRaisesRegex(ValueError, "Unreachable wiki pages"):
            wiki.validate(pages)
        pages["Home"] = wiki.link("missing", "Missing")
        with self.assertRaisesRegex(ValueError, "unknown wiki pages"):
            wiki.validate(pages)

    def test_reading_order(self):
        topics = list(wiki.TOPICS["Learn"])
        for previous, current in pairwise(topics):
            self.assertIn(wiki.link("← Previous", previous), self.pages[current + ".md"])
            if previous != "Learn":
                self.assertIn(wiki.link("Next →", current), self.pages[previous + ".md"])
        self.assertNotIn("Next →", self.pages[topics[-1] + ".md"])


class SyncTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.target = Path(temp.name)
        self.home = self.target / "Home.md"
        self.pages = {"Home.md": wiki.stamp("home\n"), "Sample-Article.md": wiki.stamp("article\n")}

    def test_initial_sync_repeat_and_pruning(self):
        self.home.write_text("Quiet Llama\n")
        manual = self.target / "Contributors.md"
        manual.write_text("keep this")
        wiki.write(self.target, self.pages)
        before = self.home.stat().st_mtime_ns
        wiki.write(self.target, self.pages)
        self.assertEqual(before, self.home.stat().st_mtime_ns)
        wiki.write(self.target, {"Home.md": wiki.stamp("updated\n")})
        self.assertFalse((self.target / "Sample-Article.md").exists())
        self.assertEqual(manual.read_text(), "keep this")
        self.assertEqual(self.home.read_text(), wiki.stamp("updated\n"))

    def test_collision_never_partially_updates(self):
        self.home.write_text("My existing wiki")
        with self.assertRaisesRegex(ValueError, "Home.md"):
            wiki.write(self.target, self.pages)
        self.assertEqual(self.home.read_text(), "My existing wiki")
        self.assertFalse((self.target / "Sample-Article.md").exists())

    def test_edited_article_blocks_removal(self):
        wiki.write(self.target, self.pages)
        article = self.target / "Sample-Article.md"
        article.write_text(article.read_text() + "Manual edit\n")
        with self.assertRaisesRegex(ValueError, "Sample-Article.md"):
            wiki.write(self.target, {"Home.md": wiki.stamp("new home\n")})
        self.assertEqual(self.home.read_text(), self.pages["Home.md"])
        self.assertIn("Manual edit", article.read_text())

    def test_existing_wiki_title_with_spaces_conflicts_with_slug(self):
        (self.target / "Sample Article.markdown").write_text("a manual page")
        with self.assertRaisesRegex(ValueError, "Sample Article"):
            wiki.write(self.target, self.pages)
        self.assertFalse(self.home.exists())

    def test_reject_symlinks(self):
        self.home.symlink_to(self.target / "other.md")
        with self.assertRaisesRegex(ValueError, "symlink"):
            wiki.write(self.target, self.pages)
        self.assertFalse((self.target / "other.md").exists())


if __name__ == "__main__":
    unittest.main()
