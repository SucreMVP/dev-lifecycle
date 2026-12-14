"""Local, read-only development health report. No network or cleanup."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time


def git(root, *args, optional=False):
    env = {key: val for key, val in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_NO_LAZY_FETCH="1")
    result = subprocess.run(
        ["git", "-C", str(root), "--no-optional-locks", "-c", "core.fsmonitor=false",
         "-c", "core.untrackedCache=false", *args],
        capture_output=True, env=env, timeout=45,
    )
    if result.returncode:
        if optional and result.returncode == 1:
            return ""
        raise ValueError(f"{root}: git {args[0]} failed ({result.returncode})")
    return result.stdout.decode("utf-8", errors="replace").rstrip("\r\n")


def common_dir(root):
    git(root, "rev-parse", "--show-toplevel")
    return Path(git(root, "rev-parse", "--path-format=absolute", "--git-common-dir"))


def worktrees(root):
    result = []
    raw = git(root, "worktree", "list", "--porcelain", "-z")
    for row in raw.split("\0\0"):
        if not row:
            continue
        fields = dict((k, v) for k, _, v in
                      (line.partition(" ") for line in row.split("\0")))
        path = Path(fields["worktree"])
        state = "unavailable"
        if path.is_dir() and "bare" not in fields and "prunable" not in fields:
            # Never report a parent repository as a clean missing checkout.
            if Path(git(path, "rev-parse", "--show-toplevel")).resolve() == path.resolve():
                changes = git(path, "status", "--porcelain=v1", "-z",
                              "--untracked-files=normal", "--ignore-submodules=none")
                state = "dirty" if changes else "clean"
        result.append(dict(path=str(path), branch=fields.get("branch", "").removeprefix("refs/heads/"),
                           head=fields.get("HEAD"), state=state, locked="locked" in fields,
                           prunable="prunable" in fields))
    return result


def inspect_repo(path, base=None, stash_days=3):
    root = Path(git(path, "rev-parse", "--show-toplevel")).resolve()
    origin_head = git(root, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD", optional=True)
    base = base or origin_head.removeprefix("refs/remotes/origin/") or "main"
    git(root, "check-ref-format", "refs/heads/" + base)
    branches = git(root, "for-each-ref", "--format=%(refname:strip=2)", "refs/heads").splitlines()
    remote = git(root, "for-each-ref", "--format=%(refname:strip=3)",
                 "refs/remotes/origin").splitlines()
    remote = [x for x in remote if x != "HEAD"]
    trees = worktrees(root)
    warnings = []
    if len(trees) != 1:
        warnings.append("review_worktrees")
    if any(t["state"] != "clean" or t["locked"] or not t["branch"] for t in trees):
        warnings.append("inspect_checkouts")
    unborn = not branches and any(
        t["branch"] and not (t["head"] or "").strip("0") for t in trees
    )
    if unborn:
        warnings.append("no_initial_commit")
    if (not unborn and set(branches) != {base}) or set(remote) - {base}:
        warnings.append("review_branches")
    ahead = behind = None
    if base in branches and base in remote:
        comparison = f"refs/heads/{base}...refs/remotes/origin/{base}"
        ahead, behind = map(int, git(root, "rev-list", "--left-right", "--count", comparison).split())
        if ahead or behind:
            warnings.append("base_differs_from_cache")
    else:
        warnings.append("base_comparison_unavailable")
    dates = git(root, "stash", "list", "--format=%ct").splitlines()
    ages = [max(0, int((time.time() - int(t)) // 86400)) for t in dates]
    if any(days >= stash_days for days in ages):
        warnings.append("review_stashes")
    metadata = common_dir(root)
    writer = os.path.lexists(metadata / "dev-lifecycle.writer")
    if os.path.lexists(metadata / "dev-lifecycle.writer.busy"):
        warnings.append("writer_busy")
    if writer:
        warnings.append("writer_claim_present")
    return dict(root=str(root), base=base, branches=branches, cached_origin=remote,
                ahead=ahead, behind=behind, worktrees=trees, stash_age_days=ages,
                writer_claim=writer, warnings=warnings)


def disk_level(free, total, warn=20, critical=10):
    if total <= 0 or not 0 <= free <= total:
        raise ValueError("Invalid disk capacity")
    pct = 100 * free / total
    return dict(free_pct=round(pct, 3), level="critical" if pct < critical
                else "warning" if pct < warn else "ok")


def audit(args):
    repos = [inspect_repo(p, args.base, args.stash_days) for p in args.repo or [Path.cwd()]]
    paths = [Path.home(), *(Path(t["path"]) for r in repos for t in r["worktrees"]
                            if t["state"] != "unavailable"), *args.disk]
    disks = {}
    for path in paths:
        path = path.expanduser().resolve(strict=True)
        if not path.is_dir():
            raise ValueError(f"Expected a directory: {path}")
        device = path.stat().st_dev
        if device not in disks:
            usage = shutil.disk_usage(path)
            disks[device] = dict(sample_path=str(path), **disk_level(
                usage.free, usage.total, args.warn, args.critical))
    return dict(remote_checked=False, thresholds=dict(warn=args.warn, critical=args.critical),
                repositories=repos, disks=list(disks.values()))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, action="append", help="Trusted checkout, repeatable")
    p.add_argument("--base", help="Override origin/HEAD or fallback main for all checkouts")
    p.add_argument("--disk", type=Path, action="append", default=[], help="Additional directory")
    p.add_argument("--warn", type=float, default=20)
    p.add_argument("--critical", type=float, default=10)
    p.add_argument("--stash-days", type=int, default=3)
    p.add_argument("--strict", action="store_true", help="Return 1 for review findings")
    args = p.parse_args()
    if not (0 <= args.critical < args.warn <= 100 and args.stash_days >= 0):
        p.error("Require 0 <= critical < warn <= 100 and nonnegative stash days")
    try:
        report = audit(args)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        p.error(str(exc))
    print(json.dumps(report, indent=2))
    flagged = any(r["warnings"] for r in report["repositories"]) or any(
        d["level"] != "ok" for d in report["disks"])
    return int(args.strict and flagged)


if __name__ == "__main__":
    sys.exit(main())
