"""Main pipeline for processing documents."""
import json
import logging
from openai import OpenAI
from langchain.text_splitter import RecursiveCharacterTextSplitter

from config import config
from database import db
from clio_client import clio_client
from processing.extractors import get_extractor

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
        self.text_splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
        self.embedding_client = OpenAI(api_key=config.EMBEDDING_API_KEY, base_url=config.EMBEDDING_BASE_URL)

    def process_document(self, doc: dict):
        """
        Orchestrates the processing of a single document from master_documents.

        Args:
            doc: A dictionary representing a row from the `master_documents` table.
        """
        file_id = doc["raw_data"]["id"]
        file_name = doc["raw_data"]["name"]
        mime_type = doc["raw_data"]["content_type"]
        
        logger.info(f"Processing document: {file_name} (ID: {file_id})")

        try:
            # 1. Cleanup
            logger.debug(f"Cleaning up existing data for file_id: {file_id}")
            db.cleanup_existing_data(file_id)

            # 2. Download
            logger.debug(f"Downloading content for file_id: {file_id}")
            content = clio_client.download_document(file_id)

            # 3. Extract
            logger.debug(f"Extracting content for MIME type: {mime_type}")
            extractor = get_extractor(mime_type)
            extraction_result = extractor(content)

            text_to_embed = ""
            if isinstance(extraction_result, dict): # Tabular data
                db.insert_document_metadata({"id": file_id, "title": file_name, "schema": json.dumps(extraction_result["schema"])})
                if extraction_result["rows"]:
                    db.insert_document_rows([{"dataset_id": file_id, "row_data": row} for row in extraction_result["rows"]])
                text_to_embed = extraction_result["text"]
                logger.info(f"Extracted {len(extraction_result['rows'])} rows of tabular data.")
            else: # Unstructured data
                db.insert_document_metadata({"id": file_id, "title": file_name})
                text_to_embed, was_ocr_used = extraction_result if isinstance(extraction_result, tuple) else (extraction_result, False)
                logger.info(f"Extracted unstructured text. OCR used: {was_ocr_used}")

            # 4. Chunk and Embed
            logger.debug("Splitting text into chunks.")
            chunks = self.text_splitter.split_text(text_to_embed)
            logger.info(f"Created {len(chunks)} chunks for embedding.")
            
            if not chunks:
                logger.warning(f"No text to embed for {file_name}. Marking as processed.")
                db.set_document_vectorized_status(doc["id"], status=True)
                return

            logger.debug("Generating embeddings for chunks.")
            embeddings = self._get_embeddings(chunks)

            # 5. Store in Vector DB
            docs_to_insert = []
            for i, chunk in enumerate(chunks):
                docs_to_insert.append({
                    "content": chunk,
                    "embedding": embeddings[i],
                    "metadata": {**doc["raw_data"], "chunk_index": i}
                })
            
            logger.debug(f"Inserting {len(docs_to_insert)} chunks into vector store.")
            db.insert_document_chunks(docs_to_insert)

            # 6. Update Status
            db.set_document_vectorized_status(doc["id"], status=True)
            logger.info(f"Successfully processed and vectorized {file_name}")

        except Exception as e:
            logger.error(f"Failed to process {file_name}. Error: {e}", exc_info=True)
            db.set_document_vectorized_status(doc["id"], status=False)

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
