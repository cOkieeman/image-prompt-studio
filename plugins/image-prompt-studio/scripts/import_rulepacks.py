# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Import selected upstream rulepacks locally without overwriting or executing them."""

from __future__ import annotations

import argparse
import io
import ntpath
import stat
import tempfile
import urllib.error
import urllib.request
import zipfile
from collections.abc import Callable
from pathlib import Path, PurePosixPath, PureWindowsPath

PACKS = {
    "M2": {
        "repo": "Moeblack/moss-image-prompt-skill",
        "ref": "f89adb2d6b9ff356d8a8f7aaf2768b437a775e9e",
        "directory": "moss-community",
    },
    "K2": {
        "repo": "AI-KSK/krea2-prompt-suite",
        "ref": "2b4a9da6d9a77d83f44ecd7a5a65a5e2ed7ffddf",
        "directory": "krea2-prompt-suite",
    },
    "A1": {
        "repo": "AI-KSK/anima-prompt-crafter-skill",
        "ref": "4487133518e2864f633da5541f7207a9f1a12671",
        "directory": "anima-prompt-crafter",
    },
    "N1": {
        "repo": "moudanji/NAI5-SKILL",
        "ref": "3b5e1a6ebe447ee786132d091bdabda5af488972",
        "directory": "nai5-skill",
        "bundle": "某单机游戏爱好者的NAI5 SKILL beta0.4.zip",
        "subdir": "nai5-prompt-expert",
    },
}
MAX_DOWNLOAD = 16 * 1024 * 1024
MAX_EXPANDED = 64 * 1024 * 1024
is_reserved_windows_name = getattr(ntpath, "isreserved", lambda name: PureWindowsPath(name).is_reserved())


def download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "image-prompt-studio-rulepack-importer"})
    with urllib.request.urlopen(request, timeout=30) as response:
        data = response.read(MAX_DOWNLOAD + 1)
    if len(data) > MAX_DOWNLOAD:
        raise ValueError("Upstream archive exceeds the download limit")
    return data


def path_in(root: Path, name: str) -> Path:
    path = PurePosixPath(name)
    if (
        not path.parts
        or path.is_absolute()
        or ".." in path.parts
        or any(character in '<>:"\\|?*' or ord(character) < 32 for character in name)
        or any(part.endswith((".", " ")) or is_reserved_windows_name(part) for part in path.parts)
    ):
        raise ValueError(f"Unsafe archive path: {name}")
    child = root.joinpath(*path.parts)
    if not child.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Archive path escapes extraction directory: {name}")
    return child


def unpack_archive(data: bytes, destination: Path) -> Path:
    """Validate every member of a single-root ZIP before extracting it."""
    if len(data) > MAX_DOWNLOAD:
        raise ValueError("Archive exceeds the download limit")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        members = archive.infolist()
        if not members or sum(member.file_size for member in members) > MAX_EXPANDED:
            raise ValueError("Archive is empty or exceeds the expanded-size limit")
        roots: set[str] = set()
        entries: set[PureWindowsPath] = set()
        spellings: dict[PureWindowsPath, tuple[str, ...]] = {}
        for member in members:
            if stat.S_ISLNK(member.external_attr >> 16):
                raise ValueError(f"Unsafe archive member: {member.filename}")
            child = path_in(destination, member.filename)
            relative = child.relative_to(destination)
            # Check implicit parent directories for aliases as well as the entries themselves.
            windows_path = PureWindowsPath(*relative.parts)
            if windows_path in entries or any(
                spellings.setdefault(prefix, prefix.parts) != prefix.parts
                for prefix in (windows_path, *windows_path.parents)
            ):
                raise ValueError(f"Unsafe archive member with an ambiguous path: {member.filename}")
            entries.add(windows_path)
            roots.add(relative.parts[0])
        if len(roots) != 1:
            raise ValueError("Expected a single repository root")
        archive.extractall(destination)
    return destination / next(iter(roots))


def extract_archive(
    data: bytes,
    destination: Path,
    *,
    subdir: str | None = None,
    bundle: str | None = None,
) -> Path:
    if bundle is None:
        source = unpack_archive(data, destination)
    else:
        repository = unpack_archive(data, destination / "repository")
        bundled_archive = path_in(repository, bundle)
        if not bundled_archive.is_file():
            raise ValueError(f"Upstream archive has no expected ZIP bundle: {bundle}")
        with bundled_archive.open("rb") as handle:
            bundled_data = handle.read(MAX_DOWNLOAD + 1)
        source = unpack_archive(bundled_data, destination / "bundle")
    if subdir is not None:
        source = path_in(source, subdir)
    skill = source / "SKILL.md"
    if not skill.is_file() or not skill.read_text(encoding="utf-8").startswith("---"):
        raise ValueError("Upstream archive has no skill with frontmatter at the expected path")
    return source


def import_pack(
    code: str,
    plugin_root: Path,
    fetch: Callable[[str], bytes] = download,
) -> bool:
    """Return True for a new import and False for an unchanged existing import."""
    pack = PACKS[code]
    rulepacks = plugin_root.resolve() / "rulepacks"
    rulepacks.mkdir(parents=True, exist_ok=True)
    if rulepacks.is_symlink():
        raise ValueError("The rulepacks directory must not be a symbolic link")
    destination = rulepacks / pack["directory"]
    if destination.exists() or destination.is_symlink():
        if (
            destination.is_symlink()
            or not destination.is_dir()
            or not (destination / "SKILL.md").is_file()
        ):
            raise ValueError(f"Existing destination is not a valid rulepack: {destination}")
        return False
    url = f"https://codeload.github.com/{pack['repo']}/zip/{pack['ref']}"
    data = fetch(url)
    with tempfile.TemporaryDirectory(prefix=".import-", dir=rulepacks) as temporary:
        source = extract_archive(
            data, Path(temporary), subdir=pack.get("subdir"), bundle=pack.get("bundle")
        )
        if destination.exists() or destination.is_symlink():
            raise ValueError("Destination appeared during import; refusing to overwrite")
        source.rename(destination)
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", nargs="*", metavar="PROFILE", help=", ".join(PACKS))
    parser.add_argument("--list", action="store_true", help="Show local availability")
    args = parser.parse_args()
    unknown = [code for code in args.profiles if code not in PACKS]
    if unknown:
        parser.error("Unknown profiles: " + ", ".join(unknown))
    plugin_root = Path(__file__).resolve().parents[1]
    if args.list:
        for code, pack in PACKS.items():
            exists = (plugin_root / "rulepacks" / pack["directory"] / "SKILL.md").is_file()
            state = "available locally" if exists else "optional; not imported"
            print(f"{code}: {state} | https://github.com/{pack['repo']}")
    if not args.profiles:
        if not args.list:
            parser.print_help()
        return 0
    try:
        for code in dict.fromkeys(args.profiles):
            imported = import_pack(code, plugin_root)
            print(f"{code}: " + ("imported from pinned upstream snapshot" if imported else "already present; preserved"))
    except (OSError, ValueError, zipfile.BadZipFile, urllib.error.URLError) as error:
        parser.exit(1, f"Import failed: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
