"""Review Result – inspect output and edit risk factors."""

import json
from pathlib import Path

import streamlit as st

from src.schemas import RunOutput, RiskFactors, RiskFactor
from src import codex_runner, risk_model, run_state

# ── Header ───────────────────────────────────────────────────────────────────

st.title("Review Result")
st.caption("Review the AI analysis, adjust risk factors, and prepare for export.")

# ── Check for data ───────────────────────────────────────────────────────────

if "run_output" not in st.session_state:
    # Try loading from a manually placed result.json
    if "run_dir" in st.session_state:
        run_dir = Path(st.session_state["run_dir"])
        candidate = codex_runner.find_manual_result_file(run_dir)
        if candidate is not None:
            try:
                data = json.loads(candidate.read_text(encoding="utf-8"))
                ro = RunOutput(**data)
                resolved_run_id = st.session_state.get("run_id", ro.run_id)
                ro.run_id = resolved_run_id

                ai_factors = ro.risk_factors.model_dump()
                default_factors = risk_model.create_default_risk_factors()
                merged_factors = risk_model.merge_ai_scores(default_factors, ai_factors)
                ro.risk_factors = merged_factors
                ro.risk_coefficients = risk_model.calculate_coefficients(merged_factors)

                run_state.store_successful_run(
                    st.session_state,
                    run_id=resolved_run_id,
                    run_dir=run_dir,
                    retrieval_result=st.session_state.get("retrieval_result", {}),
                    run_output=ro.model_dump(),
                    original_ai_factors=ai_factors,
                )
            except Exception:
                pass

if "run_output" not in st.session_state:
    st.markdown(
        '<div class="info-box">No analysis results available. '
        'Go to <strong>New RFQ</strong> to run an analysis first.</div>',
        unsafe_allow_html=True,
    )
    st.stop()

# ── Load data ────────────────────────────────────────────────────────────────

ro = RunOutput(**st.session_state["run_output"])
run_id = st.session_state.get("run_id", ro.run_id)

st.markdown(f"**Run:** `{run_id}`")
st.divider()

# ── Tabs ─────────────────────────────────────────────────────────────────────

tab_summary, tab_cases, tab_estimate, tab_risks, tab_risk_edit, tab_offer, tab_notes = st.tabs([
    "Summary",
    "Similar Cases",
    "Estimate",
    "Risks",
    "Risk Editor",
    "Offer Outline",
    "Confidence",
])

# ── Tab: Summary ─────────────────────────────────────────────────────────────

with tab_summary:
    st.subheader("RFQ Summary")

    if ro.rfq_summary.project_goal:
        st.markdown(f"**Project Goal**")
        st.markdown(ro.rfq_summary.project_goal)

    if ro.rfq_summary.requested_scope:
        st.markdown(f"**Requested Scope**")
        st.markdown(ro.rfq_summary.requested_scope)

    if ro.rfq_summary.known_constraints:
        st.markdown(f"**Known Constraints**")
        st.markdown(ro.rfq_summary.known_constraints)

    if ro.rfq_summary.open_questions:
        st.markdown("**Open Questions**")
        for q in ro.rfq_summary.open_questions:
            st.markdown(f"- {q}")

# ── Tab: Similar Cases ───────────────────────────────────────────────────────

with tab_cases:
    st.subheader("Similar Historical Cases")

    if not ro.similar_cases:
        st.markdown(
            '<div class="warning-box">No similar cases identified.</div>',
            unsafe_allow_html=True,
        )
    else:
        for i, case in enumerate(ro.similar_cases):
            with st.container():
                st.markdown(f"""<div class="risk-card">
                    <h4>{i+1}. {case.case_id}</h4>
                    <p><strong>Reason:</strong> {case.reason}</p>
                    {"<p><strong>Evidence:</strong> <code>" + "</code>, <code>".join(case.evidence_source_ids) + "</code></p>" if case.evidence_source_ids else ""}
                </div>""", unsafe_allow_html=True)

# ── Tab: Estimate ────────────────────────────────────────────────────────────

with tab_estimate:
    st.subheader("Estimate Range (MD)")

    col1, col2, col3 = st.columns(3)
    col1.metric("Low", f"{ro.estimate_range.low_md} MD")
    col2.metric("Likely", f"{ro.estimate_range.likely_md} MD")
    col3.metric("High", f"{ro.estimate_range.high_md} MD")

    # Visual bar
    if ro.estimate_range.high_md > 0:
        low_pct = ro.estimate_range.low_md / ro.estimate_range.high_md
        likely_pct = ro.estimate_range.likely_md / ro.estimate_range.high_md

        st.markdown("**Estimate range visualization:**")
        st.progress(low_pct, text=f"Low: {ro.estimate_range.low_md} MD")
        st.progress(likely_pct, text=f"Likely: {ro.estimate_range.likely_md} MD")
        st.progress(1.0, text=f"High: {ro.estimate_range.high_md} MD")

    st.divider()
    st.subheader("Estimate Breakdown")

    if ro.estimate_breakdown:
        # Build data for display
        breakdown_data = {
            "Phase": [item.label for item in ro.estimate_breakdown],
            "MD": [item.md for item in ro.estimate_breakdown],
            "Reason": [item.reason for item in ro.estimate_breakdown],
        }
        st.dataframe(breakdown_data, use_container_width=True, hide_index=True)

        # Bar chart
        import pandas as pd
        df = pd.DataFrame({"Phase": breakdown_data["Phase"], "MD": breakdown_data["MD"]})
        st.bar_chart(df, x="Phase", y="MD")
    else:
        st.info("No breakdown available.")

# ── Tab: Risks ───────────────────────────────────────────────────────────────

with tab_risks:
    st.subheader("Specific Risks")

    if not ro.specific_risks:
        st.info("No specific risks identified.")
    else:
        for i, risk in enumerate(ro.specific_risks):
            with st.expander(f"{i+1}. {risk.title}", expanded=i < 3):
                st.markdown(f"**Description:** {risk.description}")
                st.markdown(f"**Impact:** {risk.impact}")
                st.markdown(f"**Mitigation:** {risk.mitigation}")
                if risk.evidence_source_ids:
                    st.markdown("**Evidence:** " + ", ".join(f"`{sid}`" for sid in risk.evidence_source_ids))

# ── Tab: Risk Editor ────────────────────────────────────────────────────────

with tab_risk_edit:
    st.subheader("Risk Factor Editor")
    st.caption("Adjust risk scores. Changes recalculate coefficients immediately.")

    score_options = [1.0, 1.5, 2.0]
    score_labels = {1.0: "1.0 — Low risk", 1.5: "1.5 — Medium / unclear", 2.0: "2.0 — High risk"}

    edited = run_state.initialize_edited_factors(
        st.session_state,
        run_id=run_id,
        risk_factors=ro.risk_factors.model_dump(),
    )

    st.markdown("### Implementation Risk")

    impl_factors = edited.get("implementation", [])
    for j, factor_data in enumerate(impl_factors):
        col_name, col_score, col_reason = st.columns([2, 1.5, 3])

        with col_name:
            st.markdown(f"**{factor_data['factor']}**")
            st.caption(f"Weight: {factor_data['weight']}")

        with col_score:
            current_idx = score_options.index(factor_data["score"]) if factor_data["score"] in score_options else 1
            new_score = st.selectbox(
                "Score",
                score_options,
                index=current_idx,
                format_func=lambda x: score_labels[x],
                key=f"impl_score_{j}",
                label_visibility="collapsed",
            )
            if new_score != factor_data["score"]:
                factor_data["score"] = new_score

        with col_reason:
            st.caption(factor_data.get("reason", "—") or "—")

    st.markdown("### Client Risk")

    client_factors = edited.get("client", [])
    for j, factor_data in enumerate(client_factors):
        col_name, col_score, col_reason = st.columns([2, 1.5, 3])

        with col_name:
            st.markdown(f"**{factor_data['factor']}**")
            st.caption(f"Weight: {factor_data['weight']}")

        with col_score:
            current_idx = score_options.index(factor_data["score"]) if factor_data["score"] in score_options else 1
            new_score = st.selectbox(
                "Score",
                score_options,
                index=current_idx,
                format_func=lambda x: score_labels[x],
                key=f"client_score_{j}",
                label_visibility="collapsed",
            )
            if new_score != factor_data["score"]:
                factor_data["score"] = new_score

        with col_reason:
            st.caption(factor_data.get("reason", "—") or "—")

    # Recalculate coefficients
    st.session_state["edited_factors"] = edited

    edited_risk_factors = RiskFactors(
        implementation=[RiskFactor(**f) for f in impl_factors],
        client=[RiskFactor(**f) for f in client_factors],
    )
    coefficients = risk_model.calculate_coefficients(edited_risk_factors)

    st.divider()
    st.subheader("Risk Coefficients")

    cc1, cc2, cc3 = st.columns(3)

    def _coef_delta(val: float) -> str:
        if val <= 1.2:
            return "normal"
        elif val <= 1.5:
            return "off"
        return "inverse"

    cc1.metric(
        "Implementation",
        f"{coefficients.implementation:.2f}",
        delta=f"{'Low' if coefficients.implementation <= 1.2 else 'Medium' if coefficients.implementation <= 1.5 else 'High'} risk",
        delta_color=_coef_delta(coefficients.implementation),
    )
    cc2.metric(
        "Client",
        f"{coefficients.client:.2f}",
        delta=f"{'Low' if coefficients.client <= 1.2 else 'Medium' if coefficients.client <= 1.5 else 'High'} risk",
        delta_color=_coef_delta(coefficients.client),
    )
    cc3.metric(
        "Overall",
        f"{coefficients.overall:.2f}",
        delta=f"{'Low' if coefficients.overall <= 1.2 else 'Medium' if coefficients.overall <= 1.5 else 'High'} risk",
        delta_color=_coef_delta(coefficients.overall),
    )

    # Update the run output with edited values
    ro.risk_factors = edited_risk_factors
    ro.risk_coefficients = coefficients
    st.session_state["run_output"] = ro.model_dump()

# ── Tab: Offer Outline ───────────────────────────────────────────────────────

with tab_offer:
    st.subheader("Offer Outline")

    if not ro.offer_outline.sections and not ro.offer_outline.draft_snippets:
        st.info("No offer outline available.")
    else:
        if ro.offer_outline.sections:
            st.markdown("### Proposed Sections")
            for section in ro.offer_outline.sections:
                with st.expander(section.title, expanded=True):
                    if section.key_points:
                        for point in section.key_points:
                            st.markdown(f"- {point}")
                    else:
                        st.caption("No key points specified.")

        if ro.offer_outline.draft_snippets:
            st.markdown("### Draft Snippets")
            for draft in ro.offer_outline.draft_snippets:
                with st.expander(f"Draft: {draft.section}", expanded=False):
                    st.markdown(draft.content)

# ── Tab: Confidence ──────────────────────────────────────────────────────────

with tab_notes:
    st.subheader("Confidence Notes")

    if ro.confidence_notes:
        for note in ro.confidence_notes:
            icon = "⚠️" if any(w in note.lower() for w in ["weak", "low", "slabý", "chybějící", "missing"]) else "ℹ️"
            st.markdown(f"{icon} {note}")
    else:
        st.info("No confidence notes.")

    st.divider()

    st.subheader("Limitations")

    if ro.limitations:
        for lim in ro.limitations:
            st.markdown(f"- {lim}")
    else:
        st.info("No limitations noted.")
