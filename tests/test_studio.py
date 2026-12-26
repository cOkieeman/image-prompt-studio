"""Exercise desktop preferences with an isolated file and the same CLI entry point."""

import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch


PLUGIN = Path(__file__).resolve().parents[1] / "plugins/image-prompt-studio"
SPEC = importlib.util.spec_from_file_location("studio", PLUGIN / "scripts/studio.py")
studio = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(studio)


class StudioTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "studio/preferences.json"

    def invoke(self, *args):
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            self.assertEqual(studio.main(list(args), path=self.path), 0)
        return output.getvalue()

    def test_native_settings(self):
        self.assertEqual(len(json.loads(self.invoke("form"))["questions"][0]["options"]), 2)
        self.assertFalse(self.path.parent.exists())
        self.invoke("set","quick","--model","K2","--frame","16:9","--format","hub","--versions","5")
        before = self.path.read_bytes()
        fields = json.loads(self.invoke("form","quick"))["questions"]
        self.assertEqual([q["options"][0] for q in fields], ["Krea 2 · K2","16:9","Hub 分栏","5 版"])
        self.assertEqual(json.loads(self.invoke("form","batch"))["questions"][3]["options"][0],"1 版")
        self.assertEqual(before,self.path.read_bytes())

    def test_first_use_then_new_window(self):
        first = json.loads(self.invoke("startup"))
        self.assertTrue(first["first_use"])
        self.assertEqual(len(first["form"]["questions"]),1)
        self.assertEqual(first["welcome"].count("\n| "),7)
        self.assertIn("模型转换",first["welcome"])
        self.invoke("form","quick")
        self.assertTrue(json.loads(self.invoke("startup"))["first_use"])
        self.invoke("set","quick","--model","auto","--format","auto","--frame","auto","--versions","1")
        again = json.loads(self.invoke("startup"))
        self.assertFalse(again["first_use"])
        self.assertIsNone(again["form"])
        self.assertEqual(again["profiles"]["quick"],studio.DEFAULTS)

    def test_open_and_preview_do_not_create_preferences(self):
        menu = self.invoke()
        self.assertIn("看图改词", menu)
        self.assertIn("灵感抽卡", menu)
        for token in (chr(96), "当前预设", "②"):
            self.assertNotIn(token, menu)
        self.assertNotIn("{quick}", menu)
        self.assertIn("自动选模型", self.invoke("settings"))
        self.assertIn("16:9", self.invoke("get", "quick", "--frame", "16:9"))
        self.assertFalse(self.path.parent.exists())

    def test_independent_modes_single_field_changes_and_one_off_override(self):
        self.invoke("set", "quick", "--model", "Anima", "--format", "hub", "--frame", "portrait")
        self.invoke("set", "batch", "--model", "Krea 2", "--versions", "2")
        self.invoke("set", "quick", "--versions", "3")
        snapshot = self.path.read_bytes()
        self.assertEqual(json.loads(snapshot)["quick"], {
            "model": "A2", "format": "hub", "frame": "portrait", "versions": 3,
        })
        preview = self.invoke("get", "quick", "--frame", "landscape", "--model", "NAI5")
        self.assertIn("NAI5 · Hub 分栏 · 横版 · 3 版", preview)
        self.assertIn("Anima · Hub 分栏 · 竖版 · 3 版", self.invoke("settings"))
        self.assertEqual(self.path.read_bytes(), snapshot)

        self.invoke("reset", "quick")
        profiles = studio.read_preferences(self.path)
        self.assertEqual(profiles["quick"], studio.DEFAULTS)
        self.assertEqual(profiles["batch"], {**studio.DEFAULTS, "model": "K1", "versions": 2})

    def test_invalid_changes_leave_the_previous_snapshot_intact(self):
        self.invoke("set", "quick", "--model", "A3")
        snapshot = self.path.read_bytes()
        for args in ((), ("--model", "other"), ("--frame", "0:1"), ("--versions", "0")):
            with self.subTest(args=args), self.assertRaises(SystemExit) as failure:
                self.invoke("set", "quick", *args)
            self.assertNotEqual(failure.exception.code, 0)
            self.assertEqual(self.path.read_bytes(), snapshot)

    def test_bad_file_or_failed_publish_does_not_destroy_settings(self):
        self.invoke("set", "quick", "--model", "MOSS")
        snapshot = self.path.read_bytes()
        with patch.object(studio.os, "replace", side_effect=OSError), self.assertRaises(SystemExit):
            self.invoke("set", "batch", "--model", "N1")
        self.assertEqual(self.path.read_bytes(), snapshot)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

        malformed = b'{"quick":{"versions":true}}'
        self.path.write_bytes(malformed)
        with self.assertRaises(SystemExit):
            self.invoke("reset", "quick")
        self.assertEqual(self.path.read_bytes(), malformed)


if __name__ == "__main__":
    unittest.main()

class DeliveryRegression(unittest.TestCase):
    def test_blocks(self):
        good = "masterpiece, best quality, gouache, example_tag, holding a book"
        check = lambda blocks: studio.check_prompts(blocks, 1, "masterpiece, best quality", "gouache", "example_tag")
        self.assertFalse(check([good]))
        for token in ("masterpiece", "gouache", "example_tag"):
            self.assertEqual(len(check([good.replace(token, "other")])), 1)
        self.assertTrue(check([]))

class ShotTests(unittest.TestCase):
    def test_visible_evidence(self):
        block = "Low angle, she takes a cup. A wet ring remains."
        self.assertFalse(studio.check_visual([block], "low angle", "takes a cup", "wet ring"))
        self.assertEqual(len(studio.check_visual([block],"low angle","takes a cup","wet hand")),1)
        self.assertTrue(studio.check_visual(["extreme wide shot, close-up portrait"],"extreme wide shot","portrait","wide"))

class EditionTests(unittest.TestCase):
    def test_edition_independent_of_preferences(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"preferences.json"
            self.assertEqual(studio.startup(path)["edition"], "full")
            studio.edition(path,"sfw")
            self.assertTrue(studio.startup(path)["first_use"])
            studio.save_preferences(path,"quick",{"model":"K1"})
            before=path.read_bytes()
            self.assertEqual(studio.startup(path)["edition"],"sfw")
            studio.edition(path,"full")
            self.assertEqual(path.read_bytes(),before)
