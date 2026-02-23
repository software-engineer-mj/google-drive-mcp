"""Shared fixtures for Google Drive MCP tests."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from google_drive_mcp.client import DriveClient


@pytest.fixture()
def mock_service():
    """Create a mock Google Drive API service."""
    service = MagicMock()
    return service


@pytest.fixture()
def drive_client(mock_service):
    """Create a DriveClient with a mocked service."""
    with patch("google_drive_mcp.client.build_drive_service", return_value=mock_service):
        client = DriveClient()
        client._service = mock_service
        return client


@pytest.fixture()
def sample_file_metadata():
    """Sample file metadata from the Google Drive API."""
    return {
        "id": "file_123",
        "name": "test_document.txt",
        "mimeType": "text/plain",
        "size": "1024",
        "createdTime": "2024-01-01T00:00:00.000Z",
        "modifiedTime": "2024-06-15T12:00:00.000Z",
        "parents": ["folder_abc"],
        "webViewLink": "https://drive.google.com/file/d/file_123/view",
        "owners": [
            {"displayName": "Test User", "emailAddress": "test@example.com"}
        ],
        "shared": False,
        "description": "A test file",
        "trashed": False,
        "starred": False,
    }


@pytest.fixture()
def sample_google_doc_metadata():
    """Sample Google Docs file metadata."""
    return {
        "id": "doc_456",
        "name": "Test Document",
        "mimeType": "application/vnd.google-apps.document",
    }
