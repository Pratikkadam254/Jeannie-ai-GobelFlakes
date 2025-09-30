"""
Beautiful terminal UI helpers using Rich.

These helpers are opt-in and controlled by PRETTY_TERMINAL in config.
"""
from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Dict, Iterable, Iterator, List

from rich.console import Console
from rich.panel import Panel
from rich.rule import Rule
from rich.status import Status
from rich.table import Table
from rich.text import Text
from rich.markdown import Markdown

_console = Console(highlight=False)


def banner() -> None:
    """Render a big banner at startup."""
    _console.print(Rule(style="cyan"))
    title = Text("RAG Pipeline • Clio → Supabase", style="bold cyan")
    subtitle = Text("Document ingestion, OCR, chunking, embeddings, vector storage", style="dim")
    _console.print(title, justify="center")
    _console.print(subtitle, justify="center")
    _console.print(Rule(style="cyan"))


def section(title: str) -> None:
    """Render a section divider with a title."""
    _console.print(Rule(title, style="magenta"))


def step(message: str) -> None:
    """Render a single step line."""
    _console.print(f"[bold white]›[/] {message}")


def success(message: str) -> None:
    _console.print(f"[bold green]✔[/] {message}")


def warn(message: str) -> None:
    _console.print(f"[bold yellow]![/] {message}")


def error(message: str) -> None:
    _console.print(f"[bold red]✖[/] {message}")


def document_panel(raw_data: Dict[str, Any]) -> None:
    """Render a panel with document details from master_documents.raw_data."""
    lines: List[str] = []

    def add(label: str, key: str) -> None:
        value = raw_data.get(key)
        if value is not None:
            lines.append(f"[bold]{label}:[/] {value}")

    add("Name", "name")
    add("ID", "id")
    add("Content Type", "content_type")
    add("File Size", "size")
    add("Owner", "owner")

    content = "\n".join(lines) if lines else "No metadata available"
    _console.print(Panel(content, title="Document", border_style="blue"))


def docs_overview_table(docs: Iterable[Dict[str, Any]]) -> None:
    """Render a table of selected docs before processing."""
    table = Table(title="Selected Documents", title_style="bold blue", expand=True)
    table.add_column("#", style="cyan", no_wrap=True)
    table.add_column("Name", style="white")
    table.add_column("ID", style="dim")
    table.add_column("MIME", style="magenta")
    table.add_column("Vectorized?", style="green")
    for idx, d in enumerate(docs, start=1):
        rd = d.get("raw_data", {})
        table.add_row(
            str(idx),
            str(rd.get("name", "")),
            str(rd.get("id", "")),
            str(rd.get("content_type", "")),
            str(d.get("vectorized")),
        )
    _console.print(table)


def text_panel(title: str, text: str, *, max_chars: int = 2000, border: str = "green") -> None:
    """Render a large text panel, truncated for readability."""
    snippet = (text[: max_chars - 3] + "…") if len(text) > max_chars else text
    header = f"{title}  [dim](len={len(text)})[/]"
    _console.print(Panel(snippet or "<empty>", title=header, border_style=border))


def markdown_panel(title: str, markdown_text: str, *, max_chars: int = 6000, border: str = "green") -> None:
    """Render Markdown in a bordered panel with Rich's Markdown renderer."""
    snippet = (markdown_text[: max_chars - 3] + "…") if len(markdown_text) > max_chars else markdown_text
    header = f"{title}  [dim](len={len(markdown_text)})[/]"
    _console.print(Panel(Markdown(snippet or "<empty>", code_theme="monokai"), title=header, border_style=border))


def ocr_panel(text: str) -> None:
    """Render OCR output panel explicitly as Markdown."""
    markdown_panel("Mistral OCR Extracted Text", text, border="yellow")


def ocr_process_steps() -> None:
    """Render the OCR process steps information."""
    table = Table(title="Mistral OCR Process", title_style="bold yellow", expand=True)
    table.add_column("Step", style="cyan", no_wrap=True)
    table.add_column("Action", style="white")
    table.add_column("Status", style="green")
    
    table.add_row("1", "Upload file to Mistral", "🔄 In Progress...")
    table.add_row("2", "Get file URL", "⏳ Waiting...")
    table.add_row("3", "Perform OCR extraction", "⏳ Waiting...")
    
    _console.print(table)


def ocr_step_update(step_num: int, status: str, details: str = "") -> None:
    """Update a specific OCR step status."""
    status_icons = {
        "in_progress": "🔄",
        "completed": "✅", 
        "failed": "❌",
        "waiting": "⏳"
    }
    
    icon = status_icons.get(status, "🔄")
    message = f"Step {step_num}: {details}" if details else f"Step {step_num}"
    _console.print(f"[bold cyan]{icon}[/] {message}")


def ocr_summary(
    file_size: int,
    processing_time: float,
    extracted_chars: int,
    file_id: str = "",
    document_url: str = ""
) -> None:
    """Render a summary of the OCR process."""
    table = Table(title="OCR Processing Summary", title_style="bold green", expand=True)
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="white")
    
    table.add_row("File Size", f"{file_size:,} bytes")
    table.add_row("Processing Time", f"{processing_time:.2f} seconds")
    table.add_row("Extracted Characters", f"{extracted_chars:,}")
    if file_id:
        table.add_row("Mistral File ID", file_id)
    if document_url:
        # Show truncated URL for readability
        display_url = document_url[:50] + "..." if len(document_url) > 50 else document_url
        table.add_row("Document URL", display_url)
    
    _console.print(table)


def tabular_summary(schema: list[str], rows_count: int) -> None:
    """Render a compact summary table for tabular files."""
    table = Table(title="Tabular Summary", title_style="bold blue", expand=True)
    table.add_column("Columns", style="cyan")
    table.add_column("Rows", style="cyan")
    table.add_row(str(len(schema)), str(rows_count))
    if schema:
        # Show first few column names as preview
        preview = ", ".join(schema[:8]) + (" …" if len(schema) > 8 else "")
        table.add_row("Preview", preview)
    _console.print(table)


def tabular_rows_preview(rows: List[Dict[str, Any]], *, max_rows: int = 5) -> None:
    """Render a preview of first rows for tabular data."""
    if not rows:
        warn("No tabular rows to preview.")
        return
    cols = list(rows[0].keys())
    table = Table(title=f"First {min(max_rows, len(rows))} Rows", title_style="bold blue", expand=True)
    for c in cols:
        table.add_column(str(c))
    for r in rows[:max_rows]:
        table.add_row(*[str(r.get(c, "")) for c in cols])
    _console.print(table)


def chunk_panels(
    chunks: List[str],
    metadatas: List[Dict[str, Any]],
    *,
    max_boxes: int = 8,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
    dividers_enabled: bool = False,
    divider_style: str | None = None,
) -> None:
    """Render panels for the first few chunks with metadata preview.

    Optionally shows chunking configuration (size, overlap, and divider info).
    """
    if not chunks:
        warn("No chunks to display.")
        return
    
    # Build configuration info string
    config_parts = []
    if chunk_overlap is not None and chunk_size:
        pct = int(round((chunk_overlap / chunk_size) * 100))
        config_parts.append(f"size={chunk_size} overlap={chunk_overlap} ({pct}%)")
    
    if dividers_enabled and divider_style:
        config_parts.append(f"dividers={divider_style}")
    
    overlap_info = f" | {' | '.join(config_parts)}" if config_parts else ""
    for i, (ch, meta) in enumerate(zip(chunks[:max_boxes], metadatas[:max_boxes])):
        header = f"Chunk #{i}  [dim](len={len(ch)})[/]"
        meta_preview = ", ".join([f"{k}={v}" for k, v in list(meta.items())[:6]])
        subtitle = f"{meta_preview}{overlap_info}" if meta_preview else overlap_info
        _console.print(
            Panel(
                Markdown(ch or "<empty>", code_theme="monokai"),
                title=header,
                subtitle=subtitle,
                border_style="cyan",
            )
        )
    if len(chunks) > max_boxes:
        warn(f"Showing first {max_boxes}/{len(chunks)} chunks. Use logs to inspect all.")


def db_update_summary(
    *,
    master_id: Any,
    metadata_id: Any,
    chunk_ids: List[Any],
    row_ids: List[Any] | None = None,
) -> None:
    """Render a compact summary of DB updates including document row and chunk ids."""
    table = Table(title="Database Updates", title_style="bold green", expand=True)
    table.add_column("Table", style="cyan")
    table.add_column("Row IDs / Info", style="white")
    table.add_row("master_documents", f"id={master_id}, vectorized=true")
    table.add_row("document_metadata", f"id={metadata_id}")
    if row_ids:
        preview_rows = ", ".join([str(rid) for rid in row_ids[:6]]) + (" …" if len(row_ids) > 6 else "")
        table.add_row("document_rows", f"count={len(row_ids)} | ids=[{preview_rows}]")
    if chunk_ids:
        preview = ", ".join([str(cid) for cid in chunk_ids[:6]]) + (" …" if len(chunk_ids) > 6 else "")
        table.add_row("documents (chunks)", f"count={len(chunk_ids)} | ids=[{preview}]")
    _console.print(table)


@contextmanager
def status(message: str) -> Iterator[Status]:
    """A status spinner context manager."""
    with _console.status(message, spinner="dots") as s:
        yield s


def rule(style: str = "cyan", title: str | None = None) -> None:
    _console.print(Rule(title, style=style))
