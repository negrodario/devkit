"""Phase 9 checkpoint safety tests; no live Podman, GHCR or GitHub calls."""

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
    "scaffold_checkpoint_tests", str(ROOT / "bin/devkit-scaffold")
)
spec = spec_from_loader(loader.name, loader)
scaffold = module_from_spec(spec)
loader.exec_module(scaffold)
SHA = "a" * 40


def mount_target(command):
    return Path(command[command.index("-v") + 1].split(":")[0])


class ScaffoldTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(StringIO()))
        self.tmp = tempfile.TemporaryDirectory(dir="/tmp/opencode")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.receipt = self.root / "receipt.json"
        self.enterContext(
            patch.object(scaffold, "receipt_path", return_value=self.receipt)
        )

    def digests(self):
        return {name: f"sha256:{name}" for name in scaffold.images.NAMES}

    def evidence(self):
        return {
            "inputs": scaffold.fingerprint(),
            "uid": scaffold.os.getuid(),
            "head": SHA,
            "digests": self.digests(),
            "checked_at": "2026-12-17",
        }

    # -- render -----------------------------------------------------------

    def test_render_exercises_all_three_stacks(self):
        calls = []
        with patch.object(
            scaffold,
            "smoke_render",
            side_effect=lambda stack, name, options: calls.append(
                (stack, name, options)
            ),
        ):
            self.assertEqual(scaffold.render(), 3)
        self.assertEqual(
            {call[0] for call in calls}, {"react-django", "next-node", "react-rust"}
        )
        self.assertEqual(len({call[1] for call in calls}), 3)

    def fake_render_command(self, files):
        def side_effect(command, **kwargs):
            target = mount_target(command) / command[command.index("new") + 2]
            target.mkdir(parents=True)
            (target / ".copier-answers.yml").write_text(
                f"stack: {command[command.index('new') + 1]}\n"
            )
            (target / ".env.example").write_text("DEVKIT_GENERATE_PASSWORD=x\n")
            for name in files:
                path = target / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("placeholder\n")
            return ""

        return side_effect

    def test_smoke_render_accepts_a_well_formed_project(self):
        with patch.object(
            scaffold,
            "run",
            side_effect=self.fake_render_command(["backend/pyproject.toml"]),
        ):
            scaffold.smoke_render("react-django", "scaffold-smoke-dj", {})

    def test_smoke_render_rejects_wrong_stack_or_leftover_env_or_git(self):
        with patch.object(
            scaffold,
            "run",
            side_effect=self.fake_render_command(["backend/pyproject.toml"]),
        ):
            with self.assertRaisesRegex(ValueError, "application file"):
                scaffold.smoke_render("next-node", "scaffold-smoke-dj", {})

        def leaves_env(command, **kwargs):
            target = mount_target(command) / command[command.index("new") + 2]
            target.mkdir(parents=True)
            (target / ".copier-answers.yml").write_text("stack: react-django\n")
            (target / ".env.example").write_text("x\n")
            (target / ".env").write_text("secret\n")
            (target / "backend").mkdir(parents=True)
            (target / "backend/pyproject.toml").write_text("x\n")
            return ""

        with patch.object(scaffold, "run", side_effect=leaves_env):
            with self.assertRaisesRegex(ValueError, "environment example"):
                scaffold.smoke_render("react-django", "scaffold-smoke-dj", {})

    # -- registry / GitHub checks ------------------------------------------

    def test_registry_inventory_requires_source_label_current_fingerprint_and_every_tag(
        self,
    ):
        fingerprint = "f" * 64

        def inspect(command, **kwargs):
            reference = command[2]
            return json.dumps(
                {
                    "Labels": {
                        "org.opencontainers.image.source": scaffold.images.SOURCE,
                        "io.devkit.inputs": fingerprint,
                    },
                    "Digest": "sha256:"
                    + reference.rsplit("/devkit-", 1)[1].split(":")[0],
                }
            )

        versions = scaffold.images.pins()
        with (
            patch.object(scaffold, "run", side_effect=inspect),
            patch.object(scaffold.images, "fingerprint", return_value=fingerprint),
        ):
            result = scaffold.registry_inventory(versions)
        self.assertEqual(set(result), set(scaffold.images.NAMES))

        def wrong_source(command, **kwargs):
            data = json.loads(inspect(command))
            data["Labels"]["org.opencontainers.image.source"] = (
                "https://example.invalid"
            )
            return json.dumps(data)

        with (
            patch.object(scaffold, "run", side_effect=wrong_source),
            patch.object(scaffold.images, "fingerprint", return_value=fingerprint),
        ):
            with self.assertRaisesRegex(ValueError, "source label"):
                scaffold.registry_inventory(versions)

        with (
            patch.object(scaffold, "run", side_effect=inspect),
            patch.object(scaffold.images, "fingerprint", return_value="stale"),
        ):
            with self.assertRaisesRegex(ValueError, "do not match"):
                scaffold.registry_inventory(versions)

    def test_workflow_green_requires_matching_sha_and_success_for_every_workflow(self):
        def good(command, **kwargs):
            return json.dumps(
                [{"headSha": SHA, "status": "completed", "conclusion": "success"}]
            )

        with patch.object(scaffold, "run", side_effect=good):
            scaffold.workflow_green(SHA)

        def failing(command, **kwargs):
            return json.dumps(
                [{"headSha": SHA, "status": "completed", "conclusion": "failure"}]
            )

        with patch.object(scaffold, "run", side_effect=failing):
            with self.assertRaisesRegex(ValueError, "not green"):
                scaffold.workflow_green(SHA)

        with patch.object(scaffold, "run", return_value="[]"):
            with self.assertRaisesRegex(ValueError, "not green"):
                scaffold.workflow_green(SHA)

    # -- check / verify -----------------------------------------------------

    def test_check_refuses_a_dirty_tree_before_saving_evidence(self):
        with (
            patch.object(scaffold, "render", return_value=3),
            patch.object(scaffold.images, "pins", return_value={}),
            patch.object(scaffold, "registry_inventory", return_value=self.digests()),
            patch.object(scaffold, "run", return_value=" M bin/devkit-scaffold"),
            patch.object(scaffold, "workflow_green") as green,
            patch.object(scaffold, "save") as save,
        ):
            with self.assertRaisesRegex(ValueError, "Commit and push"):
                scaffold.check()
            green.assert_not_called()
            save.assert_not_called()

    def test_check_saves_evidence_only_once_everything_passes(self):
        calls = iter([SHA, ""])
        with (
            patch.object(scaffold, "render", return_value=3),
            patch.object(scaffold.images, "pins", return_value={}),
            patch.object(scaffold, "registry_inventory", return_value=self.digests()),
            patch.object(scaffold, "run", side_effect=lambda command: next(calls)),
            patch.object(scaffold, "workflow_green") as green,
            patch.object(scaffold, "save") as save,
        ):
            scaffold.check()
            green.assert_called_once_with(SHA)
        self.assertEqual(save.call_args.args[0]["head"], SHA)
        self.assertEqual(save.call_args.args[0]["digests"], self.digests())

    def test_verify_requires_a_receipt_matching_inputs_uid_head_and_clean_tree(self):
        with patch.object(scaffold, "run") as run:
            with self.assertRaisesRegex(ValueError, "check-scaffold"):
                scaffold.verify()
            run.assert_not_called()
        self.receipt.write_text(json.dumps({**self.evidence(), "inputs": "stale"}))
        with self.assertRaisesRegex(ValueError, "stale"):
            scaffold.verify()

    def test_verify_detects_head_drift_dirty_tree_and_registry_changes(self):
        self.receipt.write_text(json.dumps(self.evidence()))
        with patch.object(scaffold, "run", side_effect=["b" * 40]):
            with self.assertRaisesRegex(ValueError, "HEAD changed"):
                scaffold.verify()
        with patch.object(scaffold, "run", side_effect=[SHA, " M x"]):
            with self.assertRaisesRegex(ValueError, "uncommitted"):
                scaffold.verify()
        with (
            patch.object(scaffold, "run", side_effect=[SHA, ""]),
            patch.object(scaffold.images, "pins", return_value={}),
            patch.object(
                scaffold, "registry_inventory", return_value={"base": "changed"}
            ),
        ):
            with self.assertRaisesRegex(ValueError, "GHCR images changed"):
                scaffold.verify()

    def test_verify_passes_with_fresh_matching_evidence(self):
        self.receipt.write_text(json.dumps(self.evidence()))
        with (
            patch.object(scaffold, "run", side_effect=[SHA, ""]),
            patch.object(scaffold.images, "pins", return_value={}),
            patch.object(scaffold, "registry_inventory", return_value=self.digests()),
            patch.object(scaffold, "workflow_green") as green,
        ):
            scaffold.verify()
            green.assert_called_once_with(SHA)

    def test_cli_rejects_unknown_command(self):
        result = subprocess.run(
            ["python3", str(ROOT / "bin/devkit-scaffold"), "bogus"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid choice", result.stderr)


if __name__ == "__main__":
    unittest.main()
