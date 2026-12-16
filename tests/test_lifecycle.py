"""Offline integration tests using disposable repositories and skill directories."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "dev-lifecycle" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from audit import disk_level  # noqa: E402


def run(*args, code=0):
    result = subprocess.run([sys.executable, "-B", *args], capture_output=True,
                            encoding="utf-8", errors="replace", cwd=ROOT)
    if result.returncode != code:
        raise AssertionError(f"exit {result.returncode}, expected {code}: {result.stderr}")
    return json.loads(result.stdout) if result.stdout else {}


class Scratch(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "test area"
        self.folder.mkdir()


class InstallerTests(Scratch):
    def installer(self, *args, **kwargs):
        return run("install.py", "--skills-dir", self.folder, *args, **kwargs)

    def test_preview_verify_and_repeat(self):
        info = self.installer()
        target = Path(info["path"])
        self.assertEqual(info["state"], "preview")
        self.assertFalse(target.exists())
        self.installer("--verify", code=2)
        self.assertEqual(self.installer("--apply")["state"], "installed")
        self.assertEqual(self.installer("--apply")["state"], "verified")
        self.assertEqual(self.installer("--verify")["sha256"], info["sha256"])
        self.assertEqual(len(info["sha256"]), 4)

    def test_preserves_edits_and_foreign_files(self):
        target = Path(self.installer("--apply")["path"])
        extra = target / "other"
        extra.write_bytes(b"local")
        self.installer("--apply", code=2)
        self.assertEqual(extra.read_bytes(), b"local")
        extra.unlink()
        (target / "SKILL.md").write_bytes(b"old copy")
        self.installer("--apply", code=2)
        self.assertEqual((target / "SKILL.md").read_bytes(), b"old copy")

    def test_rejects_linked_target(self):
        outside = self.folder / "keep"
        outside.mkdir()
        try:
            (self.folder / "dev-lifecycle").symlink_to(outside, target_is_directory=True)
        except OSError:
            if sys.platform != "win32":
                raise
            import _winapi
            _winapi.CreateJunction(str(outside), str(self.folder / "dev-lifecycle"))
        self.installer("--apply", code=2)
        self.assertEqual(list(outside.iterdir()), [])


class DiskTests(unittest.TestCase):
    def test_relative_thresholds_and_boundaries(self):
        for size in [1, 10**10]:
            for percentage, level in [(20, "ok"), (19, "warning"), (10, "warning"), (9, "critical")]:
                self.assertEqual(disk_level(percentage * size, 100 * size)["level"], level)
        self.assertEqual(disk_level(22, 100, 25, 12)["level"], "warning")
        self.assertEqual(disk_level(99999, 1000000)["level"], "critical")
        with self.assertRaises(ValueError):
            disk_level(0, 0)

    def test_reject_invalid_thresholds(self):
        run(SCRIPTS / "audit.py", "--critical", "30", "--warn", "20", code=2)


class RepoTests(Scratch):
    def git(self, *args):
        return subprocess.check_output(
            ["git", "-C", self.folder, "-c", "user.name=Test", "-c", "user.email=test@example.org",
             "-c", "commit.gpgsign=false", "-c", "core.hooksPath=disabled-hooks", *args],
            stderr=subprocess.PIPE,
        )

    def setUp(self):
        super().setUp()
        self.git("init", "-b", "trunk")
        self.source = self.folder / "tracked"
        self.source.write_bytes(b"first\n")
        self.git("add", "tracked")
        self.git("commit", "-m", "base")
        self.git("update-ref", "refs/remotes/origin/trunk", "HEAD")
        self.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")

    def inspect(self, *args, **kwargs):
        return run(SCRIPTS / "audit.py", "--repo", self.folder, *args, **kwargs)["repositories"][0]

    def test_installed_scripts_and_custom_base(self):
        info = run("install.py", "--skills-dir", self.folder.parent / "skills", "--apply")
        installed = Path(info["path"]) / "scripts"
        result = run(installed / "audit.py", "--repo", self.folder, "--disk", self.folder,
                     "--strict", "--warn", "0.000001", "--critical", "0")
        self.assertFalse(result["remote_checked"])
        repo = result["repositories"][0]
        self.assertEqual(repo["base"], "trunk")
        self.assertEqual(repo["warnings"], [])
        self.assertEqual(len(result["disks"]), len({self.folder.stat().st_dev, Path.home().stat().st_dev}))
        self.assertEqual(self.inspect("--base", "main")["ahead"], None)

    def test_report_keeps_tree_refs_and_stash_unchanged(self):
        self.source.write_bytes(b"keep this")
        self.git("stash", "push", "-m", "private text")
        self.git("branch", "feature")
        (self.folder / "untracked").write_bytes(b"untouched")
        old_refs = self.git("show-ref")
        index = self.folder / ".git" / "index"
        before = (index.stat().st_mtime_ns, index.read_bytes())
        report = self.inspect("--stash-days", "0", "--strict", code=1)
        self.assertEqual((index.stat().st_mtime_ns, index.read_bytes()), before)
        self.assertEqual(self.git("show-ref"), old_refs)
        self.assertEqual((self.folder / "untracked").read_bytes(), b"untouched")
        self.assertNotIn("private text", json.dumps(report))
        self.assertCountEqual(report["warnings"], ["review_stashes", "review_branches", "inspect_checkouts"])

    def use_dual_mode(self):
        self.git("switch", "-c", "dev")
        (self.folder / ".dev-lifecycle.json").write_bytes(b'{"integration":"dev","stable":"trunk"}')
        self.git("add", ".dev-lifecycle.json")
        self.git("commit", "-m", "configure roles")
        self.git("update-ref", "refs/remotes/origin/dev", "HEAD")

    def test_pending_integration_is_normal_and_read_only(self):
        self.use_dual_mode()
        before = self.git("show-ref")
        repo = self.inspect("--strict", "--warn", "0.000001", "--critical", "0")
        self.assertEqual((repo["base"], repo["stable"]), ("dev", "trunk"))
        self.assertEqual(repo["warnings"], [])
        self.assertEqual(repo["cached_gap"]["integration_only"], 1)
        self.assertEqual(repo["cached_gap"]["stable_only"], 0)
        self.assertIsInstance(repo["cached_gap"]["oldest_pending_days"], int)
        self.assertEqual(self.git("show-ref"), before)
        self.git("branch", "-d", "trunk")
        self.assertEqual(self.inspect()["warnings"], [])  # single local checkout of dev
        self.git("branch", "feature")
        self.assertIn("review_branches", self.inspect()["warnings"])

    def test_independent_cache_drift_and_stable_hotfix(self):
        self.use_dual_mode()
        self.git("commit", "--allow-empty", "-m", "local")
        self.git("switch", "trunk")
        self.git("commit", "--allow-empty", "-m", "hotfix")
        self.git("update-ref", "refs/remotes/origin/trunk", "HEAD")
        self.git("commit", "--allow-empty", "-m", "unpublished")
        repo = self.inspect("--base", "dev", "--stable", "trunk", "--strict", code=1)
        self.assertCountEqual(repo["warnings"], ["checkout_on_stable", "base_differs_from_cache",
                                                 "stable_differs_from_cache",
                                                 "stable_changes_pending_integration"])
        self.assertEqual(repo["cached_gap"]["stable_only"], 1)
        self.assertEqual(repo["cached_gap"]["integration_only"], 1)
        self.assertEqual(repo["comparisons"]["trunk"]["ahead"], 1)

    def test_cli_and_missing_cache(self):
        self.git("switch", "-c", "dev")
        args = ["--base", "dev", "--stable", "trunk"]
        self.assertIsNone(self.inspect(*args)["cached_gap"])
        self.git("update-ref", "refs/remotes/origin/dev", "HEAD")
        self.assertIsNone(self.inspect(*args)["cached_gap"]["oldest_pending_days"])
        self.git("update-ref", "-d", "refs/remotes/origin/trunk")
        self.assertIn("stable_comparison_unavailable", self.inspect(*args)["warnings"])

    def test_configuration_conflicts_stop_the_audit(self):
        self.use_dual_mode()
        run(SCRIPTS / "audit.py", "--repo", self.folder, "--base", "trunk", code=2)
        for text in [b'{"integration":"trunk","integration":"dev","stable":"trunk"}',
                     b"{}", b"null", b'{"integration":"dev","stable":"dev"}',
                     b'{"integration":"dev","stable":"--help"}',
                     b'{"integration":"dev","stable":null}', b"{" * 5000]:
            (self.folder / ".dev-lifecycle.json").write_bytes(text)
            run(SCRIPTS / "audit.py", "--repo", self.folder, code=2)

    def test_divergence_and_detached(self):
        self.git("commit", "--allow-empty", "-m", "next")
        report = self.inspect()
        self.assertEqual((report["ahead"], report["behind"]), (1, 0))
        self.git("switch", "--detach", "HEAD")
        self.assertIn("inspect_checkouts", self.inspect()["warnings"])

    def test_one_writer_and_guarded_release(self):
        writer = SCRIPTS / "writer.py"
        args = ["claim", "--repo", self.folder, "--owner", "task-1"]
        claim = run(writer, *args)
        self.assertTrue(self.inspect()["writer_claim"])
        run(writer, *args, code=2)
        release = ["release", "--repo", self.folder, "--token"]
        run(writer, *release, "wrong", code=2)
        self.assertTrue(self.inspect()["writer_claim"])
        run(writer, *release, claim["token"])
        self.assertFalse(self.inspect()["writer_claim"])
        self.assertEqual(self.git("status", "--porcelain"), b"")

    def test_unborn_branch_has_distinct_warning(self):
        fresh = self.folder.parent / "empty"
        fresh.mkdir()
        subprocess.run(["git", "-C", fresh, "init", "-q", "-b", "main"], check=True)
        report = run(SCRIPTS / "audit.py", "--repo", fresh, "--strict", code=1)
        self.assertCountEqual(report["repositories"][0]["warnings"],
                              ["no_initial_commit", "base_comparison_unavailable"])

    def test_non_repo_and_missing_disk(self):
        run(SCRIPTS / "audit.py", "--repo", self.folder.parent, code=2)
        run(SCRIPTS / "audit.py", "--repo", self.folder, "--disk", self.folder / "absent", code=2)


if __name__ == "__main__":
    unittest.main()
