import json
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


if __name__ == "__main__":
    unittest.main()
