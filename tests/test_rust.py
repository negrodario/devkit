"""Phase 8 checkpoint safety tests, without live DBs, browsers or GitHub."""

from contextlib import redirect_stdout
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from io import StringIO
import json
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
loader = SourceFileLoader("rust_checkpoint_tests", str(ROOT / "bin/devkit-rust"))
spec = spec_from_loader(loader.name, loader)
rust = module_from_spec(spec)
loader.exec_module(rust)
SHA = "a" * 40


class RustTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(StringIO()))
        self.tmp = tempfile.TemporaryDirectory(dir="/tmp/opencode")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.receipt = self.root / "receipt.json"
        self.enterContext(patch.object(rust, "receipt_path", return_value=self.receipt))

    def rows(self):
        return [
            {
                "project_name": "demo-" + framework,
                "stack": "react-rust",
                "backend_framework": framework,
                "port_base": 20010 + index * 10,
                "source": "snapshot",
                "reload_seconds": 2.0,
            }
            for index, framework in enumerate(("axum", "actix"))
        ]

    def evidence(self):
        return {
            "inputs": rust.fingerprint(),
            "uid": rust.os.getuid(),
            "automated": True,
            "projects": self.rows(),
            "checked_at": "2026-12-17",
            "manual": {"web_hmr": True, "editor": True},
            "signed_default": {
                "project": "demo-axum",
                "repository": "negrodario/demo-axum",
                "head": SHA,
            },
        }

    def test_requires_both_frameworks_distinct_names_and_ports(self):
        rust.validate(self.rows())
        for key, value in (
            ("backend_framework", "actix"),
            ("port_base", 20020),
            ("port_base", True),
            ("port_base", "20010"),
            ("port_base", 80),
            ("project_name", "../outside"),
            ("project_name", "demo-actix"),
            ("stack", "next-node"),
        ):
            rows = self.rows()
            rows[0][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                rust.validate(rows)
        for rows in ([], [None, None], self.rows()[:1]):
            with self.assertRaises(ValueError):
                rust.validate(rows)

    def test_missing_stale_and_unconfirmed_evidence_never_queries_services(self):
        with patch.object(rust, "run") as run:
            with self.assertRaisesRegex(ValueError, "check-rust"):
                rust.verify()
            for key, value in (
                ("inputs", "old"),
                ("automated", False),
                ("manual", {"web_hmr": False, "editor": True}),
            ):
                evidence = self.evidence()
                evidence[key] = value
                self.receipt.write_text(json.dumps(evidence))
                with self.assertRaises(ValueError):
                    rust.verify()
            run.assert_not_called()

    def test_manual_confirmations_are_never_invented(self):
        with patch.object(rust, "load") as load:
            for hmr, editor in ((False, False), (True, False), (False, True)):
                with self.assertRaisesRegex(ValueError, "User confirmation"):
                    rust.complete("demo-axum", hmr, editor)
            load.assert_not_called()

    def route(self):
        path = self.root / "backend/src/routes/health.rs"
        path.parent.mkdir(parents=True)
        path.write_text("    let body = db::health(&pool).await;\n")
        return path

    def test_reload_probe_observes_changed_http_and_restores_source(self):
        path = self.route()
        original = path.read_text()
        seen = []

        def wait(port, status="ok"):
            seen.append((port, status, path.read_text()))

        with patch.object(rust, "wait_health", side_effect=wait):
            duration = rust.reload_probe(self.root, 20011)
        self.assertGreaterEqual(duration, 0)
        self.assertEqual(path.read_text(), original)
        self.assertEqual(seen[0][:2], (20011, "reload-probe"))
        self.assertIn('body.status = "reload-probe";', seen[0][2])
        self.assertEqual(seen[1], (20011, "ok", original))

    def test_reload_failure_still_restores_source(self):
        path = self.route()
        original = path.read_text()
        with patch.object(
            rust, "wait_health", side_effect=[ValueError("timeout"), None]
        ):
            with self.assertRaisesRegex(ValueError, "timeout"):
                rust.reload_probe(self.root, 20011)
        self.assertEqual(path.read_text(), original)

    def test_reload_never_overwrites_concurrent_user_edits(self):
        path = self.route()

        def edit(*args):
            path.write_text("new user work\n")

        with patch.object(rust, "wait_health", side_effect=edit):
            with self.assertRaisesRegex(ValueError, "refusing to overwrite"):
                rust.reload_probe(self.root, 20011)
        self.assertEqual(path.read_text(), "new user work\n")

    def test_reload_refuses_unrecognized_or_symlinked_sources_before_writing(self):
        path = self.route()
        path.write_text("user-customized handler\n")
        with self.assertRaisesRegex(ValueError, "Health route changed"):
            rust.reload_probe(self.root, 20011)
        target = self.root / "private"
        target.write_text("must not be read")
        path.unlink()
        path.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "regular"):
            rust.reload_probe(self.root, 20011)

    def test_failed_matrix_never_records_success(self):
        rows = self.rows()
        with (
            patch.object(rust.projects, "project", return_value=self.root),
            patch.object(rust.projects, "answers", side_effect=rows),
            patch.object(
                rust, "run", side_effect=subprocess.CalledProcessError(1, ["just"])
            ),
            patch.object(rust, "save") as save,
        ):
            with self.assertRaises(subprocess.CalledProcessError):
                rust.matrix(["demo-axum", "demo-actix"])
            save.assert_not_called()

    def test_completion_requires_unchanged_sources_signed_default_and_private_ci(self):
        evidence = self.evidence()
        answers = [
            {k: v for k, v in row.items() if k not in ("source", "reload_seconds")}
            for row in evidence["projects"]
        ]
        with (
            patch.object(rust, "load", return_value=evidence),
            patch.object(
                rust.projects, "project", side_effect=lambda name: self.root / name
            ),
            patch.object(rust.projects, "answers", side_effect=answers),
            patch.object(rust.next_checks, "snapshot", return_value="snapshot"),
            patch.object(rust, "run", return_value="") as run,
            patch.object(
                rust.django_checks, "github", return_value=(SHA, "negrodario/demo-axum")
            ),
            patch.object(rust, "save") as save,
        ):
            rust.complete("demo-axum", True, True)
            self.assertEqual(
                run.call_args_list[1].args[0], ["git", "verify-commit", "HEAD"]
            )
            self.assertEqual(save.call_args.args[0]["signed_default"]["head"], SHA)

    def test_changed_source_blocks_completion_before_git_or_github(self):
        row = self.rows()[0]
        with (
            patch.object(rust, "load", return_value=self.evidence()),
            patch.object(rust.projects, "project", return_value=self.root),
            patch.object(
                rust.projects,
                "answers",
                return_value={
                    k: v
                    for k, v in row.items()
                    if k not in ("source", "reload_seconds")
                },
            ),
            patch.object(rust.next_checks, "snapshot", return_value="changed"),
            patch.object(rust, "run") as run,
            self.assertRaisesRegex(ValueError, "source/answers changed"),
        ):
            rust.complete("demo-axum", True, True)
        run.assert_not_called()

    def test_read_only_verifier_checks_default_ci_and_exact_actix_cleanup(self):
        self.receipt.write_text(json.dumps(self.evidence()))
        with (
            patch.object(
                rust.projects, "project", side_effect=lambda name: self.root / name
            ),
            patch.object(
                rust.projects, "units_path", return_value=self.root / "no-units"
            ),
            patch.object(rust.next_checks, "snapshot", return_value="snapshot"),
            patch.object(rust, "run", return_value=""),
            patch.object(
                rust.django_checks, "github", return_value=(SHA, "negrodario/demo-axum")
            ),
            patch(
                "subprocess.run", return_value=SimpleNamespace(returncode=1)
            ) as query,
        ):
            rust.verify()
            self.assertEqual(query.call_count, 10)
            for call in query.call_args_list:
                command = call.args[0]
                self.assertEqual(command[0], "podman")
                self.assertEqual(command[2], "exists")
                self.assertTrue(command[3].startswith("dk-demo-actix"))


if __name__ == "__main__":
    unittest.main()
