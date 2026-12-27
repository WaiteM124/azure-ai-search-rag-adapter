"""Fail-closed validators for tenants, OData filters, and backend URLs."""

from __future__ import annotations

import re
from urllib.parse import urlparse

from azure_ai_search_rag_adapter.errors import EndpointValidationError, TenantIsolationError

# Strict allowlist: start with alphanumeric, then alphanumerics plus . _ -
# No quotes, spaces, slashes, or OData operators.
TENANT_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
FILTER_VALUE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
LOCAL_HTTP_HOSTS = frozenset({"localhost", "127.0.0.1"})


def validate_tenant_id(tenant_id: str | None) -> str:
    """Return a safe tenant id or raise. Empty and malformed values are denied."""
    if tenant_id is None:
        raise TenantIsolationError("tenant_id is required")
    if not isinstance(tenant_id, str):
        raise TenantIsolationError("tenant_id must be a string")
    candidate = tenant_id.strip()
    if not candidate:
        raise TenantIsolationError("tenant_id must be non-empty")
    if TENANT_ID_PATTERN.fullmatch(candidate) is None:
        raise TenantIsolationError("tenant_id failed the allowlist check")
    return candidate


def validate_filter_value(value: str | None, *, field_name: str) -> str | None:
    """Validate optional collection / source_id filters with the same fail-closed rules."""
    if value is None:
        return None
    candidate = value.strip()
    if not candidate:
        raise TenantIsolationError(f"{field_name} must be non-empty when provided")
    if FILTER_VALUE_PATTERN.fullmatch(candidate) is None:
        raise TenantIsolationError(f"{field_name} failed the allowlist check")
    return candidate


def escape_odata_string(value: str) -> str:
    """Escape a string for an OData literal. Single quotes are doubled."""
    return value.replace("'", "''")


def quote_odata_string(value: str) -> str:
    """Return a quoted, escaped OData string literal."""
    return f"'{escape_odata_string(value)}'"


def build_odata_filter(
    *,
    tenant_id: str,
    collection: str | None = None,
    source_id: str | None = None,
) -> str:
    """Build a tenant-scoped OData filter. Never interpolates unvalidated input."""
    safe_tenant = validate_tenant_id(tenant_id)
    clauses = [f"tenant_id eq {quote_odata_string(safe_tenant)}"]
    safe_collection = validate_filter_value(collection, field_name="collection")
    if safe_collection is not None:
        clauses.append(f"collection eq {quote_odata_string(safe_collection)}")
    safe_source = validate_filter_value(source_id, field_name="source_id")
    if safe_source is not None:
        clauses.append(f"source_id eq {quote_odata_string(safe_source)}")
    return " and ".join(clauses)


def validate_backend_url(url: str | None, *, purpose: str) -> str:
    """Allow HTTPS remotes. HTTP is limited to localhost / 127.0.0.1."""
    if url is None or not str(url).strip():
        raise EndpointValidationError(f"{purpose} URL is required")
    raw = str(url).strip()
    parsed = urlparse(raw)
    scheme = parsed.scheme.lower()
    host = (parsed.hostname or "").lower()
    if scheme == "file" or scheme not in {"https", "http"}:
        raise EndpointValidationError(f"{purpose} URL scheme is not allowed")
    if not host:
        raise EndpointValidationError(f"{purpose} URL host is required")
    if scheme == "http" and host not in LOCAL_HTTP_HOSTS:
        raise EndpointValidationError(f"{purpose} remote URLs must use HTTPS")
    if parsed.username or parsed.password:
        raise EndpointValidationError(f"{purpose} URL must not embed credentials")
    return raw.rstrip("/")
