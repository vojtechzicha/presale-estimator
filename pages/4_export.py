"""Export – save run bundle, JSON, Markdown, and fallback prompt."""

import json
from pathlib import Path

import streamlit as st

from src.schemas import RunOutput
from src import exporter, codex_runner


def _show_tree(root: Path, prefix: str = "", max_depth: int = 3, depth: int = 0):
    """Display a file tree."""
    if depth >= max_depth:
        return

    items = sorted(root.iterdir())
    dirs = [i for i in items if i.is_dir()]
    files = [i for i in items if i.is_file()]

    for f in files:
        size = f.stat().st_size
        size_str = f"{size:,} B" if size < 1024 else f"{size/1024:.1f} KB"
        st.text(f"{prefix}  {f.name}  ({size_str})")

    for d in dirs:
        st.text(f"{prefix}  {d.name}/")
        _show_tree(d, prefix=prefix + "  ", max_depth=max_depth, depth=depth + 1)


# ── Header ───────────────────────────────────────────────────────────────────

st.title("Export")
st.caption("Save the analysis results in auditable formats.")

st.divider()

# ── Check state ──────────────────────────────────────────────────────────────

run_id = st.session_state.get("run_id")
run_dir_str = st.session_state.get("run_dir")
run_status = st.session_state.get("run_status")
has_output = "run_output" in st.session_state

if not run_id:
    st.markdown(
        '<div class="info-box">No analysis run available. '
        'Go to <strong>New RFQ</strong> to run an analysis first.</div>',
        unsafe_allow_html=True,
    )
    st.stop()

run_dir = Path(run_dir_str) if run_dir_str else None

# ── Run Info ─────────────────────────────────────────────────────────────────

col1, col2, col3 = st.columns(3)
col1.metric("Run ID", run_id)
col2.metric("Status", run_status or "unknown")
if run_dir:
    col3.metric("Bundle Path", str(run_dir.name))

st.divider()

# ── Export Buttons ───────────────────────────────────────────────────────────

st.subheader("Export Options")

if has_output:
    ro = RunOutput(**st.session_state["run_output"])
    output_dir = run_dir / "output" if run_dir else Path("output")

    col_json, col_md, col_bundle, col_fallback = st.columns(4)

    with col_json:
        export_json_clicked = st.button(
            "Export JSON",
            type="primary",
            use_container_width=True,
        )

    with col_md:
        export_md_clicked = st.button(
            "Export Markdown",
            use_container_width=True,
        )

    with col_bundle:
        export_bundle_clicked = st.button(
            "Export Run Bundle",
            use_container_width=True,
        )

    with col_fallback:
        export_fallback_clicked = st.button(
            "Export Fallback Prompt",
            use_container_width=True,
        )

    st.divider()

    # ── JSON Export ──────────────────────────────────────────────────────────

    if export_json_clicked:
        path = exporter.export_json(ro, output_dir)

        # Also export overrides if available
        original_factors = st.session_state.get("original_ai_factors", {})
        final_factors = ro.risk_factors.model_dump()
        if original_factors:
            exporter.export_overrides(original_factors, final_factors, output_dir)

        st.markdown(
            f'<div class="success-box">JSON exported to <code>{path}</code></div>',
            unsafe_allow_html=True,
        )

        # Download button
        json_data = json.dumps(ro.model_dump(), ensure_ascii=False, indent=2)
        st.download_button(
            "Download result.json",
            data=json_data,
            file_name=f"{run_id}_result.json",
            mime="application/json",
        )

    # ── Markdown Export ──────────────────────────────────────────────────────

    if export_md_clicked:
        path = exporter.export_markdown(ro, output_dir)
        st.markdown(
            f'<div class="success-box">Markdown report exported to <code>{path}</code></div>',
            unsafe_allow_html=True,
        )

        md_content = path.read_text(encoding="utf-8")
        st.download_button(
            "Download report.md",
            data=md_content,
            file_name=f"{run_id}_report.md",
            mime="text/markdown",
        )

    # ── Bundle Export ────────────────────────────────────────────────────────

    if export_bundle_clicked:
        # Export all components
        exporter.export_json(ro, output_dir)
        exporter.export_markdown(ro, output_dir)

        original_factors = st.session_state.get("original_ai_factors", {})
        final_factors = ro.risk_factors.model_dump()
        if original_factors:
            exporter.export_overrides(original_factors, final_factors, output_dir)

        corpus_root = st.session_state.get("corpus_root", "")
        cases = st.session_state.get("retrieval_result", {}).get("top_cases", [])
        exporter.export_manifest(
            run_id=run_id,
            corpus_root=corpus_root,
            cases_processed=len(cases),
            status=run_status or "unknown",
            output_dir=output_dir,
        )

        st.markdown(
            f'<div class="success-box">Complete run bundle exported to <code>{run_dir}</code></div>',
            unsafe_allow_html=True,
        )

        # Show bundle structure
        if run_dir and run_dir.exists():
            with st.expander("Bundle structure", expanded=True):
                _show_tree(run_dir)

    # ── Fallback Export ──────────────────────────────────────────────────────

    if export_fallback_clicked:
        if run_dir:
            fallback_dir = codex_runner.generate_fallback_bundle(run_dir)
            st.markdown(
                f'<div class="success-box">Fallback bundle exported to <code>{fallback_dir}</code></div>',
                unsafe_allow_html=True,
            )

            how_to_run = fallback_dir / "HOW_TO_RUN.md"
            if how_to_run.exists():
                with st.expander("HOW_TO_RUN.md", expanded=True):
                    st.markdown(how_to_run.read_text(encoding="utf-8"))

else:
    # Fallback mode – no result yet
    st.markdown(
        '<div class="warning-box">Analysis completed in fallback mode. '
        'No AI result available yet.</div>',
        unsafe_allow_html=True,
    )

    if run_dir and run_dir.exists():
        fallback_dir = run_dir / "fallback"
        if fallback_dir.exists():
            st.subheader("Fallback Bundle")

            how_to_run = fallback_dir / "HOW_TO_RUN.md"
            if how_to_run.exists():
                st.markdown(how_to_run.read_text(encoding="utf-8"))

            with st.expander("Bundle contents"):
                _show_tree(fallback_dir)
        else:
            col_gen = st.columns([1, 2, 1])[1]
            with col_gen:
                if st.button("Generate Fallback Bundle", type="primary", use_container_width=True):
                    fallback_dir = codex_runner.generate_fallback_bundle(run_dir)
                    st.markdown(
                        f'<div class="success-box">Fallback bundle generated at <code>{fallback_dir}</code></div>',
                        unsafe_allow_html=True,
                    )
                    st.rerun()

    st.divider()
    st.subheader("Load Manual Result")
    st.caption(
        "If you ran the fallback bundle manually, upload the resulting `result.json` here."
    )

    uploaded = st.file_uploader("Upload result.json", type=["json"])
    if uploaded:
        try:
            data = json.loads(uploaded.read())
            ro = RunOutput(**data)
            ro.run_id = run_id
            st.session_state["run_output"] = ro.model_dump()
            st.session_state["run_status"] = "success"
            st.success("Result loaded! Go to **Review Result** to inspect.")
            st.rerun()
        except Exception as e:
            st.error(f"Failed to parse result.json: {e}")
