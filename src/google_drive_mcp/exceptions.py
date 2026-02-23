"""Custom exception hierarchy for the Google Drive MCP server.

Provides fine-grained error types so that callers can distinguish
between authentication failures, rate limits, missing resources,
and other API errors programmatically.
"""

from __future__ import annotations


class DriveMCPError(Exception):
    """Base exception for all Google Drive MCP errors."""


class DriveApiError(DriveMCPError):
    """Error returned by the Google Drive REST API."""

    def __init__(self, message: str, status_code: int | None = None):
        self.message = message
        self.status_code = status_code
        super().__init__(self.message)


class DriveAuthenticationError(DriveApiError):
    """Raised when authentication fails (401)."""

    def __init__(self, message: str):
        super().__init__(message, status_code=401)


class DrivePermissionError(DriveApiError):
    """Raised when permission is denied (403)."""

    def __init__(self, message: str):
        super().__init__(message, status_code=403)


class DriveNotFoundError(DriveApiError):
    """Raised when a file or resource is not found (404)."""

    def __init__(self, message: str):
        super().__init__(message, status_code=404)


class DriveRateLimitError(DriveApiError):
    """Raised when rate limit is exceeded (429)."""

    def __init__(self, message: str, retry_after: float | None = None):
        self.retry_after = retry_after
        super().__init__(message, status_code=429)
