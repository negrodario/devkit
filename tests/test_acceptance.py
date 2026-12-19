"""Phase 11 checkpoint safety tests; no live Podman, Copier, GitHub or reboot calls."""

from contextlib import redirect_stdout
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from io import StringIO
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
loader = SourceFileLoader(
    "acceptance_checkpoint_tests", str(ROOT / "bin/devkit-acceptance")
)
spec = spec_from_loader(loader.name, loader)
acceptance = module_from_spec(spec)
loader.exec_module(acceptance)


class AcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(StringIO()))
        self.tmp = tempfile.TemporaryDirectory(dir="/tmp/opencode")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.receipt = self.root / "receipt.json"
        self.enterContext(
            patch.object(acceptance, "receipt_path", return_value=self.receipt)
        )

    def scaffolds(self):
        return [
            {
                "project_name": "acc-dj",
                "stack": "react-django",
                "seconds": 120.0,
                "within_target": True,
            },
            {
                "project_name": "acc-nn",
                "stack": "next-node",
                "seconds": 90.0,
                "within_target": True,
            },
            {
                "project_name": "acc-rs",
                "stack": "react-rust",
                "seconds": 300.0,
                "within_target": True,
            },
        ]

    def drill(self, **overrides):
        base = {
            "project_name": "acc-dj",
            "stack": "react-django",
            "recipe_arrived": True,
            "local_edit_kept": True,
            "conflicts": [],
        }
        base.update(overrides)
        return base

    def evidence(self, **overrides):
        base = {
            "inputs": acceptance.fingerprint(),
            "uid": acceptance.os.getuid(),
            "checked_at": "2026-12-19T00:00:00+00:00",
            "reboot_pgtest_checked_at": "2026-12-19T00:00:00+00:00",
            "scaffolds": self.scaffolds(),
            "drill": self.drill(),
        }
        base.update(overrides)
        return base

    # -- add_drill_recipe (pure template patch; real file, no subprocess) ----

    def test_add_drill_recipe_adds_a_shared_recipe_using_the_tilde_operator(self):
        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as tmp:
            clone = Path(tmp)
            target = clone / "template/justfile.jinja"
            target.parent.mkdir(parents=True)
            target.write_text((ROOT / "template/justfile.jinja").read_text())
            acceptance.add_drill_recipe(clone)
            patched = target.read_text()
        self.assertIn(acceptance.DRILL_RECIPE, patched)
        self.assertIn('port_report := "{{', patched)
        self.assertNotIn('"web=" ~ port_base', patched)  # must stay inside {{ }}

    def test_add_drill_recipe_refuses_an_unexpected_shape(self):
        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as tmp:
            clone = Path(tmp)
            target = clone / "template/justfile.jinja"
            target.parent.mkdir(parents=True)
            target.write_text("default:\n    @just --list\n")
            with self.assertRaisesRegex(ValueError, "Unexpected justfile"):
                acceptance.add_drill_recipe(clone)

    def test_add_drill_recipe_refuses_if_already_present(self):
        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as tmp:
            clone = Path(tmp)
            target = clone / "template/justfile.jinja"
            target.parent.mkdir(parents=True)
            target.write_text(
                (ROOT / "template/justfile.jinja")
                .read_text()
                .replace(
                    "default:",
                    f"{acceptance.DRILL_RECIPE}\n    @echo hi\n\ndefault:",
                    1,
                )
            )
            with self.assertRaisesRegex(ValueError, "Unexpected justfile"):
                acceptance.add_drill_recipe(clone)

    # -- cleanup_targets ------------------------------------------------------

    def test_cleanup_targets_filters_demo_and_acc_prefixes_only(self):
        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as tmp:
            directory = Path(tmp) / "projects"
            directory.mkdir()
            for name in ("demo-dj", "acc-rs", "my-real-project"):
                (directory / name).mkdir()
            (directory / ".devkit.lock").touch()
            with (
                patch.object(
                    acceptance.projects, "projects_root", return_value=directory
                ),
                patch.object(
                    acceptance,
                    "run",
                    return_value='["demo-dj", "demo-nn-node-drizzle", "devkit", "my-real-project"]',
                ),
            ):
                local, remote = acceptance.cleanup_targets()
        self.assertEqual(local, ["acc-rs", "demo-dj"])
        self.assertEqual(remote, ["demo-dj", "demo-nn-node-drizzle"])

    def test_cleanup_targets_empty_when_projects_directory_is_absent(self):
        with (
            patch.object(
                acceptance.projects,
                "projects_root",
                return_value=Path("/tmp/opencode/does-not-exist-xyz"),
            ),
            patch.object(acceptance, "run", return_value="[]"),
        ):
            local, remote = acceptance.cleanup_targets()
        self.assertEqual((local, remote), ([], []))

    # -- scopes ----------------------------------------------------------------

    def test_scopes_parses_the_oauth_scopes_header(self):
        headers = (
            "HTTP/2 200\nX-OAuth-Scopes: repo, write:packages ,delete_repo\nOther: x\n"
        )
        with patch.object(acceptance, "run", return_value=headers):
            self.assertEqual(
                acceptance.scopes(), {"repo", "write:packages", "delete_repo"}
            )

    # -- check ---------------------------------------------------------------

    def test_check_refuses_a_dirty_factory_tree_before_touching_anything(self):
        with (
            patch.object(acceptance, "run", return_value=" M bin/devkit-acceptance"),
            patch.object(acceptance, "reboot_safe") as reboot_safe,
            patch.object(acceptance, "cold_scaffold") as cold_scaffold,
            patch.object(acceptance, "run_drill") as run_drill,
            patch.object(acceptance, "save") as save,
        ):
            with self.assertRaisesRegex(ValueError, "Commit and push the factory"):
                acceptance.check()
            reboot_safe.assert_not_called()
            cold_scaffold.assert_not_called()
            run_drill.assert_not_called()
            save.assert_not_called()

    # -- verify ------------------------------------------------------------

    def test_verify_requires_a_receipt(self):
        with self.assertRaisesRegex(ValueError, "check-acceptance"):
            acceptance.verify()

    def test_verify_requires_matching_inputs_and_uid(self):
        self.receipt.write_text(json.dumps(self.evidence(inputs="stale")))
        with self.assertRaisesRegex(ValueError, "stale"):
            acceptance.verify()

    def test_verify_requires_all_three_stacks(self):
        self.receipt.write_text(
            json.dumps(self.evidence(scaffolds=self.scaffolds()[:2]))
        )
        with self.assertRaisesRegex(ValueError, "every stack"):
            acceptance.verify()

    def test_verify_requires_a_clean_drill(self):
        for broken in (
            self.drill(recipe_arrived=False),
            self.drill(local_edit_kept=False),
            self.drill(conflicts=["justfile"]),
        ):
            with self.subTest(broken=broken):
                self.receipt.write_text(json.dumps(self.evidence(drill=broken)))
                with self.assertRaisesRegex(ValueError, "update drill"):
                    acceptance.verify()

    def test_verify_requires_the_reboot_recheck(self):
        self.receipt.write_text(
            json.dumps(self.evidence(reboot_pgtest_checked_at=None))
        )
        with self.assertRaisesRegex(ValueError, "reboot"):
            acceptance.verify()

    def test_verify_requires_local_and_remote_cleanup(self):
        self.receipt.write_text(json.dumps(self.evidence()))
        with patch.object(acceptance, "cleanup_targets", return_value=(["acc-dj"], [])):
            with self.assertRaisesRegex(ValueError, "devkit rm --volumes"):
                acceptance.verify()
        with patch.object(
            acceptance, "cleanup_targets", return_value=([], ["demo-dj"])
        ):
            with self.assertRaisesRegex(ValueError, "delete these demo"):
                acceptance.verify()

    def test_verify_requires_the_delete_repo_scope_to_be_dropped(self):
        self.receipt.write_text(json.dumps(self.evidence()))
        with (
            patch.object(acceptance, "cleanup_targets", return_value=([], [])),
            patch.object(acceptance, "scopes", return_value={"repo", "delete_repo"}),
        ):
            with self.assertRaisesRegex(ValueError, "Drop the delete_repo scope"):
                acceptance.verify()

    def test_verify_passes_with_fresh_matching_evidence_and_finished_cleanup(self):
        self.receipt.write_text(json.dumps(self.evidence()))
        with (
            patch.object(acceptance, "cleanup_targets", return_value=([], [])),
            patch.object(acceptance, "scopes", return_value={"repo"}),
        ):
            acceptance.verify()

    def test_cli_rejects_unknown_command(self):
        result = subprocess.run(
            ["python3", str(ROOT / "bin/devkit-acceptance"), "bogus"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid choice", result.stderr)


if __name__ == "__main__":
    unittest.main()
