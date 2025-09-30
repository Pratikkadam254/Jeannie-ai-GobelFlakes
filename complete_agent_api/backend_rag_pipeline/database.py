"""Handles all database interactions with Supabase."""
from supabase import create_client, Client
from typing import List, Dict, Any
import logging
import time
import random
import threading
from functools import wraps
from config import config

logger = logging.getLogger(__name__)

def retry_database_operation(max_retries: int = 3, base_delay: float = 1.0, max_delay: float = 60.0):
    """
    Decorator for database operations with exponential backoff and jitter.
    
    Args:
        max_retries: Maximum number of retry attempts
        base_delay: Base delay in seconds for exponential backoff
        max_delay: Maximum delay in seconds
    """
    def decorator(func):
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            last_exception = None
            
            for attempt in range(max_retries + 1):
                try:
                    return func(self, *args, **kwargs)
                except Exception as e:
                    last_exception = e
                    
                    # Check if it's a connection error that should be retried
                    if not _should_retry_error(e):
                        logger.error(f"Non-retryable error in {func.__name__}: {e}")
                        raise
                    
                    if attempt == max_retries:
                        logger.error(f"Max retries ({max_retries}) exceeded for {func.__name__}: {e}")
                        raise
                    
                    # Calculate delay with exponential backoff and jitter
                    delay = min(base_delay * (2 ** attempt) + random.uniform(0, 1), max_delay)
                    logger.warning(f"Database operation failed (attempt {attempt + 1}/{max_retries + 1}): {e}")
                    logger.info(f"Retrying in {delay:.2f} seconds...")
                    time.sleep(delay)
                    
                    # Recreate connection if it's a connection error
                    if _is_connection_error(e):
                        logger.info("Recreating database connection due to connection error")
                        self._recreate_connection()
            
            # This should never be reached, but just in case
            raise last_exception
        return wrapper
    return decorator

def _should_retry_error(error: Exception) -> bool:
    """Determine if an error should trigger a retry."""
    error_str = str(error).lower()
    retryable_errors = [
        'connection', 'timeout', 'network', 'socket', 'tls', 'ssl',
        'forcibly closed', 'reset', 'refused', 'unreachable',
        '10054', '10060', '10061', '10065'  # Common Windows network errors
    ]
    return any(retryable_error in error_str for retryable_error in retryable_errors)

def _is_connection_error(error: Exception) -> bool:
    """Determine if an error is specifically a connection issue."""
    error_str = str(error).lower()
    connection_errors = [
        'forcibly closed', 'connection reset', 'connection refused',
        'timeout', 'network', 'socket', 'tls', 'ssl'
    ]
    return any(conn_error in error_str for conn_error in connection_errors)

class Database:
    """
    Manages all Supabase database operations for the RAG pipeline.

    This class provides a centralized interface for querying and modifying
    the tables required by the pipeline, including fetching unprocessed
    documents, cleaning old data, and inserting new vectorized content.
    
    Thread-safe implementation with shared client and rate limiting.
    """
    # Class-level shared client and synchronization
    _shared_client: Client = None
    _client_lock = threading.Lock()
    _db_semaphore = None  # Will be initialized when first needed
    
    def __init__(self):
        """Initializes the Supabase client (shared across threads)."""
        self._ensure_client()
    
    def _ensure_client(self):
        """Ensures a shared Supabase client exists (thread-safe)."""
        if Database._shared_client is None:
            with Database._client_lock:
                # Double-check pattern for thread safety
                if Database._shared_client is None:
                    self._create_shared_connection()
        
        # Initialize semaphore if not already done
        if Database._db_semaphore is None:
            with Database._client_lock:
                if Database._db_semaphore is None:
                    Database._db_semaphore = threading.Semaphore(config.SUPABASE_INSERT_CONCURRENCY)
    
    def _create_shared_connection(self):
        """Creates a shared Supabase connection with improved connection settings."""
        try:
            # Create client with basic configuration (simplified for compatibility)
            Database._shared_client = create_client(
                config.SUPABASE_URL, 
                config.SUPABASE_SERVICE_KEY
            )
            logger.info("Successfully connected to Supabase (shared client) with connection pooling.")
        except Exception as e:
            logger.critical(f"Failed to connect to Supabase: {e}", exc_info=True)
            raise
    
    def _recreate_connection(self):
        """Recreates the shared Supabase connection after a connection error."""
        logger.info("Recreating shared Supabase connection...")
        with Database._client_lock:
            Database._shared_client = None
            self._create_shared_connection()
    
    @property
    def client(self) -> Client:
        """Get the shared Supabase client."""
        self._ensure_client()
        return Database._shared_client

    @retry_database_operation(max_retries=config.DB_MAX_RETRIES, base_delay=config.DB_BASE_DELAY, max_delay=config.DB_MAX_DELAY)
    def get_unprocessed_documents(self) -> List[Dict[str, Any]]:
        """
        Fetches master documents that have not yet been vectorized.

        Uses the `DOCUMENT_PROCESSING_LIMIT` from the config to limit the number
        of documents fetched in each run.

        Applies filters equivalent to:
        
        SELECT *
        FROM public.master_documents
        WHERE raw_data IS NOT NULL
          AND vectorized IS NULL
          AND (raw_data ->> 'content_type' NOT IN ('image/png','image/jpeg','image/gif'))
          AND (raw_data ->> 'name' NOT LIKE '%.eml')
          AND (raw_data ->> 'name' NOT LIKE '%.xmef')
          AND (raw_data ->> 'name' NOT LIKE '%.zip')
          AND (raw_data ->> 'name' NOT LIKE '%.msg');

        Returns:
            A list of document dictionaries from the `master_documents` table.
        """
        limit = config.DOCUMENT_PROCESSING_LIMIT
        logger.debug(f"Fetching up to {limit} unprocessed documents with filters (no images, no .eml, no .xmef, no .zip, no .msg).")
        try:
            query = (
                self.client
                .table("master_documents")
                .select("*")
                .is_("vectorized", None)
                .not_.is_("raw_data", None)
                .filter("raw_data->>content_type", "not.in", "(image/png,image/jpeg,image/gif)")
                .filter("raw_data->>name", "not.like", "%.eml")
                .filter("raw_data->>name", "not.like", "%.xmef")
                .filter("raw_data->>name", "not.like", "%.zip")
                .filter("raw_data->>name", "not.like", "%.msg")
                .limit(limit)
            )
            response = query.execute()
            logger.info(f"Found {len(response.data)} unprocessed documents.")
            return response.data
        except Exception as e:
            logger.error(f"Failed to fetch unprocessed documents: {e}", exc_info=True)
            return []

    @retry_database_operation(max_retries=config.DB_MAX_RETRIES, base_delay=config.DB_BASE_DELAY, max_delay=config.DB_MAX_DELAY)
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

    @retry_database_operation(max_retries=config.DB_CHUNK_RETRIES, base_delay=config.DB_CHUNK_BASE_DELAY, max_delay=config.DB_CHUNK_MAX_DELAY)
    def insert_document_chunks(self, chunks: List[Dict[str, Any]]) -> List[Any]:
        """
        Inserts document chunks with embeddings into the 'documents' table and
        returns the inserted row IDs when available.

        Args:
            chunks: A list of chunk dictionaries to insert.

        Returns:
            List of inserted row IDs (may be empty if the backend does not return them).
            
        Raises:
            Exception: If the insert operation fails, the exception is re-raised
                     to ensure proper error handling in the calling code.
        """
        if not chunks:
            return []
        logger.debug(f"Inserting {len(chunks)} document chunks.")
        
        # Rate limiting: Acquire semaphore before database operation
        with Database._db_semaphore:
            try:
                # Insert chunks and get the response
                response = self.client.table("documents").insert(chunks).execute()
                # Extract IDs from the response data
                ids = [row.get("id") for row in (response.data or []) if "id" in row]
                
                # Validate that we got the expected number of IDs back
                if len(ids) != len(chunks):
                    logger.warning(f"Expected {len(chunks)} chunk IDs, but got {len(ids)}. Some chunks may not have been inserted.")
                    # Don't raise an exception here as some chunks may have been inserted
                    
                return ids
            except Exception as e:
                logger.error(f"Failed to insert document chunks: {e}", exc_info=True)
                # Re-raise the exception so the calling code can handle it properly
                raise

    @retry_database_operation(max_retries=config.DB_CHUNK_RETRIES, base_delay=config.DB_CHUNK_BASE_DELAY, max_delay=config.DB_CHUNK_MAX_DELAY)
    def insert_document_metadata(self, metadata: Dict[str, Any]):
        """
        Inserts or updates metadata in the 'document_metadata' table.

        Args:
            metadata: The metadata dictionary to upsert.
            
        Raises:
            Exception: If the upsert operation fails, the exception is re-raised
                     to ensure proper error handling in the calling code.
        """
        logger.debug(f"Upserting metadata for id: {metadata.get('id')}")
        
        # Rate limiting: Acquire semaphore before database operation
        with Database._db_semaphore:
            try:
                self.client.table("document_metadata").upsert(metadata).execute()
            except Exception as e:
                logger.error(f"Failed to upsert document metadata: {e}", exc_info=True)
                # Re-raise the exception so the calling code can handle it properly
                raise

    @retry_database_operation(max_retries=config.DB_CHUNK_RETRIES, base_delay=config.DB_CHUNK_BASE_DELAY, max_delay=config.DB_CHUNK_MAX_DELAY)
    def insert_document_rows(self, rows: List[Dict[str, Any]]) -> List[Any]:
        """
        Inserts rows for tabular data into the 'document_rows' table and returns IDs.

        Args:
            rows: A list of row dictionaries to insert.

        Returns:
            List of inserted row IDs (may be empty if not returned by the backend).
            
        Raises:
            Exception: If the insert operation fails, the exception is re-raised
                     to ensure proper error handling in the calling code.
        """
        if not rows:
            return []
        logger.debug(f"Inserting {len(rows)} document rows.")
        
        # Rate limiting: Acquire semaphore before database operation
        with Database._db_semaphore:
            try:
                # Insert rows and get the response
                response = self.client.table("document_rows").insert(rows).execute()
                # Extract IDs from the response data
                ids = [row.get("id") for row in (response.data or []) if "id" in row]
                
                # Validate that we got the expected number of IDs back
                if len(ids) != len(rows):
                    logger.warning(f"Expected {len(rows)} row IDs, but got {len(ids)}. Some rows may not have been inserted.")
                    # Don't raise an exception here as some rows may have been inserted
                    
                return ids
            except Exception as e:
                logger.error(f"Failed to insert document rows: {e}", exc_info=True)
                # Re-raise the exception so the calling code can handle it properly
                raise

    @retry_database_operation(max_retries=config.DB_CHUNK_RETRIES, base_delay=config.DB_CHUNK_BASE_DELAY, max_delay=config.DB_CHUNK_MAX_DELAY)
    def set_document_vectorized_status(self, row_id: str, status: bool):
        """
        Updates the vectorized status of a document in 'master_documents'.

        Args:
            row_id: The unique ID of the row in `master_documents`.
            status: The boolean status to set for the `vectorized` column.
        """
        logger.debug(f"Updating vectorized status for row {row_id} to {status}.")
        
        # Rate limiting: Acquire semaphore before database operation
        with Database._db_semaphore:
            try:
                self.client.table("master_documents").update({
                    "vectorized": status,
                    "synced_at": "now()"
                }).eq("id", row_id).execute()
            except Exception as e:
                logger.error(f"Failed to update vectorized status for row {row_id}: {e}", exc_info=True)


db = Database()
