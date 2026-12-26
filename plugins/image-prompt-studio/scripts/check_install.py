"""Compare local marketplace and active Codex installation to this source tree."""
import hashlib
import json
from pathlib import Path


def inventory(root):
    return {p.relative_to(root): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file() and "__pycache__" not in p.parts
            and ".git" not in p.parts and p.suffix != ".pyc"}


def verify(source, target):
    expected = inventory(source)
    actual = inventory(target)
    return [str(name) for name, digest in expected.items() if actual.get(name) != digest]


if __name__ == "__main__":
    source = Path(__file__).resolve().parents[1]
    version = json.loads((source / ".codex-plugin/plugin.json").read_text(encoding="utf8"))["version"]
    codex = Path.home() / ".codex"
    targets = [codex / "local-marketplaces/image-prompt-studio/plugins/image-prompt-studio",
               codex / "plugins/cache/image-prompt-studio-local/image-prompt-studio" / version]
    errors = {str(root): verify(source, root) for root in targets}
    print(json.dumps(dict(version=version, differences=errors), ensure_ascii=False))
    raise SystemExit(int(any(errors.values())))
