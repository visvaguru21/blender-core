"""Repository Steward safety checks using disposable Git repositories only."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


SPEC = importlib.util.spec_from_file_location(
    "repo_maintain", Path(__file__).resolve().parents[1] / "scripts/repo_maintain.py"
)
steward = importlib.util.module_from_spec(SPEC)
previous_bytecode_setting = sys.dont_write_bytecode
try:
    sys.dont_write_bytecode = True
    SPEC.loader.exec_module(steward)
finally:
    sys.dont_write_bytecode = previous_bytecode_setting


class StewardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="steward-tests-")
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.root = self.base / "repository"
        self.root.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Steward test")
        self.git("config", "user.email", "steward@example.invalid")
        self.write("README.md", "Original documentation\n")
        self.write("docs/guide.md", "Guide\n")
        self.write("source.py", "VALUE = 1\n")
        self.write(".gitignore", "cache/\n/a-model\n/b-model\n/projects/\n")
        self.write(steward.POLICY, "Draft fixture policy; approval required.\n")
        self.git("add", ".")
        self.git("commit", "-qm", "Fixture")
        self.store = self.base / "recovery"

    def git(self, *args, root=None):
        return subprocess.check_output(
            ["git", "-C", str(root or self.root), *args],
            stderr=subprocess.PIPE,
            env=dict(os.environ, GIT_OPTIONAL_LOCKS="0", GIT_CONFIG_NOSYSTEM="1"),
        )

    def write(self, name, content, root=None):
        path = (root or self.root) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        return path

    def snapshot(self):
        """Include Git internals, ignored and untracked file bytes and modes."""
        return {
            str(p.relative_to(self.root)): (p.read_bytes(), p.stat().st_mode)
            for p in self.root.rglob("*") if p.is_file() and not p.is_symlink()
        }

    def doc_action(self, **updates):
        action = {
            "source": "README.md", "operation": "edit", "content": "Revised documentation\n",
            "reason": "Clarify existing instructions", "evidence": "Reviewed documentation",
            "references": ["README.md"], "validation": ["doc-review"],
            "recovery": "External verified byte backup",
        }
        action.update(updates)
        return action

    def move_action(self, source="a-model", **updates):
        action = {
            "source": source, "destination": "projects/" + source, "operation": "move",
            "reason": "Group local model projects under the approved directory",
            "evidence": "Model project folder with scripts, references, and outputs",
            "references": "Legacy paths retained with an in-repository symlink",
            "validation": ["project-integrity", "legacy-path"],
            "recovery": "Same-filesystem inverse rename after destination hash and link conflict checks",
        }
        action.update(updates)
        return action

    def approval(self, plan, **updates):
        value = {
            "policy_approved": True, "policy_sha256": plan["policy_sha256"],
            "plan_id": plan["plan_id"], "operation": "apply",
            "action_ids": [a["id"] for a in plan["actions"]],
            "exclusive_access": True, "coordinator": "Fixture owner",
            "active_paths": [], "recovery_acknowledged": True,
            "baseline": {"doc-review": "pass"}, "store": str(self.store),
        }
        value.update(updates)
        return value

    def test_directory_move_preserves_tree_and_legacy_path_and_scoped_undo(self):
        self.write("a-model/README.md", "Model\n")
        self.write("a-model/scripts/build.py", "VALUE=42\n")
        self.write("a-model/reports/status.json", '{"ok":true}\n')
        plan = steward.plan(self.root, [self.move_action()])
        approval = self.approval(plan, artifact_not_in_use=True,
                                 baseline={"project-integrity": "pass", "legacy-path": "pass"})
        result = steward.apply_plan(plan, approval, self.store)
        run = Path(result["run_directory"])
        destination = self.root / "projects/a-model"
        alias = self.root / "a-model"
        self.assertEqual(result["status"], "applied-awaiting-validation")
        self.assertTrue(destination.is_dir())
        self.assertTrue(alias.is_symlink())
        self.assertEqual(alias.resolve(), destination.resolve())
        self.assertEqual((alias / "scripts/build.py").read_text(), "VALUE=42\n")
        verification = steward.verify_run(run, {"project-integrity": "pass", "legacy-path": "pass"})
        self.assertEqual(verification["status"], "verified")
        undone = steward.undo_run(run, self.approval(plan, operation="undo", run_id=run.name,
            artifact_not_in_use=True, baseline={"project-integrity": "pass", "legacy-path": "pass"}))
        self.assertEqual(undone["status"], "undone")
        self.assertTrue((self.root / "a-model").is_dir())
        self.assertFalse(alias.is_symlink())
        self.assertFalse(destination.exists())
        self.assertEqual((self.root / "a-model/scripts/build.py").read_text(), "VALUE=42\n")

    def test_move_rejects_stale_contents_destination_collisions_and_links(self):
        self.write("a-model/README.md", "Before\n")
        plan = steward.plan(self.root, [self.move_action()])
        self.write("a-model/README.md", "Concurrent edit\n")
        with self.assertRaisesRegex(steward.Refused, "Stale plan"):
            steward.apply_plan(plan, self.approval(plan, artifact_not_in_use=True,
                baseline={"project-integrity": "pass", "legacy-path": "pass"}), self.store)
        self.assertTrue((self.root / "a-model").is_dir())
        self.assertFalse(self.store.exists())
        (self.root / "projects").mkdir()
        (self.root / "projects/a-model").mkdir()
        with self.assertRaisesRegex(steward.Refused, "Destination collision"):
            steward.plan(self.root, [self.move_action()])

    def test_move_refuses_symlinks_and_nonignored_projects(self):
        (self.root / "a-model").mkdir()
        (self.root / "a-model/link").symlink_to(self.base, target_is_directory=True)
        with self.assertRaisesRegex(steward.Refused, "symlink"):
            steward.plan(self.root, [self.move_action()])
        (self.root / "a-model/link").unlink()
        (self.root / "a-model/content.txt").write_text("tracked source")
        self.git("add", "-f", "a-model", root=self.root)
        with self.assertRaisesRegex(steward.Refused, "ignored local"):
            steward.plan(self.root, [self.move_action()])

    def test_interrupted_move_batch_can_safely_undo_completed_member(self):
        self.write("a-model/README.md", "Alpha\n")
        self.write("b-model/README.md", "Beta\n")
        plan = steward.plan(self.root, [self.move_action("a-model"), self.move_action("b-model")])
        approval = self.approval(plan, artifact_not_in_use=True,
                                 baseline={"project-integrity": "pass", "legacy-path": "pass"})
        rename = steward.os.rename
        def interrupt_second(source, destination):
            if Path(source) == self.root / "b-model":
                raise OSError("simulated concurrent destination failure")
            return rename(source, destination)

        with mock.patch.object(steward.os, "rename", side_effect=interrupt_second):
            with self.assertRaisesRegex(OSError, "simulated concurrent"):
                steward.apply_plan(plan, approval, self.store)
        run, = self.store.glob("run-*")
        self.assertTrue((self.root / "projects/a-model").is_dir())
        self.assertTrue((self.root / "a-model").is_symlink())
        self.assertTrue((self.root / "b-model").is_dir())
        self.assertFalse((self.root / "projects/b-model").exists())
        undone = steward.undo_run(run, self.approval(plan, operation="undo", run_id=run.name,
            artifact_not_in_use=True, baseline={"project-integrity": "pass", "legacy-path": "pass"}))
        self.assertEqual(undone["status"], "undone")
        self.assertTrue((self.root / "a-model").is_dir())
        self.assertFalse((self.root / "a-model").is_symlink())
        self.assertTrue((self.root / "b-model").is_dir())

    def worktree(self):
        target = self.base / "linked"
        self.git("worktree", "add", "-qb", "maintenance", str(target))
        return target

    def applied_doc(self):
        root = self.worktree()
        plan = steward.plan(root, [self.doc_action()])
        result = steward.apply_plan(plan, self.approval(plan), self.store)
        return root, plan, Path(result["run_directory"])

    def test_default_audit_is_stable_and_preserves_all_bytes_and_git_state(self):
        self.write("cache/output.bin", "generated output")
        self.write("important-untracked.txt", "uncommitted work")
        self.write("source.py", "VALUE = 2\n")
        before = self.snapshot()
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(steward.main(["--root", str(self.root)]), 0)
        first = json.loads(output.getvalue())
        self.assertEqual(first, steward.audit(self.root))
        self.assertEqual(first["summary"]["status"], "audited")
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(first["changes"], [])

    def test_audit_and_plan_without_unix_locking_refuse_apply_before_writes(self):
        portable = importlib.util.module_from_spec(SPEC)
        with mock.patch.dict(sys.modules, {"fcntl": None}):
            SPEC.loader.exec_module(portable)
        self.assertIsNone(portable.fcntl)
        before = self.snapshot()
        self.assertEqual(portable.audit(self.root)["summary"]["status"], "audited")
        plan = portable.plan(self.root, [self.doc_action()])
        with self.assertRaisesRegex(portable.Refused, "Unix locking"):
            portable.apply_plan(plan, self.approval(plan), self.store)
        self.assertEqual(self.snapshot(), before)
        self.assertFalse(self.store.exists())

    def test_cli_can_run_from_an_unrelated_ide_working_directory(self):
        output = subprocess.check_output(
            [sys.executable, str(Path(steward.__file__).resolve()),
             "--root", str(self.root), "audit"], cwd=self.base,
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
        )
        report = json.loads(output)
        self.assertEqual(report["summary"]["root"], str(self.root))
        self.assertEqual(report["changes"], [])

    def test_dirty_staged_and_untracked_work_prevent_apply(self):
        root = self.worktree()
        for kind in ("dirty", "staged", "untracked"):
            with self.subTest(kind=kind):
                if kind == "untracked":
                    path = self.write("important.txt", "local work", root)
                else:
                    path = self.write("source.py", "VALUE = 2\n", root)
                    if kind == "staged":
                        self.git("add", "source.py", root=root)
                plan = steward.plan(root, [self.doc_action()])
                original = path.read_bytes()
                with self.assertRaisesRegex(steward.Refused, "Dirty"):
                    steward.apply_plan(plan, self.approval(plan), self.store)
                self.assertEqual(path.read_bytes(), original)
                if kind == "untracked":
                    path.unlink()
                else:
                    self.git("restore", "--staged", "--worktree", "source.py", root=root)
        self.assertFalse(self.store.exists())

    def test_active_paths_and_in_progress_git_operations_block_writes(self):
        with self.assertRaisesRegex(steward.Refused, "Active development"):
            steward.plan(self.root, [self.doc_action()], ["README.md"])
        marker = steward.git_path(self.root, "MERGE_HEAD")
        marker.write_bytes(self.git("rev-parse", "HEAD"))
        plan = steward.plan(self.root, [self.doc_action()])
        with self.assertRaisesRegex(steward.Refused, "in-progress"):
            steward.apply_plan(plan, self.approval(plan), self.store)

    def test_protected_paths_normalize_relative_absolute_and_repository_scope(self):
        action = self.doc_action(source="docs/guide.md")
        for protected in ("./docs", str(self.root / "docs"), "."):
            with self.subTest(protected=protected), self.assertRaisesRegex(steward.Refused, "Active development"):
                steward.plan(self.root, [action], [protected])

    def test_symlink_and_nested_repository_boundaries_are_not_followed(self):
        outside = self.base / "outside"
        outside.mkdir()
        (outside / "valuable.txt").write_text("private local work")
        (self.root / "linked-outside").symlink_to(outside, target_is_directory=True)
        nested = self.root / "nested"
        nested.mkdir()
        self.git("init", "-q", root=nested)
        (nested / "valuable.txt").write_text("nested work")
        report = steward.audit(self.root)
        excluded = {e["path"] for e in report["summary"]["excluded"]}
        self.assertTrue({"linked-outside", "nested"}.issubset(excluded))
        for path in ("linked-outside/valuable.txt", "nested/valuable.txt", "../outside/valuable.txt", ".git/config"):
            with self.subTest(path=path), self.assertRaises(steward.Refused):
                steward.safe_path(self.root, path)
        self.assertEqual((outside / "valuable.txt").read_text(), "private local work")

    def test_edit_destination_and_move_destination_are_exact(self):
        for action in (
            self.doc_action(operation="move", destination="docs/guide.md"),
            self.doc_action(destination="docs/guide.md"),
        ):
            with self.subTest(action=action), self.assertRaises(steward.Refused):
                steward.plan(self.root, [action])
        self.assertEqual((self.root / "docs/guide.md").read_text(), "Guide\n")

    def test_concurrent_edits_invalidate_plan(self):
        root = self.worktree()
        plan = steward.plan(root, [self.doc_action()])
        self.write("README.md", "Concurrent writer\n", root)
        with self.assertRaisesRegex(steward.Refused, "Stale plan"):
            steward.apply_plan(plan, self.approval(plan), self.store)
        self.assertEqual((root / "README.md").read_text(), "Concurrent writer\n")

    def test_changed_policy_and_tampered_plan_are_refused(self):
        root = self.worktree()
        plan = steward.plan(root, [self.doc_action()])
        tampered = json.loads(json.dumps(plan))
        tampered["actions"][0]["content"] = "Unapproved text"
        with self.assertRaisesRegex(steward.Refused, "digest mismatch"):
            steward.apply_plan(tampered, self.approval(tampered), self.store)
        self.write(steward.POLICY, "Different policy", root)
        with self.assertRaises(steward.Refused):
            steward.apply_plan(plan, self.approval(plan), self.store)
        self.assertEqual((root / "README.md").read_text(), "Original documentation\n")

    def test_exact_approval_and_passing_baseline_required(self):
        root = self.worktree()
        plan = steward.plan(root, [self.doc_action()])
        for change in ({"policy_approved": False}, {"action_ids": []},
                       {"exclusive_access": False}, {"active_paths": ["README.md"]},
                       {"baseline": {"doc-review": "fail"}}, {"store": "elsewhere"}):
            with self.subTest(change=change), self.assertRaises(steward.Refused):
                steward.apply_plan(plan, self.approval(plan, **change), self.store)
        self.assertEqual((root / "README.md").read_text(), "Original documentation\n")

    def test_documentation_requires_isolated_worktree(self):
        plan = steward.plan(self.root, [self.doc_action()])
        with self.assertRaisesRegex(steward.Refused, "isolated linked worktree"):
            steward.apply_plan(plan, self.approval(plan), self.store)

    def test_text_build_manifests_are_not_documentation(self):
        for name in ("requirements.txt", "CMakeLists.txt"):
            self.write(name, "Build configuration\n")
        self.git("add", "requirements.txt", "CMakeLists.txt")
        self.git("commit", "-qm", "Add build configuration fixtures")
        for name in ("requirements.txt", "CMakeLists.txt"):
            with self.subTest(name=name), self.assertRaises(steward.Refused):
                steward.plan(self.root, [self.doc_action(source=name)])

    def test_separate_git_directory_is_not_a_linked_worktree(self):
        checkout = self.base / "separate-checkout"
        checkout.mkdir()
        self.git("init", "-q", "--separate-git-dir", str(self.base / "separate-metadata"), root=checkout)
        self.git("config", "user.name", "Steward test", root=checkout)
        self.git("config", "user.email", "steward@example.invalid", root=checkout)
        self.write("README.md", "Original documentation\n", checkout)
        self.write(steward.POLICY, "Draft fixture policy; approval required.\n", checkout)
        self.git("add", ".", root=checkout)
        self.git("commit", "-qm", "Separate Git directory fixture", root=checkout)
        self.assertTrue((checkout / ".git").is_file())
        plan = steward.plan(checkout, [self.doc_action()])
        with self.assertRaises(steward.Refused):
            steward.apply_plan(plan, self.approval(plan), self.store)
        self.assertEqual((checkout / "README.md").read_text(), "Original documentation\n")

    def test_apply_verify_and_scoped_undo(self):
        root, plan, run = self.applied_doc()
        self.assertEqual((self.root / "README.md").read_text(), "Original documentation\n")
        self.assertEqual((root / "README.md").read_text(), "Revised documentation\n")
        self.assertEqual(steward.verify_run(run)["not_run"], ["doc-review"])
        self.assertEqual(steward.verify_run(run, {"doc-review": "fail"})["status"], "verification-incomplete-or-failed")
        self.assertEqual(steward.verify_run(run, {"doc-review": "pass"})["status"], "verified")
        result = steward.undo_run(run, self.approval(plan, operation="undo", run_id=run.name))
        self.assertEqual(result["status"], "undone")
        self.assertEqual((root / "README.md").read_text(), "Original documentation\n")
        self.assertTrue(steward.state(root)["clean"])
        self.assertEqual((run / "before.bin").read_text(), "Original documentation\n")

    def test_undo_refuses_subsequent_edits(self):
        root, plan, run = self.applied_doc()
        self.write("README.md", "Later important edit\n", root)
        with self.assertRaisesRegex(steward.Refused, "Subsequent edits"):
            steward.undo_run(run, self.approval(plan, operation="undo", run_id=run.name))
        self.assertEqual((root / "README.md").read_text(), "Later important edit\n")

    def test_verification_recording_refuses_busy_recovery_store(self):
        root, plan, run = self.applied_doc()
        before = (run / "manifest.json").read_bytes()
        with steward.store_lock(self.store):
            with self.assertRaisesRegex(steward.Refused, "Another steward"):
                steward.verify_run(run, {"doc-review": "pass"})
        self.assertEqual((run / "manifest.json").read_bytes(), before)

    def test_verify_detects_unrelated_changes_and_undo_defers(self):
        root, plan, run = self.applied_doc()
        self.write("source.py", "VALUE = 99\n", root)
        report = steward.verify_run(run, {"doc-review": "pass"})
        self.assertFalse(report["approved_git_scope_only"])
        with self.assertRaisesRegex(steward.Refused, "Unrelated/staged"):
            steward.undo_run(run, self.approval(plan, operation="undo", run_id=run.name))

    def artifact_plan(self):
        self.write("cache/output.txt", "reproducible artifact")
        return steward.plan(self.root, [self.doc_action(
            source="cache/output.txt", operation="delete", disposable_artifact=True,
            regeneration="Fixture generator reproduces exact content", content=None,
        )])

    def test_artifacts_require_evidence_and_process_confirmation(self):
        self.write("cache/output.txt", "reproducible artifact")
        with self.assertRaisesRegex(steward.Refused, "regeneration evidence"):
            steward.plan(self.root, [self.doc_action(source="cache/output.txt", operation="delete")])
        self.write("valuable.txt", "important untracked content")
        with self.assertRaisesRegex(steward.Refused, "ignored"):
            steward.plan(self.root, [self.doc_action(source="valuable.txt", operation="delete", disposable_artifact=True, regeneration="claim")])
        (self.root / "valuable.txt").unlink()
        plan = self.artifact_plan()
        with self.assertRaisesRegex(steward.Refused, "process ownership"):
            steward.apply_plan(plan, self.approval(plan), self.store)

    def test_artifact_cleanup_retains_backup_and_can_restore(self):
        plan = self.artifact_plan()
        result = steward.apply_plan(plan, self.approval(plan, artifact_not_in_use=True), self.store)
        run = Path(result["run_directory"])
        self.assertFalse((self.root / "cache/output.txt").exists())
        report = steward.verify_run(run, {"doc-review": "pass"})
        self.assertEqual(report["status"], "verified")
        self.assertEqual(report["storage"]["gross_removed_bytes"], len(b"reproducible artifact"))
        self.assertEqual(report["storage"]["backup_bytes"], len(b"reproducible artifact"))
        self.assertIsNone(report["storage"]["net_reclaimed_bytes"])
        steward.undo_run(run, self.approval(plan, operation="undo", run_id=run.name))
        self.assertEqual((self.root / "cache/output.txt").read_text(), "reproducible artifact")

    def test_ignored_artifact_concurrent_edit_detected_without_git_status_change(self):
        plan = self.artifact_plan()
        self.write("cache/output.txt", "active generator output")
        with self.assertRaisesRegex(steward.Refused, "source changed"):
            steward.apply_plan(plan, self.approval(plan, artifact_not_in_use=True), self.store)
        self.assertEqual((self.root / "cache/output.txt").read_text(), "active generator output")

    def test_pending_and_failed_validation_block_next_artifact_batch(self):
        plan = self.artifact_plan()
        result = steward.apply_plan(plan, self.approval(plan, artifact_not_in_use=True), self.store)
        run = Path(result["run_directory"])
        next_plan = self.artifact_plan()
        for validation in (None, {"doc-review": "fail"}):
            with self.subTest(validation=validation):
                if validation is not None:
                    steward.verify_run(run, validation)
                with self.assertRaisesRegex(steward.Refused, "Previous batch"):
                    steward.apply_plan(next_plan, self.approval(next_plan, artifact_not_in_use=True), self.store)
        self.assertTrue((self.root / "cache/output.txt").exists())

    def test_sensitive_contents_are_not_reported_or_mutable(self):
        secret = "sentinel-sensitive-payload-never-print"
        self.write(".env", secret)
        self.write("local.sqlite", secret)
        report = json.dumps(steward.audit(self.root))
        self.assertNotIn(secret, report)
        for path in (".env", "local.sqlite"):
            with self.subTest(path=path), self.assertRaisesRegex(steward.Refused, "Protected"):
                steward.safe_path(self.root, path)

    def test_interrupted_before_mutation_preserves_journal_and_original(self):
        root = self.worktree()
        plan = steward.plan(root, [self.doc_action()])
        real_ready = steward.check_ready
        def interrupt_after_backup(*args):
            if list(self.store.glob("run-*/manifest.json")):
                raise KeyboardInterrupt()
            return real_ready(*args)

        with mock.patch.object(steward, "check_ready", side_effect=interrupt_after_backup):
            with self.assertRaises(KeyboardInterrupt):
                steward.apply_plan(plan, self.approval(plan), self.store)
        run, = self.store.glob("run-*")
        manifest = steward.load_json(run / "manifest.json")
        self.assertEqual(manifest["status"], "interrupted-or-failed")
        self.assertEqual((root / "README.md").read_text(), "Original documentation\n")
        self.assertEqual(steward.undo_run(run, self.approval(plan, operation="undo", run_id=run.name))["status"], "already-original")
        self.assertEqual(steward.load_json(run / "manifest.json")["status"], "undone")

    def test_ambiguous_interrupted_write_refuses_automatic_undo(self):
        root, plan, run = self.applied_doc()
        manifest = steward.load_json(run / "manifest.json")
        del manifest["after_fingerprint"]
        manifest["status"] = "prepared"
        steward.save_json(run / "manifest.json", manifest)
        with self.assertRaisesRegex(steward.Refused, "ambiguous"):
            steward.undo_run(run, self.approval(plan, operation="undo", run_id=run.name))
        self.assertEqual((root / "README.md").read_text(), "Revised documentation\n")


if __name__ == "__main__":
    unittest.main()
