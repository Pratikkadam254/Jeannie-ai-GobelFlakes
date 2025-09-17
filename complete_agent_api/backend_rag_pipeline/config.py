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
