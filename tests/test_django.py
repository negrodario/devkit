"""Phase 6 evidence, unit installation and template isolation regressions."""

from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import json
from pathlib import Path
import runpy
import shutil
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
loader = SourceFileLoader("django_checkpoint_tests", str(ROOT / "bin/devkit-django"))
spec = spec_from_loader(loader.name, loader)
django = module_from_spec(spec)
loader.exec_module(django)


class DjangoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir="/tmp/opencode")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.receipt = self.root / "receipt.json"
        patcher = patch.object(django, "receipt_path", return_value=self.receipt)
        patcher.start()
        self.addCleanup(patcher.stop)

    def evidence(self):
        return {
            "inputs": django.fingerprint(),
            "uid": django.os.getuid(),
            "automated": True,
            "project": "demo-dj",
            "head": "head",
            "repository": "negrodario/demo-dj",
            "checked_at": "2026-12-16",
            "manual": {key: True for key in django.MANUAL},
        }

    def test_missing_evidence_never_runs_live_commands(self):
        with patch.object(django, "run") as runner:
            with self.assertRaisesRegex(ValueError, "Run just check-django"):
                django.verify()
            runner.assert_not_called()

    def test_stale_incomplete_and_unconfirmed_evidence_fails_closed(self):
        for key, value in (
            ("inputs", "old"),
            ("automated", False),
            ("manual", {}),
            ("uid", -1),
        ):
            with self.subTest(key=key), patch.object(django, "run") as runner:
                evidence = self.evidence()
                evidence[key] = value
                self.receipt.write_text(json.dumps(evidence))
                with self.assertRaises(ValueError):
                    django.verify()
                runner.assert_not_called()

    def test_verify_is_read_only_and_binds_demo_head(self):
        self.receipt.write_text(json.dumps(self.evidence()))
        with (
            patch.object(django.projects, "project", return_value=self.root),
            patch.object(
                django.projects, "answers", return_value={"stack": "react-django"}
            ),
            patch.object(django, "github", return_value=("head", "negrodario/demo-dj")),
            patch.object(django, "run", return_value="") as runner,
        ):
            django.verify()
            self.assertEqual(
                [call.args[0] for call in runner.call_args_list],
                [
                    ["git", "status", "--porcelain"],
                    ["git", "verify-commit", "HEAD"],
                ],
            )

    def test_verify_rejects_changed_demo(self):
        self.receipt.write_text(json.dumps(self.evidence()))
        with (
            patch.object(django.projects, "project", return_value=self.root),
            patch.object(
                django.projects, "answers", return_value={"stack": "react-django"}
            ),
            patch.object(
                django, "github", return_value=("new-head", "negrodario/demo-dj")
            ),
            patch.object(django, "run", return_value=""),
        ):
            with self.assertRaisesRegex(ValueError, "changed"):
                django.verify()

    def test_github_gate_requires_private_synced_successful_latest_push(self):
        repo = json.dumps(
            {"nameWithOwner": "negrodario/demo-dj", "visibility": "PRIVATE"}
        )
        success = {"headSha": "head", "status": "completed", "conclusion": "success"}
        for runs in (
            [],
            [dict(success, conclusion="failure")],
            [dict(success, status="in_progress")],
        ):
            with (
                self.subTest(runs=runs),
                patch.object(
                    django, "run", side_effect=[repo, "head", "head", json.dumps(runs)]
                ),
            ):
                with self.assertRaisesRegex(ValueError, "not green"):
                    django.github(self.root)
        with patch.object(
            django,
            "run",
            side_effect=[
                repo,
                "head",
                "head",
                json.dumps([success]),
            ],
        ):
            self.assertEqual(django.github(self.root), ("head", "negrodario/demo-dj"))
        with patch.object(
            django, "run", return_value=repo.replace("PRIVATE", "PUBLIC")
        ):
            with self.assertRaisesRegex(ValueError, "private"):
                django.github(self.root)
        with patch.object(django, "run", side_effect=[repo, "local", "remote"]):
            with self.assertRaisesRegex(ValueError, "does not match"):
                django.github(self.root)

    def test_installer_uses_raw_bind_path_and_escapes_systemd_percent(self):
        project = self.root / "project with % spaces"
        scripts = project / "scripts"
        source = project / "deploy/quadlet"
        scripts.mkdir(parents=True)
        source.mkdir(parents=True)
        shutil.copy2(ROOT / "template/scripts/units.py", scripts / "units.py")
        (source / "dk-test-api.container").write_text(
            "[Container]\nVolume=@PROJECT_ROOT@/backend:/workspace:Z\n"
            "EnvironmentFile=@PROJECT_ROOT@/.env\n"
        )
        installer = runpy.run_path(str(scripts / "units.py"))["install"]
        destination = self.root / "units"
        with patch("subprocess.run", return_value=SimpleNamespace(returncode=1)):
            installer(destination)
        content = (destination / "dk-test-api.container").read_text()
        escaped = str(project).replace("%", "%%")
        self.assertIn(f"Volume={escaped}/backend:/workspace:Z\n", content)
        self.assertIn(f'EnvironmentFile="{escaped}/.env"\n', content)
        self.assertNotIn("@PROJECT_ROOT@", content)
        self.assertEqual(
            (destination / ".devkit-project").read_text(), str(project) + "\n"
        )

    def test_readiness_retries_connection_resets(self):
        source = (
            ROOT
            / "template/scripts/{% if stack in ['react-django', 'react-rust'] %}wait.py{% endif %}"
        )
        wait = runpy.run_path(str(source))["wait"]
        response = unittest.mock.MagicMock()
        response.__enter__.return_value.read.return_value = b'{"status":"ok","db":true}'
        with (
            patch.dict(
                wait.__globals__,
                {
                    "urlopen": unittest.mock.Mock(
                        side_effect=[ConnectionResetError(), response]
                    ),
                },
            ),
            patch("time.sleep"),
        ):
            wait(20000, 20000)


if __name__ == "__main__":
    unittest.main()
