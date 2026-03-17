"""Corpus Setup – connect corpus root, validate structure, reindex."""

import json
from pathlib import Path

import streamlit as st

from src import db, indexer

# ── Header ───────────────────────────────────────────────────────────────────

st.title("Corpus Setup")
st.caption("Connect your historical corpus, validate case structure, and build the search index.")

st.divider()

# ── Corpus Root ──────────────────────────────────────────────────────────────

default_corpus = str(Path(__file__).parent.parent / "corpus")
corpus_root = st.text_input(
    "Corpus root path",
    value=st.session_state.get("corpus_root", default_corpus),
    help="Local path to the folder containing historical case directories.",
)
st.session_state["corpus_root"] = corpus_root

col_scan, col_rebuild, col_clear = st.columns([1, 1, 1])

# ── Scan Corpus ──────────────────────────────────────────────────────────────

with col_scan:
    scan_clicked = st.button("Scan Corpus", type="primary", use_container_width=True)

with col_rebuild:
    rebuild_clicked = st.button("Rebuild Index", use_container_width=True)

with col_clear:
    clear_clicked = st.button("Clear All Data", use_container_width=True)

st.divider()

# ── Clear action ─────────────────────────────────────────────────────────────

if clear_clicked:
    db.clear_all()
    st.session_state.pop("scanned_cases", None)
    st.success("All data cleared.")
    st.rerun()

# ── Scan action ──────────────────────────────────────────────────────────────

if scan_clicked:
    corpus_path = Path(corpus_root)
    if not corpus_path.is_dir():
        st.error(f"Directory not found: `{corpus_root}`")
    else:
        with st.spinner("Scanning corpus directory..."):
            cases = indexer.scan_corpus(corpus_path)

        if not cases:
            st.warning("No case folders found in the corpus directory.")
        else:
            st.session_state["scanned_cases"] = cases

            # Ingest all cases
            total_warnings = []
            progress = st.progress(0, text="Ingesting cases...")

            for i, case_info in enumerate(cases):
                case_path = Path(case_info["path"])
                warnings = indexer.ingest_case(case_path, case_info["case_id"])
                total_warnings.extend(warnings)
                progress.progress(
                    (i + 1) / len(cases),
                    text=f"Ingesting {case_info['case_id']}... ({i+1}/{len(cases)})",
                )

            progress.empty()

            if total_warnings:
                with st.expander(f"Parsing warnings ({len(total_warnings)})", expanded=False):
                    for w in total_warnings:
                        st.markdown(f'<div class="warning-box">{w}</div>', unsafe_allow_html=True)

            st.markdown(
                f'<div class="success-box">Scanned and ingested <strong>{len(cases)}</strong> cases '
                f'with <strong>{db.get_chunk_count()}</strong> chunks.</div>',
                unsafe_allow_html=True,
            )

# ── Rebuild Index (embeddings) ───────────────────────────────────────────────

if rebuild_clicked:
    chunk_count = db.get_chunk_count()
    if chunk_count == 0:
        st.warning("No chunks to index. Scan the corpus first.")
    else:
        progress = st.progress(0, text="Loading embedding model...")

        def update_progress(done: int, total: int):
            progress.progress(
                done / total,
                text=f"Generating embeddings... ({done}/{total} chunks)",
            )

        indexer.build_embeddings(progress_callback=update_progress)
        progress.empty()

        embedded = db.get_cases_with_embeddings()
        st.markdown(
            f'<div class="success-box">Embedding index rebuilt. '
            f'<strong>{embedded}</strong> cases with embeddings.</div>',
            unsafe_allow_html=True,
        )

# ── Case List ────────────────────────────────────────────────────────────────

cases = db.get_all_cases()

if cases:
    st.subheader("Case Library")

    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Cases", len(cases))
    col2.metric("Total Chunks", db.get_chunk_count())
    col3.metric("With Embeddings", db.get_cases_with_embeddings())

    complete = sum(1 for c in cases if c.get("has_rfq") and c.get("has_offer") and c.get("has_estimate"))
    col4.metric("Complete Cases", f"{complete}/{len(cases)}")

    st.divider()

    # Case table
    for case in cases:
        warnings = json.loads(case.get("warnings") or "[]")
        has_warnings = bool(warnings)

        status_rfq = "ok" if case.get("has_rfq") else "missing"
        status_offer = "ok" if case.get("has_offer") else "missing"
        status_estimate = "ok" if case.get("has_estimate") else "missing"
        status_meta = "ok" if case.get("has_meta") else "n/a"

        with st.expander(
            f"**{case['case_id']}**"
            + (f"  —  {case.get('client', '')}" if case.get("client") else "")
            + (f"  |  {case.get('domain', '')}" if case.get("domain") else "")
            + ("  ⚠" if has_warnings else ""),
            expanded=False,
        ):
            c1, c2, c3, c4 = st.columns(4)

            def _status_icon(s: str) -> str:
                return {"ok": "✓", "missing": "✗", "n/a": "—"}.get(s, "?")

            def _status_color(s: str) -> str:
                return {"ok": "green", "missing": "red", "n/a": "gray"}.get(s, "gray")

            c1.markdown(f"**RFQ:** :{_status_color(status_rfq)}[{_status_icon(status_rfq)} {status_rfq}]")
            c2.markdown(f"**Offer:** :{_status_color(status_offer)}[{_status_icon(status_offer)} {status_offer}]")
            c3.markdown(f"**Estimate:** :{_status_color(status_estimate)}[{_status_icon(status_estimate)} {status_estimate}]")
            c4.markdown(f"**Meta:** :{_status_color(status_meta)}[{_status_icon(status_meta)} {status_meta}]")

            if case.get("tech_stack") and case["tech_stack"] != "[]":
                try:
                    stack = json.loads(case["tech_stack"]) if isinstance(case["tech_stack"], str) else case["tech_stack"]
                    if stack:
                        st.markdown("**Stack:** " + ", ".join(stack))
                except (json.JSONDecodeError, TypeError):
                    pass

            if case.get("actual_md"):
                st.markdown(f"**Actual MD:** {case['actual_md']}")

            if case.get("notes"):
                st.markdown(f"**Notes:** {case['notes']}")

            if has_warnings:
                for w in warnings:
                    st.markdown(f'<div class="warning-box">{w}</div>', unsafe_allow_html=True)
else:
    st.markdown(
        '<div class="info-box">No cases loaded yet. Set the corpus root path and click '
        '<strong>Scan Corpus</strong> to get started.</div>',
        unsafe_allow_html=True,
    )
