"""Document parsing for supported file formats."""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import List, Optional, Tuple


def parse_document(file_path: Path) -> Tuple[str, List[str]]:
    """Parse a document and return (text, warnings)."""
    suffix = file_path.suffix.lower()
    warnings: list[str] = []

    try:
        if suffix in (".md", ".txt"):
            text = file_path.read_text(encoding="utf-8", errors="replace")
        elif suffix == ".docx":
            text = _parse_docx(file_path)
        elif suffix == ".pdf":
            text = _parse_pdf(file_path)
        elif suffix == ".csv":
            text = _parse_csv(file_path)
        elif suffix == ".xlsx":
            text = _parse_xlsx(file_path)
        else:
            return "", [f"Unsupported format: {suffix}"]
    except Exception as e:
        return "", [f"Parse error for {file_path.name}: {e}"]

    if not text.strip():
        warnings.append(f"Empty content after parsing: {file_path.name}")

    return text, warnings


def _parse_docx(file_path: Path) -> str:
    from docx import Document

    doc = Document(str(file_path))
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]

    # Also extract tables
    for table in doc.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                paragraphs.append(" | ".join(cells))

    return "\n\n".join(paragraphs)


def _parse_pdf(file_path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(file_path))
    pages = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            pages.append(text)
    return "\n\n".join(pages)


def _parse_csv(file_path: Path) -> str:
    text = file_path.read_text(encoding="utf-8", errors="replace")
    reader = csv.reader(io.StringIO(text))
    lines = []
    for row in reader:
        lines.append(" | ".join(row))
    return "\n".join(lines)


def _parse_xlsx(file_path: Path) -> str:
    import pandas as pd

    sheets = pd.read_excel(str(file_path), sheet_name=None, engine="openpyxl")
    parts = []
    for sheet_name, df in sheets.items():
        parts.append(f"## Sheet: {sheet_name}")
        parts.append(df.to_string(index=False))
    return "\n\n".join(parts)


def find_file(case_dir: Path, prefix: str, extensions: List[str]) -> Optional[Path]:
    """Find a file matching prefix with any of the given extensions."""
    for ext in extensions:
        candidate = case_dir / f"{prefix}.{ext}"
        if candidate.exists():
            return candidate
    # Also check for files starting with prefix
    for f in case_dir.iterdir():
        if f.is_file() and f.stem.lower() == prefix.lower() and f.suffix.lstrip(".").lower() in extensions:
            return f
    return None
