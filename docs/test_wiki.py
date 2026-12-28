"""Regression tests for the publication boundary, routing and synchronization."""

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import wiki


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = wiki.build()
        cls.paths = wiki.sources()

    def test_inventory_and_translations(self):
        expected = {"Home.md", "_Sidebar.md"}
        for lang, section, topic in self.paths.values():
            name = wiki.slug(lang, topic) + ".md"
            expected.add(name)
            other = "ru" if lang == "en" else "en"
            self.assertIn(wiki.WIKI + wiki.slug(other, topic) + ")", self.pages[name])
            for index in ("Home.md", "_Sidebar.md"):
                self.assertIn(wiki.WIKI + wiki.slug(lang, section) + ")", self.pages[index])
        self.assertEqual(self.pages.keys(), expected)
        self.assertEqual(self.pages, wiki.build())

    def test_home_table_column_counts(self):
        tables = [block for block in self.pages["Home.md"].split("\n\n") if block.startswith("|")]
        self.assertEqual(len(tables), 2)
        for table in tables:
            header, divider, *rows = table.splitlines()
            width = header.count("|")
            self.assertEqual(divider, "|" + " --- |" * (width - 1))
            for row in rows:
                self.assertEqual(row.count("|"), width, row)

    def test_original_sections_are_present(self):
        for prefix in ("EN-", "RU-"):
            for name in (
                "Users",
                "Developers",
                "Headlamp",
                "Node-Overview",
                "Traefik",
                "Helm-Extra",
                "Learn",
                "Istio",
                "Istio-k3d",
                "Freefall",
                "Vicinae",
            ):
                self.assertIn(prefix + name + ".md", self.pages)
            for chapter in range(1, 12):
                self.assertIn(f"{prefix}Istio-{chapter:02}.md", self.pages)
        self.assertIn(wiki.WIKI + "RU-Helm-Extra)", self.pages["RU-Istio-k3d.md"])
        self.assertIn(wiki.WIKI + "EN-Helm-Extra)", self.pages["EN-Istio-k3d.md"])
        self.assertIn(
            "/blob/main/notes/istio/labs/1-istio-k3d/values/gateway.yaml",
            self.pages["EN-Istio-k3d.md"],
        )
        self.assertIn("/tree/main/skills/freefall)", self.pages["RU-Freefall.md"])

    def test_unpaired_or_missing_source_fails(self):
        with (
            patch.dict(wiki.TOPICS["Users"], {"Missing": ("missing.md", "other.md")}),
            self.assertRaisesRegex(ValueError, "Missing"),
        ):
            wiki.sources()

    def test_language_routing_and_anchors(self):
        source = wiki.ROOT / "docs/en/users/index.md"
        link = "[guide](../../../headlamp/node-overview/README.md#standalone-app)"
        self.assertEqual(
            wiki.rewrite(link, source, self.paths),
            f"[guide]({wiki.WIKI}EN-Node-Overview#standalone-app)",
        )
        external = "[external](https://example.org/a?q=x#anchor)"
        self.assertEqual(wiki.rewrite(external, source, self.paths), external)
        for destination in ("missing.md", "../../../../", "/etc/passwd", "#no-such-heading"):
            with self.subTest(destination=destination), self.assertRaises(ValueError):
                wiki.rewrite(f"[broken]({destination})", source, self.paths)

    def test_preserve_markdown_examples(self):
        source = wiki.ROOT / "docs/en/users/index.md"
        example = (
            "`[ignore](absent.md)`\n~~~md\n[x](absent.md)\n~~~\n````\n```\n[x](absent.md)\n````"
        )
        self.assertEqual(wiki.rewrite(example, source, self.paths), example)
        with self.assertRaisesRegex(ValueError, "unclosed"):
            wiki.rewrite("```sh\necho example", source, self.paths)

    def test_orphan_or_broken_target_fails(self):
        pages = {"Home": wiki.link("English", "EN-Test"), "EN-Test": "", "RU-Test": ""}
        with self.assertRaisesRegex(ValueError, "Unreachable ru"):
            wiki.validate(pages)
        pages["Home"] = wiki.link("missing", "EN-Missing")
        with self.assertRaisesRegex(ValueError, "unknown wiki pages"):
            wiki.validate(pages)

    def test_translation_warnings(self):
        en, ru = wiki.TOPICS["Users"]["Freefall"]
        output = io.StringIO()
        with redirect_stdout(output):
            wiki.translation_warnings({en, ru})
            self.assertFalse(output.getvalue())
            wiki.translation_warnings({en})
        self.assertIn("::warning file=" + ru, output.getvalue())


class SyncTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.target = Path(temp.name)
        self.home = self.target / "Home.md"
        self.pages = {"Home.md": wiki.stamp("home\n"), "EN-Test.md": wiki.stamp("article\n")}

    def test_initial_sync_repeat_and_pruning(self):
        self.home.write_text("Quiet Llama\n")
        manual = self.target / "Contributors.md"
        manual.write_text("keep this")
        wiki.write(self.target, self.pages)
        before = self.home.stat().st_mtime_ns
        wiki.write(self.target, self.pages)
        self.assertEqual(before, self.home.stat().st_mtime_ns)
        wiki.write(self.target, {"Home.md": wiki.stamp("updated\n")})
        self.assertFalse((self.target / "EN-Test.md").exists())
        self.assertEqual(manual.read_text(), "keep this")
        self.assertEqual(self.home.read_text(), wiki.stamp("updated\n"))

    def test_collision_never_partially_updates(self):
        self.home.write_text("My existing wiki")
        with self.assertRaisesRegex(ValueError, "Home.md"):
            wiki.write(self.target, self.pages)
        self.assertEqual(self.home.read_text(), "My existing wiki")
        self.assertFalse((self.target / "EN-Test.md").exists())

    def test_edited_article_blocks_removal(self):
        wiki.write(self.target, self.pages)
        article = self.target / "EN-Test.md"
        article.write_text(article.read_text() + "Manual edit\n")
        with self.assertRaisesRegex(ValueError, "EN-Test.md"):
            wiki.write(self.target, {"Home.md": wiki.stamp("new home\n")})
        self.assertEqual(self.home.read_text(), self.pages["Home.md"])
        self.assertIn("Manual edit", article.read_text())

    def test_existing_wiki_title_with_spaces_conflicts_with_slug(self):
        (self.target / "EN Test.markdown").write_text("a manual page")
        with self.assertRaisesRegex(ValueError, "EN Test"):
            wiki.write(self.target, self.pages)
        self.assertFalse(self.home.exists())

    def test_reject_symlinks(self):
        self.home.symlink_to(self.target / "other.md")
        with self.assertRaisesRegex(ValueError, "symlink"):
            wiki.write(self.target, self.pages)
        self.assertFalse((self.target / "other.md").exists())


if __name__ == "__main__":
    unittest.main()
