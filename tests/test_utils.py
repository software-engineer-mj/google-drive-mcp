"""Tests for google_drive_mcp.utils module."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from google_drive_mcp.utils import (
    EXPORT_MIME_MAP,
    GOOGLE_DOCS_MIME,
    GOOGLE_DRAWINGS_MIME,
    GOOGLE_FOLDER_MIME,
    GOOGLE_SHEETS_MIME,
    GOOGLE_SHORTCUT_MIME,
    GOOGLE_SLIDES_MIME,
    SUPPORTED_EXPORT_FORMATS,
    _format_size,
    _get_max_download_size,
    format_file_info,
    get_export_mime_type,
    is_google_workspace_file,
    is_text_mime_type,
)


# ── is_google_workspace_file ──────────────────────────────────────


class TestIsGoogleWorkspaceFile:
    @pytest.mark.parametrize(
        "mime_type",
        [
            GOOGLE_DOCS_MIME,
            GOOGLE_SHEETS_MIME,
            GOOGLE_SLIDES_MIME,
            GOOGLE_DRAWINGS_MIME,
            "application/vnd.google-apps.script",
            "application/vnd.google-apps.form",
        ],
    )
    def test_returns_true_for_workspace_files(self, mime_type):
        assert is_google_workspace_file(mime_type) is True

    def test_returns_false_for_folder(self):
        assert is_google_workspace_file(GOOGLE_FOLDER_MIME) is False

    def test_returns_false_for_shortcut(self):
        assert is_google_workspace_file(GOOGLE_SHORTCUT_MIME) is False

    @pytest.mark.parametrize(
        "mime_type",
        [
            "text/plain",
            "application/pdf",
            "image/png",
            "application/json",
        ],
    )
    def test_returns_false_for_regular_files(self, mime_type):
        assert is_google_workspace_file(mime_type) is False


# ── get_export_mime_type ──────────────────────────────────────────


class TestGetExportMimeType:
    def test_docs_export_to_text(self):
        assert get_export_mime_type(GOOGLE_DOCS_MIME) == "text/plain"

    def test_sheets_export_to_csv(self):
        assert get_export_mime_type(GOOGLE_SHEETS_MIME) == "text/csv"

    def test_slides_export_to_text(self):
        assert get_export_mime_type(GOOGLE_SLIDES_MIME) == "text/plain"

    def test_drawings_export_to_pdf(self):
        assert get_export_mime_type(GOOGLE_DRAWINGS_MIME) == "application/pdf"

    def test_returns_none_for_unknown(self):
        assert get_export_mime_type("text/plain") is None

    def test_returns_none_for_folder(self):
        assert get_export_mime_type(GOOGLE_FOLDER_MIME) is None


# ── is_text_mime_type ─────────────────────────────────────────────


class TestIsTextMimeType:
    @pytest.mark.parametrize(
        "mime_type",
        [
            "text/plain",
            "text/html",
            "text/csv",
            "application/json",
            "application/xml",
            "application/javascript",
        ],
    )
    def test_returns_true_for_text_types(self, mime_type):
        assert is_text_mime_type(mime_type) is True

    @pytest.mark.parametrize(
        "mime_type",
        [
            "application/pdf",
            "image/png",
            "image/jpeg",
            "application/zip",
            "application/octet-stream",
        ],
    )
    def test_returns_false_for_binary_types(self, mime_type):
        assert is_text_mime_type(mime_type) is False


# ── _format_size ──────────────────────────────────────────────────


class TestFormatSize:
    def test_bytes(self):
        assert _format_size(0) == "0 B"
        assert _format_size(512) == "512 B"
        assert _format_size(1023) == "1023 B"

    def test_kilobytes(self):
        assert _format_size(1024) == "1.0 KB"
        assert _format_size(1536) == "1.5 KB"

    def test_megabytes(self):
        assert _format_size(1024 * 1024) == "1.0 MB"
        assert _format_size(5 * 1024 * 1024) == "5.0 MB"

    def test_gigabytes(self):
        assert _format_size(1024**3) == "1.0 GB"

    def test_terabytes(self):
        assert _format_size(1024**4) == "1.0 TB"

    def test_petabytes(self):
        assert _format_size(1024**5) == "1.0 PB"


# ── format_file_info ──────────────────────────────────────────────


class TestFormatFileInfo:
    def test_basic_fields_passed_through(self):
        file = {"id": "abc", "name": "test.txt", "mimeType": "text/plain"}
        result = format_file_info(file)
        assert result == {"id": "abc", "name": "test.txt", "mime_type": "text/plain"}

    def test_none_values_are_excluded(self):
        file = {"id": "abc", "name": "test.txt", "description": None}
        result = format_file_info(file)
        assert "description" not in result

    def test_owners_are_cleaned(self):
        file = {
            "id": "abc",
            "owners": [
                {
                    "displayName": "Test User",
                    "emailAddress": "test@example.com",
                    "photoLink": "https://photo.url",
                    "kind": "drive#user",
                }
            ],
        }
        result = format_file_info(file)
        assert result["owners"] == [
            {"display_name": "Test User", "email_address": "test@example.com"}
        ]

    def test_size_is_formatted_with_raw_bytes(self):
        file = {"id": "abc", "size": "2048"}
        result = format_file_info(file)
        assert result["size"] == "2.0 KB"
        assert result["size_bytes"] == 2048

    def test_empty_dict(self):
        assert format_file_info({}) == {}

    def test_multiple_owners(self):
        file = {
            "id": "abc",
            "owners": [
                {"displayName": "User A", "emailAddress": "a@example.com"},
                {"displayName": "User B", "emailAddress": "b@example.com"},
            ],
        }
        result = format_file_info(file)
        assert len(result["owners"]) == 2


# ── Constants ─────────────────────────────────────────────────────


class TestConstants:
    def test_export_mime_map_has_expected_keys(self):
        assert GOOGLE_DOCS_MIME in EXPORT_MIME_MAP
        assert GOOGLE_SHEETS_MIME in EXPORT_MIME_MAP
        assert GOOGLE_SLIDES_MIME in EXPORT_MIME_MAP
        assert GOOGLE_DRAWINGS_MIME in EXPORT_MIME_MAP

    def test_supported_export_formats_has_expected_keys(self):
        assert GOOGLE_DOCS_MIME in SUPPORTED_EXPORT_FORMATS
        assert GOOGLE_SHEETS_MIME in SUPPORTED_EXPORT_FORMATS
        assert GOOGLE_SLIDES_MIME in SUPPORTED_EXPORT_FORMATS
        assert GOOGLE_DRAWINGS_MIME in SUPPORTED_EXPORT_FORMATS

    def test_docs_has_pdf_and_txt_export(self):
        formats = SUPPORTED_EXPORT_FORMATS[GOOGLE_DOCS_MIME]
        assert "pdf" in formats
        assert "txt" in formats

    def test_sheets_has_csv_and_xlsx_export(self):
        formats = SUPPORTED_EXPORT_FORMATS[GOOGLE_SHEETS_MIME]
        assert "csv" in formats
        assert "xlsx" in formats


# ── _get_max_download_size ───────────────────────────────────────


class TestGetMaxDownloadSize:
    def test_default_is_10mb(self):
        with patch.dict("os.environ", {}, clear=True):
            result = _get_max_download_size()
        assert result == 10 * 1024 * 1024

    def test_custom_env_value(self):
        with patch.dict("os.environ", {"GOOGLE_DRIVE_MAX_DOWNLOAD_MB": "50"}):
            result = _get_max_download_size()
        assert result == 50 * 1024 * 1024

    def test_invalid_env_falls_back_to_default(self):
        with patch.dict("os.environ", {"GOOGLE_DRIVE_MAX_DOWNLOAD_MB": "not_a_number"}):
            result = _get_max_download_size()
        assert result == 10 * 1024 * 1024

    def test_zero_falls_back_to_default(self):
        with patch.dict("os.environ", {"GOOGLE_DRIVE_MAX_DOWNLOAD_MB": "0"}):
            result = _get_max_download_size()
        assert result == 10 * 1024 * 1024

    def test_negative_falls_back_to_default(self):
        with patch.dict("os.environ", {"GOOGLE_DRIVE_MAX_DOWNLOAD_MB": "-5"}):
            result = _get_max_download_size()
        assert result == 10 * 1024 * 1024
