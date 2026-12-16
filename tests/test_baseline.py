"""Baseline verification must not accept missing, altered, or public files."""

from contextlib import redirect_stdout
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
BASELINE = runpy.run_path(str(ROOT / "bin/devkit-baseline"))


class BaselineTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(
            prefix="devkit-baseline-test-", dir="/tmp/opencode"
        )
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name) / "baseline"
        self.directory.mkdir(mode=0o700)
        self.verify = BASELINE["verify"]
        self.capture = BASELINE["capture"]
        overrides = {
            "baseline_path": lambda: self.directory,
            "require_approval": lambda: None,
        }
        patcher = patch.dict(self.verify.__globals__, overrides)
        patcher.start()
        self.addCleanup(patcher.stop)
        for name in BASELINE["FILES"]:
            text = "recorded\n"
            if name == "linger.txt":
                text = "yes\n"
            elif name == "podman.json":
                text = '{"rootless":true}\n'
            path = self.directory / name
            path.write_text(text)
            path.chmod(0o600)
        self.manifest = {
            "schema": 1,
            "kind": "post-bootstrap",
            "captured_at": datetime.now(timezone.utc).isoformat(),
            "approval": "docs/baseline.md",
            "historical_prechange_snapshot": False,
            "sha256": {
                name: hashlib.sha256((self.directory / name).read_bytes()).hexdigest()
                for name in BASELINE["FILES"]
            },
        }
        self.write_manifest()

    def write_manifest(self):
        path = self.directory / "manifest.json"
        path.write_text(json.dumps(self.manifest))
        path.chmod(0o600)

    def test_valid_replacement_is_explicit(self):
        output = io.StringIO()
        with redirect_stdout(output):
            self.verify()
        self.assertIn("post-bootstrap replacement", output.getvalue())
        self.assertIn("pre-change snapshot was missed", output.getvalue())

    def test_modified_file_fails(self):
        (self.directory / "inventory.json").write_text("modified\n")
        with self.assertRaisesRegex(ValueError, "integrity"):
            self.verify()

    def test_missing_manifest_fails(self):
        (self.directory / "manifest.json").unlink()
        with self.assertRaises(FileNotFoundError):
            self.verify()

    def test_missing_file_fails(self):
        (self.directory / "inventory.json").unlink()
        with self.assertRaises(FileNotFoundError):
            self.verify()

    def test_historical_claim_fails(self):
        self.manifest["historical_prechange_snapshot"] = True
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, "provenance"):
            self.verify()

    def test_incomplete_manifest_fails(self):
        del self.manifest["sha256"]["inventory.json"]
        self.write_manifest()
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            self.verify()

    def test_public_file_fails(self):
        (self.directory / "inventory.json").chmod(0o644)
        with self.assertRaisesRegex(ValueError, "private"):
            self.verify()

    def test_public_directory_fails(self):
        self.directory.chmod(0o755)
        with self.assertRaisesRegex(ValueError, "private"):
            self.verify()

    def test_symlink_fails(self):
        path = self.directory / "inventory.json"
        path.unlink()
        path.symlink_to(self.directory / "linger.txt")
        with self.assertRaisesRegex(ValueError, "symlink"):
            self.verify()

    def test_capture_refuses_overwrite(self):
        before = (self.directory / "manifest.json").read_bytes()
        with self.assertRaisesRegex(ValueError, "overwrite"):
            self.capture()
        self.assertEqual((self.directory / "manifest.json").read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
