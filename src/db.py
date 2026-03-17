"""SQLite database management with FTS5 support."""

from __future__ import annotations

import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "app.db"


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS cases (
            case_id TEXT PRIMARY KEY,
            corpus_path TEXT NOT NULL,
            client TEXT DEFAULT '',
            domain TEXT DEFAULT '',
            tech_stack TEXT DEFAULT '[]',
            project_size_bucket TEXT DEFAULT '',
            actual_md REAL,
            notes TEXT DEFAULT '',
            rfq_file TEXT,
            offer_file TEXT,
            estimate_file TEXT,
            meta_file TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS chunks (
            chunk_id INTEGER PRIMARY KEY AUTOINCREMENT,
            case_id TEXT NOT NULL,
            file_type TEXT NOT NULL,
            chunk_index INTEGER NOT NULL,
            text TEXT NOT NULL,
            source_id TEXT NOT NULL,
            embedding BLOB,
            FOREIGN KEY (case_id) REFERENCES cases(case_id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS parsing_status (
            case_id TEXT PRIMARY KEY,
            has_rfq INTEGER DEFAULT 0,
            has_offer INTEGER DEFAULT 0,
            has_estimate INTEGER DEFAULT 0,
            has_meta INTEGER DEFAULT 0,
            warnings TEXT DEFAULT '[]',
            FOREIGN KEY (case_id) REFERENCES cases(case_id)
        )
    """)

    # FTS5 virtual table
    cur.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
            source_id,
            case_id,
            file_type,
            text,
            content='chunks',
            content_rowid='chunk_id'
        )
    """)

    # Triggers to keep FTS in sync
    cur.executescript("""
        CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON chunks BEGIN
            INSERT INTO chunks_fts(rowid, source_id, case_id, file_type, text)
            VALUES (new.chunk_id, new.source_id, new.case_id, new.file_type, new.text);
        END;

        CREATE TRIGGER IF NOT EXISTS chunks_ad AFTER DELETE ON chunks BEGIN
            INSERT INTO chunks_fts(chunks_fts, rowid, source_id, case_id, file_type, text)
            VALUES ('delete', old.chunk_id, old.source_id, old.case_id, old.file_type, old.text);
        END;

        CREATE TRIGGER IF NOT EXISTS chunks_au AFTER UPDATE ON chunks BEGIN
            INSERT INTO chunks_fts(chunks_fts, rowid, source_id, case_id, file_type, text)
            VALUES ('delete', old.chunk_id, old.source_id, old.case_id, old.file_type, old.text);
            INSERT INTO chunks_fts(rowid, source_id, case_id, file_type, text)
            VALUES (new.chunk_id, new.source_id, new.case_id, new.file_type, new.text);
        END;
    """)

    conn.commit()
    conn.close()


def clear_case_data(case_id: str) -> None:
    conn = get_connection()
    conn.execute("DELETE FROM chunks WHERE case_id = ?", (case_id,))
    conn.execute("DELETE FROM parsing_status WHERE case_id = ?", (case_id,))
    conn.execute("DELETE FROM cases WHERE case_id = ?", (case_id,))
    conn.commit()
    conn.close()


def clear_all() -> None:
    conn = get_connection()
    conn.execute("DELETE FROM chunks")
    conn.execute("DELETE FROM parsing_status")
    conn.execute("DELETE FROM cases")
    conn.execute("INSERT INTO chunks_fts(chunks_fts) VALUES('rebuild')")
    conn.commit()
    conn.close()


def get_all_cases() -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT c.*, p.has_rfq, p.has_offer, p.has_estimate, p.has_meta, p.warnings "
        "FROM cases c LEFT JOIN parsing_status p ON c.case_id = p.case_id "
        "ORDER BY c.case_id"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_chunk_count() -> int:
    conn = get_connection()
    count = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    conn.close()
    return count


def get_cases_with_embeddings() -> int:
    conn = get_connection()
    count = conn.execute(
        "SELECT COUNT(DISTINCT case_id) FROM chunks WHERE embedding IS NOT NULL"
    ).fetchone()[0]
    conn.close()
    return count
