"""Turn this template into a fresh add-on repository.

Usage:
    python3 scaffold.py ~/projects/my-addon \
        --name "QScroller Touch Scroll" --package qscroller_touch_scroll --id 1234567890

The script copies the template (everything except .git, caches and old
.ankiaddon files) into DEST and replaces the placeholder values below in
all text files. The generated folder is a normal, standalone project:
run `git init` inside it and you are ready to develop.
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

TEMPLATE_ROOT = Path(__file__).resolve().parent

# Literal strings used throughout the template. Keep these tokens unique so
# replacements are predictable.
TOKEN_NAME = "QScroller Touch Scroll"
TOKEN_SLUG = "My_Addon"
TOKEN_PACKAGE = "qscroller_touch_scroll"
TOKEN_REPO = "my-addon"
TOKEN_ID = "1234567890"
def _current_version() -> str:
    try:
        return (TEMPLATE_ROOT / "addon" / "VERSION").read_text(encoding="utf-8").strip()
    except Exception:
        return "0.1.0"


TOKEN_VERSION = _current_version()

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", "node_modules"}
SKIP_FILE_SUFFIXES = (".ankiaddon", ".zip", ".pyc", ".pyo", ".log")
# Per-user runtime state must never be copied into a fresh project.
SKIP_FILES = {"meta.json"}
SKIP_FILE_PREFIXES = ("meta.json.bak",)
# Keep scaffold.py so the generated project's test suite (which imports it)
# is runnable, and so the new template is itself usable for further scaffolds.
SKIP_REPLACE_FILES: set[str] = set()


def slugify_package(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9]+", "_", value.strip()).strip("_").lower()
    return value or "qscroller_touch_scroll"


def slugify_repo(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "-", value.strip()).strip("-").lower() or "my-addon"


def build_mapping(name: str, package: str, addon_id: str, version: str) -> dict[str, str]:
    repo = slugify_repo(name)
    slug = "".join(part.capitalize() for part in re.split(r"[^a-zA-Z0-9]+", name) if part)
    mapping = {
        TOKEN_NAME: name,
        TOKEN_SLUG: slug or TOKEN_SLUG,
        TOKEN_PACKAGE: package,
        TOKEN_REPO: repo,
        TOKEN_ID: addon_id,
        TOKEN_VERSION: version,
    }
    # Replace longest tokens first so shorter ones cannot interfere.
    return dict(sorted(mapping.items(), key=lambda item: len(item[0]), reverse=True))


def should_skip(path: Path) -> bool:
    if any(part in SKIP_DIRS for part in path.relative_to(TEMPLATE_ROOT).parts):
        return True
    return (
        path.name in SKIP_FILES
        or path.name.startswith(SKIP_FILE_PREFIXES)
        or path.name.endswith(SKIP_FILE_SUFFIXES)
    )


def rewrite_file(path: Path, mapping: dict[str, str]) -> None:
    if path.name in SKIP_REPLACE_FILES:
        return
    try:
        text = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return
    for old, new in mapping.items():
        text = text.replace(old, new)
    path.write_text(text, encoding="utf-8")


def scaffold(dest: Path, mapping: dict[str, str]) -> int:
    dest = dest.expanduser().resolve()
    try:
        dest.relative_to(TEMPLATE_ROOT)
    except ValueError:
        pass
    else:
        print(f"Error: destination must be outside the template folder ({TEMPLATE_ROOT}).")
        return 1
    if dest.exists() and any(dest.iterdir()):
        print(f"Error: destination is not empty: {dest}")
        return 1

    dest.mkdir(parents=True, exist_ok=True)
    for source in TEMPLATE_ROOT.rglob("*"):
        relative = source.relative_to(TEMPLATE_ROOT)
        if should_skip(source):
            continue
        target = dest / relative
        if source.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        elif source.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            rewrite_file(target, mapping)

    print(f"Created add-on project at: {dest}")
    print("Next steps:")
    print(f"  cd {dest}")
    print("  git init && git add . && git commit -m 'Initial add-on'")
    print("  python3 scaffold.py --help   # (from the template) shows all options")
    print("  See docs/setup.md for symlinking into Anki for live development.")
    return 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="New project directory to create.")
    parser.add_argument("--name", default=TOKEN_NAME, help="Human-readable add-on name.")
    parser.add_argument("--package", default="", help="Package id (snake_case); derived from name if omitted.")
    parser.add_argument(
        "--id",
        default=TOKEN_ID,
        help="AnkiWeb add-on id (get it by creating the listing first).",
    )
    parser.add_argument("--version", default="0.1.0", help="Initial version (default: 0.1.0).")
    return parser.parse_args(argv[1:])


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    package = slugify_package(args.package or args.name)
    mapping = build_mapping(args.name, package, args.id, args.version)
    return scaffold(args.destination, mapping)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
