"""All HTTP is simulated. Live probes are separate, explicit and use public names only."""
import base64
import gzip
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest

ROOT = Path(os.environ.get("IPS_TEST_PLUGIN",Path(__file__).resolve().parents[1]/"plugins/image-prompt-studio"))
spec = importlib.util.spec_from_file_location("community", ROOT/"scripts/community.py")
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


class CatalogTests(unittest.TestCase):
    def test_chinese_cues(self):
        for query,name,work,alias,era in [
            ("麻煩幫我畫《原神》的宵宮（Yoimiya），海邊", "宵宮","原神","Yoimiya",""),
            ("我想畫一下《灰羽連盟》的落下（Rakka），剛到城裡","落下","灰羽連盟","Rakka",""),
            ("用 Krea2 畫個《Fate》的阿爾托莉雅，別名 Saber，第三再臨","阿爾托莉雅","Fate","Saber","第三再臨"),
            ("Krea2，宵宮，夏天快結束了","宵宮","","","")]:
            self.assertEqual(c.extract(query),dict(name=name,work=work,alias=alias,era=era))

    def test_never_search_plain_or_private(self):
        for q in ("海風", "下午的街道"):
            self.assertEqual(c.resolve(q,"krea2",fetch=self.fail)["state"],"not_needed")
        for q in ("不要联网", "禁止連網", "不要聯網，畫宵宮", "不連線", "別上網", "不允许查网", "不要查線上法典", "關掉網路", "不要上网", "只用本機", "請勿搜尋", "禁止連網", "don’t browse", "no web", "no network", "do not use the internet", "without browsing", "自家 OC", "我家角色", "原創角色", "不要查網路", "offline"):
            self.assertEqual(c.resolve(q,"anima",public="Example",fetch=self.fail)["state"],"offline")
        for name in ("secret.json","private story",r"X:\private\abc","https://fake.invalid"):
            self.assertEqual(c.resolve("","anima",public=name,fetch=self.fail)["state"],"private_or_invalid")

    def test_offline_precedes_all_public_routes(self):
        for model in ("krea2","anima","moss"):
            for lang in ("不要聯網","不联网","不要上網","請離線","no browsing"):
                for topic in ("character","style","outfit"):
                    data = c.resolve(lang,model,public="Example",topic=topic,dress_id="images/2.png.desc.txt",
                                     fetch=lambda *_: self.fail("offline network call"))
                    self.assertEqual(data["state"],"offline")

    def test_only_public_name_goes_to_anima(self):
        urls = []
        def fake(url):
            urls.append(url)
            return json.dumps({"results":[dict(name="Rakka",trigger="rakka",tags=["brown hair"])]})
        result = c.resolve("麻煩畫《灰羽連盟》的落下，在一條雨巷","anima",public="Rakka",fetch=fake)
        self.assertEqual(urls,[c.ANIMA+"/api/characters/search?q=Rakka"])
        self.assertEqual(result["results"][0]["community_tags"],"brown hair")
        self.assertNotIn("trigger",result["results"][0])

    def test_versions_and_series(self):
        def fake(url):
            self.assertEqual(url,c.KREA+"character-pass.csv")
            return "name,copyright\nOther (Saber),Fate\nSaber (Fate),Fate\nSaber Alter,Fate\nSaber,Other"
        result = c.resolve("","krea2",public="Saber",work="Fate",fetch=fake)
        self.assertTrue(result["ambiguous"])
        self.assertEqual(result["results"][0]["name"],"Saber (Fate)")
        self.assertEqual(len(result["results"]),2)
        selected = c.resolve("","krea2",public="Saber",work="Fate",era="Alter",fetch=fake)
        self.assertEqual([x["name"] for x in selected["results"]],["Saber Alter"])
        self.assertEqual(c.resolve("","krea2",public="Saber",era="Lily",fetch=fake)["state"],"no_match")

    def test_local_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"index.jsonl"
            p.write_text(json.dumps(dict(name="Rakka",aliases=["落下"],work="灰羽連盟",tags=["short hair"])),encoding="utf8")
            answer = c.resolve("畫《灰羽連盟》的落下","anima",catalog=p,public="Rakka",fetch=self.fail)
            self.assertEqual(answer["state"],"local")

    def test_failure(self):
        def fail(url):
            raise TimeoutError
        self.assertEqual(c.resolve("","anima",public="Example",fetch=fail)["state"],"unavailable")
        self.assertEqual(c.resolve("","anima",public="Example",offline=True,fetch=self.fail)["state"],"offline")

    def test_moss_slice(self):
        def fake(url,*args):
            if "/tree/" in url:
                return json.dumps([{"path":"moss-index-aaaa-v1-search-0.txt"},{"path":"catalog.json"}])
            self.assertTrue(url.endswith("-search-0.txt"))
            data = {"fields":["name","kind","copy_prompt"],"rows":[["uid",1,"Bird","character","a small bird"]]}
            return base64.b64encode(gzip.compress(json.dumps(data).encode())).decode()
        self.assertEqual(c.resolve("","moss",public="Bird",fetch=fake)["results"][0]["model_example"],"a small bird")

    def test_dress_and_artist(self):
        self.assertEqual(c.resolve("","anima",topic="outfit",fetch=self.fail)["state"],"browse")
        self.assertEqual(c.resolve("","anima",topic="outfit",dress_id="../private",fetch=self.fail)["state"],"browse")
        dress = c.resolve("","anima",topic="outfit",dress_id="images/12.png.desc.txt",fetch=lambda *_:"jacket")
        self.assertEqual(dress["results"],[dict(outfit_tags="jacket")])
        style = c.resolve("","krea2",public="Paper Cutout",topic="style",fetch=lambda url:"name,copyright\nPaper Cutout,craft")
        self.assertEqual(style["source"],c.KREA+"style-pass.csv")
