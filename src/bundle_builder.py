"""Build workspace bundle for Codex exec."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .risk_model import create_default_risk_factors, calculate_coefficients


def generate_run_id() -> str:
    now = datetime.now()
    date_str = now.strftime("%Y%m%d")
    time_str = now.strftime("%H%M%S")
    return f"RUN-{date_str}-{time_str}"


def create_run_directory(runs_root: Path, run_id: str) -> Path:
    run_dir = runs_root / run_id
    for sub in ["input", "retrieval", "workspace", "output"]:
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    return run_dir


def _strict_obj(properties: dict, **extra) -> dict:
    """Build a strict JSON Schema object with additionalProperties: false and required."""
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties.keys()),
        "additionalProperties": False,
        **extra,
    }


def build_output_schema() -> dict:
    """Build the JSON schema that Codex must produce (strict mode)."""

    rfq_summary = _strict_obj({
        "project_goal": {"type": "string"},
        "requested_scope": {"type": "string"},
        "known_constraints": {"type": "string"},
        "open_questions": {"type": "array", "items": {"type": "string"}},
    })

    similar_case_item = _strict_obj({
        "case_id": {"type": "string"},
        "reason": {"type": "string"},
        "evidence_source_ids": {"type": "array", "items": {"type": "string"}},
    })

    estimate_range = _strict_obj({
        "low_md": {"type": "number"},
        "likely_md": {"type": "number"},
        "high_md": {"type": "number"},
    })

    breakdown_item = _strict_obj({
        "label": {"type": "string"},
        "md": {"type": "number"},
        "reason": {"type": "string"},
    })

    risk_item = _strict_obj({
        "title": {"type": "string"},
        "description": {"type": "string"},
        "impact": {"type": "string"},
        "mitigation": {"type": "string"},
        "evidence_source_ids": {"type": "array", "items": {"type": "string"}},
    })

    risk_factor_item = _strict_obj({
        "factor": {"type": "string"},
        "weight": {"type": "number"},
        "score": {"type": "number", "enum": [1.0, 1.5, 2.0]},
        "reason": {"type": "string"},
        "evidence_source_ids": {"type": "array", "items": {"type": "string"}},
    })

    risk_factors = _strict_obj({
        "implementation": {"type": "array", "items": risk_factor_item},
        "client": {"type": "array", "items": risk_factor_item},
    })

    risk_coefficients = _strict_obj({
        "implementation": {"type": "number"},
        "client": {"type": "number"},
        "overall": {"type": "number"},
    })

    offer_section_item = _strict_obj({
        "title": {"type": "string"},
        "key_points": {"type": "array", "items": {"type": "string"}},
    })

    draft_snippet_item = _strict_obj({
        "section": {"type": "string"},
        "content": {"type": "string"},
    })

    offer_outline = _strict_obj({
        "sections": {"type": "array", "items": offer_section_item},
        "draft_snippets": {"type": "array", "items": draft_snippet_item},
    })

    return _strict_obj({
        "rfq_summary": rfq_summary,
        "similar_cases": {"type": "array", "items": similar_case_item},
        "estimate_range": estimate_range,
        "estimate_breakdown": {"type": "array", "items": breakdown_item},
        "specific_risks": {"type": "array", "items": risk_item},
        "risk_factors": risk_factors,
        "risk_coefficients": risk_coefficients,
        "offer_outline": offer_outline,
        "confidence_notes": {"type": "array", "items": {"type": "string"}},
        "limitations": {"type": "array", "items": {"type": "string"}},
    })


def build_prompt(
    rfq_text: str,
    context_hints: dict,
    retrieval_result: dict,
    output_language: str,
) -> str:
    """Build the reasoning prompt for Codex."""
    prompt_parts = [
        "# Presale Estimate Analysis Task",
        "",
        "You are an expert Solution Architect assistant. Analyze the following RFQ (Request for Quotation) "
        "and produce a structured presale estimate based on the provided historical cases and evidence.",
        "",
        "## Instructions",
        "",
        "1. Read the new RFQ carefully.",
        "2. Study the retrieved historical cases and snippets.",
        "3. Produce a structured JSON output following the schema in `output_schema.json`.",
        "4. For each output section:",
        "   - `rfq_summary`: Summarize the RFQ's goal, scope, constraints, and open questions.",
        "   - `similar_cases`: Identify 3-5 most relevant historical cases with reasons and evidence IDs.",
        "   - `estimate_range`: Provide low/likely/high estimate in man-days (MD).",
        "   - `estimate_breakdown`: Break down the estimate by phases or workstreams.",
        "   - `specific_risks`: Identify 5-8 specific risks with descriptions, impact, mitigation, and evidence.",
        "   - `risk_factors`: Score each risk factor (implementation and client) on the scale 1.0/1.5/2.0.",
        "   - `risk_coefficients`: Calculate weighted averages for implementation, client, and overall.",
        "   - `offer_outline`: Propose offer sections and draft key parts (Kontext, Navržené řešení, Rozsah, etc.).",
        "   - `confidence_notes`: Note any weak retrieval, missing data, or high uncertainty.",
        "   - `limitations`: List known limitations of this analysis.",
        "",
        "5. IMPORTANT rules:",
        "   - Always cite evidence using source_ids from the retrieved snippets.",
        "   - If retrieval is weak, say so explicitly in confidence_notes.",
        "   - Risk scores must be exactly 1.0, 1.5, or 2.0. Use 1.5 when uncertain.",
        "   - The estimate should be based on historical analogies, not guesswork.",
        f"   - Write all narrative output fields in {output_language}.",
        "   - Keep schema keys, IDs, and numeric values unchanged.",
        "",
        "## Output Preference",
        "",
        f"- Output language: {output_language}",
        "",
        "## Risk Factor Definitions",
        "",
        "### Implementation Risk Factors (weights):",
        "- Jasnost požadavků (0.25)",
        "- Technologická znalost (0.20)",
        "- Integrační složitost (0.20)",
        "- Zkušenost týmu (0.20)",
        "- Stabilita scope (0.15)",
        "",
        "### Client Risk Factors (weights):",
        "- Rozhodovací proces (0.25)",
        "- Platební morálka (0.20)",
        "- Technická vyspělost (0.20)",
        "- Komunikace (0.20)",
        "- Historie Scope Creep (0.15)",
        "",
        "### Coefficient calculation:",
        "- dimension_coefficient = Σ(weight_i × score_i)",
        "- overall_coefficient = round((implementation + client) / 2, 2)",
        "",
        "## New RFQ",
        "",
        rfq_text,
        "",
    ]

    if any(v for v in context_hints.values()):
        prompt_parts.append("## Context Hints")
        prompt_parts.append("")
        for key, val in context_hints.items():
            if val:
                prompt_parts.append(f"- **{key}**: {val}")
        prompt_parts.append("")

    prompt_parts.append("## Retrieved Cases and Snippets")
    prompt_parts.append("")
    prompt_parts.append("See `retrieved_cases.json` and `retrieved_snippets.json` for full details.")
    prompt_parts.append("")

    # Inline snippet summaries for context
    for snippet in retrieval_result.get("top_snippets", [])[:10]:
        prompt_parts.append(f"### Snippet: {snippet['source_id']}")
        prompt_parts.append(f"Case: {snippet['case_id']} | Type: {snippet['file_type']}")
        prompt_parts.append("")
        prompt_parts.append(snippet["text"][:500])
        prompt_parts.append("")

    prompt_parts.append("## Output")
    prompt_parts.append("")
    prompt_parts.append("Write the result as valid JSON matching `output_schema.json` to `result.json`.")

    return "\n".join(prompt_parts)


def build_scorecard_prefill(retrieval_result: dict) -> dict:
    """Create a scorecard prefill based on retrieval confidence."""
    default_factors = create_default_risk_factors()
    coefficients = calculate_coefficients(default_factors)

    return {
        "risk_factors": default_factors.model_dump(),
        "risk_coefficients": coefficients.model_dump(),
        "retrieval_confidence": retrieval_result.get("confidence", "low"),
        "n_cases_found": len(retrieval_result.get("top_cases", [])),
        "n_snippets_found": len(retrieval_result.get("top_snippets", [])),
    }


def build_workspace(
    run_dir: Path,
    rfq_text: str,
    context_hints: dict,
    retrieval_result: dict,
    output_language: str,
    rfq_original_path: str = None,
) -> Path:
    """Build the complete workspace bundle for a run."""
    workspace = run_dir / "workspace"
    run_options = {"output_language": output_language}

    # Write input files
    input_dir = run_dir / "input"
    (input_dir / "rfq_text.md").write_text(rfq_text, encoding="utf-8")
    (input_dir / "context_hints.json").write_text(
        json.dumps(context_hints, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (input_dir / "run_options.json").write_text(
        json.dumps(run_options, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # Write retrieval files
    retrieval_dir = run_dir / "retrieval"
    (retrieval_dir / "retrieved_cases.json").write_text(
        json.dumps(
            retrieval_result.get("case_metadata", {}),
            ensure_ascii=False, indent=2, default=str,
        ),
        encoding="utf-8",
    )
    (retrieval_dir / "retrieved_snippets.json").write_text(
        json.dumps(retrieval_result.get("top_snippets", []), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (retrieval_dir / "candidate_cases.json").write_text(
        json.dumps(retrieval_result.get("top_cases", []), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    # Write workspace files
    prompt = build_prompt(rfq_text, context_hints, retrieval_result, output_language)
    (workspace / "prompt.md").write_text(prompt, encoding="utf-8")

    schema = build_output_schema()
    (workspace / "output_schema.json").write_text(
        json.dumps(schema, indent=2), encoding="utf-8"
    )

    # Copy retrieval data to workspace
    (workspace / "input_rfq.md").write_text(rfq_text, encoding="utf-8")
    (workspace / "context_hints.json").write_text(
        json.dumps(context_hints, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (workspace / "run_options.json").write_text(
        json.dumps(run_options, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (workspace / "retrieved_cases.json").write_text(
        json.dumps(
            retrieval_result.get("case_metadata", {}),
            ensure_ascii=False, indent=2, default=str,
        ),
        encoding="utf-8",
    )
    (workspace / "retrieved_snippets.json").write_text(
        json.dumps(retrieval_result.get("top_snippets", []), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    scorecard = build_scorecard_prefill(retrieval_result)
    (workspace / "scorecard_prefill.json").write_text(
        json.dumps(scorecard, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    return workspace
