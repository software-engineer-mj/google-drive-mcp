"""MIME type constants, export mappings, and helper utilities."""

from __future__ import annotations

import logging
import os

# Google Workspace native MIME types
GOOGLE_DOCS_MIME = "application/vnd.google-apps.document"
GOOGLE_SHEETS_MIME = "application/vnd.google-apps.spreadsheet"
GOOGLE_SLIDES_MIME = "application/vnd.google-apps.presentation"
GOOGLE_DRAWINGS_MIME = "application/vnd.google-apps.drawing"
GOOGLE_FOLDER_MIME = "application/vnd.google-apps.folder"
GOOGLE_APPS_SCRIPT_MIME = "application/vnd.google-apps.script"
GOOGLE_FORM_MIME = "application/vnd.google-apps.form"
GOOGLE_SHORTCUT_MIME = "application/vnd.google-apps.shortcut"

# Maps Google Workspace MIME types to their preferred text-friendly export format
EXPORT_MIME_MAP: dict[str, str] = {
    GOOGLE_DOCS_MIME: "text/plain",
    GOOGLE_SHEETS_MIME: "text/csv",
    GOOGLE_SLIDES_MIME: "text/plain",
    GOOGLE_DRAWINGS_MIME: "application/pdf",
    GOOGLE_APPS_SCRIPT_MIME: "application/vnd.google-apps.script+json",
}

# Default fields to request from the Drive API
DEFAULT_FILE_FIELDS = (
    "id, name, mimeType, size, createdTime, modifiedTime, "
    "parents, webViewLink, owners, shared, description, trashed, starred"
)

DEFAULT_FILE_LIST_FIELDS = f"nextPageToken, files({DEFAULT_FILE_FIELDS})"

# MIME types that can be read as text
TEXT_MIME_PREFIXES = ("text/", "application/json", "application/xml", "application/javascript")

# Maximum file size for download (default 10MB, configurable via env var)
_DEFAULT_MAX_DOWNLOAD_MB = 10
_logger = logging.getLogger(__name__)


def _get_max_download_size() -> int:
    """Get max download size in bytes from env var or default."""
    env_val = os.environ.get("GOOGLE_DRIVE_MAX_DOWNLOAD_MB")
    if env_val is not None:
        try:
            mb = int(env_val)
            if mb <= 0:
                raise ValueError("must be positive")
            return mb * 1024 * 1024
        except ValueError:
            _logger.warning(
                "Invalid GOOGLE_DRIVE_MAX_DOWNLOAD_MB='%s', using default %dMB.",
                env_val,
                _DEFAULT_MAX_DOWNLOAD_MB,
            )
    return _DEFAULT_MAX_DOWNLOAD_MB * 1024 * 1024


MAX_DOWNLOAD_SIZE = _get_max_download_size()

# Supported export formats for export_file tool
SUPPORTED_EXPORT_FORMATS: dict[str, dict[str, str]] = {
    GOOGLE_DOCS_MIME: {
        "pdf": "application/pdf",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "odt": "application/vnd.oasis.opendocument.text",
        "txt": "text/plain",
        "html": "text/html",
    },
    GOOGLE_SHEETS_MIME: {
        "pdf": "application/pdf",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "ods": "application/vnd.oasis.opendocument.spreadsheet",
        "csv": "text/csv",
        "tsv": "text/tab-separated-values",
    },
    GOOGLE_SLIDES_MIME: {
        "pdf": "application/pdf",
        "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "txt": "text/plain",
    },
    GOOGLE_DRAWINGS_MIME: {
        "pdf": "application/pdf",
        "png": "image/png",
        "svg": "image/svg+xml",
    },
}

# Google Workspace MIME types for creating new documents
GOOGLE_DOC_TYPES: dict[str, str] = {
    "document": GOOGLE_DOCS_MIME,
    "spreadsheet": GOOGLE_SHEETS_MIME,
    "presentation": GOOGLE_SLIDES_MIME,
}

# Valid corpora values for shared drive support
VALID_CORPORA = ("user", "drive", "allDrives")

def is_google_workspace_file(mime_type: str) -> bool:
    """Check if a MIME type is a Google Workspace native file (not a folder)."""
    return (
        mime_type.startswith("application/vnd.google-apps.")
        and mime_type != GOOGLE_FOLDER_MIME
        and mime_type != GOOGLE_SHORTCUT_MIME
    )


def get_export_mime_type(mime_type: str) -> str | None:
    """Get the export MIME type for a Google Workspace file, or None for regular files."""
    return EXPORT_MIME_MAP.get(mime_type)


def is_text_mime_type(mime_type: str) -> bool:
    """Check if a MIME type represents text-readable content."""
    return any(mime_type.startswith(prefix) for prefix in TEXT_MIME_PREFIXES)


def _to_snake_case(name: str) -> str:
    """Convert camelCase or PascalCase to snake_case."""
    import re
    # Insert underscore before uppercase letters that follow lowercase letters or digits
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    return s.lower()


def format_file_info(file: dict) -> dict:
    """Clean up a Google Drive API file resource for MCP tool output.

    All keys are converted to snake_case for consistency.
    """
    result = {}
    for key, value in file.items():
        if value is None:
            continue
        snake_key = _to_snake_case(key)
        if key == "owners" and isinstance(value, list):
            result[snake_key] = [
                {"display_name": o.get("displayName"), "email_address": o.get("emailAddress")}
                for o in value
            ]
        elif key == "size" and value:
            result[snake_key] = _format_size(int(value))
            result["size_bytes"] = int(value)
        else:
            result[snake_key] = value
    return result


def _format_size(size_bytes: int) -> str:
    """Format byte count into human-readable string."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}" if unit != "B" else f"{size_bytes} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} PB"
