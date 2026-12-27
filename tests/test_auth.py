"""Managed Identity versus API key authentication paths."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from azure_ai_search_rag_adapter.auth import ApiKeyAuth, EntraIdAuth, build_azure_auth
from azure_ai_search_rag_adapter.errors import ConfigurationError


@dataclass
class _Token:
    token: str


class _FakeCredential:
    def get_token(self, scope: str) -> _Token:
        assert scope == "https://search.azure.com/.default"
        return _Token(token="fake-entra-token")


def test_api_key_headers() -> None:
    auth = ApiKeyAuth("placeholder-not-a-real-key")
    assert auth.mode == "api_key"
    assert auth.headers() == {"api-key": "placeholder-not-a-real-key"}
    assert "placeholder-not-a-real-key" not in repr(auth)


def test_managed_identity_headers() -> None:
    auth = EntraIdAuth(_FakeCredential())
    assert auth.mode == "managed_identity"
    assert auth.headers() == {"Authorization": "Bearer fake-entra-token"}


def test_build_auth_prefers_injected_credential() -> None:
    provider = build_azure_auth(
        api_key="placeholder-not-a-real-key",
        credential=_FakeCredential(),
    )
    assert provider.mode == "managed_identity"


def test_empty_api_key_fails_closed() -> None:
    with pytest.raises(ConfigurationError):
        ApiKeyAuth("")
