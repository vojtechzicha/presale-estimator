"""Regression tests for run/session state helpers."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import sys

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src import run_state


class RunStateTests(unittest.TestCase):
    def test_store_fallback_run_clears_previous_success_data(self) -> None:
        session_state = {
            "run_output": {"old": True},
            "original_ai_factors": {"implementation": []},
            "edited_factors": {"implementation": []},
            "edited_factors_run_id": "RUN-old",
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            run_state.store_fallback_run(
                session_state,
                run_id="RUN-new",
                run_dir=Path(temp_dir),
                retrieval_result={"top_cases": ["CASE-001"]},
            )

        self.assertNotIn("run_output", session_state)
        self.assertNotIn("original_ai_factors", session_state)
        self.assertNotIn("edited_factors", session_state)
        self.assertEqual(session_state["run_status"], "fallback")
        self.assertEqual(session_state["run_id"], "RUN-new")

    def test_store_successful_run_sets_fresh_result_state(self) -> None:
        session_state = {"run_output": {"stale": True}}

        with tempfile.TemporaryDirectory() as temp_dir:
            run_state.store_successful_run(
                session_state,
                run_id="RUN-123",
                run_dir=Path(temp_dir),
                retrieval_result={"top_cases": ["CASE-001"]},
                run_output={"rfq_summary": {"project_goal": "Goal"}},
                original_ai_factors={"implementation": [], "client": []},
            )

        self.assertEqual(session_state["run_status"], "success")
        self.assertEqual(session_state["run_id"], "RUN-123")
        self.assertEqual(session_state["run_output"]["rfq_summary"]["project_goal"], "Goal")
        self.assertEqual(session_state["original_ai_factors"]["client"], [])

    def test_initialize_edited_factors_resets_when_run_changes(self) -> None:
        session_state = {}
        first = run_state.initialize_edited_factors(
            session_state,
            run_id="RUN-1",
            risk_factors={"implementation": [{"score": 1.0}], "client": []},
        )
        self.assertEqual(first["implementation"][0]["score"], 1.0)

        first["implementation"][0]["score"] = 2.0
        same_run = run_state.initialize_edited_factors(
            session_state,
            run_id="RUN-1",
            risk_factors={"implementation": [{"score": 1.0}], "client": []},
        )
        self.assertEqual(same_run["implementation"][0]["score"], 2.0)

        next_run = run_state.initialize_edited_factors(
            session_state,
            run_id="RUN-2",
            risk_factors={"implementation": [{"score": 1.5}], "client": []},
        )
        self.assertEqual(next_run["implementation"][0]["score"], 1.5)
        self.assertEqual(session_state["edited_factors_run_id"], "RUN-2")


if __name__ == "__main__":
    unittest.main()
