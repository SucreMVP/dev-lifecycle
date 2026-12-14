"""Install one reviewed dev-lifecycle skill. Preview by default."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

NAME = "dev-lifecycle"
SOURCE = Path(__file__).resolve().parent / "skills" / NAME
FILES = ("SKILL.md", "agents/openai.yaml", "scripts/audit.py", "scripts/writer.py")


def links(path):
    return path.is_symlink() or bool(
        getattr(path.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def read_files(folder):
    if links(folder) or not folder.is_dir():
        raise ValueError(f"Unexpected skill directory: {folder}")
    data = {}
    for rel in FILES:
        file = folder / rel
        if links(file.parent) or links(file) or not file.is_file():
            raise ValueError(f"Expected regular file: {rel}")
        data[rel] = file.read_bytes()
    return data


def verify(folder, source):
    if read_files(folder) != source:
        raise ValueError("Content differs. Preserve existing files and review manually.")
    for directory, dirs, files in os.walk(folder, onerror=fail_walk):
        for name in dirs + files:
            entry = Path(directory) / name
            rel = entry.relative_to(folder).as_posix()
            if links(entry) or rel not in (*FILES, "agents", "scripts"):
                raise ValueError(f"Unexpected installed path: {rel}. Review manually.")


def fail_walk(error):
    raise error


def install(target, *, apply=False, check=False):
    source = read_files(SOURCE)
    info = {"path": str(target), "sha256": {
        key: hashlib.sha256(value).hexdigest() for key, value in source.items()}}
    if os.path.lexists(target):
        verify(target, source)
        return dict(info, state="verified")
    if check:
        raise ValueError("No installed skill at this path")
    if not apply:
        return dict(info, state="preview")
    target.mkdir(parents=True, exist_ok=False)
    for name, data in source.items():
        file = target / name
        if file.parent != target and not file.parent.exists():
            file.parent.mkdir()
        if links(file.parent):
            raise ValueError("Refusing a linked target")
        with file.open("xb") as output:
            output.write(data)
    verify(target, source)
    return dict(info, state="installed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skills-dir", type=Path, default=Path.home() / ".agents" / "skills",
                        help="Trusted parent skills directory. Default: ~/.agents/skills")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--apply", action="store_true", help="Create only when absent")
    modes.add_argument("--verify", action="store_true", help="Require an exact installation")
    args = parser.parse_args()
    try:
        parent = args.skills_dir.expanduser().resolve()
        target = parent / NAME
        if target == SOURCE or SOURCE in target.parents:
            raise ValueError("Choose a target outside the source skill")
        result = install(target, apply=args.apply, check=args.verify)
    except (OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    sys.exit(main())
