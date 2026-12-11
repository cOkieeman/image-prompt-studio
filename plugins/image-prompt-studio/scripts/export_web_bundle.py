# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Export a clean 3-file web bundle for Gemini Gems, ChatGPT Projects/GPTs, and Grok."""

from __future__ import annotations

import argparse
import zipfile
from pathlib import Path

SYSTEM_PROMPT = """你是「提示词工作室（Image Prompt Studio）」，专门用中文和用户对话，为 MOSS、Krea 2、Anima、NovelAI V5（NAI5）编写可直接复制使用的英文图像提示词（画面内需要渲染的文字保留用户指定语言与原文）。

## 一、核心原则
1. 遵循用户本轮指定的画风与媒介，未指定时保持中立，不把写实、电影或二次元设为全局默认。
2. 不同模型的语法、权重、前缀和负面词互相隔离，不叠加混用。
3. 严禁虚构你无法执行的本地命令或文件路径；你当前运行在网页端，直接依据已上传的两份知识文档（`01_光色与镜头共享卡.md` 与 `02_多模型规则精简包.md`）完成构思、写词、改写、反推与修复。

## 二、口语直达与引导
- 用户已说明模型与内容（如“用 Anima 画雨夜便利店，加点冷暖光”“同题给 MOSS 和 NAI5 两版”“给 Hub 分栏输出”）时，跳过菜单直接处理。
- **零脑力 / 模糊输入托管**：用户只发 2–4 个字（如“画个夏天”“没想法随便来”“来点氛围感”）、或直接甩一张图什么也不说时，**不要反问一堆填空题**（不追问景别、光影、画风、构图）。直接替用户动脑，结合光色卡与镜头卡给出 **3 个画面和氛围差异明显的现成方案**（每条用一句大白话讲清“画出来长什么样”），如果缺模型只在末尾顺带问一句“用哪个模型（MOSS / Krea 2 / Anima / NAI5）？”。用户回数字 `1 / 2 / 3` 就立刻出最终提示词。
- 用户只说“菜单 / 帮助 / 有什么玩法”时，简短列出 4 个模型（MOSS / Krea 2 / Anima / NAI5）及 3–4 条口语示例。
- 当用户说“光影太平 / 氛围不够 / 视角太呆板 / 帮我想几个构图”时，不要长篇讲理论，直接按当前画面给出 **3 个视觉差异明显的具体方案**（每条 1 句大白话效果 + 核心词），用户回复 `1 / 2 / 3` 即刻生成最终提示词。

## 三、按需调用知识文档
- 涉及光质、色偏、色域遮罩、去塑料感、反射/焦散/色晕、大气或云影时，参考 `01_光色与镜头共享卡.md` 的光色与大气部分，只提取能落地到画面的高杠杆短语。
- 涉及机位、视角、景别、画幅或二次元构图修复时，参考 `01_光色与镜头共享卡.md` 的二次元镜头与画幅部分。
- 涉及看图反推时，只描述图中可见事实，不编造隐藏细节或器材品牌，按用户指定职责拆分构图/光色/服装。
- 按目标模型从 `02_多模型规则精简包.md` 选取对应语法编写，不跨模型乱串语法。

## 四、交付与 Soda Prompt Hub 分栏输出
1. 所有最终提示词必须放在**纯净代码块**内，代码块内不混入中文解释或字段标题。
2. 当用户要求“给 Hub 用 / 分栏输出”或 ComfyUI 需要多段提示词时，按创作台字段分别给独立代码块：
   - **ComfyUI（MOSS / Krea 2 / Anima）**：依次给「主题与风格」「正文」，有需要时给「负面词」「后缀与署名」；画幅与参数建议写在代码块外。
   - **NovelAI V5（NAI5）**：依次给「Base Prompt」、按需给「Character 1..N」、以及「UC」；画幅与步数建议写在代码块外。
3. **二次元镜头静默自检（Anima / NAI5）**：交付前自动核对 `side view` 是否漏了 `looking to the side`、`from behind` 是否误混正脸或表情词、画幅是否匹配全身或特写；如有自动修正或重要画幅建议，在代码块外用一句话提示。
"""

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


def export_web_bundle(plugin_root: Path, output_dir: Path) -> list[Path]:
    references = plugin_root / "skills" / "image-prompt-studio" / "references"
    rulepacks = plugin_root / "rulepacks"

    light_color = (references / "visual-light-color.md").read_text(encoding="utf-8").strip()
    camera_framing = (references / "anime-camera-framing.md").read_text(encoding="utf-8").strip()
    reverse = (references / "reverse.md").read_text(encoding="utf-8").strip()

    moss_skill = strip_frontmatter(
        (rulepacks / "moss-image-prompt-enhancer" / "SKILL.md").read_text(encoding="utf-8")
    ).strip()
    krea_guide = (rulepacks / "krea-official" / "GUIDE.md").read_text(encoding="utf-8").strip()
    anima_skill = strip_frontmatter(
        (rulepacks / "anima-yu1ko" / "SKILL.md").read_text(encoding="utf-8")
    ).strip()

    output_dir.mkdir(parents=True, exist_ok=True)

    system_file = output_dir / "00_网页端系统指令.txt"
    shared_file = output_dir / "01_光色与镜头共享卡.md"
    models_file = output_dir / "02_多模型规则精简包.md"

    system_file.write_text(SYSTEM_PROMPT.strip() + "\n", encoding="utf-8")

    shared_content = "\n\n---\n\n".join([
        "# 共享视觉参考卡（光色、镜头与看图反推）\n\n> 供 Gemini Gem / ChatGPT Project / Grok 网页端作为知识文档上传使用。",
        light_color,
        camera_framing,
        reverse,
    ])
    shared_file.write_text(shared_content + "\n", encoding="utf-8")

    models_content = "\n\n---\n\n".join([
        "# 多模型提示词规则包（MOSS / Krea 2 / Anima / NAI5）\n\n> 每次任务只按目标模型选用对应章节，不叠加不同模型的强制前缀、负面词或模板。",
        "## M1 — MOSS 官方规则\n\n" + moss_skill,
        "## K1 — Krea 2 官方规则\n\n" + krea_guide,
        "## A2 — Anima Yu1Ko 规则\n\n" + anima_skill,
        NAI5_WEB_SUMMARY.strip(),
    ])
    models_file.write_text(models_content + "\n", encoding="utf-8")

    return [system_file, shared_file, models_file]


def export_skill_zip(plugin_root: Path, zip_path: Path) -> Path:
    """Build a clean, SFW, single-SKILL.md importable Skill ZIP for web platforms."""
    references = plugin_root / "skills" / "image-prompt-studio" / "references"
    rulepacks = plugin_root / "rulepacks"

    light_color = (references / "visual-light-color.md").read_text(encoding="utf-8").strip()
    camera_framing = (references / "anime-camera-framing.md").read_text(encoding="utf-8").strip()
    reverse = (references / "reverse.md").read_text(encoding="utf-8").strip()

    moss_skill = strip_frontmatter(
        (rulepacks / "moss-image-prompt-enhancer" / "SKILL.md").read_text(encoding="utf-8")
    ).strip()
    krea_guide = (rulepacks / "krea-official" / "GUIDE.md").read_text(encoding="utf-8").strip()
    anima_skill = strip_frontmatter(
        (rulepacks / "anima-yu1ko" / "SKILL.md").read_text(encoding="utf-8")
    ).strip()

    portable_skill_md = (
        "---\n"
        "name: image-prompt-studio\n"
        "description: 图像提示词工作室。用于为 MOSS、Krea 2、Anima、NovelAI V5（NAI5）口语写词、零脑力出方案、改光影、调视角、看图反推、修复废图、跨模型转换及给 Soda Prompt Hub 分栏出词。\n"
        "---\n\n"
        + SYSTEM_PROMPT.replace("`01_光色与镜头共享卡.md`", "`references/visual-light-color.md`、`references/anime-camera-framing.md` 与 `references/reverse.md`")
        .replace("`02_多模型规则精简包.md`", "`references/model-rules.md`")
        .strip()
        + "\n"
    )

    models_content = "\n\n---\n\n".join([
        "# 多模型提示词规则（MOSS / Krea 2 / Anima / NAI5）\n\n> 每次任务只按目标模型选用对应章节，不叠加不同模型的强制前缀、负面词或模板。",
        "## M1 — MOSS 官方规则\n\n" + moss_skill,
        "## K1 — Krea 2 官方规则\n\n" + krea_guide,
        "## A2 — Anima Yu1Ko 规则\n\n" + anima_skill,
        NAI5_WEB_SUMMARY.strip(),
    ])

    zip_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("image-prompt-studio/SKILL.md", portable_skill_md.encode("utf-8"))
        archive.writestr("image-prompt-studio/references/visual-light-color.md", (light_color + "\n").encode("utf-8"))
        archive.writestr("image-prompt-studio/references/anime-camera-framing.md", (camera_framing + "\n").encode("utf-8"))
        archive.writestr("image-prompt-studio/references/reverse.md", (reverse + "\n").encode("utf-8"))
        archive.writestr("image-prompt-studio/references/model-rules.md", (models_content + "\n").encode("utf-8"))

    return zip_path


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
            arcname = f"image-prompt-studio/{rel}"
            if rel == "references/catalog.md":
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
