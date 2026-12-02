import json
import tempfile
import unittest
from pathlib import Path

import sync_bookmarks as sb


class SanitizeAndTimeTests(unittest.TestCase):
    def test_sanitize_removes_forbidden_chars_and_trailing_dots(self):
        self.assertEqual(sb.sanitize_filename('A/B\\C:D*E?F"G<H>I|J.. '), "A-B-C-D-E-F-G-H-I-J")

    def test_sanitize_empty_and_reserved_names(self):
        self.assertEqual(sb.sanitize_filename("   ... "), "Untitled_Bookmark")
        self.assertEqual(sb.sanitize_filename("CON"), "_CON")
        self.assertEqual(sb.sanitize_filename("nul.txt"), "_nul.txt")
        self.assertEqual(sb.sanitize_filename("COM3"), "_COM3")

    def test_sanitize_respects_max_length(self):
        long_name = "a" * 120
        cleaned = sb.sanitize_filename(long_name, max_length=70)
        self.assertEqual(len(cleaned), 70)

    def test_chrome_time_to_str(self):
        self.assertEqual(sb.chrome_time_to_str("0"), "Unknown")
        self.assertEqual(sb.chrome_time_to_str(None), "Unknown")
        self.assertEqual(sb.chrome_time_to_str("bad"), "Unknown")
        # 1601-01-01 + 1 day in microseconds
        one_day_us = str(24 * 3600 * 1_000_000)
        self.assertEqual(sb.chrome_time_to_str(one_day_us), "1601-01-02 00:00:00")


class AdditiveSyncTests(unittest.TestCase):
    def setUp(self):
        self.fixture_path = Path(__file__).parent / "fixtures" / "sample_bookmarks.json"
        self.roots = sb.load_bookmarks_roots(self.fixture_path)

    def test_url_prefix_collision_is_not_treated_as_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "Archive"
            folder_node = sb.find_folders_by_name(self.roots, "ai_tools")[0][1]

            stats = {"added": 0, "updated": 0, "skipped": 0, "warnings": []}
            sb.export_node(folder_node, out_dir / "AI_Tools", stats)

            self.assertEqual(stats["added"], 4)
            self.assertEqual(stats["updated"], 0)

            first_url = sb.extract_url_from_shortcut(out_dir / "AI_Tools" / "Example- Guide - Tips.url")
            second_url = sb.extract_url_from_shortcut(out_dir / "AI_Tools" / "Example- Guide - Tips (1).url")
            self.assertEqual(first_url, "https://example.com")
            self.assertEqual(second_url, "https://example.com/article")

            # Reserved name was prefixed and valid .md created
            reserved_md = out_dir / "AI_Tools" / "_CON.md"
            self.assertTrue(reserved_md.exists())
            md_text = reserved_md.read_text(encoding="utf-8")
            self.assertIn('title: "CON"', md_text)
            self.assertIn("(<https://reserved.example.org/test(1)>)", md_text)

    def test_additive_sync_preserves_deleted_chrome_files_and_updates_existing(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "Archive"
            folder_node = sb.find_folders_by_name(self.roots, "ai_tools")[0][1]

            stats1 = {"added": 0, "updated": 0, "skipped": 0, "warnings": []}
            sb.export_node(folder_node, out_dir / "AI_Tools", stats1)
            self.assertEqual(stats1["added"], 4)

            # Simulate user deleting a bookmark from Chrome (keep only 1 item in node)
            # plus adding a pre-existing archived file on disk
            manual_old = out_dir / "AI_Tools" / "Old_Archived.url"
            manual_old.write_text("[InternetShortcut]\r\nURL=https://old.example.com\r\n", encoding="utf-8")

            trimmed_node = {
                "type": "folder",
                "name": "AI_Tools",
                "children": [folder_node["children"][0]],
            }
            stats2 = {"added": 0, "updated": 0, "skipped": 0, "warnings": []}
            sb.export_node(trimmed_node, out_dir / "AI_Tools", stats2)

            self.assertEqual(stats2["added"], 0)
            self.assertEqual(stats2["updated"], 1)
            self.assertTrue(manual_old.exists())
            self.assertTrue((out_dir / "AI_Tools" / "SubFolder" / "Nested [Tool].url").exists())

    def test_deep_nesting_stays_under_max_win_path(self):
        deep_node = {"type": "folder", "name": "Leaf", "children": [
            {"type": "url", "name": "Long Bookmark Name " * 5, "url": "https://deep.example.com/1"}
        ]}
        for i in range(8):
            deep_node = {"type": "folder", "name": f"Folder_Level_{i}_" + ("X" * 40), "children": [deep_node]}

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "Archive"
            stats = {"added": 0, "updated": 0, "skipped": 0, "warnings": []}
            sb.export_node(deep_node, out_dir / "Root", stats)

            self.assertEqual(stats["added"], 1)
            self.assertTrue(len(stats["warnings"]) >= 1)
            all_files = list(out_dir.rglob("*"))
            for path in all_files:
                self.assertLessEqual(len(str(path)), sb.MAX_WIN_PATH + 5)

    def test_cli_dry_run_writes_nothing_and_handles_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "DryOut"
            exit_code = sb.main(
                [
                    "--bookmarks-file",
                    str(self.fixture_path),
                    "--folder",
                    "AI_Tools",
                    "--output",
                    str(out_dir),
                    "--all-matches",
                    "--dry-run",
                ]
            )
            self.assertEqual(exit_code, 0)
            self.assertFalse(out_dir.exists())

    def test_yaml_escaping_for_quotes_backslashes_and_newlines(self):
        md = sb.build_md_content('Title "with" \\ [brackets]\nnewline', "https://ex.com", "2026-01-01 00:00:00")
        first_line = [line for line in md.splitlines() if line.startswith("title:")][0]
        parsed_title = json.loads(first_line.split("title: ", 1)[1])
        self.assertEqual(parsed_title, 'Title "with" \\ [brackets] newline')
        self.assertIn(r"\[brackets\]", md)


if __name__ == "__main__":
    unittest.main()
