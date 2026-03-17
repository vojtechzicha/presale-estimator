"""Helpers for managing Streamlit session state across runs."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Mapping, MutableMapping


TRANSIENT_RESULT_KEYS = (
    "run_output",
    "original_ai_factors",
    "edited_factors",
    "edited_factors_run_id",
)


def clear_transient_result_state(session_state: MutableMapping[str, object]) -> None:
    """Remove result-specific state that should not leak across runs."""
    for key in TRANSIENT_RESULT_KEYS:
        session_state.pop(key, None)


def store_successful_run(
    session_state: MutableMapping[str, object],
    *,
    run_id: str,
    run_dir: Path,
    retrieval_result: Mapping[str, object],
    run_output: Mapping[str, object],
    original_ai_factors: Mapping[str, object],
) -> None:
    """Persist the state for a successful automated or manual run."""
    clear_transient_result_state(session_state)
    session_state["run_output"] = deepcopy(dict(run_output))
    session_state["run_id"] = run_id
    session_state["run_dir"] = str(run_dir)
    session_state["run_status"] = "success"
    session_state["retrieval_result"] = deepcopy(dict(retrieval_result))
    session_state["original_ai_factors"] = deepcopy(dict(original_ai_factors))


def store_fallback_run(
    session_state: MutableMapping[str, object],
    *,
    run_id: str,
    run_dir: Path,
    retrieval_result: Mapping[str, object],
) -> None:
    """Persist the state for a failed or manual fallback run."""
    clear_transient_result_state(session_state)
    session_state["run_id"] = run_id
    session_state["run_dir"] = str(run_dir)
    session_state["run_status"] = "fallback"
    session_state["retrieval_result"] = deepcopy(dict(retrieval_result))


def initialize_edited_factors(
    session_state: MutableMapping[str, object],
    *,
    run_id: str,
    risk_factors: Mapping[str, object],
) -> Mapping[str, object]:
    """Initialize editable risk factors once per run ID."""
    if (
        session_state.get("edited_factors_run_id") != run_id
        or "edited_factors" not in session_state
    ):
        session_state["edited_factors"] = deepcopy(dict(risk_factors))
        session_state["edited_factors_run_id"] = run_id

    return session_state["edited_factors"]
