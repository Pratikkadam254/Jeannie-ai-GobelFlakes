"""
Chunk processing utilities for RAG pipeline.

This module implements industry-standard chunk divider functionality
to enhance text chunking with clear boundary markers and improved
context preservation for embedding models.
"""
import logging
from typing import List, Optional
from enum import Enum

logger = logging.getLogger(__name__)


class ChunkDividerStyle(Enum):
    """Supported chunk divider styles following industry best practices."""
    BOUNDARY = "boundary"    # Clear boundary markers between chunks
    MINIMAL = "minimal"      # Minimal dividers (just dashes)
    HEADER = "header"        # Chunk headers with metadata
    NONE = "none"           # No dividers (default behavior)


def add_chunk_dividers(
    chunks: List[str], 
    overlap_size: int,
    style: str = "boundary",
    divider_text: str = "---------- CHUNK BOUNDARY ----------"
) -> List[str]:
    """
    Add dividers to text chunks following industry best practices.
    
    This implementation follows the approach recommended by LangChain and
    modern RAG systems to clearly separate overlapping content from new
    content, improving embedding model performance and retrieval accuracy.
    
    Args:
        chunks: List of text chunks from RecursiveCharacterTextSplitter
        overlap_size: Number of overlapping characters between chunks
        style: Divider style ('boundary', 'minimal', 'header', 'none')
        divider_text: Custom divider text (used for 'boundary' style)
        
    Returns:
        List of chunks with dividers added according to specified style
        
    Raises:
        ValueError: If style is not supported or chunks are invalid
    """
    if not chunks:
        logger.debug("No chunks provided, returning empty list")
        return []
    
    if len(chunks) <= 1:
        logger.debug("Single chunk provided, no dividers needed")
        return chunks
    
    try:
        divider_style = ChunkDividerStyle(style.lower())
    except ValueError:
        logger.warning(f"Unknown divider style '{style}', using 'boundary'")
        divider_style = ChunkDividerStyle.BOUNDARY
    
    if divider_style == ChunkDividerStyle.NONE:
        return chunks
    
    logger.info(f"Adding chunk dividers with style: {divider_style.value}")
    
    if divider_style == ChunkDividerStyle.BOUNDARY:
        return _add_boundary_dividers(chunks, overlap_size, divider_text)
    elif divider_style == ChunkDividerStyle.MINIMAL:
        return _add_minimal_dividers(chunks, overlap_size)
    elif divider_style == ChunkDividerStyle.HEADER:
        return _add_header_dividers(chunks, overlap_size)
    
    return chunks


def _add_boundary_dividers(
    chunks: List[str], 
    overlap_size: int, 
    divider_text: str
) -> List[str]:
    """
    Add clear boundary dividers between overlapping and new content.
    
    This is the industry standard approach that clearly separates the
    overlapping portion from new content within each chunk.
    """
    modified_chunks = [chunks[0]]  # First chunk unchanged
    
    for i in range(1, len(chunks)):
        chunk = chunks[i]
        
        if len(chunk) > overlap_size:
            # Split chunk into overlap and new content
            overlap_part = chunk[:overlap_size]
            new_part = chunk[overlap_size:]
            
            # Add divider between overlap and new content
            divider = f"\n\n{divider_text}\n\n"
            modified_chunk = f"{overlap_part}{divider}{new_part}"
            modified_chunks.append(modified_chunk)
        else:
            # Chunk is smaller than overlap size, add as-is
            modified_chunks.append(chunk)
    
    logger.debug(f"Added boundary dividers to {len(modified_chunks)} chunks")
    return modified_chunks


def _add_minimal_dividers(chunks: List[str], overlap_size: int) -> List[str]:
    """
    Add minimal dividers (simple dashes) at overlap boundaries.
    
    This approach uses subtle markers that are less likely to interfere
    with embedding models while still providing clear boundaries.
    """
    modified_chunks = [chunks[0]]
    
    for i in range(1, len(chunks)):
        chunk = chunks[i]
        
        if len(chunk) > overlap_size:
            overlap_part = chunk[:overlap_size]
            new_part = chunk[overlap_size:]
            
            # Minimal divider
            divider = "\n\n---\n\n"
            modified_chunk = f"{overlap_part}{divider}{new_part}"
            modified_chunks.append(modified_chunk)
        else:
            modified_chunks.append(chunk)
    
    logger.debug(f"Added minimal dividers to {len(modified_chunks)} chunks")
    return modified_chunks


def _add_header_dividers(chunks: List[str], overlap_size: int) -> List[str]:
    """
    Add informative headers to each chunk with metadata.
    
    This approach adds structured metadata headers that can help with
    debugging and provide context about chunk positioning and overlap.
    """
    modified_chunks = []
    
    for i, chunk in enumerate(chunks):
        # Create header with chunk metadata
        header_lines = [
            f"========== CHUNK {i + 1} ==========",
        ]
        
        if i > 0:
            header_lines.append(f"[OVERLAP: {overlap_size} chars from previous chunk]")
        
        header_lines.append("=" * 40)
        header = "\n".join(header_lines) + "\n\n"
        
        modified_chunks.append(header + chunk)
    
    logger.debug(f"Added header dividers to {len(modified_chunks)} chunks")
    return modified_chunks


def validate_chunk_divider_config(
    add_dividers: bool,
    style: str,
    divider_text: str,
    chunk_size: int
) -> Optional[str]:
    """
    Validate chunk divider configuration parameters.
    
    Args:
        add_dividers: Whether dividers are enabled
        style: Divider style string
        divider_text: Custom divider text
        chunk_size: Configured chunk size
        
    Returns:
        Error message if validation fails, None if valid
    """
    if not add_dividers:
        return None
    
    # Validate style
    valid_styles = [style.value for style in ChunkDividerStyle]
    if style.lower() not in valid_styles:
        return f"Invalid divider style '{style}'. Valid options: {valid_styles}"
    
    # Validate divider text length
    if len(divider_text) > chunk_size * 0.1:  # Divider shouldn't be more than 10% of chunk size
        return f"Divider text too long ({len(divider_text)} chars). Should be < {chunk_size * 0.1:.0f} chars"
    
    # Check for problematic characters
    if '\x00' in divider_text:
        return "Divider text contains null characters which may cause database issues"
    
    return None


def get_effective_chunk_size_with_dividers(
    base_chunk_size: int,
    style: str,
    divider_text: str
) -> int:
    """
    Calculate the effective chunk size accounting for divider overhead.
    
    This helps ensure that chunks with dividers don't exceed token limits
    in downstream embedding models.
    
    Args:
        base_chunk_size: Original chunk size configuration
        style: Divider style
        divider_text: Custom divider text
        
    Returns:
        Effective chunk size accounting for divider overhead
    """
    if style == "none":
        return base_chunk_size
    
    # Estimate divider overhead based on style
    overhead = 0
    
    if style == "boundary":
        # Boundary style adds divider text plus newlines
        overhead = len(divider_text) + 6  # \n\n + divider + \n\n
    elif style == "minimal":
        # Minimal style adds simple dashes
        overhead = 9  # \n\n---\n\n
    elif style == "header":
        # Header style adds structured metadata
        overhead = 80  # Approximate header size
    
    effective_size = base_chunk_size - overhead
    
    # Ensure we don't go below a reasonable minimum
    return max(effective_size, base_chunk_size // 2)
