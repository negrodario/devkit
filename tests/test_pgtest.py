"""Phase 4 fixture and safety tests; never start containers or systemd services."""

import configparser
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
loader = SourceFileLoader("devkit_pgtest", str(ROOT / "bin/devkit-pgtest"))
spec = spec_from_loader(loader.name, loader)
pgtest = module_from_spec(spec)
loader.exec_module(pgtest)


class PgtestTests(unittest.TestCase):
    def fixture(self, name):
        config = configparser.ConfigParser(interpolation=None)
        config.read(pgtest.EXAMPLES / name)
        return config

    def test_userns_only_on_pod_and_loopback_port(self):
        pod = self.fixture("dk-pgtest.pod")
        self.assertEqual(pod["Pod"]["UserNS"], "keep-id")
        self.assertEqual(pod["Pod"]["PublishPort"], "127.0.0.1:55432:5432")
        for name in ("dk-pgtest-db.container", "dk-pgtest-shell.container"):
            container = self.fixture(name)
            self.assertNotIn("UserNS", container["Container"])
            self.assertEqual(container["Container"]["Pod"], "dk-pgtest.pod")
            self.assertNotIn("Install", container)
        self.assertNotIn("Install", pod)

    def test_postgres_health_and_parent_data_mount(self):
        db = self.fixture("dk-pgtest-db.container")
        self.assertEqual(db["Container"]["Image"], "docker.io/library/postgres:18")
        self.assertEqual(db["Container"]["Notify"], "healthy")
        self.assertEqual(db["Container"]["HealthCmd"], "pg_isready -U postgres -d app")
        self.assertEqual(
            db["Container"]["Volume"], "dk-pgtest-pgdata.volume:/var/lib/postgresql"
        )
        self.assertNotIn("User", db["Container"])  # No fallback required.

    def test_shell_waits_for_db_and_uses_local_image(self):
        shell = self.fixture("dk-pgtest-shell.container")
        self.assertEqual(shell["Unit"]["After"], "dk-pgtest-db.service")
        self.assertEqual(shell["Unit"]["Requires"], "dk-pgtest-db.service")
        self.assertEqual(shell["Container"]["Pull"], "never")
        self.assertTrue(shell["Container"]["Volume"].endswith(":/workspace:Z"))

    def test_existing_unit_directory_blocks_execution(self):
        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as tmp:
            with (
                patch.object(pgtest, "units_path", return_value=Path(tmp)),
                patch.object(pgtest, "run") as runner,
            ):
                with self.assertRaisesRegex(ValueError, "already exists"):
                    pgtest.check()
                runner.assert_not_called()

    def test_existing_test_resource_is_never_adopted(self):
        with (
            patch.object(Path, "exists", return_value=False),
            patch.object(Path, "is_symlink", return_value=False),
            patch.object(pgtest, "exists", return_value=True),
            patch.object(pgtest, "run") as runner,
        ):
            with self.assertRaisesRegex(ValueError, "Test pod still exists"):
                pgtest.assert_clean()
            runner.assert_not_called()

    def test_generator_requires_all_expected_services(self):
        with patch.object(
            pgtest, "run", return_value=SimpleNamespace(stdout="", stderr="")
        ):
            with self.assertRaisesRegex(ValueError, "did not generate"):
                pgtest.generate()

    def test_verify_missing_invalid_and_incomplete_evidence(self):
        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as tmp:
            path = Path(tmp) / "evidence.json"
            with patch.object(pgtest, "receipt_path", return_value=path):
                with self.assertRaisesRegex(ValueError, "Run just check-pgtest"):
                    pgtest.verify()
                for content in ("[]", "{}", "not-json"):
                    path.write_text(content)
                    with self.assertRaises(ValueError):
                        pgtest.verify()
                evidence = {
                    "inputs": pgtest.fingerprint(),
                    "uid": pgtest.os.getuid(),
                    "gid": pgtest.os.getgid(),
                    "checks": {},
                }
                path.write_text(json.dumps(evidence))
                with self.assertRaisesRegex(ValueError, "incomplete"):
                    pgtest.verify()

    def test_verify_uses_saved_checks_and_only_checks_cleanup(self):
        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as tmp:
            path = Path(tmp) / "evidence.json"
            evidence = {
                "inputs": pgtest.fingerprint(),
                "uid": pgtest.os.getuid(),
                "gid": pgtest.os.getgid(),
                "checked_at": "2026-12-16",
                "checks": {key: True for key in pgtest.REQUIRED_CHECKS},
            }
            path.write_text(json.dumps(evidence))
            with (
                patch.object(pgtest, "receipt_path", return_value=path),
                patch.object(pgtest, "assert_clean") as clean,
                patch.object(pgtest, "run") as runner,
            ):
                pgtest.verify()
                clean.assert_called_once()
                runner.assert_not_called()

    def test_teardown_preserves_modified_installed_files(self):
        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as tmp:
            directory = Path(tmp)
            names = pgtest.FILES[:2]
            for name in names:
                (directory / name).write_bytes((pgtest.EXAMPLES / name).read_bytes())
            (directory / names[-1]).write_text("user modification\n")
            with (
                patch.object(pgtest, "units_path", return_value=directory),
                patch.object(
                    pgtest, "run", return_value=SimpleNamespace(stdout="not-found\n")
                ),
            ):
                with self.assertRaisesRegex(ValueError, "modified installed file"):
                    pgtest.teardown(names)
            self.assertTrue(all((directory / name).exists() for name in names))


if __name__ == "__main__":
    unittest.main()
