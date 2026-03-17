"""Text normalization and chunking pipeline."""

from __future__ import annotations

import re
import unicodedata


CHUNK_LENGTH = 1000  # characters
CHUNK_OVERLAP = 150  # characters


def normalize_text(text: str) -> str:
    """Clean whitespace, normalize encoding, prepare for indexing."""
    # Normalize unicode
    text = unicodedata.normalize("NFKC", text)
    # Normalize line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Collapse excessive whitespace (but keep paragraph breaks)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Strip leading/trailing whitespace per line
    lines = [line.strip() for line in text.split("\n")]
    text = "\n".join(lines)
    return text.strip()


def chunk_text(
    text: str,
    chunk_length: int = CHUNK_LENGTH,
    overlap: int = CHUNK_OVERLAP,
) -> list[str]:
    """Split text into overlapping chunks."""
    if not text:
        return []

    chunks: list[str] = []
    start = 0
    text_len = len(text)

    while start < text_len:
        end = start + chunk_length

        # Try to break at paragraph or sentence boundary
        if end < text_len:
            # Look for paragraph break
            para_break = text.rfind("\n\n", start + chunk_length // 2, end)
            if para_break > start:
                end = para_break + 2
            else:
                # Look for sentence end
                sentence_end = text.rfind(". ", start + chunk_length // 2, end)
                if sentence_end > start:
                    end = sentence_end + 2

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end >= text_len:
            break

        start = end - overlap

    return chunks
