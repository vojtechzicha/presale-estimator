"""Export: JSON, Markdown report, and run bundle manifest."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .schemas import RunOutput, Manifest


def export_json(run_output: RunOutput, output_dir: Path) -> Path:
    """Export structured JSON output."""
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "result.json"
    path.write_text(
        json.dumps(run_output.model_dump(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path


def export_overrides(
    original_factors: dict, final_factors: dict, output_dir: Path
) -> Path:
    """Export risk factor overrides (original AI vs final manual)."""
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "overrides.json"
    data = {
        "original_ai_factors": original_factors,
        "final_manual_factors": final_factors,
        "timestamp": datetime.now().isoformat(),
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def export_markdown(run_output: RunOutput, output_dir: Path) -> Path:
    """Export human-readable Markdown report."""
    output_dir.mkdir(parents=True, exist_ok=True)
    ro = run_output

    lines = [
        "# RFQ Review",
        "",
        f"**Run ID:** {ro.run_id}",
        f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "---",
        "",
        "## Shrnutí RFQ",
        "",
        f"**Cíl projektu:** {ro.rfq_summary.project_goal}",
        "",
        f"**Požadovaný rozsah:** {ro.rfq_summary.requested_scope}",
        "",
        f"**Známá omezení:** {ro.rfq_summary.known_constraints}",
        "",
    ]

    if ro.rfq_summary.open_questions:
        lines.append("**Otevřené otázky:**")
        for q in ro.rfq_summary.open_questions:
            lines.append(f"- {q}")
        lines.append("")

    lines.extend([
        "---",
        "",
        "## Podobné případy",
        "",
    ])

    for i, case in enumerate(ro.similar_cases, 1):
        lines.append(f"### {i}. {case.case_id}")
        lines.append(f"**Důvod:** {case.reason}")
        if case.evidence_source_ids:
            lines.append(f"**Evidence:** {', '.join(case.evidence_source_ids)}")
        lines.append("")

    lines.extend([
        "---",
        "",
        "## Estimate range",
        "",
        f"| Scénář | MD |",
        f"|--------|-----|",
        f"| Low | {ro.estimate_range.low_md} |",
        f"| Likely | {ro.estimate_range.likely_md} |",
        f"| High | {ro.estimate_range.high_md} |",
        "",
        "---",
        "",
        "## Estimate breakdown",
        "",
        "| Fáze | MD | Důvod |",
        "|------|-----|-------|",
    ])

    for item in ro.estimate_breakdown:
        lines.append(f"| {item.label} | {item.md} | {item.reason} |")

    lines.extend(["", "---", "", "## Specifická rizika", ""])

    for i, risk in enumerate(ro.specific_risks, 1):
        lines.append(f"### {i}. {risk.title}")
        lines.append(f"**Popis:** {risk.description}")
        lines.append(f"**Dopad:** {risk.impact}")
        lines.append(f"**Mitigace:** {risk.mitigation}")
        if risk.evidence_source_ids:
            lines.append(f"**Evidence:** {', '.join(risk.evidence_source_ids)}")
        lines.append("")

    lines.extend(["---", "", "## Rizikové koeficienty", ""])

    lines.append("### Implementační riziko")
    lines.append("")
    lines.append("| Faktor | Váha | Score | Důvod |")
    lines.append("|--------|------|-------|-------|")
    for f in ro.risk_factors.implementation:
        lines.append(f"| {f.factor} | {f.weight} | {f.score} | {f.reason} |")
    lines.append("")
    lines.append(f"**Implementační koeficient:** {ro.risk_coefficients.implementation}")
    lines.append("")

    lines.append("### Zákaznické riziko")
    lines.append("")
    lines.append("| Faktor | Váha | Score | Důvod |")
    lines.append("|--------|------|-------|-------|")
    for f in ro.risk_factors.client:
        lines.append(f"| {f.factor} | {f.weight} | {f.score} | {f.reason} |")
    lines.append("")
    lines.append(f"**Zákaznický koeficient:** {ro.risk_coefficients.client}")
    lines.append("")
    lines.append(f"**Celkový koeficient:** {ro.risk_coefficients.overall}")
    lines.append("")

    lines.extend(["---", "", "## Offer outline", ""])

    for section in ro.offer_outline.sections:
        lines.append(f"### {section.title}")
        for point in section.key_points:
            lines.append(f"- {point}")
        lines.append("")

    if ro.offer_outline.draft_snippets:
        lines.append("### Drafty vybraných sekcí")
        lines.append("")
        for draft in ro.offer_outline.draft_snippets:
            lines.append(f"#### {draft.section}")
            lines.append("")
            lines.append(draft.content)
            lines.append("")

    lines.extend(["---", "", "## Confidence notes", ""])
    for note in ro.confidence_notes:
        lines.append(f"- {note}")
    lines.append("")

    lines.extend(["---", "", "## Limitations", ""])
    for lim in ro.limitations:
        lines.append(f"- {lim}")
    lines.append("")

    path = output_dir / "report.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def export_manifest(
    run_id: str,
    corpus_root: str,
    cases_processed: int,
    status: str,
    output_dir: Path,
) -> Path:
    """Export run manifest."""
    manifest = Manifest(
        run_id=run_id,
        timestamp=datetime.now().isoformat(),
        corpus_root=corpus_root,
        cases_processed=cases_processed,
        embedding_model="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        status=status,
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / "manifest.json"
    path.write_text(
        json.dumps(manifest.model_dump(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return path
