# CLAUDE.md

## Project Overview

Presale Estimate Assistant — a Streamlit prototype that uses RAG + Codex CLI to help Solution Architects produce effort estimates from historical project data.

## Python Version

Target: **Python 3.9**. Use `Optional[X]` (not `X | None`), `List[X]` from `typing` where needed, and `from __future__ import annotations` at the top of every module.

## Commands

```bash
# Run the app
streamlit run app.py

# Run tests
python -m pytest tests/ -v

# Import check
python -c "from src.schemas import RunOutput"
```

## Module Overview

| Module | Purpose |
|---|---|
| `src/schemas.py` | Pydantic models — `RunOutput` is the top-level contract |
| `src/db.py` | SQLite + FTS5 database (stored in `data/app.db`) |
| `src/parser.py` | Document parsing: MD, PDF, DOCX, XLSX, CSV |
| `src/normalizer.py` | Text cleanup and chunking |
| `src/indexer.py` | Corpus scanning, ingestion, embedding generation |
| `src/retrieval.py` | Two-phase retrieval: FTS5 → cosine reranking |
| `src/bundle_builder.py` | Assembles workspace bundle for Codex exec |
| `src/codex_runner.py` | Codex CLI orchestration with effort profiles and fallback |
| `src/risk_model.py` | Weighted risk coefficient calculation |
| `src/run_state.py` | Streamlit session state helpers |
| `src/app_config.py` | JSON config loader |
| `src/exporter.py` | JSON/Markdown report export |

## Key Patterns

- **Schemas**: All data contracts live in `src/schemas.py` as Pydantic `BaseModel` classes. `RunOutput` is the root model returned by Codex.
- **Risk model**: Implementation and client dimensions, each with weighted factors scored at 1.0 / 1.5 / 2.0. The AI suggests scores; the user can override them in the Review page.
- **Run state**: `src/run_state.py` manages transient Streamlit session state — clears result-specific keys between runs to prevent stale data leaking.
- **Paths**: Modules use `Path(__file__).parent.parent` to resolve project root. This works because `src/` is directly under the repo root.
- **Corpus**: The `corpus/` directory is gitignored. Users must provide their own historical case folders following the naming contract (see README).

## What's Not in Git

- `corpus/` — demo historical cases
- `data/` — SQLite database, normalized texts, embeddings
- `runs/` — Codex execution artifacts
- `.venv/` — virtual environment
