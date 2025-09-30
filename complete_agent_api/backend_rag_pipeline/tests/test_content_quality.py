"""
Tests for basic content quality validation.

Simple tests following KISS principle - testing only what's implemented.
"""
import pytest


class MockPipeline:
    """Mock pipeline class to test the content quality method."""
    
    def _is_content_embedding_worthy(self, text: str, context: str = "") -> bool:
        """
        Simple validation to ensure content is worth embedding.
        Follows KISS principle - single responsibility, simple logic.
        
        Args:
            text: The text content to validate
            context: Context information for logging (e.g., file name)
            
        Returns:
            True if content is suitable for embedding, False otherwise
        """
        if not text or len(text.strip()) < 50:
            return False
        
        # Check for excessive garbled characters (non-printable, non-whitespace)
        garbled_count = sum(1 for c in text if not c.isprintable() and not c.isspace())
        garbled_ratio = garbled_count / len(text)
        
        if garbled_ratio > 0.1:  # More than 10% garbled characters
            return False
        
        return True


class TestContentQuality:
    """Test basic content quality validation."""
    
    def setup_method(self):
        """Set up test pipeline instance."""
        self.pipeline = MockPipeline()
    
    def test_content_too_short_rejected(self):
        """Test that content shorter than 50 characters is rejected."""
        short_content = "Short text"
        assert not self.pipeline._is_content_embedding_worthy(short_content, "test")
    
    def test_empty_content_rejected(self):
        """Test that empty content is rejected."""
        assert not self.pipeline._is_content_embedding_worthy("", "test")
        assert not self.pipeline._is_content_embedding_worthy(None, "test")
    
    def test_whitespace_only_content_rejected(self):
        """Test that whitespace-only content is rejected."""
        whitespace_content = "   \n\t   \n   "
        assert not self.pipeline._is_content_embedding_worthy(whitespace_content, "test")
    
    def test_good_content_accepted(self):
        """Test that good quality content is accepted."""
        good_content = "This is a good quality text with sufficient length and proper characters for embedding."
        assert self.pipeline._is_content_embedding_worthy(good_content, "test")
    
    def test_garbled_content_rejected(self):
        """Test that heavily garbled content is rejected."""
        # Create content with >10% non-printable characters
        garbled_content = "Good text " + "\x00\x01\x02\x03\x04" * 10  # 50 non-printable chars in ~60 char string
        assert not self.pipeline._is_content_embedding_worthy(garbled_content, "test")
    
    def test_some_garbled_content_accepted(self):
        """Test that content with some garbled characters (<10%) is accepted."""
        # Create content with <10% non-printable characters
        mostly_good_content = "This is mostly good content with sufficient length. " + "\x00\x01"  # 2 bad chars in ~55 char string
        assert self.pipeline._is_content_embedding_worthy(mostly_good_content, "test")
    
    def test_unicode_content_accepted(self):
        """Test that proper Unicode content is accepted."""
        unicode_content = "This is good content with Unicode: café, naïve, résumé, and other proper characters."
        assert self.pipeline._is_content_embedding_worthy(unicode_content, "test")
