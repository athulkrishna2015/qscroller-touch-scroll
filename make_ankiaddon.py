"""Build a timestamped ``.ankiaddon`` package from the ``addon/`` folder.

Usage:
    python3 make_ankiaddon.py                 # bump patch, then package
    python3 make_ankiaddon.py 1.2.0           # set an explicit version, then package
    python3 make_ankiaddon.py --clean         # remove older packages first

The add-on name/version come from ``addon/manifest.json`` so you never have to
edit this file when starting a new add-on. ``.gitignore`` patterns at the repo
root are honoured, and runtime state (``meta.json``, logs, caches) is excluded.
"""

import json
import os
import argparse
import sys
import zipfile
from datetime import datetime
from pathlib import Path

from bump import (
    bump_version as bump_patch_version,
    read_current_version,
    sync_version,
    validate_version,
)

ADDON_DIR = "addon"
ALWAYS_INCLUDE = {"config.json"}
# Runtime metadata must never be shipped: it contains per-user state such as
# last_seen_version and supporter_opt_out. Anki writes ``meta.json.bak*`` when
# rotating that file, so match the whole family, not just the exact name.
NEVER_INCLUDE = {"meta.json"}
NEVER_INCLUDE_PREFIXES = ("meta.json.bak",)
SKIP_SUFFIXES = (".log", ".pyc", ".pyo")


def read_manifest(addon_path: Path) -> dict:
    manifest_path = addon_path / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Missing {manifest_path}")
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def load_gitignore_patterns(root_dir: Path) -> list[str]:
    gitignore = root_dir / ".gitignore"
    if not gitignore.exists():
        return []
    patterns = []
    for line in gitignore.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            patterns.append(line)
    return patterns


def is_ignored(path: Path, root_dir: Path, patterns: list[str]) -> bool:
    try:
        rel = path.relative_to(root_dir).as_posix()
    except ValueError:
        return False
    if ".git" in Path(rel).parts:
        return True
    candidate = Path(rel)

    def matches(pattern: str) -> bool:
        stripped = pattern.rstrip("/")
        return candidate.match(stripped) or candidate.match(stripped + "/*")

    return any(matches(pattern) for pattern in patterns)


def artifact_names(package: str, version: str, when: datetime | None = None) -> tuple[str, str]:
    stamp = (when or datetime.today()).strftime("%Y%m%d%H%M")
    base = f"{package}_v{version}_{stamp}"
    return f"{base}.zip", f"{base}.ankiaddon"


def resolve_build_version(addon_path: Path, explicit: str | None = None) -> str:
    if explicit is None:
        code = bump_patch_version(addon_path)
        if code != 0:
            raise RuntimeError("Failed to bump version")
        return read_current_version(addon_path)
    version = validate_version(explicit)
    sync_version(version, addon_path)
    print(f"Using explicit version: {version}")
    return version


def create_ankiaddon(explicit_version: str | None = None, clean: bool = False) -> int:
    root = Path(__file__).resolve().parent
    addon_path = root / ADDON_DIR
    if not addon_path.is_dir():
        print(f"Error: {ADDON_DIR}/ directory not found.")
        return 1
    try:
        manifest = read_manifest(addon_path)
        package = manifest.get("package") or manifest.get("name") or "qscroller_touch_scroll"
        version = resolve_build_version(addon_path, explicit_version)
    except Exception as exc:
        print(f"Error: could not prepare build: {exc}")
        return 1

    zip_name, final_name = artifact_names(package, version)
    if clean:
        for old in root.glob("*.ankiaddon"):
            try:
                os.remove(old)
            except OSError:
                pass

    patterns = load_gitignore_patterns(root)
    # Write the artifact into the project root, not whatever directory the
    # command happened to be run from.
    zip_path = root / zip_name
    final_path = root / final_name
    print(f"Creating {final_name} from {ADDON_DIR}/ ...")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for folder, dirs, files in os.walk(addon_path):
            dirs[:] = [
                d for d in dirs
                if not is_ignored(Path(folder) / d, root, patterns)
            ]
            for filename in files:
                path = Path(folder) / filename
                if filename in ALWAYS_INCLUDE:
                    pass
                elif is_ignored(path, root, patterns) or filename in NEVER_INCLUDE:
                    continue
                elif filename.startswith(NEVER_INCLUDE_PREFIXES):
                    continue
                elif filename.endswith(SKIP_SUFFIXES) or ".log." in filename:
                    continue
                # __init__.py must sit at the ZIP root. Force forward slashes so
                # the archive is valid on every platform, not just Linux.
                archive.write(path, path.relative_to(addon_path).as_posix())

    if final_path.exists():
        os.remove(final_path)
    os.rename(zip_path, final_path)
    print(f"Successfully created: {final_name}")
    return 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "version",
        nargs="?",
        help="Optional explicit version (major.minor[.patch]) to set before packaging.",
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        help="Delete existing root-level .ankiaddon packages before building.",
    )
    return parser.parse_args(argv[1:])


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    return create_ankiaddon(args.version, clean=args.clean)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
