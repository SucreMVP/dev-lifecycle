"""Opt-in advisory single-writer claim shared by a Git repository's worktrees."""
import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time

from audit import common_dir


def change(command, root, owner=None, token=None):
    directory = common_dir(root)
    path = directory / "dev-lifecycle.writer"
    guard = directory / "dev-lifecycle.writer.busy"
    # Serialize compare-and-release. A crash leaves visible state for manual review.
    guard.mkdir(mode=0o700)
    try:
        if command == "claim":
            if not owner or not re.fullmatch(r"[a-zA-Z0-9._-]{1,100}", owner):
                raise ValueError("Choose a short non-secret task ID (letters, digits, ._-)")
            token = secrets.token_hex(24)
            record = dict(owner=owner, since=int(time.time()),
                          digest=hashlib.sha256(token.encode()).hexdigest())
            with path.open("x", encoding="utf-8") as output:
                json.dump(record, output)
            return {"owner": owner, "token": token}
        if command != "release" or not token or path.is_symlink() or not path.is_file():
            raise ValueError("Expected a claim and matching token")
        record = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(record, dict) or not hmac.compare_digest(
                str(record.get("digest", "")), hashlib.sha256(token.encode()).hexdigest()):
            raise ValueError("Token does not match this claim")
        os.unlink(path)
        return {"released": True}
    finally:
        guard.rmdir()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("claim", "release"))
    parser.add_argument("--repo", required=True, type=Path)
    parser.add_argument("--owner")
    parser.add_argument("--token", help="For release only. Use - to read from stdin")
    args = parser.parse_args()
    try:
        token = sys.stdin.readline().strip() if args.token == "-" else args.token
        result = change(args.command, args.repo, args.owner, token)
    except FileExistsError:
        parser.error("Writer already claimed or busy. Coordinate with the owner.")
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result))


if __name__ == "__main__":
    main()
