# Presale Estimate Assistant

AI-powered tool that helps Solution Architects produce presale effort estimates by retrieving similar historical cases, generating work-breakdown estimates, and applying structured risk coefficients — all in a human-in-the-loop workflow.

Built as the prototype component of a bachelor thesis exploring RAG-based approaches to software project estimation.

## Features

- **Corpus ingestion** — parse RFQ documents, offers, and estimate spreadsheets (Markdown, PDF, DOCX, XLSX/CSV) into a local SQLite database with FTS5 full-text search
- **Multilingual embeddings** — sentence-transformers (`paraphrase-multilingual-MiniLM-L12-v2`) for semantic retrieval across Czech and English documents
- **Two-phase retrieval** — FTS5 candidate selection followed by cosine-similarity reranking
- **Codex CLI integration** — orchestrate [OpenAI Codex CLI](https://github.com/openai/codex) for structured LLM reasoning with configurable effort levels and timeout budgets
- **Risk coefficient model** — weighted implementation and client risk factors (requirement clarity, tech knowledge, integration complexity, scope stability, etc.) with three-level scoring
- **Structured output** — Pydantic-validated `RunOutput` schema covering RFQ summary, similar cases, estimate range with breakdown, specific risks, risk factors, and offer outline
- **Export** — download results as JSON or Markdown report
- **Fallback mode** — when Codex is unavailable, generates a self-contained bundle with prompt + context for manual LLM execution

## Architecture

```
┌─────────────────────────────────────────────────┐
│                  Streamlit UI                    │
│  ┌──────────┬──────────┬──────────┬──────────┐  │
│  │  Corpus  │  New RFQ │  Review  │  Export  │  │
│  │  Setup   │          │  Result  │          │  │
│  └──────────┴──────────┴──────────┴──────────┘  │
├─────────────────────────────────────────────────┤
│                   src/ modules                   │
│  parser → normalizer → indexer → retrieval      │
│  bundle_builder → codex_runner → exporter       │
│  schemas · risk_model · run_state · db          │
├─────────────────────────────────────────────────┤
│          SQLite + FTS5  │  Sentence-Transformers │
└─────────────────────────┴───────────────────────┘
         corpus/              data/        runs/
      (user-provided)     (runtime DB)  (run artifacts)
```

## Requirements

- Python 3.9+
- [Codex CLI](https://github.com/openai/codex) (optional — app works in fallback mode without it)

## Quick Start

```bash
# Clone
git clone https://github.com/vojtechzicha/presale-estimator.git
cd presale-estimator

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run
streamlit run app.py
```

The app opens at `http://localhost:8501`. Navigate through the four pages in order: Corpus Setup → New RFQ → Review Result → Export.

## Corpus Setup

The app expects a `corpus/` directory at the project root. Each subdirectory is one historical case:

```
corpus/
├── case-alpha/
│   ├── rfq.md          # or rfq.pdf, rfq.docx, rfq.txt
│   ├── offer.md        # or offer.pdf, offer.docx, offer.txt
│   ├── estimate.xlsx   # or estimate.csv
│   └── meta.json       # optional metadata
├── case-beta/
│   ├── rfq.pdf
│   ├── offer.docx
│   └── estimate.csv
└── ...
```

**File naming contract:** the parser looks for files whose name contains `rfq`, `offer`, or `estimate` (case-insensitive) with the appropriate extension.

**`meta.json` format** (all fields optional):
```json
{
  "client": "Acme Corp",
  "domain": "e-commerce",
  "tech_stack": ["React", "Node.js", "PostgreSQL"],
  "project_size_bucket": "medium",
  "actual_md": 120.5,
  "notes": "Fixed-price engagement"
}
```

The corpus directory is gitignored — you must provide your own historical data.

## Configuration

### `config/app_config.json`

Controls UI options such as available output languages:

```json
{
  "output_languages": [
    {"value": "English", "label": "English"},
    {"value": "Czech", "label": "Czech"}
  ],
  "default_output_language": "English"
}
```

### Effort Levels

The Codex runner supports four effort profiles that control reasoning depth and timeout:

| Level    | Timeout  | Typical Duration |
|----------|----------|------------------|
| `low`    | 7 min    | ~4-6 min         |
| `medium` | 12 min   | ~6-10 min        |
| `high`   | 20 min   | ~10-18 min       |
| `xhigh`  | 30 min   | ~18-30 min       |

### Environment Variables

- `PRESALE_CODEX_TIMEOUT_{LEVEL}_SECS` — override the default timeout for a specific effort level (e.g. `PRESALE_CODEX_TIMEOUT_HIGH_SECS=900`)

## Project Structure

```
.
├── app.py                  # Streamlit entry point
├── requirements.txt
├── config/
│   └── app_config.json     # UI configuration
├── pages/
│   ├── 1_corpus_setup.py   # Corpus ingestion & indexing
│   ├── 2_new_rfq.py        # RFQ input & estimation run
│   ├── 3_review_result.py  # Result review & risk editing
│   └── 4_export.py         # JSON/Markdown export
├── src/
│   ├── __init__.py
│   ├── app_config.py       # Config loader
│   ├── bundle_builder.py   # Workspace bundle for Codex
│   ├── codex_runner.py     # Codex CLI orchestration
│   ├── db.py               # SQLite + FTS5
│   ├── exporter.py         # Report generation
│   ├── indexer.py           # Corpus scanning & embedding
│   ├── normalizer.py       # Text normalization & chunking
│   ├── parser.py           # Document parsing (MD/PDF/DOCX/XLSX)
│   ├── retrieval.py        # Two-phase retrieval pipeline
│   ├── risk_model.py       # Risk coefficient calculation
│   ├── run_state.py        # Streamlit session state helpers
│   └── schemas.py          # Pydantic data contracts
├── tests/
│   ├── test_app_config_and_bundle.py
│   ├── test_codex_runner.py
│   └── test_run_state.py
├── docs/
│   └── prd.md              # Product requirements (Czech)
└── .streamlit/
    └── config.toml         # Streamlit theme & server config
```

## Tests

```bash
python -m pytest tests/ -v
```

## License

[MIT](LICENSE)

## Author

Vojtech Zicha — [github.com/vojtechzicha](https://github.com/vojtechzicha)
