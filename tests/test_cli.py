"""Dependency-free regression tests for the Phase 2 skeleton."""

from pathlib import Path
import os
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "bin" / "devkit"


class CliTests(unittest.TestCase):
    def run_cli(self, *args, executable=CLI, cwd=ROOT):
        return subprocess.run(
            [str(executable), *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_help(self):
        for flag in ("help", "--help", "-h"):
            with self.subTest(flag=flag):
                result = self.run_cli(flag)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("Usage: devkit", result.stdout)

    def test_default_help(self):
        self.assertEqual(self.run_cli().returncode, 0)

    def test_version(self):
        result = self.run_cli("version")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "devkit 0.0.0-dev\n")

    def test_unknown_command(self):
        result = self.run_cli("not-a-command")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Unknown command", result.stderr)

    def test_reject_extra_arguments(self):
        result = self.run_cli("doctor", "--unexpected")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Unexpected arguments", result.stderr)

    def test_project_commands_validate_arguments(self):
        for command in ("new", "open", "rm"):
            with self.subTest(command=command):
                result = self.run_cli(command)
                self.assertEqual(result.returncode, 2)
                self.assertIn("required", result.stderr)
        result = self.run_cli("list", "--unexpected")
        self.assertEqual(result.returncode, 2)

    def test_symlink_from_unrelated_directory(self):
        with tempfile.TemporaryDirectory(
            prefix="devkit-test-", dir="/tmp/opencode"
        ) as directory:
            link = Path(directory) / "devkit"
            link.symlink_to(CLI)
            result = self.run_cli("version", executable=link, cwd=directory)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, "devkit 0.0.0-dev\n")

    def test_ignored_paths(self):
        for path in (
            "projects/example/README.md",
            ".ruff_cache/test",
            ".env",
            ".env.production",
            "settings.local",
            "tmp/test",
        ):
            with self.subTest(path=path):
                result = subprocess.run(
                    ["git", "check-ignore", "-q", "--", path], cwd=ROOT
                )
                self.assertEqual(result.returncode, 0)
        result = subprocess.run(
            ["git", "check-ignore", "-q", "--", ".env.example"], cwd=ROOT
        )
        self.assertEqual(result.returncode, 1)

    def test_bash_syntax(self):
        result = subprocess.run(["bash", "-n", str(CLI)], capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_doctor_discovers_phase_functions_instead_of_a_stale_phase_limit(self):
        script = """
source "$1" help >/dev/null
for phase in {0..9}; do
    eval "phase_$phase() { DETAIL=stub; return 0; }"
done
if [[ "$2" == fail ]]; then
    phase_8() { DETAIL=blocked; return 1; }
fi
doctor
"""
        for outcome, code, status in (("pass", 0, "PASS"), ("fail", 1, "FAIL")):
            with self.subTest(outcome=outcome):
                result = subprocess.run(
                    ["bash", "-c", script, "doctor-test", str(CLI), outcome],
                    cwd=ROOT,
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertRegex(
                    result.stdout, rf"(?m)^ 8  {status}  Template: react-rust$"
                )
                self.assertRegex(
                    result.stdout, r"(?m)^ 9  PASS  Scaffold image, GHCR, CI$"
                )
                self.assertRegex(
                    result.stdout, r"(?m)^10  TODO  Docs \+ editor integration$"
                )

    def test_executable(self):
        self.assertTrue(os.access(CLI, os.X_OK))


if __name__ == "__main__":
    unittest.main()
