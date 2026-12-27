"""Settings fail closed on missing APP_ENV and unsafe backend configuration."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from azure_ai_search_rag_adapter.errors import SemanticRankerNotAvailableError
from azure_ai_search_rag_adapter.settings import Settings, clear_settings_cache


def test_missing_app_env_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("APP_ENV", raising=False)
    clear_settings_cache()
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_semantic_ranker_refused_on_free_sku(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AZURE_SEARCH_SEMANTIC_RANKER", "true")
    monkeypatch.setenv("AZURE_SEARCH_SKU", "free")
    with pytest.raises((SemanticRankerNotAvailableError, ValidationError)):
        Settings(_env_file=None)


def test_azure_backend_requires_https_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RAG_USE_FAKES", "false")
    monkeypatch.setenv("RAG_VECTOR_BACKEND", "azure_ai_search")
    monkeypatch.setenv("AZURE_SEARCH_ENDPOINT", "http://search.example.com")
    with pytest.raises((ValidationError, Exception)):
        Settings(_env_file=None)


def test_api_key_refused_in_production_without_allow_flag(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("RAG_USE_FAKES", "false")
    monkeypatch.setenv("RAG_VECTOR_BACKEND", "azure_ai_search")
    monkeypatch.setenv("AZURE_SEARCH_ENDPOINT", "https://example-service.search.windows.net")
    monkeypatch.setenv("AZURE_SEARCH_API_KEY", "placeholder-not-a-real-key")
    monkeypatch.setenv("AZURE_SEARCH_ALLOW_API_KEY", "false")
    with pytest.raises((ValidationError, Exception)):
        Settings(_env_file=None)


def test_local_api_key_fallback_is_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RAG_USE_FAKES", "false")
    monkeypatch.setenv("RAG_VECTOR_BACKEND", "azure_ai_search")
    monkeypatch.setenv("AZURE_SEARCH_ENDPOINT", "https://example-service.search.windows.net")
    monkeypatch.setenv("AZURE_SEARCH_API_KEY", "placeholder-not-a-real-key")
    settings = Settings(_env_file=None)
    assert settings.azure_search_api_key is not None
    assert "placeholder-not-a-real-key" in settings.secret_values()
