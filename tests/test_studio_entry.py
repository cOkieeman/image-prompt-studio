"""Black-box local acceptance. No real settings, network, GPU, or private data."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest


PLUGIN = Path(os.getenv("IPS_TEST_PLUGIN", Path(__file__).resolve().parents[1] / "plugins/image-prompt-studio"))


class EntryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root / "profile"
        self.env = {k:v for k,v in os.environ.items() if not k.startswith(("IPS_", "PROMPT_HUB_"))}
        self.env["IPS_HOME"] = str(self.home)

    def cli(self, *args, script="inspire", stdin=None):
        if script == "inspire" and self._testMethodName != "test_first_gate" and not (self.home/"preferences.json").exists():
            self.home.mkdir(exist_ok=True)
            (self.home/"preferences.json").write_text('{"quick":{"model":"K1"}}',encoding="utf8")
        value = subprocess.run([sys.executable, "-B", "-X", "utf8", str(PLUGIN/"scripts"/(script+".py")), *args],
                               env=self.env, cwd=self.root, input=stdin, encoding="utf8",
                               capture_output=True, timeout=12)
        self.assertEqual(value.returncode, 0, value.stderr)
        return json.loads(value.stdout) if script == "inspire" else value.stdout

    def test_first_gate(self):
        for query in ("--active","想画一张测试角色甲"):
            first = self.cli(query)
            self.assertEqual(first["next_action"],"request_user_input_async")
            self.assertNotIn("sources",first)
        self.assertFalse(self.home.exists())
        self.cli("set","quick","--model","Krea 2",script="studio")
        self.assertEqual(self.cli("想画一张测试角色甲")["intent"]["mode"],"quick")

    def test_no_setup(self):
        self.assertIn("快速", self.cli("get","quick",script="studio"))
        self.assertEqual(self.cli("夏末街角")["intent"]["mode"], "quick")
        self.assertEqual([p.name for p in self.home.iterdir()],["preferences.json"])
        self.assertNotIn("hint", self.cli("宵宮，夏天快結束了，給我做一組六張"))
        self.assertNotIn("hint", self.cli("給 Hub 分欄"))
        self.assertNotIn("hint", self.cli("不用 Wildcard，描寫日落"))
        self.assertEqual([p.name for p in self.home.iterdir()],["preferences.json"])

    def test_no_setup_prompts(self):
        first = self.cli("用素材庫選一個場景")
        self.assertNotIn("hint", first)
        self.assertEqual(first["sources"]["wildcard"], "unconfigured")
        self.assertNotIn("hint", self.cli("抽素材", "--extra","wildcard"))
        self.assertNotIn("hint", self.cli("夏日"))

    def test_missing_configured(self):
        folder = self.root/"lost"
        self.cli("--configure","--wildcard",str(folder))
        result = self.cli("查素材庫")
        self.assertNotIn("hint",result)
        self.assertEqual(result["sources"]["wildcard"],"invalid")
        self.assertEqual(result["intent"]["mode"],"quick")
        folder.mkdir()
        (folder/"mood.txt").write_text("# rain ignored\nrain on blue glass",encoding="utf8")
        self.assertEqual(self.cli("rain")["wildcard"][0][3],"rain on blue glass")
        self.assertEqual(self.cli("sand")["sources"]["wildcard"],"no_match")

    def test_malformed_settings(self):
        self.home.mkdir(exist_ok=True)
        (self.home/"sources.json").write_text("{", encoding="utf8")
        result = self.cli("使用素材庫")
        self.assertNotIn("config_error",result)
        self.assertIn("config_error",self.cli("--status"))
        self.assertNotIn("hint",result)

    def test_hub_partial_schema_and_favorites(self):
        path = self.root/"hub.sqlite"
        db = sqlite3.connect(path)
        db.executescript("""
            create table gallery_assets(asset_id,title,note,favorite,tags_json);
            insert into gallery_assets values(101,'rain','evening',1,'[]');
            insert into gallery_assets values(102,'rain','unstarred',0,'[]');
            create table creative_recipes(recipe_id,name,snapshot_json,favorite);
            insert into creative_recipes values(8,'rain','{"prompt":"summer","api_key":"PRIVATE"}',1);
        """)
        record = {"outputs":{"krea2":{"positive":"rainy terrace"},"anima":{"positive":"rain, balcony"}}}
        db.execute("insert into creative_recipes values(9,?,?,1)", ("test",json.dumps(record)))
        db.commit()
        db.close()
        before = path.read_bytes()
        self.cli("--configure","--hub",str(path))
        result = self.cli("rain")
        self.assertEqual({x[1] for x in result["hub"]},{"gallery/101","recipe/8","recipe/9"})
        self.assertIn("rainy terrace",str(result))
        self.assertNotIn("balcony",str(result))
        self.assertNotIn("PRIVATE",str(result))
        self.assertEqual(before,path.read_bytes())
        self.assertNotIn("hint",self.cli("我的收藏"))

    def test_separate_consent_even_for_embedded_recipes(self):
        root = self.root / "loras"
        recipes = root / "recipes"
        recipes.mkdir(parents=True)
        (recipes/"a.recipe.json").write_text(json.dumps(dict(id="a",title="summer",base_model="Krea 2")),encoding="utf8")
        self.assertEqual(self.cli("--configure","--loras",str(root))["recipes"],"unconfigured")
        self.assertFalse(self.cli("夏天")["recipe"])
        self.cli("連接配方庫："+str(recipes))
        result = self.cli("夏天")
        self.assertEqual(result["sources"]["recipes"],"ready")
        self.assertEqual(result["recipe"][0]["id"],"a")
        self.cli("斷開配方庫")
        self.assertFalse(self.cli("夏天")["recipe"])
        self.assertTrue((self.home/"recipes-v2.json").exists())

    def test_separate_recipe_and_missing_evaluator(self):
        recipes = self.root/"recipes"
        recipes.mkdir()
        (recipes/"a.recipe.json").write_text(json.dumps(dict(id="a",title="summer",base_model="Krea 2",
                                                       gen_params={"prompt":"glass"})),encoding="utf8")
        result = self.cli("夏日","--recipes",str(recipes),"--eval-lora","water")
        self.assertEqual(result["recipe"][0]["id"],"a")
        self.assertIn("unavailable",result["evaluation"])
        self.assertFalse(self.cli("夏日")["recipe"])

    def test_owned_and_components(self):
        owned = self.root/"materials/owned"
        owned.mkdir(parents=True)
        (owned/"index.json").write_text(json.dumps(dict(schema=1,active=["ok","bad"],
            scenes=[dict(id="ok",title_zh="x",nl_core="rain",facets={"series":"星空"}),
                    dict(id="bad",title_zh="rain",nl_core="rainy",review={"status":"edit"})],
            models={"ok":["krea2"],"bad":["krea2"]},
            components=[dict(id="c",category="sky",nl="rain clouds",tags="rain sky")])),encoding="utf8")
        self.cli("--configure","--wildcard",str(owned.parent))
        self.assertEqual({x[1] for x in self.cli("rain")["wildcard"]},{"c","ok"})
        self.assertEqual(self.cli("星空")["wildcard"][0][1],"ok")
        self.assertEqual(self.cli("rain","--model","Anima")["wildcard"][0][3],"rain sky")

    def test_series_and_revision(self):
        self.assertEqual(self.cli("幫我做六張")["intent"],dict(mode="series",count=6))
        self.assertEqual(self.cli("做三個版本")["intent"]["mode"],"variants")
        self.assertEqual(self.cli("再近一點","--previous","3")["intent"]["targets"],[3])
        self.assertEqual(self.cli("全部都改","--previous","3")["intent"]["targets"],"all")
        shots = [dict(event=name,scale=str(i),angle="front",location="porch",light="night")
                 for i,name in enumerate(["fold","run","fold"])]
        issues = self.cli("--audit","-",stdin=json.dumps(dict(shots=shots)))
        self.assertIn("1/3: repeated event",issues)

    def test_raf_and_bypass(self):
        path = self.root/"list.txt"
        path.write_text("42, 125, sky, summer, field",encoding="utf8")
        self.cli("--configure","--raf",str(path))
        self.assertEqual(self.cli("用RAF找夏日")["raf"][0][3],"sky, summer, field")
        self.assertNotIn("sources", self.cli("完全自由發揮"))

    def test_private_data_excluded(self):
        import zipfile
        canary = "IPS_TEST_DO_NOT_PACKAGE"
        self.home.mkdir(exist_ok=True)
        (self.home/"sources.json").write_text(json.dumps({"hub":canary}),encoding="utf8")
        web = self.root/"web"
        archives = [self.root/"sfw.zip",self.root/"full.zip"]
        cmd = [sys.executable,"-B","-X","utf8",str(PLUGIN/"scripts/export_web_bundle.py"),
               "--out",str(web),"--sfw-zip",str(archives[0]),"--full-zip",str(archives[1])]
        subprocess.run(cmd,env=self.env,cwd=self.root,capture_output=True,check=True,timeout=15)
        for path in archives:
            with zipfile.ZipFile(path) as z:
                for name in z.namelist():
                    self.assertNotIn(Path(name).name,{"sources.json","index-v1.json","preferences.json",
                                                       "recipes-v1.json","connections-v1.json","recipes-v2.json","weights-v2.json","creation.md","wildcard-hint-v1"})
                    self.assertNotIn(canary.encode(),z.read(name))
        for path in web.iterdir():
            self.assertNotIn(canary.encode(),path.read_bytes())

    def test_migration_requires_explicit_confirmation(self):
        self.home.mkdir(exist_ok=True)
        old = self.home/"sources.json"
        folder = self.root/"wild"
        folder.mkdir()
        (folder/"scene.txt").write_text("summer canary",encoding="utf8")
        old.write_text(json.dumps(dict(wildcard=str(folder),hub="old-or-auto")),encoding="utf8")
        before = old.read_bytes()
        self.env.update(IPS_WILDCARD=str(folder), SODA_WILDCARD_INDEX=str(folder), PROMPT_HUB_DATABASE="bad")
        self.assertEqual(self.cli("夏日")["sources"],{})
        self.assertEqual(self.cli("查看連接")["unverified_legacy"],["hub","wildcard"])
        self.cli("--confirm-legacy","wildcard")
        self.assertEqual(self.cli("夏日")["wildcard"][0][3],"summer canary")
        self.assertNotIn("hub",self.cli("夏日")["sources"])
        self.cli("断开 Wildcard")
        self.assertEqual(self.cli("夏日")["sources"],{})
        self.assertEqual(before,old.read_bytes())

    def test_catalog_connection_by_chat(self):
        db = self.root/"public examples.json"
        db.write_text(json.dumps([{"name":"Example","aliases":["Alias"],"tags":["red"],"model":"Krea 2"}]),encoding="utf8")
        self.assertEqual(self.cli("連接本地法典")["need_path"],"catalog")
        self.cli("連接本地法典："+str(db))
        self.assertEqual(self.cli("畫 Alias","--offline")["community"]["state"],"local")
        self.cli("斷開全部")
        self.assertEqual(self.cli("畫 Alias","--offline")["community"]["state"],"offline")
        self.assertTrue(db.is_file())

    def test_manifest_and_instructions(self):
        version = json.loads((PLUGIN/".codex-plugin/plugin.json").read_text(encoding="utf8"))["version"]
        self.assertEqual(version, json.loads((PLUGIN/"plugin.json").read_text(encoding="utf8"))["version"])
        entry = (PLUGIN/"skills/image-prompt-studio/SKILL.md").read_text(encoding="utf8")
        for token in ("scripts/inspire.py", "--public-name", "references/creation.md", "系列创作"):
            self.assertIn(token,entry)
        self.assertNotIn("先展示可选方案",entry)


if __name__ == "__main__":
    unittest.main()
