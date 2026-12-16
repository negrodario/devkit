"""Read-only Phase 5 evidence checks; no project, Podman or systemd side effects."""

from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
loader = SourceFileLoader("skeleton_tests", str(ROOT / "bin/devkit-skeletons"))
spec = spec_from_loader(loader.name, loader)
skeletons = module_from_spec(spec)
loader.exec_module(skeletons)


class SkeletonTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir="/tmp/opencode")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.receipt = self.root / "receipt.json"
        self.receipt_patch = patch.object(
            skeletons, "receipt_path", return_value=self.receipt
        )
        self.receipt_patch.start()
        self.addCleanup(self.receipt_patch.stop)

    def evidence(self):
        return {
            "inputs": skeletons.fingerprint(),
            "uid": skeletons.os.getuid(),
            "gid": skeletons.os.getgid(),
            "checked_at": "2026-12-16",
            "checks": {key: True for key in skeletons.CHECKS},
            "projects": ["skel", "skel-two"],
        }

    def test_verify_requires_receipt(self):
        with self.assertRaisesRegex(ValueError, "Run just check-skeletons"):
            skeletons.verify()

    def test_verify_rejects_stale_or_incomplete_receipt(self):
        for key, value in (("inputs", "old"), ("checks", {}), ("projects", ["skel"])):
            with self.subTest(key=key):
                evidence = self.evidence()
                evidence[key] = value
                self.receipt.write_text(json.dumps(evidence))
                with self.assertRaises(ValueError):
                    skeletons.verify()

    def test_verify_reports_pending_user_cleanup_without_changes(self):
        self.receipt.write_text(json.dumps(self.evidence()))
        with (
            patch.object(skeletons.projects, "project", return_value=self.root),
            patch.object(skeletons, "run") as runner,
        ):
            with self.assertRaisesRegex(ValueError, "Finish cleanup"):
                skeletons.verify()
            runner.assert_not_called()

    def test_verify_only_uses_read_only_resource_queries(self):
        self.receipt.write_text(json.dumps(self.evidence()))
        with (
            patch.object(
                skeletons.projects, "project", return_value=self.root / "gone"
            ),
            patch.object(
                skeletons.projects, "units_path", return_value=self.root / "units"
            ),
            patch.object(
                skeletons, "run", return_value=SimpleNamespace(returncode=1)
            ) as runner,
        ):
            skeletons.verify()
            self.assertEqual(runner.call_count, 8)
            for call in runner.call_args_list:
                command = call.args[0]
                self.assertEqual(command[0], "podman")
                self.assertEqual(command[2], "exists")

    def test_live_check_refuses_to_stage_in_existing_project(self):
        with (
            patch.object(skeletons.projects, "project", return_value=self.root),
            patch.object(
                skeletons.projects, "answers", return_value={"port_base": 20000}
            ),
            patch.object(
                skeletons, "run", return_value=SimpleNamespace(stdout="user-work.txt\n")
            ),
            patch.object(skeletons, "render_matrix") as render,
            patch.object(skeletons, "hook_checks") as hooks,
        ):
            with self.assertRaisesRegex(ValueError, "fresh"):
                skeletons.check(["skel", "skel-two"])
            render.assert_not_called()
            hooks.assert_not_called()


if __name__ == "__main__":
    unittest.main()
