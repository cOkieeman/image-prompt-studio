import importlib.util
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

PLUGIN = Path(__file__).resolve().parents[1] / "plugins/image-prompt-studio"
spec = importlib.util.spec_from_file_location("inspire", PLUGIN / "scripts/inspire.py")
studio = importlib.util.module_from_spec(spec)
spec.loader.exec_module(studio)


class InspireTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.cache = self.root / "index.json"
        self.base = self.root / "Krea2"
        self.base.mkdir()
        self.weight = self.base / "water.safetensors"
        self.weight.touch()
        self.meta = self.weight.with_suffix(".metadata.json")
        self.meta.write_text(json.dumps(dict(base_model="Krea 2", sha256="abc", model_name="Blue",
                                            civitai=dict(id=123, trainedWords=["aqua"]))), encoding="utf8")
        self.recipe = self.root / "a.recipe.json"
        self.recipe.write_text(json.dumps(dict(id="a", title="rain", base_model="Krea 2 Turbo",
                                               gen_params={"steps": 16, "prompt": "rain"*90},
                                               loras=[dict(file_name="old", hash="abc", strength=0),
                                                      dict(file_name="lost")])), encoding="utf8")

    def load(self):
        return studio.index(self.root, self.cache)

    def test_incremental(self):
        self.assertEqual(self.load()[1]["changed"], 2)
        self.assertEqual(self.load()[1]["changed"], 0)
        self.meta.write_text('{"base_model":"Anima"}', encoding="utf8")
        self.assertEqual(self.load()[1]["changed"], 1)
        self.weight.unlink()
        self.assertEqual(self.load()[1]["removed"], 1)

    def test_preview_and_invalid_cache(self):
        self.cache.write_text('{"root":false}', encoding="utf8")
        sample = self.base / "water.preview.webp"
        sample.touch()
        item = studio.search(self.load()[0], "Krea 2", "", lock="a")["recipe"][0]
        self.assertEqual(item["loras"][0]["preview"], str(sample))
        sample.unlink()
        item = studio.search(self.load()[0], "Krea 2", "", lock="a")["recipe"][0]
        self.assertIsNone(item["loras"][0]["preview"])

    def test_lookup(self):
        rows, _ = self.load()
        for query in ("aqua", "Blue", "water"):
            item = studio.search(rows, "Krea 2 RAW", query)["lora"][0]
            self.assertTrue(item["exact_base"])
            self.assertIsNone(item["preview"])
        self.assertFalse(studio.search(rows, "Anima", "water")["lora"])

    def test_lock(self):
        rows, _ = self.load()
        result = studio.search(rows, "Krea 2", "", lock="a")
        self.assertEqual(result["lock_matches"], 1)
        item = result["recipe"][0]
        self.assertFalse(item["exact_base"])
        self.assertTrue(item["mixed"])
        self.assertEqual(len(item["params"]["prompt"]), 360)
        self.assertEqual(item["loras"][0]["match"], "hash")
        self.assertEqual(item["loras"][0]["strength"], 0)
        self.assertEqual(item["loras"][1]["match"], "missing")
        self.assertNotIn("strength", item["loras"][1])
        self.assertEqual(studio.search(rows, "Krea 2", "", lock="absent")["lock_matches"], 0)

    def test_conflicts(self):
        lookup = studio.links(self.load()[0])
        for data, expected in ((dict(hash="other", file_name="water"), "hash conflict"),
                               (dict(hash="abc", modelVersionId=99), "version conflict"),
                               (dict(hash="abc", exclude=True), "disabled")):
            self.assertEqual(studio.resolve(data, lookup, "Krea 2"), (expected, None))

    def test_bad_metadata(self):
        self.meta.write_text("{", encoding="utf8")
        self.assertEqual(len(self.load()[1]["errors"]), 1)

    def test_intents(self):
        for query, mode in (("夏日祭", "quick"), ("給我三個版本", "variants"), ("抽卡", "ideas"),
                            ("夏日\n雨天", "batch"), ("批量，每題兩版", "batch"),
                            ("一套寫真", "series"), ("2，改成雨夜", "revise")):
            self.assertEqual(studio.route(query)["mode"], mode)
        self.assertEqual(studio.route("做一組十二張")["count"], 12)
        self.assertEqual(studio.route("一套寫真")["count"], 6)
        self.assertEqual(studio.route("第③張只改正文"), dict(mode="revise", targets=[3], body_only=True))
        self.assertEqual(studio.route("頭髮再亂一點", 3)["targets"], [3])
        self.assertEqual(studio.route("只換場景", 3)["targets"], [3])

    def test_audit(self):
        shots = [dict(event=event, scale=scale, angle="side", location="shore", light="sunset",
                      before=i, after=i+1) for i,(event,scale) in enumerate(zip(
                          ["arrive", "unpack", "unfold", "light", "watch", "leave"],
                          ["wide","medium","detail"]*2))]
        plan = dict(count=6, fixed=dict(coat="red"), shots=shots)
        self.assertEqual(studio.audit(plan), [])
        shots[2].update(before=0, coat="gray", back_only=True, face_visible=True, full_body=True)
        self.assertEqual(len(studio.audit(plan)), 4)

    def test_owned(self):
        master = self.root / "master"
        master.mkdir()
        owned = self.root / "owned"
        owned.mkdir()
        (owned / "index.json").write_text(json.dumps(dict(
            active=["a","b"], models={"a":["krea2"],"b":["moss"],"c":["krea2"]},
            scenes=[dict(id=k,nl_core="rain") for k in "abc"], parts=[])), encoding="utf8")
        rows = studio.extras("wildcard", master, {"rain"}, 3, "Krea 2 Turbo")
        self.assertEqual([r[1] for r in rows], ["a"])

    def test_hub_readonly(self):
        path = self.root / "hub.sqlite"
        db = sqlite3.connect(path)
        db.executescript("""
            create table entries(id,source_id,external_id,title,content);
            create table user_marks(source_id,external_id,favorite);
            create table creative_recipes(recipe_id,name,snapshot_json,favorite);
            create table gallery_assets(asset_id,title,note,favorite);
            insert into entries values(1,2,3,'rain','a');
            insert into user_marks values(2,3,1);
            insert into gallery_assets values(2,'rain','ignore',0);
        """)
        db.close()
        original = path.read_bytes()
        rows = studio.extras("hub", path, {"rain"}, 3, "Krea 2")
        self.assertEqual([r[1] for r in rows], ["1"])
        self.assertEqual(original, path.read_bytes())

    def test_missing_sources(self):
        for kind in ["hub","raf","nai","wildcard"]:
            self.assertIn("unavailable", studio.extras(kind, self.root/"missing", set(), 2, "MOSS"))
        self.assertFalse((self.root/"missing").exists())


class PresetRegression(unittest.TestCase):
    def test_model_ids(self):
        for code, base in zip("K1 K2 M1 M2 A1 A2 N1".split(), "Krea2 Krea2 MOSS MOSS Anima Anima NAI5".split()):
            self.assertEqual(studio.family(code), studio.family(base))
            self.assertEqual(studio.variant(code), studio.variant(base))

class ProfileTests(unittest.TestCase):
    def test_live_versions(self):
        with tempfile.TemporaryDirectory() as folder:
            def weight(label, base, stem):
                return dict(kind="lora", category="character", aliases=[stem, label], stem=stem,
                            path=str(Path(folder)/stem), base_model=base, triggers=[stem], sha256=stem)
            rows = [weight("测试甲/别名甲", "Krea 2", "summer"),
                    weight("测试甲（冬装）", "Anima", "winter"),
                    dict(kind="recipe", base_model="Krea 2", title="画风", loras=[{"hash":"summer"}])]
            card, hits = studio.character_profile(rows, "K1", "今天别名甲做什么")
            self.assertEqual(card["recipes"][0]["evidence"], "hash")
            self.assertEqual(hits[0]["name"], "summer")
            self.assertFalse(studio.character_profile(rows, "K1", "冬装的测试甲")[1])
            self.assertEqual(studio.character_profile(rows, "A2", "冬装的测试甲")[1][0]["name"], "winter")
            self.assertIsNone(studio.character_profile([], "K1", "测试甲")[0])
            rows.pop(0)
            self.assertFalse(studio.character_profile(rows, "K1", "测试甲")[1])

class DisplayTests(unittest.TestCase):
    def test_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rows = []
            for name in ("one", "two", "unused"):
                (root / (name+".png")).touch()
                rows.append(dict(kind="lora", aliases=[name], stem=name, base_model="Krea 2",
                                 category="style", path=str(root/(name+".safetensors"))))
            (root/"bundle.webp").touch()
            rows.append(dict(kind="recipe", stem="bundle", id="id", path=str(root/"bundle.recipe.json"),
                             base_model="Krea 2", loras=[dict(file_name=n,strength=.4) for n in ("two","one")]))
            manual = studio.display_plan(rows,"K1",None,["one=0.5","two"])
            self.assertEqual(len(manual["images"]),2)
            self.assertTrue(manual["issues"])
            recipe = studio.display_plan(rows,"K1","id")
            self.assertEqual(len(recipe["images"]),1)
            self.assertEqual([x["name"] for x in recipe["stack"]],["two","one"])
            self.assertFalse(recipe["issues"])
            self.assertFalse(recipe["submitted"])
            (root/"bundle.webp").unlink()
            self.assertFalse(studio.display_plan(rows,"K1","id")["images"])
            self.assertTrue(studio.display_plan(rows,"A1","id")["issues"])

class GuideTests(unittest.TestCase):
    def test_full_sections(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"sample.safetensors"
            data = {"modelDescription":"<h2>Anima 版本</h2><p>wrong</p><h2>Krea 2 版本</h2><pre><code>"+("abc "*200)+"key phrase</code></pre><h2>MOSS 版本</h2>wrong", "notes":"note"}
            p.with_suffix(".metadata.json").write_text(json.dumps(data),encoding="utf8")
            guide = studio.manager_guide({"path":str(p)},"K1")
            self.assertIn("key phrase",guide["modelDescription"])
            self.assertNotIn("wrong",guide["modelDescription"])
            self.assertEqual("note",guide["notes"])

class ChoiceTests(unittest.TestCase):
    def test_choice(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = [dict(kind="lora",category="character",stem=n,aliases=["测试甲"],path=str(Path(tmp)/n),
                         base_model="Krea 2", triggers=[n]) for n in ("first","second")]
            def card(selected=None):
                return studio.character_profile(rows,"K1","测试甲",limit=1,selected=selected)[0]
            self.assertEqual(len(card()["choices"]),2)
            self.assertTrue(card()["form"])
            self.assertIsNone(card("second")["form"])
            self.assertEqual(card("second")["candidates"][0]["triggers"],["second"])
            self.assertFalse(card("missing")["candidates"])
            rows.pop()
            self.assertIsNone(card()["form"])

class TransferTests(unittest.TestCase):
    def test_reference_plan(self):
        plan = studio.reference_plan
        self.assertEqual(plan("MJ","K1",None)["state"],"need_source")
        self.assertEqual(plan("midj","A2",{"form":True})["state"],"choose_version")
        self.assertTrue(plan("N1","M1",{"candidates":[1]},True)["prefer_same_outfit"])
        self.assertFalse(plan("J1","K1",{"candidates":[1]})["uploaded"])
        with self.assertRaises(ValueError):
            plan("K1","N1",None)

class BaseRouteTests(unittest.TestCase):
    def test_choice_before_version(self):
        single = {"candidates":[1]}
        multi = {"form":True}
        route = studio.base_route
        for profile in (single, multi):
            self.assertEqual(route("N1","K1",profile)["state"],"choose_method")
            self.assertEqual(route("MJ","K1",profile,"builtin",True)["state"],"plan_builtin")
        self.assertEqual(route("N1","K1",multi,"lora")["state"],"choose_version")
        self.assertEqual(route("N1","K1",single,"lora")["state"],"plan_base_image")
        self.assertEqual(route("MJ","K1",None,status="ready")["state"],"need_reference")
        self.assertEqual(route("MJ","K1",None,supplied=True)["state"],"plan_builtin")
        self.assertNotIn("form",route("N1","K1",None))

class WritingBriefTests(unittest.TestCase):
    def test_local_edit(self):
        self.assertEqual(studio.route("刚才那张只改成夜里，动作别动。",7)["targets"],[7])
        self.assertEqual(studio.route("上一张只换光线")["mode"],"revise")

    def test_reject_wrong_character_and_deduplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            def row(name):
                return dict(stem=name, kind="lora", aliases=[name], category="character",
                            base_model="Krea 2", path=str(Path(tmp)/name))
            def recipe(name, subject):
                return dict(stem=name, kind="recipe", title=name, path=str(Path(tmp)/name),
                            base_model="Krea 2", params={}, loras=[dict(file_name=subject,strength=.8)])
            rows=[row("alpha"),row("beta"),recipe("summer","alpha"),recipe("winter","alpha"),
                  recipe("other","beta"),recipe("missing","absent")]
            card={"candidates":[{"name":"alpha"}]}
            result=studio.writing_brief(rows,"K1","winter",card)
            self.assertEqual([r["title"] for r in result["recipes"]],["winter"])
            self.assertTrue(studio.writing_brief(rows,"K1","winter",card,"other")["error"])
            self.assertFalse(studio.writing_brief(rows,"K1","summer",None)["recipes"])
            self.assertEqual(studio.writing_brief(rows,"K1","winter",card,"summer")["recipes"][0]["title"],"summer")

class DirectionTests(unittest.TestCase):
    def test_scale_and_revision(self):
        self.assertIn("轮廓",studio.shot_direction("离她远一点",{}))
        self.assertIn("局改",studio.shot_direction("只换时间",{"mode":"revise"}))
        self.assertIn("独立",studio.shot_direction("新主题",{},True))

    def test_reconsider_style(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows=[]
            for key in ("pink", "ink"):
                rows.append(dict(kind="lora",category="style",stem=key,aliases=[key],base_model="Krea 2",path=str(Path(tmp)/key)))
                rows.append(dict(kind="recipe",stem=key,title=key,base_model="Krea 2",path=str(Path(tmp)/key),params={},loras=[dict(file_name=key,strength=.3)]))
            result=studio.writing_brief(rows,"K1","pink ink",None,explore="ink")
            self.assertEqual(result["recipes"][0]["title"],"ink")
            self.assertEqual(studio.writing_brief(rows,"K1","ink",None,lock="pink",explore="ink")["recipes"][0]["title"],"pink")

class EditionTests(unittest.TestCase):
    def test_selected_edition(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows=[dict(kind="lora",stem="sample",aliases=["sample"],category="style",base_model="Krea 2",path=str(Path(tmp)/"lora")),
                  dict(kind="recipe",stem="r",title="NSFW watercolor",base_model="Krea 2",path=str(Path(tmp)/"r"),params={},loras=[dict(file_name="sample",strength=.5)])]
            for edition,expected in [("full",1),("sfw",0)]:
                items=studio.edition_rows(rows,edition)
                brief=studio.writing_brief(items,"K1","watercolor",None,explore="watercolor")
                self.assertEqual(len(brief["recipes"]),expected)
