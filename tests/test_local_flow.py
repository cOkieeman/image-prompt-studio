"""Exercise native local discovery without consulting the real user profile."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class LocalFlow(unittest.TestCase):
    def test_opt_in(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder)
            scripts = Path(__file__).resolve().parents[1] / "plugins/image-prompt-studio/scripts"
            def run(name, *args):
                return subprocess.check_output([sys.executable, "-B", "-X", "utf8", scripts / name, *args],
                    env=dict(os.environ, IPS_HOME=folder, APPDATA=folder, USERPROFILE=folder, HOME=folder),
                    encoding="utf8")
            recipes = home / "models/loras/recipes"
            recipes.mkdir(parents=True)
            (home / "sources.json").write_text(json.dumps({"evaluator": folder, "raf": "relative"}))
            save = lambda: run("studio.py", "set", "quick", "--model", "K1")
            self.assertIn("request_user_input_async", save())
            self.assertNotIn("request_user_input_async", save())
            self.assertNotIn("candidates", json.loads(run("studio.py", "local")))
            scan = json.loads(run("studio.py", "local", "--scan", "--desktop", folder))
            self.assertEqual(set(scan["candidates"]), {"recipes", "loras"})
            active = lambda: json.loads(run("inspire.py", "--active"))["active"]
            self.assertEqual(active(), [])
            run("inspire.py", "--connect", "--recipes", recipes)
            self.assertEqual(active(), ["recipes"])
            run("inspire.py", "--disconnect", "recipes")
            self.assertEqual(active(), [])
