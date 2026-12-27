"""Fail-closed tenant isolation, OData escaping, and URL validation."""

from __future__ import annotations

import pytest

from azure_ai_search_rag_adapter.errors import EndpointValidationError, TenantIsolationError
from azure_ai_search_rag_adapter.security import (
    build_odata_filter,
    escape_odata_string,
    validate_backend_url,
    validate_tenant_id,
)

INJECTION_PAYLOADS = [
    "tenant-alpha' or tenant_id ne 'x",
    "tenant-alpha' or 1 eq 1 or tenant_id eq 'x",
    "' or '' eq '",
    "tenant alpha",
    "tenant/alpha",
    "tenant_alpha;drop",
    "*",
    "",
    "   ",
]


@pytest.mark.parametrize("value", [None, "", "   "])
def test_missing_or_empty_tenant_id_fails_closed(value: str | None) -> None:
    with pytest.raises(TenantIsolationError):
        validate_tenant_id(value)


@pytest.mark.parametrize("payload", INJECTION_PAYLOADS)
def test_odata_injection_payloads_are_rejected(payload: str) -> None:
    with pytest.raises(TenantIsolationError):
        build_odata_filter(tenant_id=payload)


def test_valid_tenant_filter_is_quoted_and_escaped() -> None:
    expression = build_odata_filter(tenant_id="tenant-alpha", collection="kb")
    assert expression == "tenant_id eq 'tenant-alpha' and collection eq 'kb'"
    assert escape_odata_string("O'Brien") == "O''Brien"


def test_https_remote_endpoint_is_accepted() -> None:
    url = validate_backend_url(
        "https://example-service.search.windows.net",
        purpose="Azure AI Search",
    )
    assert url == "https://example-service.search.windows.net"


@pytest.mark.parametrize(
    "url",
    [
        "http://example-service.search.windows.net",
        "file:///etc/passwd",
        "ftp://example-service.search.windows.net",
        "https://user:pass@example-service.search.windows.net",
        "",
        None,
    ],
)
def test_unsafe_endpoints_are_refused(url: str | None) -> None:
    with pytest.raises(EndpointValidationError):
        validate_backend_url(url, purpose="Azure AI Search")


@pytest.mark.parametrize("url", ["http://localhost:6333", "http://127.0.0.1:6333"])
def test_local_http_is_allowed_for_emulators(url: str) -> None:
    assert validate_backend_url(url, purpose="Qdrant") == url
