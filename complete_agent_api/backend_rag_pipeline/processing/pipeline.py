"""Main pipeline for processing documents."""
import json
import logging
import re
from typing import List, Dict, Any
from openai import OpenAI
from langchain.text_splitter import RecursiveCharacterTextSplitter

from config import config
from database import db
from clio_client import clio_client
from processing.extractors import get_extractor
from processing.markdown_utils import ensure_markdown, tabular_to_markdown
from processing.chunk_utils import add_chunk_dividers, validate_chunk_divider_config

# Optional pretty console
if config.PRETTY_TERMINAL:
    from console_ui import (
        section,
        step,
        document_panel,
        tabular_summary,
        tabular_rows_preview,
        success,
        warn,
        text_panel,
        ocr_panel,
        chunk_panels,
        db_update_summary,
        ocr_process_steps,
        ocr_step_update,
        ocr_summary,
    )
else:
    def section(_msg: str):
        pass
    def step(_msg: str):
        pass
    def document_panel(_data):
        pass
    def tabular_summary(_schema, _rows):
        pass
    def tabular_rows_preview(_rows, max_rows: int = 5):
        pass
    def success(_msg: str):
        pass
    def warn(_msg: str):
        pass
    def text_panel(_title: str, _text: str, max_chars: int = 2000, border: str = "green"):
        pass
    def ocr_panel(_text: str):
        pass
    def chunk_panels(_chunks: List[str], _metas: List[Dict[str, Any]], *, max_boxes: int = 8, chunk_size: int | None = None, chunk_overlap: int | None = None, dividers_enabled: bool = False, divider_style: str | None = None):
        pass
    def db_update_summary(master_id: Any, metadata_id: Any, chunk_ids: List[Any], row_ids: List[Any] | None = None):
        pass
    def ocr_process_steps():
        pass
    def ocr_step_update(step_num: int, status: str, details: str = ""):
        pass
    def ocr_summary(file_size: int, processing_time: float, extracted_chars: int, file_id: str = "", document_url: str = ""):
        pass

logger = logging.getLogger(__name__)

class ProcessingPipeline:
    """
    Orchestrates the document processing workflow.

    This class handles the end-to-end process of taking a document
    record from the database, downloading it, extracting content,
    generating embeddings, and storing the results back in the database.
    """
    def __init__(self):
        """Initializes the ProcessingPipeline."""
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=config.CHUNK_SIZE,
            chunk_overlap=config.CHUNK_OVERLAP,
        )
        self.embedding_client = OpenAI(api_key=config.EMBEDDING_API_KEY, base_url=config.EMBEDDING_BASE_URL)
        
        # Validate chunk divider configuration
        if config.ADD_CHUNK_DIVIDERS:
            validation_error = validate_chunk_divider_config(
                add_dividers=config.ADD_CHUNK_DIVIDERS,
                style=config.CHUNK_DIVIDER_STYLE,
                divider_text=config.CHUNK_DIVIDER_TEXT,
                chunk_size=config.CHUNK_SIZE
            )
            if validation_error:
                logger.error(f"Invalid chunk divider configuration: {validation_error}")
                raise ValueError(f"Chunk divider configuration error: {validation_error}")
            
            logger.info(f"Chunk dividers enabled with style: {config.CHUNK_DIVIDER_STYLE}")

    def process_document(self, doc: dict):
        """
        Orchestrates the processing of a single document from master_documents.

        Args:
            doc: A dictionary representing a row from the `master_documents` table.
        """
        file_id = doc["raw_data"]["id"]
        file_name = doc["raw_data"]["name"]
        mime_type = doc["raw_data"]["content_type"]
        master_row_id = doc.get("id")
        
        section(f"Document • {file_name}")
        document_panel(doc["raw_data"]) if config.PRETTY_TERMINAL else None
        logger.info(f"Processing document: {file_name} (ID: {file_id})")

        # Track created row/chunk IDs for summary
        row_ids: List[Any] = []
        chunk_ids: List[Any] = []

        try:
            # 1. Cleanup
            step("🧹 Cleanup existing data")
            logger.debug(f"Cleaning up existing data for file_id: {file_id}")
            db.cleanup_existing_data(file_id)

            # 2. Download
            step("⬇️  Download from Clio")
            logger.debug(f"Downloading content for file_id: {file_id}")
            content = clio_client.download_document(file_id)
            
            # Validate content exists and is not empty
            if not content:
                error_msg = f"Downloaded content for {file_name} is empty"
                logger.error(error_msg)
                warn(f"⚠️ Empty content detected for {file_name}")
                db.set_document_vectorized_status(master_row_id, status=False)
                raise ValueError(error_msg)

            # 3. Extract
            step(f"📁 Extract content (MIME: {mime_type})")
            logger.debug(f"Extracting content for MIME type: {mime_type}")
            extractor = get_extractor(mime_type)
            
            # Pass filename to PDF extractor for OCR
            if "pdf" in mime_type:
                extraction_result = extractor(content, file_name)
            else:
                extraction_result = extractor(content)

            # Normalize to Markdown
            markdown_text = ""
            used_ocr = False
            metadata_id = file_id
            if isinstance(extraction_result, dict): # Tabular data
                step("💾 Store tabular metadata and rows")
                try:
                    db.insert_document_metadata({"id": file_id, "title": file_name, "schema": json.dumps(extraction_result["schema"])})
                except Exception as e:
                    logger.error(f"Failed to insert document metadata for {file_name}: {e}", exc_info=True)
                    db.set_document_vectorized_status(master_row_id, status=False)
                    raise
                    
                if extraction_result["rows"]:
                    try:
                        row_ids = db.insert_document_rows([{"dataset_id": file_id, "row_data": row} for row in extraction_result["rows"]])
                    except Exception as e:
                        logger.error(f"Failed to insert document rows for {file_name}: {e}", exc_info=True)
                        db.set_document_vectorized_status(master_row_id, status=False)
                        raise
                        
                tabular_summary(extraction_result["schema"], len(extraction_result["rows"]))
                tabular_rows_preview(extraction_result["rows"])
                markdown_text = ensure_markdown(
                    tabular_to_markdown(extraction_result["schema"], extraction_result["rows"]),
                    title=file_name,
                )
                
                # Validate Unicode encoding for tabular data
                if not self._validate_unicode_encoding(markdown_text, "tabular markdown text"):
                    error_msg = f"Unicode encoding validation failed for tabular data in {file_name}. Document contains problematic characters that would cause processing errors."
                    logger.error(error_msg)
                    warn(f"⚠️ Unicode encoding issues detected in tabular data for {file_name}")
                    db.set_document_vectorized_status(master_row_id, status=False)
                    raise ValueError(error_msg)
                
                logger.info("Tabular content rendered to Markdown for downstream steps.")
                text_panel("Tabular Markdown", markdown_text, border="cyan")
                
                # Basic Content Quality Check for tabular data
                if not self._is_content_embedding_worthy(markdown_text, file_name):
                    error_msg = f"Content quality validation failed for tabular data in {file_name}. Content is not suitable for embedding."
                    logger.error(error_msg)
                    warn(f"⚠️ Content quality issues detected in tabular data for {file_name}")
                    db.set_document_vectorized_status(master_row_id, status=False)
                    raise ValueError(error_msg)
            else: # Unstructured data
                try:
                    db.insert_document_metadata({"id": file_id, "title": file_name})
                except Exception as e:
                    logger.error(f"Failed to insert document metadata for {file_name}: {e}", exc_info=True)
                    db.set_document_vectorized_status(master_row_id, status=False)
                    raise
                if isinstance(extraction_result, tuple):
                    raw_text, used_ocr = extraction_result
                else:
                    raw_text = extraction_result
                markdown_text = ensure_markdown(raw_text, title=file_name)
                
                # Validate Unicode encoding before proceeding
                if not self._validate_unicode_encoding(markdown_text, "extracted markdown text"):
                    error_msg = f"Unicode encoding validation failed for {file_name}. Document contains problematic characters that would cause processing errors."
                    logger.error(error_msg)
                    warn(f"⚠️ Unicode encoding issues detected in {file_name}")
                    db.set_document_vectorized_status(master_row_id, status=False)
                    raise ValueError(error_msg)
                
                # Sanitize text to remove problematic characters
                markdown_text = self._sanitize_text_for_db(markdown_text)
                
                if used_ocr:
                    ocr_panel(markdown_text)
                else:
                    text_panel("Extracted Markdown", markdown_text)
                logger.info(f"Extracted unstructured text (Markdown). OCR used: {used_ocr}")

            # 3.5. Basic Content Quality Check
            step("🔍 Validate content quality")
            if not self._is_content_embedding_worthy(markdown_text, file_name):
                error_msg = f"Content quality validation failed for {file_name}. Content is not suitable for embedding."
                logger.error(error_msg)
                warn(f"⚠️ Content quality issues detected in {file_name}")
                db.set_document_vectorized_status(master_row_id, status=False)
                raise ValueError(error_msg)

            # 4. Chunk and Embed
            step(f"✂️  Split Markdown into chunks (size={config.CHUNK_SIZE}, overlap={config.CHUNK_OVERLAP})")
            logger.debug("Splitting markdown into chunks.")
            chunks = self.text_splitter.split_text(markdown_text)
            step(f"🧱 Created {len(chunks)} chunk(s)")
            logger.info(f"Created {len(chunks)} chunks for embedding.")
            
            if not chunks:
                warn(f"No text to embed for {file_name}. Marking as processed.")
                db.set_document_vectorized_status(master_row_id, status=True)
                db_update_summary(master_id=master_row_id, metadata_id=metadata_id, chunk_ids=[])
                return
            
            # 4.1. Add chunk dividers if enabled (Industry Standard Implementation)
            if config.ADD_CHUNK_DIVIDERS:
                step(f"🔗 Add chunk dividers (style={config.CHUNK_DIVIDER_STYLE})")
                logger.debug(f"Adding chunk dividers with style: {config.CHUNK_DIVIDER_STYLE}")
                try:
                    chunks = add_chunk_dividers(
                        chunks=chunks,
                        overlap_size=config.CHUNK_OVERLAP,
                        style=config.CHUNK_DIVIDER_STYLE,
                        divider_text=config.CHUNK_DIVIDER_TEXT
                    )
                    logger.info(f"Added dividers to {len(chunks)} chunks")
                except Exception as e:
                    logger.error(f"Failed to add chunk dividers: {e}", exc_info=True)
                    warn(f"⚠️ Chunk divider processing failed for {file_name}")
                    # Continue without dividers rather than failing the entire document
                    chunks = self.text_splitter.split_text(markdown_text)

            # Validate Unicode encoding for all chunks before embedding
            step("🔍 Validate chunk encoding")
            logger.debug("Validating Unicode encoding for all chunks.")
            for i, chunk in enumerate(chunks):
                if not self._validate_unicode_encoding(chunk, f"chunk {i+1}/{len(chunks)}"):
                    error_msg = f"Unicode encoding validation failed for chunk {i+1} in {file_name}. Chunk contains problematic characters."
                    logger.error(error_msg)
                    warn(f"⚠️ Unicode encoding issues detected in chunk {i+1} of {file_name}")
                    db.set_document_vectorized_status(master_row_id, status=False)
                    raise ValueError(error_msg)

            step("🧠 Generate embeddings")
            logger.debug("Generating embeddings for chunks.")
            try:
                embeddings = self._get_embeddings(chunks)
                if not embeddings or len(embeddings) != len(chunks):
                    raise ValueError(f"Embedding generation failed. Expected {len(chunks)} embeddings, got {len(embeddings) if embeddings else 0}")
            except Exception as e:
                logger.error(f"Failed to generate embeddings for {file_name}: {e}", exc_info=True)
                db.set_document_vectorized_status(master_row_id, status=False)
                raise

            # 5. Store in Vector DB
            step("💾 Insert chunks + metadata into vector store")
            docs_to_insert = []
            metadatas: List[Dict[str, Any]] = []
            for i, chunk in enumerate(chunks):
                # Sanitize chunk content to remove null characters and other problematic Unicode
                sanitized_chunk = self._sanitize_text_for_db(chunk)
                
                meta = {**doc["raw_data"], "chunk_index": i}
                metadatas.append(meta)
                docs_to_insert.append({
                    "content": sanitized_chunk,
                    "embedding": embeddings[i],
                    "metadata": meta
                })
            
            logger.debug(f"Inserting {len(docs_to_insert)} chunks into vector store.")
            try:
                chunk_ids = db.insert_document_chunks(docs_to_insert)
                if not chunk_ids or len(chunk_ids) != len(chunks):
                    error_msg = f"Critical failure: Expected {len(chunks)} chunk IDs, but got {len(chunk_ids) if chunk_ids else 0}. Vector store insertion failed."
                    logger.error(error_msg)
                    db.set_document_vectorized_status(master_row_id, status=False)
                    raise ValueError(error_msg)
                
                # Simple terminal view: Show chunk count and IDs (always displayed)
                chunk_ids_str = ", ".join(str(chunk_id) for chunk_id in chunk_ids[:10])  # Show first 10 IDs
                if len(chunk_ids) > 10:
                    chunk_ids_str += f", ... (+{len(chunk_ids) - 10} more)"
                logger.info(f"CHUNKS {file_name}: {len(chunk_ids)} chunks embedded -> IDs: [{chunk_ids_str}]")
                
            except Exception as e:
                logger.error(f"Failed to insert chunks for {file_name}: {e}", exc_info=True)
                db.set_document_vectorized_status(master_row_id, status=False)
                raise
                
            # Show chunk preview panels (include chunking params with overlap percentage and divider info)
            chunk_panels(
                chunks,
                metadatas,
                max_boxes=8,
                chunk_size=config.CHUNK_SIZE,
                chunk_overlap=config.CHUNK_OVERLAP,
                dividers_enabled=config.ADD_CHUNK_DIVIDERS,
                divider_style=config.CHUNK_DIVIDER_STYLE if config.ADD_CHUNK_DIVIDERS else None,
            )

            # 6. Update Status - Only mark as successful if all operations completed
            step("✅ Mark document vectorized")
            try:
                db.set_document_vectorized_status(master_row_id, status=True)
                success(f"Done • {file_name}")
            except Exception as e:
                logger.error(f"Critical failure: Failed to update vectorized status for {file_name}: {e}", exc_info=True)
                # This is a critical failure - if we can't mark the document as processed,
                # it will be reprocessed again, causing duplicate work and potential issues
                raise

            # DB update summary (row & chunk IDs)
            db_update_summary(master_id=master_row_id, metadata_id=metadata_id, chunk_ids=chunk_ids, row_ids=row_ids)

        except Exception as e:
            logger.error(f"Failed to process {file_name}. Error: {e}", exc_info=True)
            db.set_document_vectorized_status(master_row_id, status=False)
            # Re-raise the exception so the main loop can count this as a failure
            raise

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
            logger.warning(f"Content too short for embedding ({context}): {len(text.strip()) if text else 0} characters")
            return False
        
        # Check for excessive garbled characters (non-printable, non-whitespace)
        garbled_count = sum(1 for c in text if not c.isprintable() and not c.isspace())
        garbled_ratio = garbled_count / len(text)
        
        if garbled_ratio > 0.1:  # More than 10% garbled characters
            logger.warning(f"Content too garbled for embedding ({context}): {garbled_ratio:.2%} garbled characters")
            return False
        
        logger.debug(f"Content quality validation passed ({context}): {len(text.strip())} characters, {garbled_ratio:.2%} garbled")
        return True

    def _validate_unicode_encoding(self, text: str, context: str = "") -> bool:
        """
        Validate that text content has proper Unicode encoding and doesn't contain
        problematic characters that would cause processing failures.
        
        Args:
            text: The text to validate
            context: Context information for logging (e.g., "extracted text", "chunk content")
            
        Returns:
            True if text is safe to process, False if it contains problematic encoding
        """
        if not text:
            return True
            
        try:
            # Check for null characters that cause PostgreSQL errors
            if '\x00' in text:
                logger.warning(f"Unicode validation failed ({context}): Contains null characters (\\x00)")
                return False
                
            # Check for excessive replacement characters (indicates encoding issues)
            replacement_char_count = text.count('\ufffd')
            if replacement_char_count > 10:  # Allow some, but not excessive amounts
                logger.warning(f"Unicode validation failed ({context}): Contains {replacement_char_count} replacement characters (\\ufffd)")
                return False
                
            # Check for other problematic control characters
            control_chars = re.findall(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', text)
            if len(control_chars) > 20:  # Allow some, but not excessive amounts
                logger.warning(f"Unicode validation failed ({context}): Contains {len(control_chars)} control characters")
                return False
                
            # Try to encode/decode to catch encoding issues
            text.encode('utf-8').decode('utf-8')
            
            return True
            
        except UnicodeError as e:
            logger.warning(f"Unicode validation failed ({context}): {e}")
            return False
        except Exception as e:
            logger.warning(f"Unicode validation failed ({context}): Unexpected error - {e}")
            return False

    def _sanitize_text_for_db(self, text: str) -> str:
        """
        Sanitize text content to remove characters that cause database insertion issues.
        
        Args:
            text: The text to sanitize
            
        Returns:
            Sanitized text safe for database insertion
        """
        if not text:
            return text
            
        # Remove null characters and other problematic Unicode characters
        # that cause PostgreSQL insertion errors
        sanitized = text.replace('\x00', '')  # Remove null characters
        sanitized = sanitized.replace('\ufffd', '')  # Remove replacement characters
        
        # Remove other control characters that might cause issues
        sanitized = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', sanitized)
        
        return sanitized

    def _get_embeddings(self, texts: list[str]) -> list[list[float]]:
        """
        Generates embeddings for a list of texts.

        Args:
            texts: A list of strings to be embedded.

        Returns:
            A list of embedding vectors.
        """
        response = self.embedding_client.embeddings.create(
            model=config.EMBEDDING_MODEL_CHOICE,
            input=texts
        )
        return [item.embedding for item in response.data]

pipeline = ProcessingPipeline()
