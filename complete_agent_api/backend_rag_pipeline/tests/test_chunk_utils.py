"""
Tests for chunk processing utilities.

This module tests the chunk divider functionality to ensure it follows
industry best practices and handles edge cases properly.
"""
import pytest
from processing.chunk_utils import (
    add_chunk_dividers,
    ChunkDividerStyle,
    validate_chunk_divider_config,
    get_effective_chunk_size_with_dividers,
)


class TestAddChunkDividers:
    """Test suite for add_chunk_dividers function."""
    
    def test_empty_chunks_returns_empty_list(self):
        """Test that empty chunk list returns empty list."""
        result = add_chunk_dividers([], overlap_size=100)
        assert result == []
    
    def test_single_chunk_returns_unchanged(self):
        """Test that single chunk is returned unchanged."""
        chunks = ["This is a single chunk of text."]
        result = add_chunk_dividers(chunks, overlap_size=100)
        assert result == chunks
    
    def test_boundary_style_adds_dividers_correctly(self):
        """Test boundary style dividers are added correctly."""
        chunks = [
            "First chunk content here.",
            "here.Second chunk content continues.",
            "continues.Third chunk final content."
        ]
        overlap_size = 5  # "here." and "continues."
        
        result = add_chunk_dividers(
            chunks, 
            overlap_size=overlap_size, 
            style="boundary",
            divider_text="--- BOUNDARY ---"
        )
        
        # First chunk should be unchanged
        assert result[0] == chunks[0]
        
        # Second chunk should have divider after overlap
        assert "--- BOUNDARY ---" in result[1]
        assert result[1].startswith("here.")
        
        # Third chunk should have divider after overlap
        assert "--- BOUNDARY ---" in result[2]
        # The overlap part is "conti" (first 5 chars), so it should start with that
        assert result[2].startswith("conti")
    
    def test_minimal_style_adds_simple_dividers(self):
        """Test minimal style adds simple dash dividers."""
        chunks = [
            "First chunk content here.",
            "here.Second chunk content continues.",
        ]
        overlap_size = 5
        
        result = add_chunk_dividers(chunks, overlap_size=overlap_size, style="minimal")
        
        assert result[0] == chunks[0]
        assert "---" in result[1]
        assert "---------- CHUNK BOUNDARY ----------" not in result[1]
    
    def test_header_style_adds_metadata_headers(self):
        """Test header style adds structured metadata."""
        chunks = [
            "First chunk content.",
            "Second chunk content.",
            "Third chunk content."
        ]
        overlap_size = 10
        
        result = add_chunk_dividers(chunks, overlap_size=overlap_size, style="header")
        
        # All chunks should have headers
        for i, chunk in enumerate(result):
            assert f"CHUNK {i + 1}" in chunk
            assert "==========" in chunk
        
        # First chunk should not mention overlap
        assert "OVERLAP" not in result[0]
        
        # Subsequent chunks should mention overlap
        for i in range(1, len(result)):
            assert "OVERLAP" in result[i]
    
    def test_none_style_returns_unchanged_chunks(self):
        """Test that 'none' style returns chunks unchanged."""
        chunks = ["First chunk.", "Second chunk."]
        result = add_chunk_dividers(chunks, overlap_size=5, style="none")
        assert result == chunks
    
    def test_invalid_style_defaults_to_boundary(self):
        """Test that invalid style defaults to boundary with warning."""
        chunks = ["First chunk.", "Second chunk."]
        
        # Should not raise exception, should default to boundary
        result = add_chunk_dividers(chunks, overlap_size=5, style="invalid_style")
        
        # Should have added boundary-style dividers
        assert len(result) == 2
        assert result[0] == chunks[0]
    
    def test_chunk_smaller_than_overlap_unchanged(self):
        """Test chunks smaller than overlap size are unchanged."""
        chunks = [
            "First chunk content here.",
            "tiny",  # Smaller than overlap
            "Another normal chunk."
        ]
        overlap_size = 10
        
        result = add_chunk_dividers(chunks, overlap_size=overlap_size, style="boundary")
        
        assert result[0] == chunks[0]
        assert result[1] == chunks[1]  # Should be unchanged
        assert "---------- CHUNK BOUNDARY ----------" in result[2]
    
    def test_custom_divider_text_used(self):
        """Test that custom divider text is properly used."""
        chunks = ["First chunk.", "Second chunk content."]
        custom_divider = "*** CUSTOM SEPARATOR ***"
        
        result = add_chunk_dividers(
            chunks, 
            overlap_size=5, 
            style="boundary",
            divider_text=custom_divider
        )
        
        assert custom_divider in result[1]
        assert "---------- CHUNK BOUNDARY ----------" not in result[1]


class TestValidateChunkDividerConfig:
    """Test suite for validate_chunk_divider_config function."""
    
    def test_disabled_dividers_returns_none(self):
        """Test that disabled dividers pass validation."""
        result = validate_chunk_divider_config(
            add_dividers=False,
            style="boundary",
            divider_text="test",
            chunk_size=1000
        )
        assert result is None
    
    def test_valid_config_returns_none(self):
        """Test that valid configuration passes validation."""
        result = validate_chunk_divider_config(
            add_dividers=True,
            style="boundary",
            divider_text="--- DIVIDER ---",
            chunk_size=1000
        )
        assert result is None
    
    def test_invalid_style_returns_error(self):
        """Test that invalid style returns error message."""
        result = validate_chunk_divider_config(
            add_dividers=True,
            style="invalid_style",
            divider_text="test",
            chunk_size=1000
        )
        assert result is not None
        assert "Invalid divider style" in result
    
    def test_divider_text_too_long_returns_error(self):
        """Test that overly long divider text returns error."""
        long_divider = "x" * 200  # 20% of 1000 chunk size
        
        result = validate_chunk_divider_config(
            add_dividers=True,
            style="boundary",
            divider_text=long_divider,
            chunk_size=1000
        )
        assert result is not None
        assert "too long" in result
    
    def test_null_character_in_divider_returns_error(self):
        """Test that null characters in divider text return error."""
        result = validate_chunk_divider_config(
            add_dividers=True,
            style="boundary",
            divider_text="test\x00null",
            chunk_size=1000
        )
        assert result is not None
        assert "null characters" in result


class TestGetEffectiveChunkSizeWithDividers:
    """Test suite for get_effective_chunk_size_with_dividers function."""
    
    def test_none_style_returns_original_size(self):
        """Test that 'none' style returns original chunk size."""
        result = get_effective_chunk_size_with_dividers(1000, "none", "test")
        assert result == 1000
    
    def test_boundary_style_reduces_size(self):
        """Test that boundary style reduces effective size."""
        result = get_effective_chunk_size_with_dividers(
            1000, 
            "boundary", 
            "---------- CHUNK BOUNDARY ----------"
        )
        assert result < 1000
        assert result > 500  # Should not reduce below half
    
    def test_minimal_style_small_overhead(self):
        """Test that minimal style has small overhead."""
        result = get_effective_chunk_size_with_dividers(1000, "minimal", "")
        assert result < 1000
        assert result > 990  # Should have minimal overhead
    
    def test_header_style_moderate_overhead(self):
        """Test that header style has moderate overhead."""
        result = get_effective_chunk_size_with_dividers(1000, "header", "")
        assert result < 1000
        assert result > 900  # Should have moderate overhead
    
    def test_minimum_size_enforced(self):
        """Test that minimum effective size is enforced."""
        # Very small chunk size with large divider
        result = get_effective_chunk_size_with_dividers(
            100, 
            "boundary", 
            "x" * 50
        )
        assert result >= 50  # Should be at least half of original


class TestChunkDividerStyle:
    """Test suite for ChunkDividerStyle enum."""
    
    def test_enum_values_correct(self):
        """Test that enum values are correct."""
        assert ChunkDividerStyle.BOUNDARY.value == "boundary"
        assert ChunkDividerStyle.MINIMAL.value == "minimal"
        assert ChunkDividerStyle.HEADER.value == "header"
        assert ChunkDividerStyle.NONE.value == "none"
    
    def test_enum_creation_from_string(self):
        """Test that enum can be created from string values."""
        assert ChunkDividerStyle("boundary") == ChunkDividerStyle.BOUNDARY
        assert ChunkDividerStyle("minimal") == ChunkDividerStyle.MINIMAL
        assert ChunkDividerStyle("header") == ChunkDividerStyle.HEADER
        assert ChunkDividerStyle("none") == ChunkDividerStyle.NONE
    
    def test_invalid_enum_value_raises_error(self):
        """Test that invalid enum value raises ValueError."""
        with pytest.raises(ValueError):
            ChunkDividerStyle("invalid")


class TestIntegrationScenarios:
    """Integration tests for real-world scenarios."""
    
    def test_realistic_document_chunking(self):
        """Test with realistic document content and chunking."""
        # Simulate realistic chunks from RecursiveCharacterTextSplitter
        document_text = """
        This is a legal document that contains important information about contracts and agreements.
        The document discusses various clauses and provisions that are commonly found in legal agreements.
        
        Section 1: Introduction
        This section provides an overview of the document structure and purpose.
        
        Section 2: Terms and Conditions  
        This section outlines the specific terms that govern the agreement between parties.
        """
        
        # Simulate how RecursiveCharacterTextSplitter might chunk this
        chunks = [
            "This is a legal document that contains important information about contracts and agreements. The document discusses various clauses and provisions that are commonly found in legal agreements.",
            "agreements. Section 1: Introduction This section provides an overview of the document structure and purpose.",
            "purpose. Section 2: Terms and Conditions This section outlines the specific terms that govern the agreement between parties."
        ]
        
        overlap_size = 11  # "agreements." and "purpose."
        
        result = add_chunk_dividers(chunks, overlap_size, style="boundary")
        
        # Verify structure
        assert len(result) == 3
        assert result[0] == chunks[0]  # First unchanged
        
        # Verify dividers are in correct positions
        for i in range(1, len(result)):
            assert "---------- CHUNK BOUNDARY ----------" in result[i]
    
    def test_edge_case_very_small_chunks(self):
        """Test edge case with very small chunks."""
        chunks = ["A", "B", "C"]
        overlap_size = 1
        
        result = add_chunk_dividers(chunks, overlap_size, style="minimal")
        
        # Should handle gracefully without errors
        assert len(result) == 3
        assert result[0] == "A"
    
    def test_edge_case_no_actual_overlap(self):
        """Test case where overlap_size is 0."""
        chunks = ["First chunk", "Second chunk", "Third chunk"]
        overlap_size = 0
        
        result = add_chunk_dividers(chunks, overlap_size, style="boundary")
        
        # Should still add dividers at the beginning of each chunk
        assert len(result) == 3
        assert result[0] == chunks[0]
        
        for i in range(1, len(result)):
            assert "---------- CHUNK BOUNDARY ----------" in result[i]
