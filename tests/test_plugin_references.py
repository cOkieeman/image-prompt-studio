import json
import posixpath
import re
import unittest
from pathlib import Path
from urllib.parse import unquote, urlsplit


REPO = Path(__file__).resolve().parents[1]
PLUGIN = REPO / "plugins" / "image-prompt-studio"
SKILL = PLUGIN / "skills" / "image-prompt-studio"
REFERENCES = SKILL / "references"


class ReferenceCardTests(unittest.TestCase):
    def test_shared_cards_have_expected_sections(self):
        cards = {
            "visual-light-color.md": (
                "物理光源与色偏",
                "布光与投影纵深",
                "色域遮罩与控色",
                "视知觉与边线层级",
                "表面材质与光学特效",
                "大气、水雪与光变组画",
            ),
            "anime-camera-framing.md": (
                "四维镜头词表",
                "画幅与构图绑定",
                "写词与修复防坑",
            ),
        }
        for filename, headings in cards.items():
            with self.subTest(card=filename):
                content = (REFERENCES / filename).read_text(encoding="utf-8")
                self.assertTrue(content.strip())
                sections = re.findall(r"^## (.+)$", content, flags=re.MULTILINE)
                for heading in headings:
                    with self.subTest(section=heading):
                        self.assertIn(heading, sections)

    def test_skill_and_reference_links_resolve(self):
        documents = (
            SKILL / "SKILL.md",
            REFERENCES / "catalog.md",
            REFERENCES / "reverse.md",
        )
        for document in documents:
            with self.subTest(document=document.name):
                content = document.read_text(encoding="utf-8")
                links = re.findall(r"\]\(\s*(?:<([^>\n]+)>|([^\s)]+))", content)
                relative_links = []
                for angle_url, bare_url in links:
                    link = urlsplit(angle_url or bare_url)
                    if not link.scheme and not link.netloc:
                        relative_links.append(link)
                self.assertTrue(relative_links, "Expected relative Markdown links")

                for link in relative_links:
                    with self.subTest(link=link.geturl()):
                        target = document
                        if link.path:
                            target = (document.parent / unquote(link.path)).resolve()
                        self.assertTrue(target.is_relative_to(REPO), str(target))
                        self.assertTrue(target.exists(), str(target))
                        if link.fragment and target.suffix == ".md":
                            target_text = target.read_text(encoding="utf-8")
                            headings = re.findall(
                                r"^#{1,6} (.+)$", target_text, flags=re.MULTILINE
                            )
                            slugs = {
                                re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-")
                                for heading in headings
                            }
                            self.assertIn(unquote(link.fragment), slugs)


class PluginManifestTests(unittest.TestCase):
    def test_plugin_manifests_have_matching_versions(self):
        codex = json.loads((PLUGIN / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
        portable = json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))

        self.assertRegex(codex["version"], r"^\d+\.\d+\.\d+$")
        self.assertEqual(codex["version"], portable["version"])
        interface = codex["interface"]
        self.assertEqual(interface, portable["extensions"]["com.openai"]["interface"])
        agent = (SKILL / "agents/openai.yaml").read_text(encoding="utf-8")
        self.assertIn(interface["defaultPrompt"], agent)
        self.assertIn("打开提示词工作室", interface["defaultPrompt"])


class WebBundleExportTests(unittest.TestCase):
    def test_export_web_bundle_creates_three_clean_files(self):
        import importlib.util
        import tempfile

        script = PLUGIN / "scripts" / "export_web_bundle.py"
        spec = importlib.util.spec_from_file_location("export_web_bundle", script)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        with tempfile.TemporaryDirectory() as temporary:
            out_dir = Path(temporary) / "web-bundle"
            files = module.export_web_bundle(PLUGIN, out_dir)
            self.assertEqual(len(files), 3)
            names = [f.name for f in files]
            self.assertEqual(
                names,
                [
                    "00_网页端系统指令.txt",
                    "01_光色与镜头共享卡.md",
                    "02_多模型规则精简包.md",
                ],
            )
            sys_prompt = files[0].read_text(encoding="utf-8")
            self.assertNotIn("import_rulepacks.py", sys_prompt)
            self.assertNotIn("../../../rulepacks", sys_prompt)
            self.assertIn("Soda Prompt Hub", sys_prompt)
            self.assertIn("01_光色与镜头共享卡.md", sys_prompt)
            self.assertIn("02_多模型规则精简包.md", sys_prompt)
            shared = files[1].read_text(encoding="utf-8")
            self.assertIn("物理光源与色偏", shared)
            self.assertIn("四维镜头词表", shared)
            models = files[2].read_text(encoding="utf-8")
            self.assertIn("NAI5", models)

            import zipfile

            zip_path = Path(temporary) / "image-prompt-studio-skill.zip"
            module.export_skill_zip(PLUGIN, zip_path)
            self.assertTrue(zip_path.is_file())
            with zipfile.ZipFile(zip_path, "r") as archive:
                names = set(archive.namelist())
                self.assertEqual(
                    names,
                    {
                        "image-prompt-studio/SKILL.md",
                        "image-prompt-studio/references/visual-light-color.md",
                        "image-prompt-studio/references/anime-camera-framing.md",
                        "image-prompt-studio/references/reverse.md",
                        "image-prompt-studio/references/model-rules.md",
                    },
                )
                sfw_entry = archive.read("image-prompt-studio/SKILL.md").decode("utf-8")
                self.assertIn("references/model-rules.md", sfw_entry)
                for member in names:
                    content = archive.read(member).decode("utf-8").lower()
                    self.assertNotIn("nsfw", content)
                    self.assertNotIn("hentai", content)
                    for link in re.findall(r"\]\(([^)]+)\)", content):
                        url = urlsplit(link)
                        if url.path and not url.scheme:
                            target = posixpath.join(posixpath.dirname(member), url.path)
                            self.assertIn(posixpath.normpath(target), names)

            full_zip = Path(temporary) / "image-prompt-studio-skill-full.zip"
            module.export_full_skill_zip(PLUGIN, full_zip)
            self.assertTrue(full_zip.is_file())
            with zipfile.ZipFile(full_zip, "r") as archive:
                full_names = set(archive.namelist())
                self.assertIn("image-prompt-studio/SKILL.md", full_names)
                self.assertIn("image-prompt-studio/rulepacks/anima-v4/anima-nsfw-prompt/SKILL.md", full_names)
                catalog_text = archive.read("image-prompt-studio/references/catalog.md").decode("utf-8")
                self.assertNotIn("../../../rulepacks/", catalog_text)
                self.assertIn("../rulepacks/", catalog_text)
                full_entry = archive.read("image-prompt-studio/SKILL.md").decode("utf-8")
                self.assertIn("references/nai5-web-summary.md", full_entry)

            for edition, entry in (("web", sys_prompt), ("sfw", sfw_entry), ("full", full_entry)):
                with self.subTest(edition=edition):
                    self.assertIn("接着改", entry)
                    self.assertIn("看图改词", entry)
                    self.assertIn("只在当前对话生效", entry)
                    self.assertNotIn("{quick}", entry)
                    self.assertNotIn("scripts/studio.py", entry)
                    self.assertNotIn("import_rulepacks.py", entry)


if __name__ == "__main__":
    unittest.main()
