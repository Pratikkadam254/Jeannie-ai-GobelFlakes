"""
Load and validate environment variables for the RAG pipeline.
"""
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class AppConfig:
    """
    Application configuration loaded from environment variables.
    """
    # Supabase
    SUPABASE_URL = os.getenv("SUPABASE_URL")
    SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY")

    # Embeddings (OpenAI)
    EMBEDDING_API_KEY = os.getenv("EMBEDDING_API_KEY")
    EMBEDDING_BASE_URL = os.getenv("EMBEDDING_BASE_URL")
    EMBEDDING_MODEL_CHOICE = os.getenv("EMBEDDING_MODEL_CHOICE", "text-embedding-3-small")

    # Clio API
    CLIO_CLIENT_ID = os.getenv("CLIO_CLIENT_ID")
    CLIO_CLIENT_SECRET = os.getenv("CLIO_CLIENT_SECRET")
    CLIO_REFRESH_TOKEN = os.getenv("CLIO_REFRESH_TOKEN")
    CLIO_TOKEN_URL = os.getenv("CLIO_TOKEN_URL", "https://app.clio.com/oauth/token")

    # Mistral OCR
    MISTRAL_API_KEY = os.getenv("MISTRAL_API_KEY")

    # Pipeline Settings
    RUN_MODE = os.getenv("RUN_MODE", "continuous")
    CHECK_INTERVAL = int(os.getenv("CHECK_INTERVAL", 300))
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    DOCUMENT_PROCESSING_LIMIT = int(os.getenv("DOCUMENT_PROCESSING_LIMIT", 30))
    PRETTY_TERMINAL = os.getenv("PRETTY_TERMINAL", "true").lower() in {"1", "true", "yes", "on"}

    # Chunking
    CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", 1000))
    CHUNK_OVERLAP_PERCENT = float(os.getenv("CHUNK_OVERLAP_PERCENT", 0.2))  # 20% default
    
    # Chunk Dividers (Industry Standard Implementation)
    ADD_CHUNK_DIVIDERS = os.getenv("ADD_CHUNK_DIVIDERS", "false").lower() in {"1", "true", "yes", "on"}
    CHUNK_DIVIDER_STYLE = os.getenv("CHUNK_DIVIDER_STYLE", "boundary")  # boundary, minimal, header
    CHUNK_DIVIDER_TEXT = os.getenv("CHUNK_DIVIDER_TEXT", "---------- CHUNK BOUNDARY ----------")
    
    # Calculate actual overlap based on percentage
    @property
    def CHUNK_OVERLAP(self) -> int:
        """Calculate chunk overlap as percentage of chunk size."""
        return int(self.CHUNK_SIZE * self.CHUNK_OVERLAP_PERCENT)

    # Database Connection Retry Settings
    DB_MAX_RETRIES = int(os.getenv("DB_MAX_RETRIES", 3))
    DB_BASE_DELAY = float(os.getenv("DB_BASE_DELAY", 1.0))
    DB_MAX_DELAY = float(os.getenv("DB_MAX_DELAY", 60.0))
    DB_CHUNK_RETRIES = int(os.getenv("DB_CHUNK_RETRIES", 5))  # More retries for chunk operations
    DB_CHUNK_BASE_DELAY = float(os.getenv("DB_CHUNK_BASE_DELAY", 2.0))
    DB_CHUNK_MAX_DELAY = float(os.getenv("DB_CHUNK_MAX_DELAY", 60.0))

    # Batch & Rate Limit Settings (optional, used by orchestrators/workers)
    # Clio download throttling
    CLIO_MAX_RPM = int(os.getenv("CLIO_MAX_RPM", 45))
    CLIO_CONCURRENCY = int(os.getenv("CLIO_CONCURRENCY", 1))

    # Mistral OCR throttling (exact limits depend on your tier)
    MISTRAL_OCR_MAX_RPS = int(os.getenv("MISTRAL_OCR_MAX_RPS", 2))
    MISTRAL_OCR_CONCURRENCY = int(os.getenv("MISTRAL_OCR_CONCURRENCY", 2))
    # Informational caps from public docs (not enforced unless used by caller)
    MISTRAL_OCR_MAX_PAGES_PER_DOC = int(os.getenv("MISTRAL_OCR_MAX_PAGES_PER_DOC", 1000))
    MISTRAL_OCR_MAX_FILE_MB = int(os.getenv("MISTRAL_OCR_MAX_FILE_MB", 50))

    # Embedding batching & throttling
    EMBEDDING_BATCH_SIZE = int(os.getenv("EMBEDDING_BATCH_SIZE", 32))
    EMBEDDING_CONCURRENCY = int(os.getenv("EMBEDDING_CONCURRENCY", 2))
    # Optional RPM budget for embeddings (varies by OpenAI tier). Keep conservative by default.
    EMBEDDING_RATE_RPM = int(os.getenv("EMBEDDING_RATE_RPM", 180))

    # Supabase insert batching
    SUPABASE_INSERT_BATCH_SIZE = int(os.getenv("SUPABASE_INSERT_BATCH_SIZE", 300))
    SUPABASE_INSERT_CONCURRENCY = int(os.getenv("SUPABASE_INSERT_CONCURRENCY", 2))

    # Pipeline-level parallelism (how many documents to process concurrently)
    PIPELINE_MAX_PARALLEL_DOCS = int(os.getenv("PIPELINE_MAX_PARALLEL_DOCS", 4))

def validate_config(config: AppConfig):
    """
    Validates that all required configuration variables are present.
    Raises ValueError if a required variable is missing.
    """
    required_vars = [
        "SUPABASE_URL", "SUPABASE_SERVICE_KEY", "EMBEDDING_API_KEY",
        "CLIO_CLIENT_ID", "CLIO_CLIENT_SECRET", "CLIO_REFRESH_TOKEN",
        "MISTRAL_API_KEY"
    ]
    missing_vars = [var for var in required_vars if not getattr(config, var)]
    if missing_vars:
        raise ValueError(f"Missing required environment variables: {', '.join(missing_vars)}")

# Initialize and validate config
config = AppConfig()
validate_config(config)
