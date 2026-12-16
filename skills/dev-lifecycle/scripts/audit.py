"""Local, read-only development health report. No network or cleanup."""
import argparse
import json
import os
from pathlib import Path
import shutil
import stat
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


def unique_keys(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate branch configuration key")
    return dict(pairs)


def branch_roles(root, base, stable, origin_head):
    policy = root / ".dev-lifecycle.json"
    if os.path.lexists(policy):
        info = policy.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_size > 4096 or
                getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError("Expected small regular .dev-lifecycle.json")
        config = json.loads(policy.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
        if not isinstance(config, dict) or set(config) != {"integration", "stable"}:
            raise ValueError("Expected integration and stable keys in .dev-lifecycle.json")
        if ((base is not None and base != config["integration"]) or
                (stable is not None and stable != config["stable"])):
            raise ValueError("Branch arguments disagree with .dev-lifecycle.json")
        base, stable = config["integration"], config["stable"]
        if stable is None:
            raise ValueError("Missing stable branch")
    elif base is None:
        if stable is not None:
            raise ValueError("Specify --base with --stable")
        base = origin_head.removeprefix("refs/remotes/origin/") or "main"
    if base == stable:
        raise ValueError("Integration and stable branches must differ")
    for name in [base] if stable is None else [base, stable]:
        if not isinstance(name, str) or not name or name.startswith("-") or name == "HEAD":
            raise ValueError("Invalid branch name")
        git(root, "check-ref-format", "refs/heads/" + name)
    return base, stable


def counts(root, left, right):
    result = git(root, "rev-list", "--left-right", "--count", f"{left}...{right}")
    return tuple(map(int, result.split()))


def cached_gap(root, base, stable, remote, warnings):
    if not {base, stable}.issubset(remote):
        warnings.append("branch_gap_unavailable")
        return None
    if git(root, "rev-parse", "--is-shallow-repository") == "true":
        warnings.append("shallow_branch_history")
        return None
    integration, release = [git(root, "rev-parse", "refs/remotes/origin/" + name)
                            for name in (base, stable)]
    if not git(root, "merge-base", integration, release, optional=True):
        warnings.append("unrelated_branch_history")
        return None
    pending, missing = counts(root, integration, release)
    if missing:
        warnings.append("stable_changes_pending_integration")
    oldest = None
    if pending:
        dates = git(root, "log", "--format=%ct", f"{release}..{integration}").splitlines()
        oldest = max(0, int((time.time() - min(map(int, dates))) // 86400))
    return dict(integration_head=integration, stable_head=release,
                integration_only=pending, stable_only=missing, oldest_pending_days=oldest)


def inspect_repo(path, base=None, stash_days=3, stable=None):
    root = Path(git(path, "rev-parse", "--show-toplevel")).resolve()
    origin_head = git(root, "symbolic-ref", "--quiet", "refs/remotes/origin/HEAD", optional=True)
    base, stable = branch_roles(root, base, stable, origin_head)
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
    roles = {"base": base}
    if stable:
        roles["stable"] = stable
        if len(trees) == 1 and trees[0]["branch"] == stable:
            warnings.append("checkout_on_stable")
    expected = set(roles.values())
    if (not unborn and base not in branches) or (set(branches) | set(remote)) - expected:
        warnings.append("review_branches")
    comparisons = {}
    for role, name in roles.items():
        ahead = behind = None
        if name in branches and name in remote:
            ahead, behind = counts(root, f"refs/heads/{name}", f"refs/remotes/origin/{name}")
            if ahead or behind:
                warnings.append(role + "_differs_from_cache")
        elif name not in remote or role == "base":
            warnings.append(role + "_comparison_unavailable")
        comparisons[name] = dict(ahead=ahead, behind=behind)
    gap = cached_gap(root, base, stable, remote, warnings) if stable else None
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
                stable=stable, comparisons=comparisons, cached_gap=gap,
                **comparisons[base], worktrees=trees, stash_age_days=ages,
                writer_claim=writer, warnings=warnings)


def disk_level(free, total, warn=20, critical=10):
    if total <= 0 or not 0 <= free <= total:
        raise ValueError("Invalid disk capacity")
    pct = 100 * free / total
    return dict(free_pct=round(pct, 3), level="critical" if pct < critical
                else "warning" if pct < warn else "ok")


def audit(args):
    repos = [inspect_repo(p, args.base, args.stash_days, args.stable) for p in args.repo or [Path.cwd()]]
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
    p.add_argument("--stable", help="Stable branch in dual mode, e.g. --base dev --stable main")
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
