"""Azure AI Search authentication: Managed Identity first, API key fallback."""

from __future__ import annotations

from typing import Any, Protocol

from azure_ai_search_rag_adapter.errors import ConfigurationError

SEARCH_SCOPE = "https://search.azure.com/.default"


class AuthHeaderProvider(Protocol):
    """Produces request headers without exposing secret material in logs."""

    mode: str

    def headers(self) -> dict[str, str]:
        """Return authentication headers for one request."""


class ApiKeyAuth:
    """Local/dev fallback. The key is never included in repr or audit events."""

    mode = "api_key"

    def __init__(self, api_key: str) -> None:
        if not api_key:
            raise ConfigurationError("Azure AI Search API key is empty")
        self._api_key = api_key

    def headers(self) -> dict[str, str]:
        return {"api-key": self._api_key}

    def __repr__(self) -> str:
        return "ApiKeyAuth(mode='api_key')"


class EntraIdAuth:
    """Production path using DefaultAzureCredential or an injected credential."""

    mode = "managed_identity"

    def __init__(self, credential: Any | None = None) -> None:
        self._credential = credential

    def _get_credential(self) -> Any:
        if self._credential is None:
            from azure.identity import DefaultAzureCredential

            self._credential = DefaultAzureCredential()
        return self._credential

    def headers(self) -> dict[str, str]:
        token = self._get_credential().get_token(SEARCH_SCOPE)
        access_token = getattr(token, "token", None)
        if not access_token:
            raise ConfigurationError("Managed Identity token acquisition failed")
        return {"Authorization": f"Bearer {access_token}"}

    def __repr__(self) -> str:
        return "EntraIdAuth(mode='managed_identity')"


def build_azure_auth(
    *,
    api_key: str | None,
    credential: Any | None = None,
    prefer_api_key: bool = False,
) -> AuthHeaderProvider:
    """Prefer Entra ID. Use an API key only when explicitly selected or injected."""
    if credential is not None:
        return EntraIdAuth(credential)
    if prefer_api_key:
        if not api_key:
            raise ConfigurationError("API key authentication was requested but no key is set")
        return ApiKeyAuth(api_key)
    if api_key:
        return ApiKeyAuth(api_key)
    return EntraIdAuth(credential)
