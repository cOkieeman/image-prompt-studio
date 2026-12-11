import importlib.util
import io
import stat
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "plugins/image-prompt-studio/scripts/import_rulepacks.py"
SPEC = importlib.util.spec_from_file_location("import_rulepacks", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def archive_with(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def symlink_entry(name):
    entry = zipfile.ZipInfo(name)
    entry.create_system = 3
    entry.external_attr = (stat.S_IFLNK | 0o777) << 16
    return entry


def archive_with_nai5(files, *, outer_files=None):
    return archive_with({
        "repo-sha/README.md": "Upstream distribution notes",
        "repo-sha/某单机游戏爱好者的NAI5 SKILL beta0.4.zip": archive_with(files),
        **(outer_files or {}),
    })


class RulepackImportTests(unittest.TestCase):
    def test_complete_upstream_files_and_license_are_preserved(self):
        payload = archive_with({
            "repo-sha/SKILL.md": "---\nname: upstream\ndescription: Original rules\n---\nBody",
            "repo-sha/LICENSE": "Original license",
            "repo-sha/references/details.md": "Original details",
        })
        urls = []

        def fetch(url):
            urls.append(url)
            return payload

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.assertTrue(MODULE.import_pack("M2", root, fetch))
            target = root / "rulepacks/moss-community"
            self.assertEqual((target / "LICENSE").read_text(), "Original license")
            self.assertEqual((target / "references/details.md").read_text(), "Original details")
            self.assertIn(MODULE.PACKS["M2"]["ref"], urls[0])
            self.assertEqual(list((root / "rulepacks").glob(".import-*")), [])

    def test_existing_rulepack_is_not_downloaded_or_overwritten(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / "rulepacks/krea2-prompt-suite"
            target.mkdir(parents=True)
            (target / "SKILL.md").write_text("Reviewed local edits")
            self.assertFalse(MODULE.import_pack("K2", root, lambda _: self.fail("unexpected fetch")))
            self.assertEqual((target / "SKILL.md").read_text(), "Reviewed local edits")

    def test_invalid_destination_is_preserved(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / "rulepacks/anima-prompt-crafter"
            target.mkdir(parents=True)
            (target / "notes.txt").write_text("Keep this")
            with self.assertRaises(ValueError):
                MODULE.import_pack("A1", root, lambda _: self.fail("unexpected fetch"))
            self.assertEqual((target / "notes.txt").read_text(), "Keep this")

    def test_path_traversal_leaves_no_partial_import(self):
        payload = archive_with({"repo-sha/SKILL.md": "---", "../escape.txt": "bad"})
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with self.assertRaises(ValueError):
                MODULE.import_pack("M2", root, lambda _: payload)
            self.assertEqual(list((root / "rulepacks").iterdir()), [])
            self.assertFalse((root / "escape.txt").exists())

    def test_symbolic_link_archive_is_rejected(self):
        payload = archive_with({symlink_entry("repo-sha/link"): "../../elsewhere"})
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaises(ValueError):
                MODULE.extract_archive(payload, Path(temporary))
            self.assertEqual(list(Path(temporary).iterdir()), [])

    def test_missing_skill_is_not_promoted(self):
        payload = archive_with({"repo-sha/README.md": "No skill here"})
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with self.assertRaises(ValueError):
                MODULE.import_pack("A1", root, lambda _: payload)
            self.assertEqual(list((root / "rulepacks").iterdir()), [])

    def test_download_failure_leaves_no_partial_import(self):
        def fail(_):
            raise OSError("network unavailable")

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with self.assertRaises(OSError):
                MODULE.import_pack("K2", root, fail)
            self.assertEqual(list((root / "rulepacks").iterdir()), [])

    def test_nai5_import_uses_pinned_bundle_and_preserves_skill_subtree(self):
        skill = "---\r\nname: nai5-prompt-expert\r\n---\r\n原始规则".encode("utf-8")
        details = "原创参考".encode("utf-8")
        payload = archive_with_nai5({
            "作者发行包/nai5-prompt-expert/SKILL.md": skill,
            "作者发行包/nai5-prompt-expert/references/通用写法.md": details,
            "作者发行包/使用教程.txt": "Outside the skill directory",
        })

        def fetch(url):
            self.assertEqual(url, "https://codeload.github.com/moudanji/NAI5-SKILL/zip/"
                                  "3b5e1a6ebe447ee786132d091bdabda5af488972")
            return payload

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.assertTrue(MODULE.import_pack("N1", root, fetch))
            rulepacks = root / "rulepacks"
            target = rulepacks / "nai5-skill"
            self.assertEqual((target / "SKILL.md").read_bytes(), skill)
            self.assertEqual((target / "references/通用写法.md").read_bytes(), details)
            self.assertEqual({path.name for path in target.iterdir()}, {"SKILL.md", "references"})
            self.assertEqual(list(rulepacks.iterdir()), [target])
            self.assertFalse(MODULE.import_pack("N1", root, lambda _: self.fail("unexpected fetch")))

    def test_optional_subdir_works_without_a_nested_bundle(self):
        payload = archive_with({
            "repo-sha/SKILL.md": "---\nUnrelated root skill",
            "repo-sha/nai5-prompt-expert/SKILL.md": "---\nSelected skill",
        })
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.assertEqual(
                MODULE.extract_archive(payload, root, subdir="nai5-prompt-expert"),
                root / "repo-sha/nai5-prompt-expert",
            )

    def test_nai5_missing_or_invalid_bundle_skill_leaves_no_partial_import(self):
        cases = {
            "no expected zip": archive_with({"repo-sha/README.md": "No bundle"}),
            "wrong skill directory": archive_with_nai5({"release/SKILL.md": "---\nWrong skill"}),
            "no frontmatter": archive_with_nai5({"release/nai5-prompt-expert/SKILL.md": "Plain text"}),
        }
        for name, payload in cases.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                with self.assertRaises(ValueError):
                    MODULE.import_pack("N1", root, lambda _: payload)
                self.assertEqual(list((root / "rulepacks").iterdir()), [])

    def test_nai5_rejects_unsafe_paths_in_both_zip_layers(self):
        skill = {"release/nai5-prompt-expert/SKILL.md": "---\nValid skill"}
        cases = {
            "outer traversal": archive_with_nai5(skill, outer_files={"repo-sha/../../escape.txt": "bad"}),
            "outer symlink": archive_with_nai5(skill, outer_files={symlink_entry("repo-sha/link"): "../.."}),
            "inner traversal": archive_with_nai5({**skill, "release/../../escape.txt": "bad"}),
            "inner symlink": archive_with_nai5({**skill, symlink_entry("release/link"): "../.."}),
            "Windows device name": archive_with_nai5({**skill, "release/nai5-prompt-expert/NUL.txt": "bad"}),
            "Windows normalized path": archive_with_nai5({**skill, "release/nai5-prompt-expert/.. /escape.txt": "bad"}),
            "case-insensitive directory alias": archive_with_nai5({**skill, "release/NAI5-PROMPT-EXPERT/extra.md": "bad"}),
            "case-insensitive file alias": archive_with_nai5({**skill, "release/nai5-prompt-expert/skill.md": "bad"}),
        }
        for name, payload in cases.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                with self.assertRaisesRegex(ValueError, "Unsafe archive"):
                    MODULE.import_pack("N1", root, lambda _: payload)
                self.assertEqual(list(root.iterdir()), [root / "rulepacks"])
                self.assertEqual(list((root / "rulepacks").iterdir()), [])

    def test_subdir_rejects_paths_outside_repository(self):
        payload = archive_with({"repo-sha/SKILL.md": "---\nRoot skill"})
        for subdir in ("../repo-sha", "/repo-sha", "C:/repo-sha", "repo-sha\\other", ".. /repo-sha"):
            with self.subTest(subdir=subdir), tempfile.TemporaryDirectory() as temporary:
                with self.assertRaisesRegex(ValueError, "Unsafe archive path"):
                    MODULE.extract_archive(payload, Path(temporary), subdir=subdir)


if __name__ == "__main__":
    unittest.main()
