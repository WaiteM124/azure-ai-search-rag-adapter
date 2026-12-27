"""Typed process settings. Fail closed if a required variable is missing."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal, Self

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from azure_ai_search_rag_adapter.errors import ConfigurationError, SemanticRankerNotAvailableError
from azure_ai_search_rag_adapter.security import validate_backend_url

Environment = Literal["local", "staging", "production"]
VectorBackendName = Literal["qdrant", "azure_ai_search"]
AzureSearchSku = Literal[
    "free",
    "basic",
    "standard",
    "standard2",
    "standard3",
    "storage_optimized_l1",
    "storage_optimized_l2",
]


class Settings(BaseSettings):
    """Runtime settings loaded from the environment (and optional `.env`)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: Environment
    log_level: str = "INFO"
    rag_vector_backend: VectorBackendName = "qdrant"
    rag_use_fakes: bool = False
    rag_embedding_dimensions: int = Field(default=32, ge=1, le=4096)

    azure_search_endpoint: str | None = None
    azure_search_index: str = "rag-chunks"
    azure_search_api_version: str = "2024-07-01"
    azure_search_sku: AzureSearchSku = "free"
    azure_search_semantic_ranker: bool = False
    azure_search_api_key: SecretStr | None = None
    azure_search_allow_api_key: bool = False

    qdrant_url: str | None = None
    qdrant_collection: str = "rag-chunks"
    qdrant_api_key: SecretStr | None = None

    @field_validator(
        "azure_search_endpoint",
        "azure_search_api_key",
        "qdrant_url",
        "qdrant_api_key",
        mode="before",
    )
    @classmethod
    def empty_to_none(cls, value: object) -> object:
        if value == "":
            return None
        return value

    @model_validator(mode="after")
    def validate_backend_configuration(self) -> Self:
        if self.azure_search_semantic_ranker and self.azure_search_sku == "free":
            raise SemanticRankerNotAvailableError(
                "Semantic ranker requires Basic or higher and is disabled on Free F0"
            )
        if self.rag_use_fakes:
            return self
        if self.rag_vector_backend == "azure_ai_search":
            if not self.azure_search_endpoint:
                raise ConfigurationError("AZURE_SEARCH_ENDPOINT is required for azure_ai_search")
            validate_backend_url(self.azure_search_endpoint, purpose="Azure AI Search")
            api_key = self.azure_search_api_key
            has_key = api_key is not None and bool(api_key.get_secret_value())
            if has_key and self.app_env != "local" and not self.azure_search_allow_api_key:
                raise ConfigurationError(
                    "API key auth is refused outside local unless "
                    "AZURE_SEARCH_ALLOW_API_KEY=true; prefer Managed Identity"
                )
        if self.rag_vector_backend == "qdrant":
            url = self.qdrant_url or ("http://localhost:6333" if self.app_env == "local" else None)
            if not url:
                raise ConfigurationError("QDRANT_URL is required when APP_ENV is not local")
            validate_backend_url(url, purpose="Qdrant")
            object.__setattr__(self, "qdrant_url", url)
        return self

    def secret_values(self) -> list[str]:
        """Plain secret strings, for redaction only. Never log these."""
        values: list[str] = []
        for item in (self.azure_search_api_key, self.qdrant_api_key):
            if item is not None:
                plain = item.get_secret_value()
                if plain:
                    values.append(plain)
        return values


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def clear_settings_cache() -> None:
    get_settings.cache_clear()
