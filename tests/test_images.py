"""Dependency-free image driver tests; no Podman or network calls."""

from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
loader = SourceFileLoader("devkit_images", str(ROOT / "bin/devkit-images"))
spec = spec_from_loader(loader.name, loader)
images = module_from_spec(spec)
loader.exec_module(images)


class ImageTests(unittest.TestCase):
    def setUp(self):
        self.versions = images.pins()

    def test_language_tags(self):
        self.assertEqual(images.language_tag("base", self.versions), "trixie")
        self.assertEqual(images.language_tag("node", self.versions), "24")
        self.assertEqual(images.language_tag("python", self.versions), "3.14")
        self.assertEqual(images.language_tag("rust", self.versions), "1.100")
        self.assertEqual(images.language_tag("scaffold", self.versions), "9.19.1")

    def test_pin_parser_rejects_shell_and_duplicates(self):
        for content in ("NODE_VERSION=$(id)\n", "X=1\nX=2\n", "export X=1\n"):
            with self.subTest(content=content):
                with patch.object(Path, "read_text", return_value=content):
                    with self.assertRaises(ValueError):
                        images.pins()

    def test_build_arguments_are_separate_and_three_tags(self):
        calls = []
        with (
            patch.object(
                images, "run", side_effect=lambda command, **kw: calls.append(command)
            ),
            patch.object(images, "inspect", return_value={"Id": "built-id"}),
        ):
            images.build(images.NAMES, self.versions)
        build_calls = [call for call in calls if call[:2] == ["podman", "build"]]
        self.assertEqual(len(build_calls), 5)
        for name, call in zip(images.NAMES, build_calls):
            context, containerfile = images.build_inputs(name)
            self.assertEqual(call[:3], ["podman", "build", "--pull=missing"])
            self.assertEqual(call[3:5], ["--file", str(containerfile)])
            self.assertEqual(call.count("--tag"), 3)
            self.assertIn(images.image(name), call)
            self.assertIn(
                images.image(name, images.language_tag(name, self.versions)), call
            )
            self.assertIn("RUST_VERSION=1.100.1", call)
            self.assertIn(f"BASE_IMAGE={images.LOCAL_BASE}", call)
            self.assertEqual(call[-1], str(context))

    def test_build_forces_latest_tag_onto_the_image_just_built(self):
        tag_calls = []
        with (
            patch.object(
                images,
                "run",
                side_effect=lambda command, **kw: tag_calls.append(command),
            ),
            patch.object(images, "inspect", return_value={"Id": "built-id"}),
        ):
            images.build(("base",), self.versions)
        retag = [
            call
            for call in tag_calls
            if call[:2] == ["podman", "tag"]
            and call[-1] == images.image("base", "latest")
        ]
        self.assertEqual(
            retag, [["podman", "tag", "built-id", images.image("base", "latest")]]
        )

    def test_build_tags_local_base_alias_only_for_base_itself(self):
        self.assertTrue(images.LOCAL_BASE.startswith("localhost/"))
        tag_calls = []
        with (
            patch.object(
                images,
                "run",
                side_effect=lambda command, **kw: tag_calls.append(command),
            ),
            patch.object(images, "inspect", return_value={"Id": "built-id"}),
        ):
            images.build(("base", "node"), self.versions)
        local_base_retags = [
            c
            for c in tag_calls
            if c[:2] == ["podman", "tag"] and c[-1] == images.LOCAL_BASE
        ]
        self.assertEqual(
            local_base_retags, [["podman", "tag", "built-id", images.LOCAL_BASE]]
        )

    def test_build_rejects_a_latest_tag_that_still_does_not_match(self):
        with (
            patch.object(images, "run"),
            patch.object(
                images, "inspect", side_effect=[{"Id": "built-id"}, {"Id": "stale-id"}]
            ),
        ):
            with self.assertRaisesRegex(ValueError, "does not match"):
                images.build(("base",), self.versions)

    def test_build_inputs_scaffold_uses_root_context(self):
        context, containerfile = images.build_inputs("scaffold")
        self.assertEqual(context, ROOT)
        self.assertEqual(containerfile, ROOT / "images/scaffold/Containerfile")
        context, containerfile = images.build_inputs("node")
        self.assertEqual(context, ROOT / "images/node")
        self.assertEqual(containerfile, ROOT / "images/node/Containerfile")

    def metadata(self, name):
        return {
            "Id": f"sha256:{name}",
            "Config": {
                "User": "dev",
                "WorkingDir": images.WORKDIR.get(name, "/workspace"),
                "Entrypoint": images.ENTRYPOINT.get(name, ["tini", "--"]),
                "Labels": {
                    "org.opencontainers.image.source": images.SOURCE,
                    "io.devkit.inputs": images.fingerprint(),
                    "io.devkit.build-date": "20261216",
                },
            },
            "RepoTags": [
                images.image(name, tag)
                for tag in (
                    "latest",
                    "20261216",
                    images.language_tag(name, self.versions),
                )
            ],
        }

    def test_inventory_checks_all_images(self):
        with patch.object(
            images,
            "inspect",
            side_effect=lambda ref: self.metadata(
                ref.rsplit("/devkit-", 1)[1].split(":")[0]
            ),
        ):
            ids = images.inventory(self.versions)
        self.assertEqual(set(ids), set(images.NAMES))

    def test_inventory_rejects_stale_missing_or_root_images(self):
        for mutation in (
            lambda data: data["Config"]["Labels"].update({"io.devkit.inputs": "old"}),
            lambda data: data["Config"].update({"User": "root"}),
            lambda data: data["Config"].update({"Entrypoint": []}),
            lambda data: data["Config"]["Labels"].pop(
                "org.opencontainers.image.source"
            ),
            lambda data: data["RepoTags"].pop(),
        ):
            data = self.metadata("base")
            mutation(data)
            with patch.object(images, "inspect", return_value=data):
                with self.assertRaises(ValueError):
                    images.inventory(self.versions)

    def test_version_boundary(self):
        images.require_version("v24.15.0", "v", "24")
        images.require_version("uv 0.13.10 (abc)", "uv ", "0.13.10")
        with self.assertRaises(ValueError):
            images.require_version("v240.1.0", "v", "24")
        with self.assertRaises(ValueError):
            images.require_version("bun 1.4.50", "bun ", "1.4.5")

    def test_verify_is_read_only_and_requires_matching_evidence(self):
        ids = {name: f"sha256:{name}" for name in images.NAMES}
        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as tmp:
            path = Path(tmp) / "receipt.json"
            with (
                patch.object(images, "inventory", return_value=ids),
                patch.object(images, "receipt_path", return_value=path),
                patch.object(images, "run") as runner,
            ):
                with self.assertRaisesRegex(ValueError, "Run just check-images"):
                    images.verify(self.versions)
                evidence = {
                    "inputs": images.fingerprint(),
                    "images": ids,
                    "uid": images.os.getuid(),
                    "gid": images.os.getgid(),
                    "checked_at": "2026-12-16",
                }
                path.write_text(json.dumps(evidence))
                images.verify(self.versions)
                evidence["images"] = {"base": "replaced"}
                path.write_text(json.dumps(evidence))
                with self.assertRaisesRegex(ValueError, "stale"):
                    images.verify(self.versions)
                runner.assert_not_called()

    def test_push_requires_current_inventory_and_pushes_every_tag(self):
        ids = {name: name for name in images.NAMES}
        pushed = []
        data_by_name = {
            name: {
                "RepoTags": [
                    images.image(name, tag)
                    for tag in (
                        "latest",
                        "20261216",
                        images.language_tag(name, self.versions),
                    )
                ]
            }
            for name in images.NAMES
        }
        with (
            patch.object(images, "inventory", return_value=ids),
            patch.object(
                images,
                "inspect",
                side_effect=lambda ref: data_by_name[
                    ref.rsplit("/devkit-", 1)[1].split(":")[0]
                ],
            ),
            patch.object(
                images, "run", side_effect=lambda command: pushed.append(command)
            ),
        ):
            images.push(self.versions)
        self.assertEqual(len(pushed), 3 * len(images.NAMES))
        for command in pushed:
            self.assertEqual(command[:2], ["podman", "push"])

    def test_push_skips_the_local_only_base_alias(self):
        ids = {name: name for name in images.NAMES}
        pushed = []
        data_by_name = {
            name: {
                "RepoTags": [
                    images.image(name, tag)
                    for tag in (
                        "latest",
                        "20261216",
                        images.language_tag(name, self.versions),
                    )
                ]
            }
            for name in images.NAMES
        }
        # Reproduces the bug: `build()` also tags LOCAL_BASE onto "base",
        # so its RepoTags carry a local-only reference that is not pushable.
        data_by_name["base"]["RepoTags"].append(images.LOCAL_BASE)
        with (
            patch.object(images, "inventory", return_value=ids),
            patch.object(
                images,
                "inspect",
                side_effect=lambda ref: data_by_name[
                    ref.rsplit("/devkit-", 1)[1].split(":")[0]
                ],
            ),
            patch.object(
                images, "run", side_effect=lambda command: pushed.append(command)
            ),
        ):
            images.push(self.versions)
        self.assertEqual(len(pushed), 3 * len(images.NAMES))
        self.assertNotIn(["podman", "push", images.LOCAL_BASE], pushed)

    def test_publish_builds_then_pushes_in_one_call_with_no_gap(self):
        calls = []
        with (
            patch.object(
                images,
                "build",
                side_effect=lambda names, v: calls.append(("build", names)),
            ),
            patch.object(images, "push", side_effect=lambda v: calls.append(("push",))),
        ):
            images.publish(self.versions)
        self.assertEqual(calls, [("build", images.NAMES), ("push",)])

    def test_invalid_build_name_has_no_side_effects(self):
        result = subprocess.run(
            ["python3", str(ROOT / "bin/devkit-images"), "build", "../bad"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("invalid choice", result.stderr)

    def runtime_output(self, name, command):
        keys = {
            "base": [("just ", "JUST_VERSION")],
            "node": [
                ("v", "NODE_VERSION"),
                ("", "COREPACK_VERSION"),
                ("pnpm ", "PNPM_VERSION"),
                ("bun ", "BUN_VERSION"),
            ],
            "python": [
                ("Python ", "PYTHON_VERSION"),
                ("uv ", "UV_VERSION"),
                ("uvx ", "UV_VERSION"),
            ],
            "rust": [
                ("rustc ", "RUST_VERSION"),
                ("bacon ", "BACON_VERSION"),
                ("cargo-watch ", "CARGO_WATCH_VERSION"),
                ("sccache ", "SCCACHE_VERSION"),
                ("sqlx-cli ", "SQLX_CLI_VERSION"),
            ],
            "scaffold": [("copier ", "COPIER_VERSION")],
        }
        return "\n".join(prefix + self.versions[key] for prefix, key in keys[name])

    def test_check_records_only_successful_current_images(self):
        def ownership_run(command):
            mount = command[command.index("-v") + 1]
            (Path(mount.split(":")[0]) / "owner-test").touch()

        ids = {name: name for name in images.NAMES}
        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as tmp:
            path = Path(tmp) / "images.json"
            with (
                patch.object(images, "inventory", return_value=ids),
                patch.object(images, "receipt_path", return_value=path),
                patch.object(images, "runtime", side_effect=self.runtime_output),
                patch.object(images, "scaffold_smoke_render"),
                patch.object(images, "run", side_effect=ownership_run),
            ):
                images.check(self.versions)
            self.assertEqual(json.loads(path.read_text())["images"], ids)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_check_does_not_write_evidence_on_runtime_failure(self):
        with tempfile.TemporaryDirectory(dir="/tmp/opencode") as tmp:
            path = Path(tmp) / "images.json"
            with (
                patch.object(images, "inventory", return_value={}),
                patch.object(images, "receipt_path", return_value=path),
                patch.object(images, "runtime", return_value="wrong-version"),
            ):
                with self.assertRaises(ValueError):
                    images.check(self.versions)
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
