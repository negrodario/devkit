"""Project lifecycle tests; no real services, registry, GitHub, or user Git config."""

from contextlib import redirect_stdout
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from io import StringIO
import os
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
loader = SourceFileLoader("projects_tests", str(ROOT / "bin/devkit-projects"))
spec = spec_from_loader(loader.name, loader)
projects = module_from_spec(spec)
loader.exec_module(projects)


class ProjectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(
            prefix="devkit-unit-", dir="/tmp/opencode"
        )
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.root_patch = patch.object(projects, "ROOT", self.root)
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)

    def make_project(self, name="sample", port=20000):
        path = self.root / "projects" / name
        path.mkdir(parents=True)
        (path / ".copier-answers.yml").write_text(
            f"project_name: {name}\nstack: react-django\nport_base: {port}\n"
        )
        (path / ".git").mkdir()
        (path / "deploy/quadlet").mkdir(parents=True)
        return path

    def test_name_validation_blocks_traversal_options_and_shell(self):
        for name in ("x", "../other", "/tmp/x", "--force", "UPPER", "xx;id", "a" * 32):
            with self.subTest(name=name), self.assertRaises(ValueError):
                projects.project(name)
        self.assertEqual(projects.project("valid-name2").name, "valid-name2")

    def test_project_and_root_symlinks_are_rejected(self):
        (self.root / "projects").symlink_to(self.root)
        with self.assertRaises(ValueError):
            projects.project("sample")
        (self.root / "projects").unlink()
        (self.root / "projects").mkdir()
        (self.root / "projects/sample").symlink_to(self.root)
        with self.assertRaises(ValueError):
            projects.project("sample")

    def test_port_allocation_skips_answers_and_any_socket_in_block(self):
        self.make_project(port=20000)
        with patch.object(projects, "listening_ports", return_value={20019, 20025}):
            self.assertEqual(projects.allocate_port(), 20030)

    def test_socket_parser_includes_ipv6_and_wildcards(self):
        output = (
            "LISTEN 0 4096 127.0.0.1:20001 0.0.0.0:*\nLISTEN 0 4096 [::]:20012 [::]:*\n"
        )
        with patch.object(projects, "run", return_value=SimpleNamespace(stdout=output)):
            self.assertEqual(projects.listening_ports(), {20001, 20012})

    def test_unknown_directories_fail_closed_for_allocator(self):
        (self.root / "projects/unknown").mkdir(parents=True)
        with self.assertRaises(FileNotFoundError):
            projects.allocate_port()

    def test_answers_reject_duplicates_or_wrong_name(self):
        path = self.make_project()
        with (path / ".copier-answers.yml").open("a") as handle:
            handle.write("port_base: 20010\n")
        with self.assertRaises(ValueError):
            projects.answers(path)
        (path / ".copier-answers.yml").write_text(
            "project_name: another\nstack: react-django\nport_base: 20000\n"
        )
        with self.assertRaises(ValueError):
            projects.answers(path)

    def test_next_answers_preserve_and_validate_runtime_orm(self):
        path = self.make_project()
        source = path / ".copier-answers.yml"
        source.write_text(
            "project_name: sample\nstack: next-node\nport_base: 20000\n"
            "js_runtime: bun\norm: prisma\n"
        )
        self.assertEqual(projects.answers(path)["js_runtime"], "bun")
        self.assertEqual(projects.answers(path)["orm"], "prisma")
        for invalid in (
            "js_runtime: deno\norm: prisma\n",
            "js_runtime: node\norm: other\n",
            "",
            "js_runtime: node\norm: prisma\norm: drizzle\n",
        ):
            source.write_text(
                "project_name: sample\nstack: next-node\nport_base: 20000\n" + invalid
            )
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                projects.answers(path)

    def test_copier_command_uses_safe_mode_and_separate_arguments(self):
        command = projects.render_command(
            self.root / "destination",
            "react-rust",
            "example",
            20000,
            {"backend_framework": "actix"},
        )
        self.assertIn("--skip-tasks", command)
        self.assertIn("--vcs-ref=HEAD", command)
        self.assertNotIn("--trust", command)
        self.assertNotIn("--trust=false", command)
        self.assertIn("backend_framework=actix", command)
        self.assertEqual(command.count("-d"), 4)

    def test_rust_answers_require_and_preserve_valid_framework(self):
        path = self.make_project()
        source = path / ".copier-answers.yml"
        for framework in ("axum", "actix"):
            source.write_text(
                "project_name: sample\nstack: react-rust\nport_base: 20000\n"
                f"backend_framework: {framework}\n"
            )
            self.assertEqual(projects.answers(path)["backend_framework"], framework)
        source.write_text("project_name: sample\nstack: react-rust\nport_base: 20000\n")
        with self.assertRaisesRegex(ValueError, "Rust framework"):
            projects.answers(path)

    def test_existing_directory_blocks_new_before_any_external_calls(self):
        self.make_project()
        args = projects.parser().parse_args(
            ["new", "react-django", "sample", "--no-github"]
        )
        with patch.object(projects, "run") as runner:
            with self.assertRaisesRegex(ValueError, "already exists"):
                projects.new(args)
            runner.assert_not_called()

    def test_next_cache_collision_blocks_rendering(self):
        args = projects.parser().parse_args(
            ["new", "next-node", "sample", "--no-github"]
        )

        def resource_query(command, **kwargs):
            return SimpleNamespace(
                returncode=0 if command[-1] == "dk-sample-js-cache" else 1
            )

        with (
            patch.object(projects, "run", side_effect=resource_query) as runner,
            patch.object(projects, "allocate_port") as allocate,
            patch.object(projects, "units_path", return_value=self.root / "absent"),
        ):
            with self.assertRaisesRegex(ValueError, "existing volume"):
                projects.new(args)
            allocate.assert_not_called()
            self.assertTrue(
                all(call.args[0][0] == "podman" for call in runner.call_args_list)
            )

    def test_rust_cache_collision_blocks_rendering(self):
        args = projects.parser().parse_args(
            ["new", "react-rust", "sample", "--no-github"]
        )
        for suffix in ("cargo", "target", "sccache", "pnpm-cache"):
            with (
                self.subTest(suffix=suffix),
                patch.object(
                    projects,
                    "run",
                    side_effect=lambda command, **kwargs: SimpleNamespace(
                        returncode=0 if command[-1] == f"dk-sample-{suffix}" else 1
                    ),
                ),
                patch.object(projects, "allocate_port") as allocate,
                patch.object(projects, "units_path", return_value=self.root / "absent"),
            ):
                with self.assertRaisesRegex(ValueError, "existing volume"):
                    projects.new(args)
                allocate.assert_not_called()

    def test_stack_specific_options_are_validated_before_side_effects(self):
        args = projects.parser().parse_args(
            ["new", "react-django", "sample", "--runtime", "bun"]
        )
        with patch.object(projects, "run") as runner:
            with self.assertRaisesRegex(ValueError, "only to next-node"):
                projects.new(args)
            runner.assert_not_called()
        self.assertFalse((self.root / "projects").exists())

    def test_cancel_removal_changes_nothing(self):
        path = self.make_project()
        args = projects.parser().parse_args(["rm", "sample", "--volumes"])
        with (
            patch.object(
                projects, "validate_units", return_value=(self.root / "absent", [])
            ),
            patch.object(projects, "resources", return_value=False),
            patch.object(projects, "run") as runner,
            patch("builtins.input", return_value="no"),
            redirect_stdout(StringIO()),
        ):
            projects.remove(args)
            runner.assert_not_called()
        self.assertTrue(path.exists())

    def test_confirmed_removal_preserves_volumes_by_default(self):
        path = self.make_project()
        args = projects.parser().parse_args(["rm", "sample"])
        with (
            patch.object(
                projects, "validate_units", return_value=(self.root / "absent", [])
            ),
            patch.object(projects, "resources", return_value=False),
            patch.object(projects, "run") as runner,
            patch("builtins.input", return_value="sample"),
            redirect_stdout(StringIO()),
        ):
            projects.remove(args)
            runner.assert_not_called()
        self.assertFalse(path.exists())

    def test_next_removal_deletes_only_declared_db_and_cache_volumes(self):
        path = self.make_project()
        (path / ".copier-answers.yml").write_text(
            "project_name: sample\nstack: next-node\nport_base: 20000\n"
            "js_runtime: node\norm: drizzle\n"
        )
        for suffix in ("pgdata", "js-cache"):
            (path / f"deploy/quadlet/dk-sample-{suffix}.volume").write_text(
                "[Volume]\n"
            )
        args = projects.parser().parse_args(["rm", "sample", "--volumes"])
        with (
            patch.object(
                projects, "validate_units", return_value=(self.root / "absent", [])
            ),
            patch.object(projects, "resources", return_value=False),
            patch.object(
                projects, "run", return_value=SimpleNamespace(returncode=0)
            ) as runner,
            patch("builtins.input", return_value="sample"),
            redirect_stdout(StringIO()),
        ):
            projects.remove(args)
            removed = {
                tuple(call.args[0])
                for call in runner.call_args_list
                if call.args[0][:3] == ["podman", "volume", "rm"]
            }
            self.assertEqual(
                removed,
                {
                    ("podman", "volume", "rm", "dk-sample-pgdata"),
                    ("podman", "volume", "rm", "dk-sample-js-cache"),
                },
            )
        self.assertFalse(path.exists())

    def test_rust_removal_deletes_only_declared_runtime_volumes(self):
        path = self.make_project()
        (path / ".copier-answers.yml").write_text(
            "project_name: sample\nstack: react-rust\nport_base: 20000\n"
            "backend_framework: axum\n"
        )
        suffixes = ("pgdata", "cargo", "target", "sccache", "pnpm-cache")
        for suffix in suffixes:
            (path / f"deploy/quadlet/dk-sample-{suffix}.volume").write_text(
                "[Volume]\n"
            )
        with (
            patch.object(
                projects, "validate_units", return_value=(self.root / "absent", [])
            ),
            patch.object(projects, "resources", return_value=False),
            patch.object(
                projects, "run", return_value=SimpleNamespace(returncode=0)
            ) as run,
            patch("builtins.input", return_value="sample"),
        ):
            projects.remove(projects.parser().parse_args(["rm", "sample", "--volumes"]))
        removed = {
            call.args[0][-1]
            for call in run.call_args_list
            if call.args[0][:3] == ["podman", "volume", "rm"]
        }
        self.assertEqual(removed, {f"dk-sample-{suffix}" for suffix in suffixes})

    def test_unmarked_units_cannot_be_removed(self):
        path = self.make_project()
        units = self.root / "units"
        units.mkdir()
        with patch.object(projects, "units_path", return_value=units):
            with self.assertRaisesRegex(ValueError, "do not belong"):
                projects.validate_units(path)

    def test_pod_resources_allow_declared_application_containers_only(self):
        path = self.make_project()
        for service in ("db", "api", "web"):
            (path / f"deploy/quadlet/dk-sample-{service}.container").write_text(
                "[Container]\n"
            )
        import json

        info = {
            "Labels": {"io.devkit.root": str(path)},
            "Containers": [
                {"Name": f"dk-sample-{s}"} for s in ("infra", "db", "api", "web")
            ],
        }
        for extra in (False, True):
            if extra:
                info["Containers"].append({"Name": "unrelated"})
            with patch.object(
                projects,
                "run",
                side_effect=[
                    SimpleNamespace(stdout="dk-sample\tRunning\n"),
                    SimpleNamespace(stdout=json.dumps([info])),
                ],
            ):
                if extra:
                    with self.assertRaisesRegex(ValueError, "unexpected containers"):
                        projects.resources("sample")
                else:
                    self.assertTrue(projects.resources("sample"))

    def test_open_session_has_four_tabs_and_explicit_environment_activation(self):
        text = projects.session_text(self.root / "projects/sample")
        self.assertEqual(text.count("new_tab "), 4)
        self.assertIn("NVIM_APPNAME=nvim-negro", text)
        self.assertIn("mise hook-env --force --shell zsh", text)
        self.assertIn("direnv export zsh", text)
        self.assertIn("exec just logs", text)
        self.assertIn("launch zsh -l", text)

    def test_install_hook_does_not_overwrite_existing_hook(self):
        path = self.make_project()
        hooks = path / ".git/hooks"
        hooks.mkdir()
        (hooks / "pre-commit").write_text("user hook\n")
        with patch.object(projects, "run") as runner:
            with self.assertRaisesRegex(ValueError, "overwrite"):
                projects.install_hook(path)
            runner.assert_not_called()
        self.assertEqual((hooks / "pre-commit").read_text(), "user hook\n")

    def test_hook_runs_global_before_project_without_recursion(self):
        path = self.root / "isolated-repo"
        global_dir = self.root / "global-hooks"
        bin_dir = self.root / "bin"
        for directory in (path, global_dir, bin_dir):
            directory.mkdir()
        log = self.root / "order.txt"
        # Mimics the current global hook's git-path/self test.
        global_hook = global_dir / "pre-commit"
        global_hook.write_text(
            "#!/usr/bin/env bash\nset -euo pipefail\n"
            f"echo global >> '{log}'\n"
            'repo_hook="$(git rev-parse --git-path hooks/pre-commit)"\n'
            'if [[ "$repo_hook" -ef "$0" ]]; then :; '
            'else exec "$repo_hook"; fi\n'
        )
        global_hook.chmod(0o755)
        stub = bin_dir / "pre-commit"
        stub.write_text(
            f'#!/usr/bin/env bash\nif [[ "$1" == run ]]; then echo project >> "{log}"; fi\n'
        )
        stub.chmod(0o755)
        config = self.root / "global.gitconfig"
        config.write_text(f"[core]\n\thooksPath = {global_dir}\n")
        env = {
            "HOME": str(self.root),
            "GIT_CONFIG_GLOBAL": str(config),
            "GIT_CONFIG_NOSYSTEM": "1",
            "PATH": str(bin_dir) + os.pathsep + os.environ["PATH"],
        }
        with patch.dict(os.environ, env):
            subprocess.run(
                ["git", "init", "-q", "-b", "main"], cwd=path, check=True, timeout=10
            )
            projects.install_hook(path)
            subprocess.run(
                ["git", "hook", "run", "pre-commit"], cwd=path, check=True, timeout=10
            )
        self.assertEqual(log.read_text().splitlines(), ["global", "project"])


if __name__ == "__main__":
    unittest.main()
