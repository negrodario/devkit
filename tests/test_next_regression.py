"""Supplemental regression evidence cannot invent new browser approvals."""

from contextlib import redirect_stdout
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from io import StringIO
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
loader = SourceFileLoader(
    "next_regression_tests", str(ROOT / "bin/devkit-next-regression")
)
spec = spec_from_loader(loader.name, loader)
regression = module_from_spec(spec)
loader.exec_module(regression)
SHA = "a" * 40


class NextRegressionTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(StringIO()))
        self.tmp = tempfile.TemporaryDirectory(dir="/tmp/opencode")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.original = self.root / "next.json"
        self.original.write_text(
            json.dumps(
                {
                    "hmr_confirmed_by_user": True,
                    "signed_default": {
                        "repository": "negrodario/demo-next",
                        "head": SHA,
                    },
                }
            )
        )
        self.receipt = self.root / "next-regression.json"
        self.enterContext(
            patch.object(
                regression.next_checks, "receipt_path", return_value=self.original
            )
        )

    def fixtures(self):
        paths = [self.root / name for name in ("old", "current")]
        for path in paths:
            (path / "app").mkdir(parents=True)
            (path / "app/page.tsx").write_text("same approved UI\n")
            (path / ".envrc").write_text("dotenv_if_exists\n")
        return paths

    def evidence(self):
        rows = [
            {
                "project_name": f"gate-{runtime}-{orm}",
                "stack": "next-node",
                "js_runtime": runtime,
                "orm": orm,
                "port_base": 20000 + index * 10,
            }
            for index, (runtime, orm) in enumerate(
                sorted(regression.next_checks.VARIANTS)
            )
        ]
        return {
            "inputs": regression.fingerprint(),
            "uid": regression.os.getuid(),
            "checked_at": "2026-12-17",
            "historical_signed_template": SHA,
            "original_receipt_sha256": regression.original_digest(),
            "runtime_comparisons": ["b" * 64] * 4,
            "prior_user_checks_retained": True,
            "matrix": {
                "inputs": regression.next_checks.fingerprint(),
                "automated": True,
                "projects": rows,
                "hmr_confirmed_by_user": False,
            },
        }

    def test_equivalence_allows_only_documentation_and_copier_metadata_changes(self):
        old, current = self.fixtures()
        for name in ("README.md", "AGENTS.md", ".copier-answers.yml"):
            (old / name).write_text("old\n")
            (current / name).write_text("new\n")
        self.assertRegex(regression.equivalent(old, current), r"^[0-9a-f]{64}$")

    def test_equivalence_rejects_application_environment_and_file_set_changes(self):
        old, current = self.fixtures()
        for name in ("app/page.tsx", ".envrc", "new-script.sh"):
            target = current / name
            original = target.read_text() if target.exists() else None
            target.write_text("changed\n")
            with (
                self.subTest(name=name),
                self.assertRaisesRegex(ValueError, "fresh user approval"),
            ):
                regression.equivalent(old, current)
            if original is None:
                target.unlink()
            else:
                target.write_text(original)

    def test_equivalence_permits_only_the_specific_rust_hook_skip_change_in_ci(self):
        old, current = self.fixtures()
        for path in (old, current):
            (path / ".github/workflows").mkdir(parents=True)
        before = "run: SKIP=backend-ruff,frontend-lint,next-lint pre-commit run --all-files\n"
        (old / ".github/workflows/ci.yml").write_text(before)
        target = current / ".github/workflows/ci.yml"
        target.write_text(
            before.replace("next-lint ", "next-lint,rust-fmt,rust-clippy ")
        )
        regression.equivalent(old, current)
        target.write_text("run: echo skipped all tests\n")
        with self.assertRaisesRegex(ValueError, "ci.yml"):
            regression.equivalent(old, current)

    def test_equivalence_rejects_symlinks(self):
        old, current = self.fixtures()
        (current / "link").symlink_to(self.original)
        with self.assertRaisesRegex(ValueError, "Symlinks"):
            regression.equivalent(old, current)

    def test_historical_cache_reconstruction_never_changes_source_or_accepts_links(
        self,
    ):
        factory = self.root / "factory"
        cache = factory / "template/backend/.ruff_cache"
        cache.mkdir(parents=True)
        (cache / "CACHEDIR.TAG").write_text("cache bytes\n")
        archive = self.root / "archive"
        archive.mkdir()
        with patch.object(regression, "ROOT", factory):
            added = regression.historical_caches(archive)
            self.assertEqual(
                (archive / "template/backend/.ruff_cache/CACHEDIR.TAG").read_text(),
                "cache bytes\n",
            )
            self.assertEqual(added, [archive / "template/backend/.ruff_cache"])
            (cache / "link").symlink_to(self.original)
            with self.assertRaisesRegex(ValueError, "Unexpected Ruff cache entry"):
                regression.historical_caches(self.root / "second-archive")
        self.assertEqual((cache / "CACHEDIR.TAG").read_text(), "cache bytes\n")

    def test_missing_stale_or_incomplete_supplement_never_queries_services(self):
        with (
            patch.object(regression.next_checks, "run") as run,
            patch("subprocess.run") as query,
        ):
            with self.assertRaisesRegex(ValueError, "No current"):
                regression.verify()
            for key, value in (
                ("inputs", "old"),
                ("original_receipt_sha256", "changed"),
                ("prior_user_checks_retained", False),
                ("runtime_comparisons", []),
            ):
                evidence = self.evidence()
                evidence[key] = value
                self.receipt.write_text(json.dumps(evidence))
                with self.subTest(key=key), self.assertRaises(ValueError):
                    regression.verify()
            run.assert_not_called()
            query.assert_not_called()

    def test_original_approval_is_required_and_never_written(self):
        self.original.write_text(json.dumps({"hmr_confirmed_by_user": False}))
        self.receipt.write_text(json.dumps(self.evidence()))
        before = self.original.read_bytes()
        with self.assertRaisesRegex(ValueError, "Original Phase 7"):
            regression.verify()
        self.assertEqual(self.original.read_bytes(), before)

    def test_cleanup_is_required_before_signature_or_github_queries(self):
        self.receipt.write_text(json.dumps(self.evidence()))
        with (
            patch.object(regression.projects, "project", return_value=self.root),
            patch.object(
                regression.projects, "units_path", return_value=self.root / "absent"
            ),
            patch.object(regression.next_checks, "run") as run,
            patch.object(regression.next_checks, "github") as github,
            self.assertRaisesRegex(ValueError, "Finish regression cleanup"),
        ):
            regression.verify()
        run.assert_not_called()
        github.assert_not_called()

    def test_read_only_verification_keeps_old_receipt_and_does_not_claim_new_hmr(self):
        self.receipt.write_text(json.dumps(self.evidence()))
        original, supplemental = self.original.read_bytes(), self.receipt.read_bytes()
        with (
            patch.object(
                regression.projects, "project", return_value=self.root / "absent"
            ),
            patch.object(
                regression.projects, "units_path", return_value=self.root / "no-units"
            ),
            patch.object(regression.next_checks, "run") as run,
            patch.object(regression.next_checks, "github") as github,
            patch(
                "subprocess.run", return_value=SimpleNamespace(returncode=1)
            ) as query,
        ):
            regression.verify()
        self.assertEqual(query.call_count, 24)
        self.assertTrue(
            all(call.args[0][2] == "exists" for call in query.call_args_list)
        )
        run.assert_called_once_with(["git", "verify-commit", SHA])
        github.assert_called_once_with("negrodario/demo-next", SHA)
        self.assertEqual(self.original.read_bytes(), original)
        self.assertEqual(self.receipt.read_bytes(), supplemental)
        self.assertFalse(json.loads(supplemental)["matrix"]["hmr_confirmed_by_user"])


if __name__ == "__main__":
    unittest.main()
