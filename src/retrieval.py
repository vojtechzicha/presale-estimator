"""Two-phase retrieval: FTS5 candidates → embedding reranking."""

from __future__ import annotations

import json

import numpy as np

from . import db, indexer
from .schemas import Snippet


FTS_CANDIDATES = 12
MAX_CASES = 5
MAX_SNIPPETS = 10


def _cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    norm_a = np.linalg.norm(a)
    norm_b = np.linalg.norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return float(np.dot(a, b) / (norm_a * norm_b))


def extract_query_terms(rfq_text: str) -> str:
    """Extract key terms from RFQ text for FTS query."""
    import re

    # Remove very short words and common stopwords
    words = re.findall(r"\b\w{3,}\b", rfq_text.lower())

    # Czech + English stopwords
    stopwords = {
        "the", "and", "for", "are", "but", "not", "you", "all", "can", "had",
        "her", "was", "one", "our", "out", "has", "have", "been", "will",
        "with", "this", "that", "from", "they", "were", "which", "their",
        "what", "there", "when", "make", "like", "than", "each", "would",
        "pro", "jako", "nebo", "tak", "aby", "jen", "při", "jeho", "pod",
        "nad", "které", "která", "který", "jsou", "být", "bude", "může",
        "kde", "jak", "tyto", "tato", "toto", "tedy", "také", "mezi",
    }

    filtered = [w for w in words if w not in stopwords]

    # Take top terms by frequency, max 20
    from collections import Counter
    counter = Counter(filtered)
    top_terms = [term for term, _ in counter.most_common(20)]

    return " OR ".join(top_terms)


def phase1_fts_candidates(rfq_text: str) -> list[dict]:
    """Phase 1: Get candidate chunks via FTS5."""
    conn = db.get_connection()
    query = extract_query_terms(rfq_text)

    if not query:
        conn.close()
        return []

    try:
        rows = conn.execute(
            "SELECT c.chunk_id, c.source_id, c.case_id, c.file_type, c.text, c.embedding "
            "FROM chunks_fts f "
            "JOIN chunks c ON c.chunk_id = f.rowid "
            "WHERE chunks_fts MATCH ? "
            "ORDER BY rank "
            f"LIMIT {FTS_CANDIDATES * 3}",
            (query,),
        ).fetchall()
    except Exception:
        # Fallback: just get all chunks
        rows = conn.execute(
            "SELECT chunk_id, source_id, case_id, file_type, text, embedding "
            "FROM chunks WHERE embedding IS NOT NULL "
            f"LIMIT {FTS_CANDIDATES * 3}"
        ).fetchall()

    conn.close()
    return [dict(r) for r in rows]


def phase2_rerank(candidates: list[dict], query_embedding: np.ndarray) -> list[dict]:
    """Phase 2: Rerank candidates by embedding cosine similarity."""
    scored = []
    for cand in candidates:
        if cand["embedding"] is None:
            continue
        emb = np.frombuffer(cand["embedding"], dtype=np.float32)
        sim = _cosine_similarity(query_embedding, emb)
        scored.append({**cand, "similarity": sim})

    scored.sort(key=lambda x: x["similarity"], reverse=True)
    return scored


def retrieve(rfq_text: str, context_hints: dict = None) -> dict:
    """Full two-phase retrieval pipeline.

    Returns dict with:
      - top_cases: list of case_ids (max 5)
      - top_snippets: list of Snippet dicts (max 10)
      - case_metadata: dict of case_id -> metadata
      - confidence: "high" | "medium" | "low"
    """
    # Combine RFQ text with context hints for better retrieval
    search_text = rfq_text
    if context_hints:
        hints_parts = []
        for key, val in context_hints.items():
            if val:
                hints_parts.append(f"{key}: {val}")
        if hints_parts:
            search_text = rfq_text + "\n\n" + "\n".join(hints_parts)

    # Phase 1: FTS candidates
    candidates = phase1_fts_candidates(search_text)

    if not candidates:
        # Fallback: get all chunks with embeddings
        conn = db.get_connection()
        rows = conn.execute(
            "SELECT chunk_id, source_id, case_id, file_type, text, embedding "
            "FROM chunks WHERE embedding IS NOT NULL"
        ).fetchall()
        conn.close()
        candidates = [dict(r) for r in rows]

    if not candidates:
        return {
            "top_cases": [],
            "top_snippets": [],
            "case_metadata": {},
            "confidence": "low",
        }

    # Compute query embedding
    model = indexer.get_embedding_model()
    query_embedding = model.encode(search_text[:2000], show_progress_bar=False)

    # Phase 2: Rerank
    ranked = phase2_rerank(candidates, query_embedding)

    # Select top snippets
    seen_source_ids = set()
    top_snippets = []
    for item in ranked:
        if item["source_id"] not in seen_source_ids and len(top_snippets) < MAX_SNIPPETS:
            top_snippets.append(
                Snippet(
                    source_id=item["source_id"],
                    case_id=item["case_id"],
                    file_type=item["file_type"],
                    text=item["text"],
                ).model_dump()
            )
            seen_source_ids.add(item["source_id"])

    # Select top cases (by best snippet similarity per case)
    case_best_sim: dict[str, float] = {}
    for item in ranked:
        cid = item["case_id"]
        if cid not in case_best_sim or item["similarity"] > case_best_sim[cid]:
            case_best_sim[cid] = item["similarity"]

    sorted_cases = sorted(case_best_sim.items(), key=lambda x: x[1], reverse=True)
    top_case_ids = [cid for cid, _ in sorted_cases[:MAX_CASES]]

    # Get case metadata
    conn = db.get_connection()
    case_metadata = {}
    for cid in top_case_ids:
        row = conn.execute("SELECT * FROM cases WHERE case_id = ?", (cid,)).fetchone()
        if row:
            meta = dict(row)
            meta["tech_stack"] = json.loads(meta.get("tech_stack", "[]"))
            case_metadata[cid] = meta
    conn.close()

    # Determine confidence
    n_cases = len(top_case_ids)
    n_snippets = len(top_snippets)
    best_sim = sorted_cases[0][1] if sorted_cases else 0

    if n_cases >= 3 and n_snippets >= 5 and best_sim > 0.5:
        confidence = "high"
    elif n_cases >= 2 and best_sim > 0.3:
        confidence = "medium"
    else:
        confidence = "low"

    return {
        "top_cases": top_case_ids,
        "top_snippets": top_snippets,
        "case_metadata": case_metadata,
        "confidence": confidence,
    }
