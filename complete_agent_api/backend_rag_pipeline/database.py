"""Handles all database interactions with Supabase."""
from supabase import create_client, Client
from typing import List, Dict, Any
import logging
from config import config

logger = logging.getLogger(__name__)

class Database:
    """
    Manages all Supabase database operations for the RAG pipeline.

    This class provides a centralized interface for querying and modifying
    the tables required by the pipeline, including fetching unprocessed
    documents, cleaning old data, and inserting new vectorized content.
    """
    def __init__(self):
        """Initializes the Supabase client."""
        try:
            self.client: Client = create_client(config.SUPABASE_URL, config.SUPABASE_SERVICE_KEY)
            logger.info("Successfully connected to Supabase.")
        except Exception as e:
            logger.critical(f"Failed to connect to Supabase: {e}", exc_info=True)
            raise

    def get_unprocessed_documents(self, limit: int = 30) -> List[Dict[str, Any]]:
        """
        Fetches master documents that have not yet been vectorized.

        Args:
            limit: The maximum number of documents to fetch.

        Returns:
            A list of document dictionaries from the `master_documents` table.
        """
        logger.debug(f"Fetching up to {limit} unprocessed documents.")
        try:
            response = self.client.table("master_documents").select("*").is_("vectorized", None).not_.is_("raw_data", None).limit(limit).execute()
            logger.info(f"Found {len(response.data)} unprocessed documents.")
            return response.data
        except Exception as e:
            logger.error(f"Failed to fetch unprocessed documents: {e}", exc_info=True)
            return []

    def cleanup_existing_data(self, file_id: str):
        """
        Deletes all data associated with a file_id to ensure idempotency.

        Args:
            file_id: The unique identifier for the file.
        """
        logger.debug(f"Cleaning up data for file_id: {file_id}")
        try:
            self.client.table("documents").delete().eq("metadata->>file_id", file_id).execute()
            self.client.table("document_rows").delete().eq("dataset_id", file_id).execute()
            self.client.table("document_metadata").delete().eq("id", file_id).execute()
            logger.debug(f"Successfully cleaned up data for file_id: {file_id}")
        except Exception as e:
            logger.error(f"Error during data cleanup for file_id {file_id}: {e}", exc_info=True)

    def insert_document_chunks(self, chunks: List[Dict[str, Any]]):
        """
        Inserts document chunks with embeddings into the 'documents' table.

        Args:
            chunks: A list of chunk dictionaries to insert.
        """
        if not chunks:
            return
        logger.debug(f"Inserting {len(chunks)} document chunks.")
        try:
            self.client.table("documents").insert(chunks).execute()
        except Exception as e:
            logger.error(f"Failed to insert document chunks: {e}", exc_info=True)

    def insert_document_metadata(self, metadata: Dict[str, Any]):
        """
        Inserts or updates metadata in the 'document_metadata' table.

        Args:
            metadata: The metadata dictionary to upsert.
        """
        logger.debug(f"Upserting metadata for id: {metadata.get('id')}")
        try:
            self.client.table("document_metadata").upsert(metadata).execute()
        except Exception as e:
            logger.error(f"Failed to upsert document metadata: {e}", exc_info=True)

    def insert_document_rows(self, rows: List[Dict[str, Any]]):
        """
        Inserts rows for tabular data into the 'document_rows' table.

        Args:
            rows: A list of row dictionaries to insert.
        """
        if not rows:
            return
        logger.debug(f"Inserting {len(rows)} document rows.")
        try:
            self.client.table("document_rows").insert(rows).execute()
        except Exception as e:
            logger.error(f"Failed to insert document rows: {e}", exc_info=True)

    def set_document_vectorized_status(self, row_id: str, status: bool):
        """
        Updates the vectorized status of a document in 'master_documents'.

        Args:
            row_id: The unique ID of the row in `master_documents`.
            status: The boolean status to set for the `vectorized` column.
        """
        logger.debug(f"Updating vectorized status for row {row_id} to {status}.")
        try:
            self.client.table("master_documents").update({
                "vectorized": status,
                "synced_at": "now()"
            }).eq("id", row_id).execute()
        except Exception as e:
            logger.error(f"Failed to update vectorized status for row {row_id}: {e}", exc_info=True)

db = Database()
