"""Explicit adapter errors. Callers should treat these as fail-closed refusals."""

from __future__ import annotations


class AdapterError(Exception):
    """Base error for retrieval adapter failures."""


class ConfigurationError(AdapterError):
    """Raised when required configuration is missing or unsafe."""


class TenantIsolationError(AdapterError):
    """Raised when tenant_id is missing, empty, or fails the allowlist."""


class EndpointValidationError(AdapterError):
    """Raised when a backend URL is not an allowed HTTPS (or local) endpoint."""


class SemanticRankerNotAvailableError(ConfigurationError):
    """Raised when semantic ranker is requested on a SKU that cannot run it."""


class BackendRequestError(AdapterError):
    """Raised when a backend transport returns an unsuccessful response."""
