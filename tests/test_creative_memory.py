"""Black-box tests against temporary studio homes. No personal records or generation."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(os.getenv("IPS_TEST_PLUGIN",Path(__file__).resolve().parents[1]/"plugins/image-prompt-studio"))


class CreativeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root/"sandbox"

    def call(self,*args,stdin=None,script="creative_memory",fail=False):
        result = subprocess.run([sys.executable,"-B","-X","utf8",str(ROOT/"scripts"/(script+".py")),*args],
            env=dict(os.environ,IPS_HOME=str(self.home)),cwd=self.root,capture_output=True,
            input=json.dumps(stdin) if stdin is not None else None,encoding="utf8",timeout=10)
        if fail:
            self.assertNotEqual(result.returncode,0)
            return
        self.assertEqual(result.returncode,0,result.stderr)
        return json.loads(result.stdout)

    def test_no_home(self):
        self.assertFalse(self.call("startup",script="studio")["memory_enabled"])
        self.assertFalse(self.call("add",stdin=dict(kind="idea",text="cafe"))["enabled"])
        self.assertFalse(self.call("recall"))
        self.assertFalse(self.home.exists())

    def test_scope_feedback(self):
        self.call("on")
        vote=dict(kind="like",text="broad brush",aspect="brush",subject="A",model="K1",work="01",source="image")
        self.assertEqual(self.call("add",stdin=[vote,vote])["count"],1)
        args=("recall","--subject","A","--model","Krea 2")
        self.assertFalse(self.call(*args)["tentative"])
        self.call("add",stdin=dict(vote,work="02"))
        self.assertEqual(len(self.call(*args)["tentative"][0]["evidence"]),2)
        self.assertFalse(self.call("recall","--subject","B","--model","K1")["tentative"])
        self.assertFalse(self.call("recall","--subject","A","--model","M1")["tentative"])
        self.call("add",stdin=dict(vote,work="03",kind="dislike"))
        self.assertFalse(self.call(*args)["tentative"])

    def test_series_and_override(self):
        self.call("on")
        row=dict(kind="prefer",series="winter",aspect="light",text="cold")
        self.call("add",stdin=[row,dict(row,text="warm")])
        self.assertFalse(self.call("recall")["confirmed"])
        saved=self.call("recall","--series","winter")["confirmed"]
        self.assertEqual([x["text"] for x in saved],["warm"])
        self.call("forget",saved[0]["id"])
        self.assertEqual(self.call("list")["entries"],[])

    def test_roundtrip(self):
        self.call("on")
        self.call("add",stdin=dict(kind="idea",text="风筝挂在树上"))
        for ext in ("md","json"):
            path=self.root/("notes."+ext)
            self.call("export",str(path))
            self.call("export",str(path),fail=True)
            self.call("clear","--confirm")
            self.assertFalse(self.call("status")["enabled"])
            self.assertEqual(self.call("preview",str(path))["entries"][0]["text"],"风筝挂在树上")
            self.call("on")
            self.call("import",str(path))
            self.assertEqual(self.call("import",str(path))["changed"],0)
            self.assertEqual(self.call("recall")["recent"][0]["text"],"风筝挂在树上")

    def test_no_library_and_pause(self):
        self.call("on")
        (self.home/"preferences.json").write_text('{"quick":{"model":"K1"}}',encoding="utf8")
        self.call("add",stdin=dict(kind="idea",subject="测试甲",text="湖边折纸船"))
        def request(q):
            return self.call(q,"--brief","--subject","测试甲","--model","K1","--offline",script="inspire")["brief"]
        self.assertTrue(request("再来")["creative_memory"]["recent"])
        self.assertNotIn("creative_memory",request("这次别记"))
        self.call("off")
        self.assertNotIn("creative_memory",request("再来"))
        self.call("on")
        self.assertTrue(request("再来")["creative_memory"]["recent"])
        self.call("clear","--confirm")
        self.assertTrue((self.home/"preferences.json").exists())

    def test_bad_data(self):
        self.call("on")
        self.call("add",stdin=[{"kind":"idea","text":"one"},{"kind":"idea","text":"https://example.invalid"}],fail=True)
        self.assertFalse(self.call("list")["entries"])
        self.call("add",stdin=dict(kind="like",text="valid",output="x"),fail=True)
        self.call("add",stdin=dict(kind="like",text="valid"),fail=True)
        self.call("clear",fail=True)
        self.assertTrue(self.call("status")["enabled"])

    def test_repeat_check_is_read_only(self):
        self.call("on")
        row=dict(kind="idea",text="桥上归还风筝",subject="甲",prop="风筝",action="归还",ending="目送")
        self.call("add",stdin=row)
        self.assertTrue(self.call("compare",stdin=dict(row,text="河边归还风筝",ending="告别"))["suggest_change"])
        self.assertFalse(self.call("compare",stdin=dict(row,text="风筝挂树",action="解线",ending="落下"))["suggest_change"])
        self.assertFalse(self.call("compare",stdin=dict(row,subject="乙"))["suggest_change"])
        self.assertEqual(len(self.call("list")["entries"]),1)

    def test_role_across_sessions(self):
        self.call("on")
        self.call("add",stdin=dict(kind="idea",subject="阿沐",role="修伞匠",text="雨后收摊"))
        self.call("add",stdin=[dict(kind="idea",subject="阿沐",text=str(i)) for i in range(15)])
        self.assertFalse(self.call("recall","--subject","乙")["confirmed"])
        notes=self.call("recall","--subject","阿沐","--model","M1")
        self.assertEqual(notes["confirmed"][0]["text"],"修伞匠")
        self.assertNotIn("雨后收摊",[r["text"] for r in notes["recent"]])

    def test_rephrased_vote(self):
        self.call("on")
        vote=dict(kind="like",source="prompt",work="A",aspect="点色",text="角落一点橘红")
        self.call("add",stdin=[vote,dict(vote,text="一点橘红",work="a")])
        self.assertEqual(len(self.call("list")["entries"]),1)
        self.assertFalse(self.call("recall")["tentative"])
        self.call("add",stdin=dict(vote,kind="dislike"))
        self.assertEqual([r["kind"] for r in self.call("list")["entries"]],["dislike"])

    def test_evidence(self):
        self.call("on")
        vote=dict(kind="like",work="01",aspect="点色",text="橘红")
        self.call("add",stdin=[vote,dict(vote,work="02"),dict(vote,source="prompt"),
                               dict(vote,source="image",work="03"),dict(vote,source="idea",work="04")])
        self.assertFalse(self.call("recall")["tentative"])
        self.call("add",stdin=dict(vote,source="prompt",work="05"))
        self.assertEqual([v["source"] for v in self.call("recall")["tentative"]],["prompt"])
        self.call("add",stdin=dict(vote,source="guess"),fail=True)

    def test_temporary_web_roundtrip(self):
        self.call("on")
        file=self.root/"web.json"
        entries=[dict(kind="prefer",text="留白"),dict(kind="idea",text="仅本次使用高饱和"),
                 dict(kind="idea",text="暗背景",lifetime="once"),dict(kind="idea",text="只有这次用红色")]
        file.write_text(json.dumps(dict(schema="image-prompt-studio/1",entries=entries)),encoding="utf8")
        self.call("import",str(file))
        self.call("add",stdin=entries)
        out=self.root/"travel.md"
        self.call("export",str(out))
        self.assertEqual([r["text"] for r in self.call("preview",str(out))["entries"]],["留白"])

    def test_web_fence_at_start(self):
        file = self.root/"copy.md"
        data = dict(schema="image-prompt-studio/1", entries=[dict(kind="prefer",text="留白")])
        for fence in ("~~~", chr(96)*3):
            file.write_text(f"{fence}json\n{json.dumps(data)}\n{fence}",encoding="utf8")
            self.assertEqual(self.call("preview",str(file))["entries"],data["entries"])

    def test_import_keeps_votes_linked(self):
        self.call("on")
        idea = dict(kind="idea", text="雨后收摊")
        self.call("add",stdin=idea)
        key = self.call("list")["entries"][0]["id"]
        vote = dict(kind="like", source="prompt", aspect="色彩", text="橘红", work=key)
        self.call("add",stdin=vote)
        file = self.root/"notes.json"
        self.call("export",str(file))
        self.call("clear","--confirm")
        self.call("on")
        self.call("add",stdin=idea)
        self.call("import",str(file))
        current = self.call("recall")["recent"][0]["id"]
        self.call("add",stdin=dict(vote,work=current))
        self.assertFalse(self.call("recall")["tentative"])
        self.assertEqual(self.call("import",str(file))["changed"],0)

    def test_explicit_preference_over_generic_votes(self):
        self.call("on")
        vote = dict(kind="like",source="image",work="01",aspect="点色",text="橘红")
        self.call("add",stdin=[vote,dict(vote,work="02"),
                  dict(kind="avoid",subject="甲",aspect="点色",text="橘红")])
        self.assertFalse(self.call("recall","--subject","甲")["tentative"])
        self.assertTrue(self.call("recall","--subject","乙")["tentative"])

    def test_series_role_is_local(self):
        self.call("on")
        self.call("add",stdin=dict(kind="idea",subject="甲",series="雪夜",role="掌柜",text="打烊"))
        self.assertFalse(self.call("recall","--subject","甲","--series","夏日")["confirmed"])
        self.assertEqual(self.call("recall","--subject","甲","--series","雪夜")["confirmed"][0]["text"],"掌柜")

    def test_compare_accepts_same_input_as_add(self):
        self.call("on")
        row = dict(kind="idea",subject="乙",role="裁缝",text="量尺寸")
        self.assertFalse(self.call("compare",stdin=row)["suggest_change"])
        self.call("add",stdin=row)
        self.assertTrue(self.call("compare",stdin=row)["suggest_change"])

    def test_legacy_notes_survive_unrelated_write(self):
        self.call("on")
        file = self.home/"creative-notes.json"
        row = dict(kind="idea",text="这次只画雪",id="123456789abc")
        file.write_text(json.dumps(dict(schema="image-prompt-studio/1",entries=[row])),encoding="utf8")
        self.assertFalse(self.call("recall")["recent"])
        self.call("add",stdin=dict(kind="idea",text="夏天"))
        self.assertIn(row,json.loads(file.read_text(encoding="utf8"))["entries"])
        out = self.root/"export.json"
        self.assertEqual(self.call("export",str(out))["exported"],1)

    def test_forget_does_not_revive_old_vote(self):
        self.call("on")
        file = self.home/"creative-notes.json"
        row = dict(kind="like", source="image", aspect="点色", work="01", text="橘红", id="111111111111")
        entries = [row, dict(row,text="一点橘红",id="222222222222"),dict(row,work="02",id="333333333333")]
        file.write_text(json.dumps(dict(schema="image-prompt-studio/1", entries=entries)),encoding="utf8")
        self.call("forget","222222222222")
        self.assertEqual(self.call("list")["entries"],entries[2:])
