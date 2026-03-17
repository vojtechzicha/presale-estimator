"""Tests for configurable output language settings and bundle propagation."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
import sys

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src import app_config, bundle_builder


class AppConfigTests(unittest.TestCase):
    def tearDown(self) -> None:
        app_config.load_app_config.cache_clear()

    def test_default_output_language_is_english(self) -> None:
        app_config.load_app_config.cache_clear()
        self.assertEqual(app_config.get_default_output_language(), "English")
        self.assertEqual(
            [option["value"] for option in app_config.get_output_language_options()],
            ["English", "Czech"],
        )

    def test_output_languages_can_be_overridden_via_config_file(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_path = Path(temp_dir) / "app_config.json"
            config_path.write_text(
                json.dumps(
                    {
                        "output_languages": [
                            {"value": "German", "label": "German"},
                            {"value": "English", "label": "English"},
                        ],
                        "default_output_language": "German",
                    }
                ),
                encoding="utf-8",
            )

            with mock.patch.dict(
                os.environ,
                {"PRESALE_APP_CONFIG_PATH": str(config_path)},
                clear=False,
            ):
                app_config.load_app_config.cache_clear()
                self.assertEqual(app_config.get_default_output_language(), "German")
                self.assertEqual(
                    [option["value"] for option in app_config.get_output_language_options()],
                    ["German", "English"],
                )


class BundleBuilderLanguageTests(unittest.TestCase):
    def test_prompt_includes_explicit_output_language(self) -> None:
        prompt = bundle_builder.build_prompt(
            "RFQ text",
            {"client": "", "domain": "", "stack": "", "team_seniority": "", "known_constraints": ""},
            {"top_snippets": []},
            "English",
        )

        self.assertIn("Write all narrative output fields in English.", prompt)
        self.assertIn("- Output language: English", prompt)

    def test_workspace_writes_run_options_file(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            run_dir = Path(temp_dir) / "RUN-1"
            bundle_builder.create_run_directory(Path(temp_dir), "RUN-1")

            workspace = bundle_builder.build_workspace(
                run_dir,
                "RFQ text",
                {"client": "", "domain": "", "stack": "", "team_seniority": "", "known_constraints": ""},
                {"top_cases": [], "top_snippets": [], "case_metadata": {}, "confidence": "low"},
                "Czech",
            )

            run_options = json.loads((workspace / "run_options.json").read_text(encoding="utf-8"))
            self.assertEqual(run_options["output_language"], "Czech")

            input_run_options = json.loads(
                (run_dir / "input" / "run_options.json").read_text(encoding="utf-8")
            )
            self.assertEqual(input_run_options["output_language"], "Czech")


if __name__ == "__main__":
    unittest.main()
