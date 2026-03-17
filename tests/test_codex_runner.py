"""Regression tests for Codex runner orchestration."""

from __future__ import annotations

import json
import os
import tempfile
import textwrap
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
import sys

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src import codex_runner


def _minimal_run_output() -> dict:
    return {
        "rfq_summary": {
            "project_goal": "Goal",
            "requested_scope": "Scope",
            "known_constraints": "Constraints",
            "open_questions": [],
        },
        "similar_cases": [],
        "estimate_range": {
            "low_md": 1,
            "likely_md": 2,
            "high_md": 3,
        },
        "estimate_breakdown": [],
        "specific_risks": [],
        "risk_factors": {
            "implementation": [],
            "client": [],
        },
        "risk_coefficients": {
            "implementation": 1.0,
            "client": 1.0,
            "overall": 1.0,
        },
        "offer_outline": {
            "sections": [],
            "draft_snippets": [],
        },
        "confidence_notes": [],
        "limitations": [],
    }


class CodexRunnerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)
        self.workspace = self.root / "workspace"
        self.workspace.mkdir()
        (self.workspace / "prompt.md").write_text("Return structured JSON.", encoding="utf-8")
        (self.workspace / "output_schema.json").write_text(
            json.dumps({"type": "object"}, indent=2),
            encoding="utf-8",
        )

        self.bin_dir = self.root / "bin"
        self.bin_dir.mkdir()
        self._write_fake_codex()

        env = {"PATH": f"{self.bin_dir}{os.pathsep}{os.environ.get('PATH', '')}"}
        self.path_patcher = mock.patch.dict(os.environ, env, clear=False)
        self.path_patcher.start()
        self.addCleanup(self.path_patcher.stop)

    def _write_fake_codex(self) -> None:
        result_json = json.dumps(_minimal_run_output())
        script = textwrap.dedent(
            f"""\
            #!/usr/bin/env python3
            import json
            import os
            import sys
            import time

            RESULT = json.loads({result_json!r})

            def _arg_value(flag):
                args = sys.argv[1:]
                for idx, value in enumerate(args[:-1]):
                    if value == flag:
                        return args[idx + 1]
                return None

            if sys.argv[1:] == ["--version"]:
                print("codex-cli test")
                raise SystemExit(0)

            if len(sys.argv) < 2 or sys.argv[1] != "exec":
                raise SystemExit(2)

            output_path = _arg_value("-o")
            if not output_path:
                raise SystemExit("missing -o")

            sys.stdin.buffer.read()
            mode = os.environ.get("FAKE_CODEX_MODE", "slow_success")

            if mode == "timeout_with_empty_result":
                open(output_path, "w", encoding="utf-8").close()
                print("still working", file=sys.stderr, flush=True)
                time.sleep(2.0)
                raise SystemExit(0)

            if mode == "invalid_result":
                with open(output_path, "w", encoding="utf-8") as handle:
                    handle.write('{{"broken":')
                print("wrote invalid result", file=sys.stderr, flush=True)
                raise SystemExit(0)

            if mode == "chunky_output":
                print("stream start", file=sys.stderr, flush=True)
                payload = ("X" * 1024 + "\\n") * 80
                sys.stdout.write(payload)
                sys.stdout.flush()
                time.sleep(0.1)

            if mode == "slow_success":
                print("starting analysis", file=sys.stderr, flush=True)
                time.sleep(1.2)
                print("finishing up", file=sys.stderr, flush=True)

            with open(output_path, "w", encoding="utf-8") as handle:
                json.dump(RESULT, handle)

            print(json.dumps(RESULT), end="", flush=True)
            print("done", file=sys.stderr, flush=True)
            raise SystemExit(0)
            """
        )

        codex_path = self.bin_dir / "codex"
        codex_path.write_text(script, encoding="utf-8")
        codex_path.chmod(0o755)

    def test_reliability_default_timeout_is_raised(self) -> None:
        profile = codex_runner.get_effort_profile("low")
        self.assertEqual(profile["timeout_seconds"], 420)
        self.assertEqual(profile["cli_flag"], "low")

    def test_run_codex_succeeds_and_writes_diagnostics(self) -> None:
        with mock.patch.dict(os.environ, {"FAKE_CODEX_MODE": "slow_success"}, clear=False):
            success, result, message = codex_runner.run_codex(self.workspace, effort="low")

        self.assertTrue(success)
        self.assertIsNotNone(result)
        self.assertIn("completed", message)

        diagnostics = json.loads(
            codex_runner.diagnostics_path_for(self.workspace).read_text(encoding="utf-8")
        )
        self.assertTrue(diagnostics["success"])
        self.assertFalse(diagnostics["timed_out"])
        self.assertEqual(diagnostics["timeout_seconds"], 420)

    def test_timeout_cleans_up_empty_result_artifact(self) -> None:
        with mock.patch.dict(
            os.environ,
            {
                "FAKE_CODEX_MODE": "timeout_with_empty_result",
                "PRESALE_CODEX_TIMEOUT_LOW_SECS": "1",
            },
            clear=False,
        ):
            success, result, message = codex_runner.run_codex(self.workspace, effort="low")

        self.assertFalse(success)
        self.assertIsNone(result)
        self.assertIn("timed out", message)
        self.assertIn("Removed empty result.json artifact.", message)
        self.assertFalse((self.workspace / "result.json").exists())

        diagnostics = json.loads(
            codex_runner.diagnostics_path_for(self.workspace).read_text(encoding="utf-8")
        )
        self.assertFalse(diagnostics["success"])
        self.assertTrue(diagnostics["timed_out"])

    def test_invalid_result_file_is_reported_and_removed(self) -> None:
        with mock.patch.dict(os.environ, {"FAKE_CODEX_MODE": "invalid_result"}, clear=False):
            success, result, message = codex_runner.run_codex(self.workspace, effort="low")

        self.assertFalse(success)
        self.assertIsNone(result)
        self.assertIn("Failed to parse result.json", message)
        self.assertFalse((self.workspace / "result.json").exists())

    def test_large_stream_output_does_not_block_completion(self) -> None:
        with mock.patch.dict(os.environ, {"FAKE_CODEX_MODE": "chunky_output"}, clear=False):
            started = time.monotonic()
            success, result, message = codex_runner.run_codex(self.workspace, effort="low")
            elapsed = time.monotonic() - started

        self.assertTrue(success)
        self.assertIsNotNone(result)
        self.assertIn("completed", message)
        self.assertLess(elapsed, 5.0)

    def test_find_manual_result_file_ignores_workspace_artifact(self) -> None:
        run_dir = self.root / "run"
        (run_dir / "workspace").mkdir(parents=True)
        (run_dir / "output").mkdir()
        (run_dir / "fallback").mkdir()

        (run_dir / "workspace" / "result.json").write_text("", encoding="utf-8")
        self.assertIsNone(codex_runner.find_manual_result_file(run_dir))

        (run_dir / "fallback" / "result.json").write_text('{"ok": true}', encoding="utf-8")
        self.assertEqual(
            codex_runner.find_manual_result_file(run_dir),
            run_dir / "fallback" / "result.json",
        )


if __name__ == "__main__":
    unittest.main()
