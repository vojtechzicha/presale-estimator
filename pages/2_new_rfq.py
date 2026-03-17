"""New RFQ – submit a new RFQ and run analysis."""

import json
import tempfile
from pathlib import Path

import streamlit as st

from src import (
    app_config,
    db,
    retrieval,
    parser,
    normalizer,
    bundle_builder,
    codex_runner,
    risk_model,
    run_state,
)
from src.schemas import RunOutput

RUNS_DIR = Path(__file__).parent.parent / "runs"

# ── Header ───────────────────────────────────────────────────────────────────

st.title("New RFQ")
st.caption("Submit a new Request for Quotation and run the presale analysis pipeline.")

# Check if corpus is ready
chunk_count = db.get_chunk_count()
embedded_cases = db.get_cases_with_embeddings()

if chunk_count == 0:
    st.warning("No corpus data available. Please set up and index your corpus first.")
    st.stop()

if embedded_cases == 0:
    st.warning("No embeddings built yet. Go to Corpus Setup and click **Rebuild Index**.")
    st.stop()

st.divider()

# ── RFQ Input ────────────────────────────────────────────────────────────────

st.subheader("RFQ Input")

input_method = st.radio(
    "Input method",
    ["Paste text", "Upload file"],
    horizontal=True,
    label_visibility="collapsed",
)

rfq_text = ""
uploaded_file_name = None

if input_method == "Paste text":
    rfq_text = st.text_area(
        "RFQ text",
        height=250,
        placeholder="Paste the full RFQ text here...",
    )
else:
    uploaded = st.file_uploader(
        "Upload RFQ document",
        type=["txt", "md", "pdf", "docx"],
    )
    if uploaded:
        uploaded_file_name = uploaded.name
        # Save to temp and parse
        suffix = Path(uploaded.name).suffix
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            tmp.write(uploaded.read())
            tmp_path = Path(tmp.name)

        text, warnings = parser.parse_document(tmp_path)
        rfq_text = normalizer.normalize_text(text)
        tmp_path.unlink(missing_ok=True)

        if warnings:
            for w in warnings:
                st.markdown(f'<div class="warning-box">{w}</div>', unsafe_allow_html=True)

        if rfq_text:
            with st.expander("Parsed RFQ text", expanded=False):
                st.text(rfq_text[:3000] + ("..." if len(rfq_text) > 3000 else ""))

st.divider()

# ── Context Hints ────────────────────────────────────────────────────────────

st.subheader("Context Hints")
st.caption("Optional fields to improve retrieval and analysis quality.")

col1, col2 = st.columns(2)

with col1:
    hint_client = st.text_input("Known client", placeholder="e.g. HLT, ACME Corp")
    hint_domain = st.text_input("Domain", placeholder="e.g. healthcare, fintech, e-commerce")
    hint_stack = st.text_input("Expected tech stack", placeholder="e.g. React, Node.js, PostgreSQL")

with col2:
    hint_seniority = st.selectbox(
        "Expected team seniority",
        ["", "Junior-heavy", "Mixed", "Senior-heavy"],
    )
    hint_constraints = st.text_area(
        "Known constraints",
        placeholder="e.g. fixed deadline, compliance requirements, legacy integration",
        height=100,
    )

context_hints = {
    "client": hint_client,
    "domain": hint_domain,
    "stack": hint_stack,
    "team_seniority": hint_seniority,
    "known_constraints": hint_constraints,
}

st.divider()

# ── Mode & Effort ────────────────────────────────────────────────────────────

codex_available, codex_msg = codex_runner.check_codex_available()
language_options = app_config.get_output_language_options()
language_labels = {option["value"]: option["label"] for option in language_options}
default_output_language = app_config.get_default_output_language()
default_language_index = next(
    (
        idx for idx, option in enumerate(language_options)
        if option["value"] == default_output_language
    ),
    0,
)

col_mode, col_effort, col_language = st.columns([2, 1, 1])

with col_mode:
    if codex_available:
        st.markdown(
            f'<div class="success-box"><strong>Codex mode:</strong> {codex_msg}</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f'<div class="warning-box"><strong>Fallback mode:</strong> {codex_msg} — '
            f'will generate a prompt bundle for manual execution.</div>',
            unsafe_allow_html=True,
        )

with col_effort:
    effort_options = list(codex_runner.EFFORT_PROFILES.keys())
    effort_labels = {
        name: f"{name.title()} ({codex_runner.get_effort_profile(name)['typical_duration_label']})"
        for name in effort_options
    }
    selected_effort = st.selectbox(
        "Codex effort level",
        effort_options,
        index=effort_options.index("high"),
        format_func=lambda x: effort_labels.get(x, x),
        disabled=not codex_available,
    )

with col_language:
    selected_output_language = st.selectbox(
        "Output language",
        [option["value"] for option in language_options],
        index=default_language_index,
        format_func=lambda value: language_labels.get(value, value),
    )

if codex_available:
    st.caption(
        "Large RFQs can take several minutes even in low effort mode. "
        "These ranges are based on real runs, and the timeout shown during execution is a hard cap rather than the expected finish time."
    )

st.divider()

# ── Retrieval Preview & Run ──────────────────────────────────────────────────

col_run, col_preview = st.columns([1, 1])

with col_preview:
    preview_clicked = st.button("Preview Retrieval", use_container_width=True, disabled=not rfq_text)

with col_run:
    run_clicked = st.button(
        "Run Analysis",
        type="primary",
        use_container_width=True,
        disabled=not rfq_text,
    )

# ── Retrieval Preview ────────────────────────────────────────────────────────

if preview_clicked and rfq_text:
    with st.spinner("Running retrieval..."):
        result = retrieval.retrieve(rfq_text, context_hints)
        st.session_state["retrieval_preview"] = result

if "retrieval_preview" in st.session_state:
    result = st.session_state["retrieval_preview"]

    st.subheader("Retrieval Preview")

    conf = result["confidence"]
    conf_labels = {"high": "High", "medium": "Medium", "low": "Low"}

    pcol1, pcol2, pcol3 = st.columns(3)
    pcol1.metric("Matched Cases", len(result["top_cases"]))
    pcol2.metric("Snippets", len(result["top_snippets"]))
    pcol3.metric("Confidence", conf_labels.get(conf, conf))

    if conf == "low":
        st.markdown(
            '<div class="warning-box">Low retrieval confidence. Results may not be reliable. '
            'Consider providing more context hints or verifying the corpus.</div>',
            unsafe_allow_html=True,
        )

    if result["top_cases"]:
        with st.expander("Top candidate cases", expanded=True):
            for cid in result["top_cases"]:
                meta = result["case_metadata"].get(cid, {})
                client = meta.get("client", "")
                domain = meta.get("domain", "")
                label = f"**{cid}**"
                if client:
                    label += f"  ---  {client}"
                if domain:
                    label += f"  |  {domain}"
                st.markdown(label)

    if result["top_snippets"]:
        with st.expander("Top snippets", expanded=False):
            for snippet in result["top_snippets"][:5]:
                st.markdown(f"**`{snippet['source_id']}`**")
                st.text(snippet["text"][:300] + ("..." if len(snippet["text"]) > 300 else ""))
                st.markdown("---")

# ── Run Analysis ─────────────────────────────────────────────────────────────


def _format_elapsed(seconds):
    """Format elapsed seconds as M:SS."""
    m, s = divmod(int(seconds), 60)
    return f"{m}:{s:02d}"


if run_clicked and rfq_text:
    run_state.clear_transient_result_state(st.session_state)

    effort_profile = codex_runner.get_effort_profile(selected_effort)
    timeout_secs = effort_profile["timeout_seconds"]
    typical_label = effort_profile["typical_duration_label"]

    with st.status("Running analysis pipeline...", expanded=True) as status:
        # ── Phase 1: Retrieval ───────────────────────────────────────────
        st.write("**Phase 1:** Retrieval...")
        retrieval_result = retrieval.retrieve(rfq_text, context_hints)
        st.write(
            f"Found {len(retrieval_result['top_cases'])} cases, "
            f"{len(retrieval_result['top_snippets'])} snippets "
            f"(confidence: {retrieval_result['confidence']})"
        )

        # ── Phase 2: Build workspace bundle ──────────────────────────────
        st.write("**Phase 2:** Building workspace bundle...")
        run_id = bundle_builder.generate_run_id()
        run_dir = bundle_builder.create_run_directory(RUNS_DIR, run_id)
        workspace = bundle_builder.build_workspace(
            run_dir, rfq_text, context_hints, retrieval_result, selected_output_language
        )
        st.write(f"Bundle created: `{run_id}`")

        # ── Phase 3: Codex exec or fallback ──────────────────────────────
        if codex_available:
            st.write(
                f"**Phase 3:** Running Codex exec "
                f"(effort: **{selected_effort}**, typically {typical_label}, "
                f"timeout: {timeout_secs // 60} min)..."
            )

            # Live progress placeholder
            progress_placeholder = st.empty()

            def on_progress(elapsed, stderr_line):
                elapsed_str = _format_elapsed(elapsed)
                timeout_str = _format_elapsed(timeout_secs)
                pct = min(elapsed / timeout_secs, 1.0)

                parts = [f"Codex running... **{elapsed_str}** / {timeout_str}"]
                if stderr_line:
                    parts.append(f"  |  `{stderr_line[:80]}`")

                progress_placeholder.progress(pct, text="  ".join(parts))

            success, result_output, message = codex_runner.run_codex(
                workspace,
                effort=selected_effort,
                on_progress=on_progress,
            )
            progress_placeholder.empty()

            if success and result_output:
                # Merge AI risk scores with default structure
                ai_factors = result_output.risk_factors.model_dump()
                default_factors = risk_model.create_default_risk_factors()
                merged_factors = risk_model.merge_ai_scores(default_factors, ai_factors)
                result_output.risk_factors = merged_factors
                result_output.risk_coefficients = risk_model.calculate_coefficients(merged_factors)
                result_output.run_id = run_id

                run_state.store_successful_run(
                    st.session_state,
                    run_id=run_id,
                    run_dir=run_dir,
                    retrieval_result=retrieval_result,
                    run_output=result_output.model_dump(),
                    original_ai_factors=ai_factors,
                )

                status.update(label=f"Analysis complete! ({message})", state="complete")
                st.success(f"Run `{run_id}` completed successfully. Go to **Review Result** to inspect.")
            else:
                st.warning(f"Codex exec failed: {message}")
                st.write("Generating fallback bundle...")
                fallback_dir = codex_runner.generate_fallback_bundle(run_dir, effort=selected_effort)

                run_state.store_fallback_run(
                    st.session_state,
                    run_id=run_id,
                    run_dir=run_dir,
                    retrieval_result=retrieval_result,
                )

                status.update(label="Fallback bundle generated", state="complete")
                st.info(f"Fallback bundle saved to `{fallback_dir}`. See Export page for details.")
        else:
            st.write("**Phase 3:** Generating fallback bundle (Codex not available)...")
            fallback_dir = codex_runner.generate_fallback_bundle(run_dir, effort=selected_effort)

            run_state.store_fallback_run(
                st.session_state,
                run_id=run_id,
                run_dir=run_dir,
                retrieval_result=retrieval_result,
            )

            status.update(label="Fallback bundle generated", state="complete")
            st.info(f"Fallback bundle saved to `{fallback_dir}`. See Export page for details.")

    # Check for manually placed result.json (from fallback run)
    if st.session_state.get("run_status") == "fallback":
        result_path = codex_runner.find_manual_result_file(run_dir)

        if result_path is not None:
            try:
                result_data = json.loads(result_path.read_text(encoding="utf-8"))
                run_output = RunOutput(**result_data)
                run_output.run_id = run_id

                ai_factors = run_output.risk_factors.model_dump()
                default_factors = risk_model.create_default_risk_factors()
                merged_factors = risk_model.merge_ai_scores(default_factors, ai_factors)
                run_output.risk_factors = merged_factors
                run_output.risk_coefficients = risk_model.calculate_coefficients(merged_factors)

                run_state.store_successful_run(
                    st.session_state,
                    run_id=run_id,
                    run_dir=run_dir,
                    retrieval_result=retrieval_result,
                    run_output=run_output.model_dump(),
                    original_ai_factors=ai_factors,
                )

                st.success("Found result.json from manual run! Go to **Review Result**.")
            except Exception as e:
                st.error(f"Failed to load result.json: {e}")
