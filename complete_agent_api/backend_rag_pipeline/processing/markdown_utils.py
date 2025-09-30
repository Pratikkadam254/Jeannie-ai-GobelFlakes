"""
Markdown formatting utilities for RAG pipeline.

These helpers convert extracted content into consistent Markdown so that
chunking and embeddings operate on a structured representation.
"""
from __future__ import annotations

from typing import Dict, List, Optional


def ensure_markdown(text: str, *, title: Optional[str] = None) -> str:
    """Wrap plain text into a simple Markdown document.

    - Adds an optional H1 title
    - Preserves paragraphs
    """
    text = text or ""
    parts: List[str] = []
    if title:
        parts.append(f"# {title}\n")
    parts.append(text.strip())
    return "\n\n".join(p for p in parts if p)


def tabular_to_markdown(schema: List[str], rows: List[Dict[str, object]], *, max_rows: int = 50) -> str:
    """Render tabular data into a GitHub-flavored Markdown table.

    Args:
        schema: List of column names
        rows: List of dictionaries (row data)
        max_rows: Limit number of rows rendered to keep markdown manageable
    """
    if not schema:
        return "(empty table)"

    # Header
    header = "| " + " | ".join(str(col) for col in schema) + " |"
    sep = "| " + " | ".join(["---"] * len(schema)) + " |"

    # Body
    body_lines: List[str] = []
    for row in rows[:max_rows]:
        cells = [str(row.get(col, "")) for col in schema]
        body_lines.append("| " + " | ".join(cells) + " |")

    body = "\n".join(body_lines) if body_lines else "(no rows)"
    return "\n".join([header, sep, body])
