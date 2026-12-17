"""Phase 7 matrix/evidence safety tests; no real services, credentials or GitHub."""

from contextlib import redirect_stdout
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
import json
from io import StringIO
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError


ROOT = Path(__file__).resolve().parents[1]
loader = SourceFileLoader("next_checkpoint_tests", str(ROOT / "bin/devkit-next"))
spec = spec_from_loader(loader.name, loader)
next_gate = module_from_spec(spec)
loader.exec_module(next_gate)
SHA = "a" * 40


class NextTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(StringIO()))
        self.tmp = tempfile.TemporaryDirectory(dir="/tmp/opencode")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.receipt = self.root / "receipt.json"
        patcher = patch.object(next_gate, "receipt_path", return_value=self.receipt)
        patcher.start()
        self.addCleanup(patcher.stop)

    def rows(self):
        return [
            {
                "project_name": f"demo-{runtime}-{orm}",
                "stack": "next-node",
                "js_runtime": runtime,
                "orm": orm,
                "port_base": 20000 + 10 * index,
                "source": "snapshot",
            }
            for index, (runtime, orm) in enumerate(sorted(next_gate.VARIANTS))
        ]

    def evidence(self):
        return {
            "inputs": next_gate.fingerprint(),
            "uid": next_gate.os.getuid(),
            "automated": True,
            "projects": self.rows(),
            "checked_at": "2026-12-17",
            "hmr_confirmed_by_user": True,
            "signed_default": {"repository": "negrodario/demo-next", "head": SHA},
        }

    def test_matrix_requires_all_four_combinations_and_unique_ports_names(self):
        next_gate.validate_matrix(self.rows())
        invalid = [[], self.rows()[:3], [None] * 4]
        for key, value in (
            ("js_runtime", "node"),
            ("orm", "prisma"),
            ("project_name", self.rows()[1]["project_name"]),
            ("port_base", self.rows()[1]["port_base"]),
            ("port_base", 80),
            ("port_base", "20000"),
            ("project_name", "../outside"),
        ):
            rows = self.rows()
            rows[0][key] = value
            if rows == self.rows():
                continue
            invalid.append(rows)
        for rows in invalid:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                next_gate.validate_matrix(rows)

    def test_snapshot_rejects_staged_environment_before_reading_it(self):
        for filename in (".env", "app/.env.local", "../outside", "/etc/passwd"):
            with (
                self.subTest(filename=filename),
                patch(
                    "subprocess.check_output", return_value=(filename + "\0").encode()
                ),
            ):
                with self.assertRaises(ValueError):
                    next_gate.snapshot(self.root)

    def test_snapshot_hashes_only_git_listed_regular_files(self):
        (self.root / "source.ts").write_text("export {};\n")
        (self.root / ".env").write_text("must never be read")
        with patch("subprocess.check_output", return_value=b"source.ts\0"):
            before = next_gate.snapshot(self.root)
            (self.root / "source.ts").write_text("export const changed = true;\n")
            self.assertNotEqual(next_gate.snapshot(self.root), before)
        (self.root / "link.ts").symlink_to(self.root / ".env")
        with patch("subprocess.check_output", return_value=b"link.ts\0"):
            with self.assertRaisesRegex(ValueError, "regular"):
                next_gate.snapshot(self.root)

    def test_missing_stale_or_unconfirmed_receipt_does_not_query_services(self):
        with patch.object(next_gate, "run") as run:
            with self.assertRaisesRegex(ValueError, "check-next"):
                next_gate.verify()
            for key, value in (
                ("inputs", "old"),
                ("automated", False),
                ("hmr_confirmed_by_user", False),
            ):
                evidence = self.evidence()
                evidence[key] = value
                self.receipt.write_text(json.dumps(evidence))
                with self.subTest(key=key), self.assertRaises(ValueError):
                    next_gate.verify()
            run.assert_not_called()

    def test_complete_never_invents_hmr_confirmation(self):
        with (
            patch.object(next_gate, "load") as load,
            patch.object(next_gate, "save") as save,
        ):
            with self.assertRaisesRegex(ValueError, "Confirm browser HMR"):
                next_gate.complete("demo-next", False)
            load.assert_not_called()
            save.assert_not_called()

    def test_failed_matrix_never_writes_a_passing_receipt(self):
        rows = self.rows()
        with (
            patch.object(next_gate.projects, "project", return_value=self.root),
            patch.object(next_gate.projects, "answers", side_effect=rows),
            patch.object(
                next_gate,
                "run",
                side_effect=subprocess.CalledProcessError(1, ["just", "up"]),
            ),
            patch.object(next_gate, "save") as save,
        ):
            with self.assertRaises(subprocess.CalledProcessError):
                next_gate.matrix([row["project_name"] for row in rows])
            save.assert_not_called()

    def response(self, status=200, body=b""):
        response = MagicMock()
        response.status = status
        response.read.return_value = body
        response.__enter__.return_value = response
        return response

    def test_dev_origins_probes_real_asset_with_origin_and_referer(self):
        asset = "/_next/static/chunks/app.js"
        responses = [
            self.response(body=f'<script src="{asset}"></script>'.encode()),
            *[self.response() for _ in range(4)],
            *[HTTPError("asset", 403, "Forbidden", {}, None) for _ in range(2)],
        ]
        with patch.object(next_gate, "urlopen", side_effect=responses) as request:
            next_gate.dev_origins(20010)
        self.assertEqual(request.call_count, 7)
        requests = [call.args[0] for call in request.call_args_list[1:]]
        self.assertTrue(
            all(req.full_url == "http://127.0.0.1:20010" + asset for req in requests)
        )
        self.assertEqual(
            [req.get_header("Origin") for req in requests],
            [
                "http://127.0.0.1:20010",
                None,
                "http://localhost:20010",
                None,
                "https://untrusted.invalid",
                None,
            ],
        )
        self.assertEqual(
            requests[-1].get_header("Referer"), "https://untrusted.invalid/"
        )
        self.assertEqual(requests[-1].get_header("Sec-fetch-mode"), "no-cors")

    def test_dev_origins_rejects_missing_assets_blocked_loopback_and_allowed_attacker(
        self,
    ):
        page = b'<script src="/_next/static/chunks/app.js"></script>'
        for responses in (
            [self.response(body=b'<script src="//untrusted.invalid/a.js"></script>')],
            [self.response(body=page), HTTPError("asset", 403, "Forbidden", {}, None)],
            [self.response(body=page), *[self.response() for _ in range(5)]],
        ):
            with (
                patch.object(next_gate, "urlopen", side_effect=responses),
                self.assertRaises(ValueError),
            ):
                next_gate.dev_origins(20010)

    def test_hydration_requires_real_status_text_not_payload_or_loading(self):
        for body, passed in (
            ('<p role="status">API: ok</p>', True),
            ('<p role="status">API: <span>ok</span></p>', True),
            ('<p role="status">API: loading</p><script>"API: ok"</script>', False),
            ('<p role="status">API: unavailable</p>', False),
            (
                "<script>const payload = '<p role=\"status\">API: ok</p>'</script>",
                False,
            ),
        ):
            with (
                self.subTest(body=body),
                patch.object(
                    next_gate.shutil, "which", return_value="/usr/bin/chromium"
                ),
                patch(
                    "subprocess.run", return_value=SimpleNamespace(stdout=body)
                ) as run,
            ):
                if passed:
                    next_gate.hydration(20010)
                else:
                    with self.assertRaisesRegex(ValueError, "hydration failed"):
                        next_gate.hydration(20010)
                command = run.call_args.args[0]
                self.assertIn("--headless", command)
                self.assertNotIn("--no-sandbox", command)
                self.assertTrue(
                    any(
                        arg.startswith("--user-data-dir=/tmp/opencode/")
                        for arg in command
                    )
                )
                self.assertEqual(command[-1], "http://127.0.0.1:20010")

    def test_hydration_missing_browser_fails_without_launching(self):
        with (
            patch.object(next_gate.shutil, "which", return_value=None),
            patch("subprocess.run") as run,
            self.assertRaisesRegex(ValueError, "requires Chrome or Chromium"),
        ):
            next_gate.hydration(20010)
        run.assert_not_called()

    def test_browser_regression_blocks_matrix_receipt(self):
        rows = self.rows()
        for check in ("dev_origins", "hydration"):
            response = self.response()
            response.headers = {"X-Devkit-Runtime": rows[0]["js_runtime"]}
            with (
                self.subTest(check=check),
                patch.object(next_gate.projects, "project", return_value=self.root),
                patch.object(next_gate.projects, "answers", side_effect=rows),
                patch.object(next_gate, "run", return_value="PASS"),
                patch.object(next_gate, "urlopen", return_value=response),
                patch.object(
                    next_gate.json, "load", return_value={"status": "ok", "db": True}
                ),
                patch.object(next_gate, "dev_origins"),
                patch.object(next_gate, "hydration"),
                patch.object(
                    next_gate, check, side_effect=ValueError("browser regression")
                ),
                patch.object(next_gate, "save") as save,
                self.assertRaisesRegex(ValueError, "browser regression"),
            ):
                next_gate.matrix([row["project_name"] for row in rows])
            save.assert_not_called()

    def test_completion_checks_sources_signature_and_ci_before_saving(self):
        evidence = self.evidence()
        answers = [
            {key: value for key, value in row.items() if key != "source"}
            for row in evidence["projects"]
        ]
        with (
            patch.object(next_gate, "load", return_value=evidence),
            patch.object(next_gate.projects, "project", return_value=self.root),
            patch.object(next_gate.projects, "answers", side_effect=answers),
            patch.object(next_gate, "snapshot", return_value="snapshot"),
            patch.object(
                next_gate,
                "run",
                side_effect=[
                    "",
                    "Good signature",
                    SHA,
                    '{"nameWithOwner":"negrodario/demo-next"}',
                ],
            ) as run,
            patch.object(next_gate, "github") as github,
            patch.object(next_gate, "save") as save,
        ):
            default = next(
                row["project_name"]
                for row in evidence["projects"]
                if (row["js_runtime"], row["orm"]) == ("node", "drizzle")
            )
            next_gate.complete(default, True)
            self.assertEqual(
                run.call_args_list[1].args[0], ["git", "verify-commit", "HEAD"]
            )
            github.assert_called_once_with("negrodario/demo-next", SHA)
            save.assert_called_once()
            self.assertTrue(save.call_args.args[0]["hmr_confirmed_by_user"])

    def test_changed_matrix_source_blocks_completion(self):
        evidence = self.evidence()
        row = evidence["projects"][0]
        with (
            patch.object(next_gate, "load", return_value=evidence),
            patch.object(next_gate.projects, "project", return_value=self.root),
            patch.object(
                next_gate.projects,
                "answers",
                return_value={
                    key: value for key, value in row.items() if key != "source"
                },
            ),
            patch.object(next_gate, "snapshot", return_value="changed"),
            patch.object(next_gate, "save") as save,
        ):
            with self.assertRaisesRegex(ValueError, "Matrix source changed"):
                next_gate.complete("demo-next", True)
            save.assert_not_called()

    def test_verify_requires_cleanup_before_github_checks(self):
        self.receipt.write_text(json.dumps(self.evidence()))
        with (
            patch.object(next_gate.projects, "project", return_value=self.root),
            patch.object(next_gate, "github") as github,
            patch("subprocess.run") as run,
        ):
            with self.assertRaisesRegex(ValueError, "Finish cleanup"):
                next_gate.verify()
            github.assert_not_called()
            run.assert_not_called()

    def test_verify_only_checks_resource_absence_and_remote_ci(self):
        self.receipt.write_text(json.dumps(self.evidence()))
        with (
            patch.object(
                next_gate.projects, "project", return_value=self.root / "gone"
            ),
            patch.object(
                next_gate.projects, "units_path", return_value=self.root / "gone-units"
            ),
            patch.object(next_gate, "github") as github,
            patch("subprocess.run", return_value=SimpleNamespace(returncode=1)) as run,
        ):
            next_gate.verify()
            self.assertEqual(run.call_count, 24)
            for call in run.call_args_list:
                self.assertEqual(call.args[0][0], "podman")
                self.assertEqual(call.args[0][2], "exists")
            github.assert_called_once_with("negrodario/demo-next", SHA)

    def test_verify_rejects_remaining_volume_or_failed_resource_query(self):
        self.receipt.write_text(json.dumps(self.evidence()))
        for code in (0, 125):
            with (
                self.subTest(code=code),
                patch.object(
                    next_gate.projects, "project", return_value=self.root / "gone"
                ),
                patch.object(
                    next_gate.projects,
                    "units_path",
                    return_value=self.root / "gone-units",
                ),
                patch("subprocess.run", return_value=SimpleNamespace(returncode=code)),
                self.assertRaisesRegex(ValueError, "remains or cannot"),
            ):
                next_gate.verify()

    def test_github_requires_private_synced_green_latest_push(self):
        success = {"headSha": SHA, "status": "completed", "conclusion": "success"}
        for runs in (
            [],
            [dict(success, conclusion="failure")],
            [dict(success, status="in_progress")],
        ):
            with (
                patch.object(
                    next_gate,
                    "run",
                    side_effect=[
                        '{"visibility":"PRIVATE"}',
                        SHA,
                        json.dumps(runs),
                    ],
                ),
                self.assertRaisesRegex(ValueError, "not green"),
            ):
                next_gate.github("negrodario/demo-next", SHA)
        with patch.object(
            next_gate,
            "run",
            side_effect=[
                '{"visibility":"PRIVATE"}',
                SHA,
                json.dumps([success]),
            ],
        ):
            next_gate.github("negrodario/demo-next", SHA)
        with patch.object(next_gate, "run", return_value='{"visibility":"PUBLIC"}'):
            with self.assertRaisesRegex(ValueError, "private"):
                next_gate.github("negrodario/demo-next", SHA)
        with patch.object(
            next_gate, "run", side_effect=['{"visibility":"PRIVATE"}', "b" * 40]
        ):
            with self.assertRaisesRegex(ValueError, "does not match"):
                next_gate.github("negrodario/demo-next", SHA)


if __name__ == "__main__":
    unittest.main()
