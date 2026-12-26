# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Export a clean 3-file web bundle for Gemini Gems, ChatGPT Projects/GPTs, and Grok."""

from __future__ import annotations

import argparse
import re
import zipfile
from pathlib import Path

NAI5_WEB_SUMMARY = """## NAI5 — NovelAI V5 通用写法规范

- **权重语法**：优先使用数值权重 `1.2::tag::`（增强）、`0.5::tag::`（弱化）、`-2::tag::`（负权重）；`{tag}` / `[tag]` 为兼容语法。
- **字段分工**：
  - 单人常规图：Base Prompt 写总人数（如 `1girl`）、机位、动作、场景、光影与画风；Character 1 写外貌（发眼、体型）与服饰（已知版权角色可极简，不重复写默认发色瞳色）。
  - 多人图：Base Prompt 只写总人数、镜头、场景、光影与站位互动，**不写各自面部表情**；表情、眼神与个体细节拆入各自 Character 槽位。人数标签只在 Base 开头写一次，Character 内只写 `girl` / `boy`。
  - 复杂宏大构图：所有 Character 槽位留空，在 Base Prompt 中用自然语言介词短语按前/中/远景编排。
  - 漫画分镜：默认从右向左阅读；常规模式 Base Prompt 只写格数与版式框线，角色/气泡/旁白拆入 Character 槽位并用 `text"中文台词"` 渲染文字；若用户明确说“简单漫画”，则 Character 槽位留空，仅用 Base Prompt 按 `there are [X] comic panels, the first panel shows ..., the second panel shows ...` 逐格直出。
- **质量词与画风实操注意点**：
  - 质量词放 Base Prompt 末尾。
  - NAI5 中质量词与负面词（UC）会直接改变画风，用户自带画风配方时勿盲目套用通用正负面覆盖。
  - 部分 NAI5 画风刻意采用低步数（14–20 步）控制完成度，勿随意建议拉高步数。
"""


def strip_frontmatter(text: str) -> str:
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) == 3:
            return parts[2].lstrip("\r\n")
    return text


def portable_instructions(skill_dir: Path, edition: str) -> str:
    """Reuse the conversation and output rules without requiring the desktop CLI."""
    entry = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
    entry = re.sub(r"<!-- desktop-start -->.*?<!-- desktop-end -->", "", entry, flags=re.S).replace("完成首次设置后，", "").replace("创作前必须先执行 startup，首次必须调用原生设置，", "")
    opening, local = entry.split("\n## 本机入口与设置\n", 1)
    delivery = local[local.index("## 交付与 Soda Prompt Hub 分栏"):]
    card = (skill_dir / "references/welcome.md").read_text(encoding="utf-8").strip()
    card = card.split("桌面版还可说")[0].rstrip()
    card = card.replace("{quick}", "自动选模型 · 按模型排版 · 画幅随构图 · 1 版")
    if edition == "web":
        opening = strip_frontmatter(opening)
        sources = (
            "改光色、调镜头或看图反推时查《01_光色与镜头共享卡.md》对应章节。"
            "模型写法查《02_多模型规则精简包.md》。"
        )
    elif edition == "sfw":
        sources = (
            "按需读 [光色](references/visual-light-color.md)、[镜头](references/anime-camera-framing.md)"
            "和 [反推](references/reverse.md)。模型写法查 [模型规则](references/model-rules.md)。"
        )
    elif edition == "full":
        sources = (
            "按需读 [光色](references/visual-light-color.md)、[镜头](references/anime-camera-framing.md)"
            "和 [反推](references/reverse.md)。按 [方案目录](references/catalog.md) 选择已随包提供的规则。"
            "MOSS 默认 M1，Krea 2 默认 K1，Anima 默认 A2，明确要求成人向 Anima 时按目录 A3 加载专项补充。NAI5 用 [通用写法](references/nai5-web-summary.md)。"
            "用户点名缺失方案时说明情况，并提供可用的同模型版本。"
        )
    else:
        raise ValueError(f"Unknown export edition: {edition}")

    return "\n\n".join([
        opening.strip(),
        "## 开场与设置",
        "只在单独打开或问菜单时展示下面的简短介绍。已有内容就直接创作。",
        card,
        "本版本的设置只在当前对话生效。仅主动打开设置时使用宿主原生选项，先选快速或批量，再一次选模型、画幅、输出和每题版数。没有控件就用自然对话，不模拟按钮。"
        "说“以后默认”时说明作用范围，并在本对话继续使用。只在用户问规则时介绍现有方案。",
        "## 按需查阅",
        sources + " 只用包内实际提供的资料。缺少外部参考或本地编译器时，按现有规则给可用草案。先看原图，按指定职责取用多张参考。"
        "跨模型按共同画面分别编译，保留各自的语法、权重、前缀和负面词。",
        delivery.strip(),
    ]) + "\n"


def compact_references(plugin_root: Path) -> dict[str, str]:
    """Build the same four reference sections for the web and single-entry ZIP."""
    references = plugin_root / "skills/image-prompt-studio/references"
    rulepacks = plugin_root / "rulepacks"
    reverse = (references / "reverse.md").read_text(encoding="utf-8")
    reverse = reverse.replace(
        "读 [官方原始预设](moss-recaptioner.txt)，只输出要求的 JSON。",
        "按用户提供的标注预设输出 JSON，缺少指定预设时请用户提供。",
    ).strip()
    reverse = reverse.replace("[方案目录](catalog.md)", "[模型规则](model-rules.md)")
    models = "\n\n---\n\n".join([
        "# 多模型提示词规则（MOSS / Krea 2 / Anima / NAI5）\n\n> 每次任务只按目标模型选用对应章节，不叠加不同模型的强制前缀、负面词或模板。",
        "## M1 — MOSS 官方规则\n\n" + strip_frontmatter(
            (rulepacks / "moss-image-prompt-enhancer/SKILL.md").read_text(encoding="utf-8")
        ).strip(),
        "## K1 — Krea 2 官方规则\n\n" + (rulepacks / "krea-official/GUIDE.md").read_text(encoding="utf-8").strip(),
        "## A2 — Anima Yu1Ko 规则\n\n" + strip_frontmatter(
            (rulepacks / "anima-yu1ko/SKILL.md").read_text(encoding="utf-8")
        ).strip(),
        NAI5_WEB_SUMMARY.strip(),
    ])
    return {
        "visual-light-color.md": (references / "visual-light-color.md").read_text(encoding="utf-8").strip(),
        "anime-camera-framing.md": (references / "anime-camera-framing.md").read_text(encoding="utf-8").strip(),
        "reverse.md": reverse,
        # The compact editions carry upstream excerpts without their auxiliary files.
        "model-rules.md": re.sub(r"\[([^\]\n]+)\]\((?!https?://)[^()\n]+\)", r"\1", models),
    }


def export_web_bundle(plugin_root: Path, output_dir: Path) -> list[Path]:
    skill_dir = plugin_root / "skills/image-prompt-studio"
    sections = compact_references(plugin_root)
    output_dir.mkdir(parents=True, exist_ok=True)
    system_file = output_dir / "00_网页端系统指令.txt"
    shared_file = output_dir / "01_光色与镜头共享卡.md"
    models_file = output_dir / "02_多模型规则精简包.md"

    system_file.write_text(portable_instructions(skill_dir, "web"), encoding="utf-8")
    reverse = sections["reverse.md"].replace("[光色与大气](visual-light-color.md)", "本篇光色与大气部分")
    reverse = reverse.replace("[二次元镜头与画幅](anime-camera-framing.md)", "本篇镜头与画幅部分")
    reverse = reverse.replace("[模型规则](model-rules.md)", "《02_多模型规则精简包.md》")
    shared_content = "\n\n---\n\n".join([
        "# 共享视觉参考卡（光色、镜头与看图反推）",
        sections["visual-light-color.md"],
        sections["anime-camera-framing.md"],
        reverse,
    ])
    shared_file.write_text(shared_content + "\n", encoding="utf-8")
    models_file.write_text(sections["model-rules.md"] + "\n", encoding="utf-8")
    return [system_file, shared_file, models_file]


def export_skill_zip(plugin_root: Path, zip_path: Path) -> Path:
    """Build the SFW import with a single skill entry and its references."""
    skill_dir = plugin_root / "skills/image-prompt-studio"
    instructions = portable_instructions(skill_dir, "sfw")
    sections = compact_references(plugin_root)
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("image-prompt-studio/SKILL.md", instructions)
        for name, text in sections.items():
            archive.writestr(f"image-prompt-studio/references/{name}", text + "\n")
    return zip_path


# Explicit allowlists prevent private indexes, extra references and local profiles from entering exports.
PUBLIC_SKILL = {
    'SKILL.md',
    'agents/openai.yaml',
    'references/anime-camera-framing.md',
    'references/catalog.md',
    'references/character-reference.md',
    'references/moss-recaptioner.txt',
    'references/reverse.md',
    'references/visual-light-color.md',
}

PUBLIC_RULES = {
    'anima-v4/LICENSE',
    'anima-v4/anima-change/SKILL.md',
    'anima-v4/anima-change/references/style-design.md',
    'anima-v4/anima-change/references/style-light.md',
    'anima-v4/anima-doujin-plan/SKILL.md',
    'anima-v4/anima-nsfw-prompt/SKILL.md',
    'anima-v4/anima-prompt/SKILL.md',
    'anima-v4/anima-scene-prompt/SKILL.md',
    'anima-v4/anima-workflow/SKILL.md',
    'anima-v4/anima-workflow/references/dialogue-style-common.md',
    'anima-v4/anima-workflow/references/dialogue-style-nsfw.md',
    'anima-v4/anima-workflow/references/dialogue-style-safe.md',
    'anima-v4/anima-workflow/references/dialogue-style-sensitive.md',
    'anima-v4/anima-workflow/references/dialogue-style.md',
    'anima-yu1ko/LICENSE',
    'anima-yu1ko/README.md',
    'anima-yu1ko/SKILL.md',
    'anima-yu1ko/agents/openai.yaml',
    'anima-yu1ko/references/anima-prompting.md',
    'anima-yu1ko/references/civitai-showcase-patterns.md',
    'anima-yu1ko/references/layout-and-binding.md',
    'krea-official/GUIDE.md',
    'krea-official/LICENSE.md',
    'krea-official/expansion.txt',
    'krea-official/prompting.md',
    'moss-image-prompt-enhancer/LICENSE',
    'moss-image-prompt-enhancer/SKILL.md',
    'moss-image-prompt-enhancer/USERGUIDE_ZH.md',
    'moss-image-prompt-enhancer/agents/openai.yaml',
    'moss-image-prompt-enhancer/references/layout.md',
    'moss-image-prompt-enhancer/scripts/compile_prompt.py',
    'moss-image-prompt-enhancer/scripts/test_compile_prompt.py',
}

def export_full_skill_zip(plugin_root: Path, zip_path: Path) -> Path:
    """Build a full self-contained Skill ZIP including all bundled rulepacks (with anima-v4)."""
    skill_dir = plugin_root / "skills" / "image-prompt-studio"
    rulepacks_dir = plugin_root / "rulepacks"
    bundled_rulepacks = (
        "moss-image-prompt-enhancer",
        "krea-official",
        "anima-yu1ko",
        "anima-v4",
    )

    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for file_path in sorted(skill_dir.rglob("*")):
            if not file_path.is_file() or "__pycache__" in file_path.parts:
                continue
            rel = file_path.relative_to(skill_dir).as_posix()
            if rel not in PUBLIC_SKILL or file_path.is_symlink() or not file_path.resolve().is_relative_to(skill_dir.resolve()):
                continue
            arcname = f"image-prompt-studio/{rel}"
            if rel == "SKILL.md":
                archive.writestr(arcname, portable_instructions(skill_dir, "full"))
            elif rel in ("references/welcome.md", "references/creation.md"):
                continue  # Embedded welcome or local-only integration instructions.
            elif rel == "references/catalog.md":
                text = file_path.read_text(encoding="utf-8").replace(
                    "../../../rulepacks/", "../rulepacks/"
                )
                archive.writestr(arcname, text.encode("utf-8"))
            else:
                archive.write(file_path, arcname)

        for pack_name in bundled_rulepacks:
            pack_dir = rulepacks_dir / pack_name
            if not pack_dir.is_dir():
                continue
            for file_path in sorted(pack_dir.rglob("*")):
                if not file_path.is_file() or "__pycache__" in file_path.parts or file_path.suffix == ".pyc":
                    continue
                rel = file_path.relative_to(rulepacks_dir).as_posix()
                if rel in PUBLIC_RULES and not file_path.is_symlink() and file_path.resolve().is_relative_to(rulepacks_dir.resolve()):
                    archive.write(file_path, f"image-prompt-studio/rulepacks/{rel}")

        archive.writestr(
            "image-prompt-studio/references/nai5-web-summary.md",
            NAI5_WEB_SUMMARY.strip() + "\n",
        )

    return zip_path


def main(argv: list[str] | None = None) -> int:
    plugin_root = Path(__file__).resolve().parents[1]
    default_out = plugin_root.parents[1] / "dist" / "web-bundle"
    default_sfw_zip = plugin_root.parents[1] / "dist" / "image-prompt-studio-skill-sfw.zip"
    default_full_zip = plugin_root.parents[1] / "dist" / "image-prompt-studio-skill-full.zip"

    parser = argparse.ArgumentParser(
        description="Export a 3-file SFW web bundle plus SFW and Full importable Skill ZIPs."
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=default_out,
        help=f"Output directory for web bundle (default: {default_out})",
    )
    parser.add_argument(
        "--sfw-zip",
        type=Path,
        default=default_sfw_zip,
        help=f"Output path for SFW importable Skill ZIP (default: {default_sfw_zip})",
    )
    parser.add_argument(
        "--full-zip",
        type=Path,
        default=default_full_zip,
        help=f"Output path for Full importable Skill ZIP (default: {default_full_zip})",
    )
    args = parser.parse_args(argv)
    files = export_web_bundle(plugin_root, args.out)
    for file_path in files:
        print(f"Exported: {file_path} ({file_path.stat().st_size} bytes)")
    sfw_zip = export_skill_zip(plugin_root, args.sfw_zip)
    print(f"Exported (SFW): {sfw_zip} ({sfw_zip.stat().st_size} bytes)")
    full_zip = export_full_skill_zip(plugin_root, args.full_zip)
    print(f"Exported (Full): {full_zip} ({full_zip.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
