"""HTTP transports for live Azure AI Search and Qdrant endpoints."""

from __future__ import annotations

from typing import Any, Protocol

import httpx

from azure_ai_search_rag_adapter.auth import AuthHeaderProvider
from azure_ai_search_rag_adapter.errors import BackendRequestError


class JsonTransport(Protocol):
    """Minimal JSON request surface so adapters can run against fakes or HTTP."""

    def request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Issue one request and return a decoded JSON object."""


class AzureSearchHttpTransport:
    """Live Azure AI Search REST transport."""

    def __init__(
        self,
        *,
        endpoint: str,
        api_version: str,
        auth: AuthHeaderProvider,
        timeout_s: float = 30.0,
        client: httpx.Client | None = None,
    ) -> None:
        self._endpoint = endpoint.rstrip("/")
        self._api_version = api_version
        self._auth = auth
        self._client = client or httpx.Client(timeout=timeout_s)

    def request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        query = {"api-version": self._api_version}
        if params:
            query.update(params)
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        headers.update(self._auth.headers())
        response = self._client.request(
            method,
            f"{self._endpoint}{path}",
            params=query,
            json=json,
            headers=headers,
        )
        if response.status_code >= 400:
            raise BackendRequestError(
                f"Azure AI Search request failed with HTTP {response.status_code}"
            )
        if not response.content:
            return {}
        payload = response.json()
        if not isinstance(payload, dict):
            raise BackendRequestError("Azure AI Search returned a non-object JSON body")
        return payload


class QdrantHttpTransport:
    """Live Qdrant REST transport."""

    def __init__(
        self,
        *,
        url: str,
        api_key: str | None = None,
        timeout_s: float = 30.0,
        client: httpx.Client | None = None,
    ) -> None:
        self._url = url.rstrip("/")
        self._api_key = api_key
        self._client = client or httpx.Client(timeout=timeout_s)

    def request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self._api_key:
            headers["api-key"] = self._api_key
        response = self._client.request(
            method,
            f"{self._url}{path}",
            params=params,
            json=json,
            headers=headers,
        )
        if response.status_code >= 400:
            raise BackendRequestError(f"Qdrant request failed with HTTP {response.status_code}")
        if not response.content:
            return {}
        payload = response.json()
        if not isinstance(payload, dict):
            raise BackendRequestError("Qdrant returned a non-object JSON body")
        return payload
