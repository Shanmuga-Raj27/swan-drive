"""
backend/tests/unit/core/test_config.py

Unit tests for RAG configuration settings and startup model validation.
"""
import os
import pytest
from pydantic import ValidationError
from app.core.config import Settings


def test_settings_load_defaults(monkeypatch):
    """Test that Settings loads default RAG values and passes validation cleanly."""
    settings = Settings()
    expected_gen_model = os.getenv("GEMINI_GENERATION_MODEL", settings.GEMINI_GENERATION_MODEL)
    expected_emb_model = os.getenv("GEMINI_EMBEDDING_MODEL", settings.GEMINI_EMBEDDING_MODEL)
    assert settings.GEMINI_GENERATION_MODEL == expected_gen_model
    assert settings.GEMINI_EMBEDDING_MODEL == expected_emb_model
    assert settings.EMBEDDING_DIMENSIONS == 768
    assert settings.QDRANT_RAG_COLLECTION_NAME == "document_chunks_v1"
    assert settings.QDRANT_DISTANCE == "COSINE"
    assert settings.RAG_CHUNK_WORDS == 800
    assert settings.RAG_CHUNK_OVERLAP_WORDS == 100
    assert settings.RAG_DEFAULT_TOP_K <= settings.RAG_MAX_TOP_K
    assert settings.RAG_SCORE_THRESHOLD == 0.35


def test_invalid_embedding_dimensions():
    """Test that an invalid EMBEDDING_DIMENSIONS value raises a ValidationError."""
    with pytest.raises(ValidationError) as exc_info:
        Settings(EMBEDDING_DIMENSIONS=1536)
    assert "EMBEDDING_DIMENSIONS must be 768" in str(exc_info.value)


def test_invalid_chunk_overlap():
    """Test that RAG_CHUNK_OVERLAP_WORDS >= RAG_CHUNK_WORDS raises a ValidationError."""
    with pytest.raises(ValidationError) as exc_info:
        Settings(RAG_CHUNK_WORDS=500, RAG_CHUNK_OVERLAP_WORDS=500)
    assert "RAG_CHUNK_OVERLAP_WORDS must be smaller than RAG_CHUNK_WORDS" in str(exc_info.value)


def test_invalid_top_k():
    """Test that RAG_DEFAULT_TOP_K > RAG_MAX_TOP_K raises a ValidationError."""
    with pytest.raises(ValidationError) as exc_info:
        Settings(RAG_DEFAULT_TOP_K=25, RAG_MAX_TOP_K=20)
    assert "RAG_DEFAULT_TOP_K must be <= RAG_MAX_TOP_K" in str(exc_info.value)


def test_invalid_qdrant_distance():
    """Test that QDRANT_DISTANCE != COSINE raises a ValidationError."""
    with pytest.raises(ValidationError) as exc_info:
        Settings(QDRANT_DISTANCE="EUCLIDEAN")
    assert "QDRANT_DISTANCE must be COSINE" in str(exc_info.value)


def test_local_dev_settings_allow_empty_cloud_keys():
    """Test that local development mode allows empty Qdrant/Resend keys and normalizes blanks to None."""
    local_settings = Settings(
        APP_ENV="development",
        OTP_DELIVERY_MODE="console",
        RESEND_API_KEY="",
        QDRANT_HOST="http://localhost:6333",
        QDRANT_API_KEY="",
        REDIS_URL="redis://localhost:6379/0",
        S3_PUBLIC_ENDPOINT_URL="   ",
    )
    assert local_settings.QDRANT_API_KEY is None
    assert local_settings.S3_PUBLIC_ENDPOINT_URL is None
    assert local_settings.REDIS_URL == "redis://localhost:6379/0"


def test_production_forbids_dev_otp_modes():
    """Test fail-closed validation blocking console/dev_fixed OTP modes in production."""
    for mode in ("console", "dev_fixed"):
        with pytest.raises(ValidationError) as exc_info:
            Settings(APP_ENV="production", OTP_DELIVERY_MODE=mode)
        assert "OTP_DELIVERY_MODE must be 'resend' when APP_ENV is 'production'" in str(exc_info.value)


def test_production_requires_resend_api_key():
    """Test fail-closed validation requiring RESEND_API_KEY in production resend mode."""
    with pytest.raises(ValidationError) as exc_info:
        Settings(APP_ENV="production", OTP_DELIVERY_MODE="resend", RESEND_API_KEY="")
    assert "RESEND_API_KEY is required in production" in str(exc_info.value)


def test_invalid_dev_fixed_otp_rejected():
    """Test that DEV_FIXED_OTP must be a 6-digit numeric string."""
    with pytest.raises(ValidationError) as exc_info:
        Settings(APP_ENV="development", OTP_DELIVERY_MODE="dev_fixed", DEV_FIXED_OTP="12345")
    assert "DEV_FIXED_OTP must be a 6-digit numeric string" in str(exc_info.value)
