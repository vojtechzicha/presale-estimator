"""Indexing pipeline: FTS5 + embedding generation."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import numpy as np

from . import db, parser, normalizer


EMBEDDING_MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

# Lazy-loaded model
_model = None


def get_embedding_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    return _model


def scan_corpus(corpus_root: Path) -> list[dict]:
    """Scan corpus directory and return case info without modifying anything."""
    cases = []
    if not corpus_root.is_dir():
        return cases

    doc_exts = ["md", "txt", "pdf", "docx"]
    estimate_exts = ["csv", "xlsx"]

    for case_dir in sorted(corpus_root.iterdir()):
        if not case_dir.is_dir() or case_dir.name.startswith("."):
            continue

        case_id = case_dir.name
        info = {
            "case_id": case_id,
            "path": str(case_dir),
            "has_rfq": parser.find_file(case_dir, "rfq", doc_exts) is not None,
            "has_offer": parser.find_file(case_dir, "offer", doc_exts) is not None,
            "has_estimate": parser.find_file(case_dir, "estimate", estimate_exts) is not None,
            "has_meta": (case_dir / "meta.json").exists(),
            "warnings": [],
        }

        if not info["has_rfq"]:
            info["warnings"].append("Missing required rfq file")
        if not info["has_offer"]:
            info["warnings"].append("Missing required offer file")
        if not info["has_estimate"]:
            info["warnings"].append("Missing required estimate file")

        cases.append(info)

    return cases


def ingest_case(case_dir: Path, case_id: str) -> list[str]:
    """Ingest a single case: parse, normalize, chunk, index."""
    warnings: list[str] = []
    conn = db.get_connection()

    doc_exts = ["md", "txt", "pdf", "docx"]
    estimate_exts = ["csv", "xlsx"]

    # Clear existing data for this case
    conn.execute("DELETE FROM chunks WHERE case_id = ?", (case_id,))
    conn.execute("DELETE FROM cases WHERE case_id = ?", (case_id,))
    conn.execute("DELETE FROM parsing_status WHERE case_id = ?", (case_id,))

    # Load metadata
    meta_file = case_dir / "meta.json"
    meta = {}
    has_meta = False
    if meta_file.exists():
        try:
            meta = json.loads(meta_file.read_text(encoding="utf-8"))
            has_meta = True
        except Exception as e:
            warnings.append(f"Failed to parse meta.json: {e}")

    # Find files
    rfq_file = parser.find_file(case_dir, "rfq", doc_exts)
    offer_file = parser.find_file(case_dir, "offer", doc_exts)
    estimate_file = parser.find_file(case_dir, "estimate", estimate_exts)

    # Insert case record
    conn.execute(
        "INSERT INTO cases (case_id, corpus_path, client, domain, tech_stack, "
        "project_size_bucket, actual_md, notes, rfq_file, offer_file, estimate_file, meta_file) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            case_id,
            str(case_dir),
            meta.get("client", ""),
            meta.get("domain", ""),
            json.dumps(meta.get("tech_stack", [])),
            meta.get("project_size_bucket", ""),
            meta.get("actual_md"),
            meta.get("notes", ""),
            str(rfq_file) if rfq_file else None,
            str(offer_file) if offer_file else None,
            str(estimate_file) if estimate_file else None,
            str(meta_file) if has_meta else None,
        ),
    )

    # Parse and chunk each file type
    file_map = {
        "rfq": (rfq_file, doc_exts),
        "offer": (offer_file, doc_exts),
        "estimate": (estimate_file, estimate_exts),
    }

    has_rfq = False
    has_offer = False
    has_estimate = False

    for file_type, (file_path, _) in file_map.items():
        if file_path is None:
            continue

        text, parse_warnings = parser.parse_document(file_path)
        warnings.extend(parse_warnings)

        if not text.strip():
            warnings.append(f"Empty content for {file_type} in {case_id}")
            continue

        if file_type == "rfq":
            has_rfq = True
        elif file_type == "offer":
            has_offer = True
        elif file_type == "estimate":
            has_estimate = True

        # Normalize and save full text
        normalized = normalizer.normalize_text(text)
        norm_dir = Path(__file__).parent.parent / "data" / "normalized" / case_id
        norm_dir.mkdir(parents=True, exist_ok=True)
        (norm_dir / f"{file_type}.txt").write_text(normalized, encoding="utf-8")

        # Chunk
        chunks = normalizer.chunk_text(normalized)

        # Insert chunks
        for i, chunk_text in enumerate(chunks):
            source_id = f"{case_id}::{file_type}::chunk-{i:02d}"
            conn.execute(
                "INSERT INTO chunks (case_id, file_type, chunk_index, text, source_id) "
                "VALUES (?, ?, ?, ?, ?)",
                (case_id, file_type, i, chunk_text, source_id),
            )

    # Insert parsing status
    conn.execute(
        "INSERT INTO parsing_status (case_id, has_rfq, has_offer, has_estimate, has_meta, warnings) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (case_id, int(has_rfq), int(has_offer), int(has_estimate), int(has_meta), json.dumps(warnings)),
    )

    conn.commit()
    conn.close()
    return warnings


def build_embeddings(progress_callback=None) -> None:
    """Generate embeddings for all chunks that don't have them."""
    model = get_embedding_model()
    conn = db.get_connection()

    chunks = conn.execute(
        "SELECT chunk_id, text FROM chunks WHERE embedding IS NULL"
    ).fetchall()

    total = len(chunks)
    if total == 0:
        conn.close()
        return

    batch_size = 32
    for i in range(0, total, batch_size):
        batch = chunks[i : i + batch_size]
        texts = [row["text"] for row in batch]
        embeddings = model.encode(texts, show_progress_bar=False)

        for row, emb in zip(batch, embeddings):
            emb_bytes = np.array(emb, dtype=np.float32).tobytes()
            conn.execute(
                "UPDATE chunks SET embedding = ? WHERE chunk_id = ?",
                (emb_bytes, row["chunk_id"]),
            )

        conn.commit()

        if progress_callback:
            progress_callback(min(i + batch_size, total), total)

    conn.close()
