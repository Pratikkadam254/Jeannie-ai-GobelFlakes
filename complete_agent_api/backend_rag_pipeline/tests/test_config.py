"""Tests for the config module."""
import os
from unittest.mock import patch
import pytest

def test_config_loads_from_env():
    """
    Tests that the config object correctly loads variables from the environment.
    """
    with patch.dict(os.environ, {
        "SUPABASE_URL": "test_url",
        "SUPABASE_SERVICE_KEY": "test_key",
        "EMBEDDING_API_KEY": "test_embedding_key",
        "CLIO_CLIENT_ID": "test_clio_id",
        "CLIO_CLIENT_SECRET": "test_clio_secret",
        "CLIO_REFRESH_TOKEN": "test_clio_refresh",
        "MISTRAL_API_KEY": "test_mistral_key",
        "RUN_MODE": "single",
        "CHECK_INTERVAL": "10",
        "LOG_LEVEL": "DEBUG"
    }):
        from config import config, AppConfig
        
        assert isinstance(config, AppConfig)
        assert config.SUPABASE_URL == "test_url"
        assert config.RUN_MODE == "single"
        assert config.CHECK_INTERVAL == 10
        assert config.LOG_LEVEL == "DEBUG"

def test_validate_config_raises_error_on_missing_var():
    """
    Tests that the validation function raises a ValueError if a required
    environment variable is missing.
    """
    with patch.dict(os.environ, {
        "SUPABASE_URL": "test_url"
        # Missing other required variables
    }, clear=True):
        from config import AppConfig, validate_config
        
        test_config = AppConfig()
        with pytest.raises(ValueError) as excinfo:
            validate_config(test_config)
        
        assert "Missing required environment variables" in str(excinfo.value)
        assert "SUPABASE_SERVICE_KEY" in str(excinfo.value)
