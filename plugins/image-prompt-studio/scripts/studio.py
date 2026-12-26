"""Render the studio's chat cards and manage opt-in local writing presets."""

from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
from pathlib import Path


WELCOME = Path(__file__).resolve().parents[1] / "skills/image-prompt-studio/references/welcome.md"
PREFERENCES = Path(os.getenv("IPS_HOME", Path.home() / ".image-prompt-studio")).expanduser() / "preferences.json"
MODES = {"quick": "⚡ 快速", "batch": "📦 批量"}
MODELS = {
    "auto": "自动选模型",
    "M1": "MOSS", "M2": "MOSS · M2",
    "K1": "Krea 2", "K2": "Krea 2 · K2",
    "A1": "Anima · A1", "A2": "Anima", "A3": "Anima · A3",
    "N1": "NAI5", "J1": "Midjourney",
}
ALIASES = {"NAI":"N1", "MJ":"J1", "MIDJ":"J1", "MIDJOURNEY":"J1", "MOSS": "M1", "KREA2": "K1", "ANIMA": "A2", "NAI5": "N1", "NOVELAIV5": "N1"}
FORMATS = {"auto": "按模型排版", "plain": "整段", "hub": "Hub 分栏"}
FRAMES = {"auto": "画幅随构图", "portrait": "竖版", "landscape": "横版", "square": "方图"}
DEFAULTS = {"model": "auto", "format": "auto", "frame": "auto", "versions": 1}


def model_id(value: str) -> str:
    key = value.upper().replace(" ", "")
    if key == "AUTO":
        return "auto"
    model = ALIASES.get(key, key)
    if model not in MODELS:
        raise ValueError("模型请用 MOSS、Krea 2、Anima、NAI5、Midjourney、规则编号或 auto。")
    return model


def frame_id(value: str) -> str:
    if value not in FRAMES and not re.fullmatch(r"[1-9][0-9]{0,2}:[1-9][0-9]{0,2}", value):
        raise ValueError("画幅请用 auto、portrait、landscape、square 或 16:9 这样的比例。")
    return value


def read_preferences(path: Path) -> dict[str, dict]:
    profiles = {mode: DEFAULTS.copy() for mode in MODES}
    try:
        raw = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return profiles
    try:
        saved = json.loads(raw)
        if not isinstance(saved, dict) or saved.keys() - MODES.keys():
            raise ValueError
        for mode, values in saved.items():
            if not isinstance(values, dict) or values.keys() - DEFAULTS.keys():
                raise ValueError
            profile = profiles[mode]
            profile.update(values)
            if profile["model"] not in MODELS or profile["format"] not in FORMATS:
                raise ValueError
            frame_id(profile["frame"])
            if type(profile["versions"]) is not int or profile["versions"] < 1:
                raise ValueError
    except (TypeError, ValueError):
        raise ValueError("预设文件格式有误，已保留原文件。可按本次要求继续写词。") from None
    return profiles


def save_preferences(path: Path, mode: str, changes: dict) -> dict:
    """Merge into the latest snapshot and publish the complete file in one step."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_suffix(".lock")
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError("另一轮正在修改设置，请稍后重试。") from None
    temporary = None
    try:
        profiles = read_preferences(path)
        profiles[mode].update(changes)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as handle:
            temporary = Path(handle.name)
            json.dump(profiles, handle, indent=2)
            handle.write("\n")
        os.replace(temporary, path)
        return profiles[mode]
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
        lock.rmdir()


def display_values(profile: dict) -> tuple[str, str, str, str]:
    frame = profile["frame"]
    return (
        MODELS[profile["model"]],
        FORMATS[profile["format"]],
        FRAMES.get(frame, frame),
        f"{profile['versions']} 版",
    )


def settings_card(profiles: dict[str, dict]) -> str:
    return "\n".join(name + "　" + " · ".join(display_values(profiles[mode]))
                     for mode, name in MODES.items())


def native_form(mode=None, profile=None):
    """Host supplies the actual controls. Building questions never saves a preference."""
    if not mode:
        return {"questions": [{"title": "想设置哪种写词方式？",
                "options": ["快速写词（单张或同主题系列）", "批量写词（多个独立题目）"]}]}
    label = "快速写词" if mode == "quick" else "批量写词"
    def choices(current, values):
        return list(dict.fromkeys([current, *values]))

    return {"questions": [
        {"title": f"{label}默认用哪个模型？",
         "options": choices(MODELS[profile["model"]], ["自动选模型", "Krea 2", "Anima", "MOSS", "NAI5", "Midjourney"])},
        {"title": "画幅怎么定？也可以输入具体比例。",
         "options": choices(FRAMES.get(profile["frame"], profile["frame"]), FRAMES.values())},
        {"title": "提示词怎么交付？",
         "options": choices(FORMATS[profile["format"]], FORMATS.values())},
        {"title": "每个画面默认写几版？系列张数另外指定。提交后保存这组默认值。",
         "options": choices(str(profile["versions"]) + " 版", ["1 版", "2 版", "3 版"])}
    ]}


def check_visual(blocks, shot, action, cue):
    issues = []
    for i, block in enumerate(blocks, 1):
        body = " ".join(block.lower().split())
        for key, term in (("镜位",shot), ("主动作",action), ("可见证据",cue)):
            if not term or not term.strip() or " ".join(term.lower().split()) not in body:
                issues.append(f"{i} 缺{key}")
        if shot and re.search(r"extreme wide|extreme long|distant (?:wide )?shot", shot, re.I) and re.search(
                r"extreme close.up|macro shot|close.up portrait", body):
            issues.append(f"{i} 远景与特写冲突")
    return issues


def check_prompts(blocks, count, prefix, style, trigger, require=(), forbid=()):
    if not isinstance(blocks, list) or not all(isinstance(x, str) for x in blocks):
        raise ValueError("请输入独立提示词的 JSON 数组")
    if count < 1 or not prefix.strip() or not style.strip():
        raise ValueError("请提供数量、质量前缀和画风短语")
    issues = [] if len(blocks) == count else ["数量不符"]
    for i, block in enumerate(blocks, 1):
        body = block.strip().casefold()
        for phrase in require:
            if phrase.strip().casefold() not in body:
                issues.append(f"{i} 缺选定描述 {phrase}")
        for phrase in forbid:
            if phrase.strip().casefold() in body:
                issues.append(f"{i} 互斥描述 {phrase}")
        if not body.startswith(prefix.strip().casefold()):
            issues.append(f"{i} 缺质量前缀")
        if style.strip().casefold() not in body:
            issues.append(f"{i} 缺画风")
        if trigger and not re.search(r"(?<![\w])"+re.escape(trigger.casefold())+r"(?![\w])", body):
            issues.append(f"{i} 缺角色触发词")
    return issues


def local_form():
    return {"questions": [{"title": "这台电脑上的素材怎么用？选扫描后先列出候选路径，等你点选才连接。",
                           "options": ["扫描本地（ComfyUI Desktop、Prompt Hub 和旧配置里的素材路径）",
                                       "自己指定路径", "暂时跳过，直接写词"]}]}


def scan_local(home, desktop=None):
    """Check known locations only after the user chooses Scan. Never index or connect here."""
    from inspire import connections, legacy, read
    active = connections(home)
    warnings = []
    try:
        old = legacy(home)
    except (ValueError, OSError):
        old = {}
        warnings.append("旧配置无法读取")
    found = {}
    def candidate(key, path):
        path = Path(path)
        if (key in active or key in found or not path.is_absolute()
                or str(path).startswith(("//", chr(92)*2)) or "portable" in str(path).lower()
                or ".." in path.parts or path == Path(path.anchor)):
            return
        try:
            if path.is_file() if key in ("hub", "raf") else path.is_dir():
                found[key] = str(path)
        except (OSError, ValueError):
            warnings.append(f"{key} 路径不可访问")

    roots = [desktop] if desktop else []
    if not desktop and os.getenv("APPDATA"):
        config = Path(os.environ["APPDATA"]) / "ComfyUI/config.json"
        try:
            base = read(config).get("basePath") if config.is_file() else None
            if isinstance(base, str):
                roots.append(Path(base))
        except (OSError, ValueError, AttributeError):
            warnings.append("Desktop 配置无法读取")
    for root in roots:
        candidate("loras", root / "models/loras")
        candidate("raf", root / "custom_nodes/ComfyUI-Raffle/lists/taglists-general.txt")
    candidate("hub", Path.home() / "Documents/Soda Prompt Hub/prompt-library/database/prompt-library.sqlite")
    for key in ("loras", "recipes", "wildcard", "raf", "nai", "hub", "catalog"):
        if key in old:
            candidate(key, old[key])
    root = active.get("loras") or found.get("loras")
    if root:
        candidate("recipes", Path(root) / "recipes")
    if root and "mounts" in old:
        candidate("mounts", old["mounts"])
    labels = {"recipes":"画风配方库", "loras":"LoRA 库", "wildcard":"Wildcard", "hub":"Prompt Hub 收藏",
              "raf":"RAF 词库", "nai":"NAI 索引", "catalog":"本地法典", "mounts":"LoRA 映射目录"}
    found = {k: found[k] for k in labels if k in found}
    questions = [{"title": f"连接{labels[key]}？ {value}", "options": ["连接并记住", "跳过"]}
                 for key, value in found.items()]
    return dict(candidates=found, questions=questions, active=sorted(active), warnings=warnings)


def edition(path, value=None):
    file = path.with_name("edition.txt")
    if value is not None:
        if value not in ("full", "sfw"):
            raise ValueError("未知规则版本")
        file.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", dir=file.parent, delete=False, encoding="utf8") as tmp:
            tmp.write(value)
        os.replace(tmp.name, file)
    try:
        name = file.read_text(encoding="utf8").strip()
    except FileNotFoundError:
        return "full"
    if name not in ("full", "sfw"):
        raise ValueError("版本设置损坏，请重新选择 Full 或 SFW")
    return name


def startup(path=PREFERENCES):
    profiles = read_preferences(path)
    first = not path.exists() or not json.loads(path.read_text(encoding="utf-8"))
    return dict(memory_enabled=(path.parent/"creative.enabled").is_file(), edition=edition(path), first_use=first, next_action="request_user_input_async" if first else "resume_original_request",
                form=native_form() if first else None, profiles=None if first else profiles)


def main(argv: list[str] | None = None, *, path: Path = PREFERENCES) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("edition").add_argument("value", nargs="?", type=str.lower, choices=("full","sfw"))
    commands.add_parser("startup", help="检查首次使用并返回开场与原生设置问题")
    check = commands.add_parser("check")
    check.add_argument("--count", type=int, required=True)
    check.add_argument("--prefix", required=True)
    check.add_argument("--style", required=True)
    check.add_argument("--trigger", default="")
    for field in ("--shot","--action","--cue"):
        check.add_argument(field)
    for flag in ("--require", "--forbid"):
        check.add_argument(flag, action="append", default=[])
    local = commands.add_parser("local")
    local.add_argument("--scan", action="store_true")
    local.add_argument("--desktop", type=Path)
    form = commands.add_parser("form", help="生成原生设置控件的问题")
    form.add_argument("mode", nargs="?", choices=MODES)
    commands.add_parser("menu", help="显示开场卡（默认）")
    commands.add_parser("settings", help="查看快速和批量预设")
    for action, help_text in (("get", "本次预览"), ("set", "保存指定字段"), ("reset", "恢复单个模式默认值")):
        command = commands.add_parser(action, help=help_text)
        command.add_argument("mode", choices=MODES)
        if action != "reset":
            command.add_argument("--model", help="模型名、规则编号或 auto")
            command.add_argument("--format", choices=FORMATS)
            command.add_argument("--frame", help="方向、比例或 auto")
            command.add_argument("--versions", type=int, help="每题的完整提示词版数")

    args = parser.parse_args(argv)
    try:
        if args.command in (None, "menu"):
            print(WELCOME.read_text(encoding="utf-8").strip())
            return 0
        if args.command == "check":
            import sys
            blocks = json.load(sys.stdin)
            issues = check_prompts(blocks, args.count, args.prefix, args.style, args.trigger, args.require, args.forbid)
            if any(x is not None for x in (args.shot,args.action,args.cue)):
                issues.extend(check_visual(blocks, args.shot, args.action, args.cue))
            print(json.dumps(issues, ensure_ascii=False))
            return int(bool(issues))
        if args.command == "local":
            result = scan_local(path.parent, args.desktop) if args.scan else local_form()
            print(json.dumps(result, ensure_ascii=False))
            return 0
        if args.command == "edition":
            print(edition(path, args.value))
            return 0
        if args.command == "startup":
            state = startup(path)
            if not state["first_use"]:
                state["writing"] = "Krea 2 正式稿每轮先 scripts/inspire.py 原句 --brief --model K1 --subject 角色名 --pick-character 已选主名，未选省略该项。先读 brief.recipes 看图选配方并贴图，按 quality_prefix 开头，交付前执行 studio.py check --shot 镜位原文 --action 动作原文 --cue 可见证据原文。续写沿用角色，局改锁配方。"
            state["welcome"] = WELCOME.read_text(encoding="utf-8").strip()
            print(json.dumps(state, ensure_ascii=False))
            return 0
        if args.command == "form":
            profile = read_preferences(path)[args.mode] if args.mode else None
            print(json.dumps(native_form(args.mode, profile), ensure_ascii=False))
            return 0
        if args.command == "settings":
            print(settings_card(read_preferences(path)))
            print("规则版本", edition(path))
            print("创作记忆", "已开启" if (path.parent/"creative.enabled").is_file() else "仅当前会话")
            return 0

        if args.command == "reset":
            changes = DEFAULTS.copy()
        else:
            changes = {key: vars(args)[key] for key in DEFAULTS if vars(args)[key] is not None}
            if args.command == "set" and not changes:
                parser.error("请指定要保存的设置。")
            if "model" in changes:
                changes["model"] = model_id(changes["model"])
            if "frame" in changes:
                changes["frame"] = frame_id(changes["frame"])
            if "versions" in changes and changes["versions"] < 1:
                parser.error("每题至少一版。")

        if args.command == "get":
            profile = read_preferences(path)[args.mode] | changes
        else:
            initial = args.command == "set" and startup(path)["first_use"]
            profile = save_preferences(path, args.mode, changes)
        status = {"set": "已保存", "reset": "已恢复默认", "get": "本次"}[args.command]
        summary = " · ".join(display_values(profile))
        print(f"{MODES[args.mode]} · {status}　{summary}")
        if args.command == "set" and initial:
            print(json.dumps(dict(next_action="request_user_input_async", **local_form()), ensure_ascii=False))
        return 0
    except (ValueError, OSError) as error:
        parser.exit(1, f"无法使用本机预设。{error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
