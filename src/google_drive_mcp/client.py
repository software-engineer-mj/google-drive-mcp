"""Google Drive API v3 wrapper class."""

from __future__ import annotations

import base64
import functools
import io
import logging
import threading
import time

from googleapiclient.errors import HttpError
from googleapiclient.http import MediaInMemoryUpload, MediaIoBaseDownload

from google_drive_mcp.auth import build_drive_service
from google_drive_mcp.exceptions import (
    DriveApiError,
    DriveAuthenticationError,
    DriveNotFoundError,
    DrivePermissionError,
    DriveRateLimitError,
)
from google_drive_mcp.validators import VALID_LINK_ROLES, VALID_SHARE_ROLES, validate_enum
from google_drive_mcp.utils import (
    DEFAULT_FILE_FIELDS,
    DEFAULT_FILE_LIST_FIELDS,
    GOOGLE_DOC_TYPES,
    GOOGLE_FOLDER_MIME,
    MAX_DOWNLOAD_SIZE,
    SUPPORTED_EXPORT_FORMATS,
    VALID_CORPORA,
    _format_size,
    format_file_info,
    get_export_mime_type,
    is_google_workspace_file,
    is_text_mime_type,
)


logger = logging.getLogger(__name__)

MAX_RETRIES = 3
RETRY_STATUS_CODES = {429, 500, 502, 503, 504}


def _get_retry_delay(e: HttpError, attempt: int) -> float:
    """Calculate retry delay: respect Retry-After header or use exponential backoff."""
    retry_after = e.resp.get("retry-after")
    if retry_after:
        try:
            return float(retry_after)
        except (ValueError, TypeError):
            pass
    return min(2 ** attempt, 30)


def _handle_http_error(method):
    """Decorator: retry transient errors, then convert HttpError to typed DriveApiError."""
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        last_exception = None
        for attempt in range(MAX_RETRIES + 1):
            try:
                return method(self, *args, **kwargs)
            except HttpError as e:
                if e.resp.status in RETRY_STATUS_CODES and attempt < MAX_RETRIES:
                    delay = _get_retry_delay(e, attempt)
                    logger.warning(
                        "Retryable error %d on %s, retrying in %.1fs (attempt %d/%d)",
                        e.resp.status, method.__name__, delay, attempt + 1, MAX_RETRIES,
                    )
                    time.sleep(delay)
                    last_exception = e
                    continue
                raise self._handle_error(e, method.__name__) from e
        if last_exception:
            raise self._handle_error(last_exception, method.__name__) from last_exception
    return wrapper


_ERROR_MESSAGES = {
    400: "Bad request: {detail}",
    401: "Authentication expired. Please re-authenticate.",
    403: "Permission denied. You may not have access to this file.",
    404: "File not found. The file ID may be incorrect or the file may have been deleted.",
    429: "Rate limit exceeded. Please wait a moment and try again.",
}

class DriveClient:
    """Wraps all Google Drive API v3 calls."""

    def __init__(self):
        self._service = None
        self._lock = threading.Lock()

    @property
    def service(self):
        """Lazy-initialize the Drive service (thread-safe)."""
        if self._service is None:
            with self._lock:
                if self._service is None:
                    self._service = build_drive_service()
        return self._service

    def _reset_service(self):
        """Force re-authentication on next call."""
        with self._lock:
            self._service = None

    def _handle_error(self, e: HttpError, context: str = "") -> DriveApiError:
        """Convert HttpError to a typed DriveApiError subclass."""
        status = e.resp.status
        detail = str(e)

        if status == 401:
            self._reset_service()

        template = _ERROR_MESSAGES.get(status)
        if template:
            message = template.format(detail=detail)
        elif status >= 500:
            message = f"Google Drive service error ({status}). Please try again later."
        else:
            message = f"Drive API error ({status}): {detail}"

        if context:
            message = f"{context}: {message}"

        if status == 401:
            return DriveAuthenticationError(message)
        if status == 403:
            return DrivePermissionError(message)
        if status == 404:
            return DriveNotFoundError(message)
        if status == 429:
            retry_after_val = e.resp.get("retry-after")
            retry_after = float(retry_after_val) if retry_after_val else None
            return DriveRateLimitError(message, retry_after=retry_after)
        return DriveApiError(message, status_code=status)

    def _download_to_bytes(self, request) -> bytes:
        """Download content from a Drive API media request into bytes."""
        buffer = io.BytesIO()
        downloader = MediaIoBaseDownload(buffer, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()
        buffer.seek(0)
        return buffer.read()

    def _apply_corpora(self, kwargs: dict, corpora: str | None, drive_id: str | None) -> None:
        """Apply corpora filtering to API request kwargs."""
        if not corpora:
            return
        if corpora not in VALID_CORPORA:
            raise DriveApiError(
                f"Invalid corpora '{corpora}'. Must be one of: {', '.join(VALID_CORPORA)}"
            )
        kwargs["corpora"] = corpora
        if corpora in ("drive", "allDrives"):
            kwargs["includeItemsFromAllDrives"] = True
            kwargs["supportsAllDrives"] = True
        if corpora == "drive" and drive_id:
            kwargs["driveId"] = drive_id

    @staticmethod
    def _format_file_list(result: dict) -> dict:
        """Format a Drive API file list response with pagination token."""
        files = [format_file_info(f) for f in result.get("files", [])]
        response: dict = {"files": files}
        if result.get("nextPageToken"):
            response["next_page_token"] = result["nextPageToken"]
        return response

    # ── File Operations ──────────────────────────────────────────

    @_handle_http_error
    def list_files(
        self,
        folder_id: str | None = None,
        page_size: int = 20,
        order_by: str = "modifiedTime desc",
        page_token: str | None = None,
        corpora: str | None = None,
        drive_id: str | None = None,
    ) -> dict:
        """List files in Drive, optionally filtered by folder."""
        query = "trashed = false"
        if folder_id:
            query = f"'{folder_id}' in parents and trashed = false"

        kwargs: dict = {
            "q": query,
            "pageSize": page_size,
            "orderBy": order_by,
            "fields": DEFAULT_FILE_LIST_FIELDS,
        }
        if page_token:
            kwargs["pageToken"] = page_token

        self._apply_corpora(kwargs, corpora, drive_id)

        result = (
            self.service.files()
            .list(**kwargs)
            .execute()
        )

        return self._format_file_list(result)

    @_handle_http_error
    def search_files(
        self,
        query: str,
        page_size: int = 20,
        page_token: str | None = None,
        corpora: str | None = None,
        drive_id: str | None = None,
    ) -> dict:
        """Search files using Drive query syntax."""
        full_query = f"({query}) and trashed = false"
        kwargs: dict = {
            "q": full_query,
            "spaces": "drive",
            "pageSize": page_size,
            "fields": DEFAULT_FILE_LIST_FIELDS,
        }
        if page_token:
            kwargs["pageToken"] = page_token

        self._apply_corpora(kwargs, corpora, drive_id)

        result = (
            self.service.files()
            .list(**kwargs)
            .execute()
        )

        return self._format_file_list(result)

    def search_file_content(
        self,
        text: str,
        file_type: str | None = None,
        page_size: int = 20,
        page_token: str | None = None,
        corpora: str | None = None,
        drive_id: str | None = None,
    ) -> dict:
        """Search files by their content using fullText contains query."""
        escaped = text.replace("\\", "\\\\").replace("'", "\\'")
        query = f"fullText contains '{escaped}'"
        if file_type:
            query += f" and mimeType = '{file_type}'"
        return self.search_files(
            query=query,
            page_size=page_size,
            page_token=page_token,
            corpora=corpora,
            drive_id=drive_id,
        )

    @_handle_http_error
    def read_file(self, file_id: str) -> dict:
        """Read file content. Google Workspace files are auto-exported to text."""
        # Get file metadata first
        meta = (
            self.service.files()
            .get(fileId=file_id, fields="id, name, mimeType, size")
            .execute()
        )
        mime_type = meta.get("mimeType", "")
        name = meta.get("name", "")

        # Handle Google Workspace files (export)
        if is_google_workspace_file(mime_type):
            export_mime = get_export_mime_type(mime_type)
            if not export_mime:
                raise DriveApiError(
                    f"This Google Workspace file type ({mime_type}) cannot be exported as text."
                )

            request = self.service.files().export_media(
                fileId=file_id, mimeType=export_mime
            )
            content = self._download_to_bytes(request).decode("utf-8", errors="replace")
            return {
                "file_id": file_id,
                "name": name,
                "mime_type": mime_type,
                "exported_as": export_mime,
                "content": content,
            }

        # Check file size for regular files
        size = int(meta.get("size", 0))
        if size > MAX_DOWNLOAD_SIZE:
            raise DriveApiError(
                f"File too large ({size} bytes). Maximum supported size is {MAX_DOWNLOAD_SIZE} bytes."
            )

        # Download regular file
        request = self.service.files().get_media(fileId=file_id)
        raw = self._download_to_bytes(request)

        if is_text_mime_type(mime_type):
            content = raw.decode("utf-8", errors="replace")
        else:
            content = base64.b64encode(raw).decode("ascii")

        return {
            "file_id": file_id,
            "name": name,
            "mime_type": mime_type,
            "content": content,
            "encoding": "text" if is_text_mime_type(mime_type) else "base64",
        }

    @_handle_http_error
    def upload_file(
        self,
        name: str,
        content: str,
        mime_type: str = "text/plain",
        parent_id: str | None = None,
    ) -> dict:
        """Upload a file with text content."""
        metadata: dict = {"name": name}
        if parent_id:
            metadata["parents"] = [parent_id]

        media = MediaInMemoryUpload(
            content.encode("utf-8"), mimetype=mime_type, resumable=True
        )

        file = (
            self.service.files()
            .create(
                body=metadata,
                media_body=media,
                fields="id, name, webViewLink",
            )
            .execute()
        )

        return {
            "file_id": file["id"],
            "name": file["name"],
            "web_view_link": file.get("webViewLink"),
        }

    @_handle_http_error
    def update_file_content(
        self,
        file_id: str,
        content: str,
        mime_type: str = "text/plain",
    ) -> dict:
        """Update the content of an existing file."""
        media = MediaInMemoryUpload(
            content.encode("utf-8"), mimetype=mime_type, resumable=True
        )

        file = (
            self.service.files()
            .update(
                fileId=file_id,
                media_body=media,
                fields="id, name, modifiedTime, webViewLink",
            )
            .execute()
        )

        return {
            "file_id": file["id"],
            "name": file["name"],
            "modified_time": file.get("modifiedTime"),
            "web_view_link": file.get("webViewLink"),
        }

    @_handle_http_error
    def append_to_file(
        self,
        file_id: str,
        content: str,
        mime_type: str = "text/plain",
    ) -> dict:
        """Read existing text file, append content, and update the file."""
        meta = (
            self.service.files()
            .get(fileId=file_id, fields="id, name, mimeType, size")
            .execute()
        )
        file_mime = meta.get("mimeType", "")

        if is_google_workspace_file(file_mime):
            raise DriveApiError(
                "Cannot append to Google Workspace files (Docs, Sheets, etc.). "
                "Only regular text files are supported."
            )

        if not is_text_mime_type(file_mime):
            raise DriveApiError(
                f"Cannot append to binary file (MIME type: {file_mime}). "
                "Only text files are supported."
            )

        request = self.service.files().get_media(fileId=file_id)
        existing_bytes = self._download_to_bytes(request)
        existing_content = existing_bytes.decode("utf-8", errors="replace")

        updated_content = existing_content + content

        media = MediaInMemoryUpload(
            updated_content.encode("utf-8"), mimetype=mime_type, resumable=True
        )

        file = (
            self.service.files()
            .update(
                fileId=file_id,
                media_body=media,
                fields="id, name, modifiedTime, webViewLink",
            )
            .execute()
        )

        return {
            "file_id": file["id"],
            "name": file["name"],
            "modified_time": file.get("modifiedTime"),
            "web_view_link": file.get("webViewLink"),
        }

    @_handle_http_error
    def export_file(self, file_id: str, export_format: str) -> dict:
        """Export a Google Workspace file to a specific format."""
        meta = (
            self.service.files()
            .get(fileId=file_id, fields="id, name, mimeType")
            .execute()
        )
        mime_type = meta.get("mimeType", "")
        name = meta.get("name", "")

        if not is_google_workspace_file(mime_type):
            raise DriveApiError(
                f"'{name}' is not a Google Workspace file. Export is only supported for Google Docs, Sheets, Slides, and Drawings."
            )

        formats = SUPPORTED_EXPORT_FORMATS.get(mime_type)
        if not formats:
            raise DriveApiError(
                f"Export is not supported for this file type ({mime_type})."
            )

        export_mime = formats.get(export_format.lower())
        if not export_mime:
            raise DriveApiError(
                f"Unsupported format '{export_format}'. Available formats: {', '.join(formats.keys())}"
            )

        request = self.service.files().export_media(
            fileId=file_id, mimeType=export_mime
        )
        raw = self._download_to_bytes(request)

        if len(raw) > MAX_DOWNLOAD_SIZE:
            raise DriveApiError(
                f"Exported file too large ({_format_size(len(raw))}). "
                f"Maximum supported size is {_format_size(MAX_DOWNLOAD_SIZE)}."
            )

        if export_mime.startswith("text/") or export_mime.endswith("+xml"):
            content = raw.decode("utf-8", errors="replace")
            encoding = "text"
        else:
            content = base64.b64encode(raw).decode("ascii")
            encoding = "base64"

        return {
            "file_id": file_id,
            "name": name,
            "export_format": export_format,
            "export_mime_type": export_mime,
            "content": content,
            "encoding": encoding,
        }

    @_handle_http_error
    def create_google_doc(
        self,
        name: str,
        doc_type: str = "document",
        parent_id: str | None = None,
    ) -> dict:
        """Create a new blank Google Docs/Sheets/Slides file."""
        mime_type = GOOGLE_DOC_TYPES.get(doc_type.lower())
        if not mime_type:
            raise DriveApiError(
                f"Invalid doc_type '{doc_type}'. Must be one of: {', '.join(GOOGLE_DOC_TYPES.keys())}"
            )

        metadata: dict = {"name": name, "mimeType": mime_type}
        if parent_id:
            metadata["parents"] = [parent_id]

        file = (
            self.service.files()
            .create(body=metadata, fields="id, name, mimeType, webViewLink")
            .execute()
        )

        return {
            "file_id": file["id"],
            "name": file["name"],
            "mime_type": file["mimeType"],
            "web_view_link": file.get("webViewLink"),
        }

    # ── Trash ────────────────────────────────────────────────────

    @_handle_http_error
    def trash_file(self, file_id: str) -> dict:
        """Move a file to trash (recoverable)."""
        file = (
            self.service.files()
            .update(
                fileId=file_id,
                body={"trashed": True},
                fields="id, name, trashed",
            )
            .execute()
        )

        return {
            "file_id": file["id"],
            "name": file["name"],
            "status": "trashed",
        }

    @_handle_http_error
    def restore_file(self, file_id: str) -> dict:
        """Restore a file from trash."""
        file = (
            self.service.files()
            .update(
                fileId=file_id,
                body={"trashed": False},
                fields="id, name, trashed",
            )
            .execute()
        )

        return {
            "file_id": file["id"],
            "name": file["name"],
            "status": "restored",
        }

    @_handle_http_error
    def list_trash(self, page_size: int = 20, page_token: str | None = None) -> dict:
        """List files in trash."""
        kwargs: dict = {
            "q": "trashed = true",
            "pageSize": page_size,
            "fields": DEFAULT_FILE_LIST_FIELDS,
        }
        if page_token:
            kwargs["pageToken"] = page_token

        result = (
            self.service.files()
            .list(**kwargs)
            .execute()
        )

        return self._format_file_list(result)

    # ── Folder Management ────────────────────────────────────────

    @_handle_http_error
    def create_folder(self, name: str, parent_id: str | None = None) -> dict:
        """Create a new folder."""
        metadata: dict = {"name": name, "mimeType": GOOGLE_FOLDER_MIME}
        if parent_id:
            metadata["parents"] = [parent_id]

        folder = (
            self.service.files()
            .create(body=metadata, fields="id, name, webViewLink")
            .execute()
        )

        return {
            "folder_id": folder["id"],
            "name": folder["name"],
            "web_view_link": folder.get("webViewLink"),
        }

    # ── File Organization ────────────────────────────────────────

    @_handle_http_error
    def move_file(self, file_id: str, new_parent_id: str) -> dict:
        """Move a file to a different folder."""
        # Get current parents
        file = (
            self.service.files()
            .get(fileId=file_id, fields="parents")
            .execute()
        )
        previous_parents = ",".join(file.get("parents", []))

        file = (
            self.service.files()
            .update(
                fileId=file_id,
                addParents=new_parent_id,
                removeParents=previous_parents,
                fields="id, name, parents",
            )
            .execute()
        )

        return {
            "file_id": file["id"],
            "name": file["name"],
            "parents": file.get("parents", []),
        }

    @_handle_http_error
    def copy_file(
        self,
        file_id: str,
        new_name: str | None = None,
        parent_id: str | None = None,
    ) -> dict:
        """Copy a file."""
        body: dict = {}
        if new_name:
            body["name"] = new_name
        if parent_id:
            body["parents"] = [parent_id]

        file = (
            self.service.files()
            .copy(fileId=file_id, body=body, fields="id, name, webViewLink")
            .execute()
        )

        return {
            "file_id": file["id"],
            "name": file["name"],
            "web_view_link": file.get("webViewLink"),
        }

    # ── Sharing & Permissions ────────────────────────────────────

    @_handle_http_error
    def share_file(self, file_id: str, email: str, role: str = "reader") -> dict:
        """Share a file with a user by email."""
        validate_enum(role, VALID_SHARE_ROLES, "role")

        permission = {
            "type": "user",
            "role": role,
            "emailAddress": email,
        }

        kwargs: dict = {
            "fileId": file_id,
            "body": permission,
            "sendNotificationEmail": True,
            "fields": "id, role, emailAddress",
        }
        if role == "owner":
            kwargs["transferOwnership"] = True

        result = self.service.permissions().create(**kwargs).execute()

        return {
            "permission_id": result["id"],
            "role": result.get("role"),
            "email": result.get("emailAddress"),
        }

    @_handle_http_error
    def list_permissions(self, file_id: str) -> dict:
        """List all permissions for a file."""
        result = (
            self.service.permissions()
            .list(
                fileId=file_id,
                fields="permissions(id, role, type, emailAddress, displayName)",
            )
            .execute()
        )

        return {"permissions": result.get("permissions", [])}

    @_handle_http_error
    def remove_permission(self, file_id: str, permission_id: str) -> dict:
        """Remove a permission from a file."""
        self.service.permissions().delete(
            fileId=file_id, permissionId=permission_id
        ).execute()

        return {"status": "removed", "permission_id": permission_id}

    @_handle_http_error
    def create_share_link(
        self, file_id: str, role: str = "reader"
    ) -> dict:
        """Create a shareable link (anyone with the link)."""
        validate_enum(role, VALID_LINK_ROLES, "role")

        permission = {
            "type": "anyone",
            "role": role,
        }

        self.service.permissions().create(
            fileId=file_id,
            body=permission,
            fields="id, role",
        ).execute()

        # Get the updated file to return the webViewLink
        file = (
            self.service.files()
            .get(fileId=file_id, fields="id, name, webViewLink")
            .execute()
        )

        return {
            "file_id": file["id"],
            "name": file["name"],
            "web_view_link": file.get("webViewLink"),
            "role": role,
            "access": "anyone_with_link",
        }

    # ── Metadata ─────────────────────────────────────────────────

    @_handle_http_error
    def get_file_info(self, file_id: str) -> dict:
        """Get detailed file metadata."""
        file = (
            self.service.files()
            .get(fileId=file_id, fields=DEFAULT_FILE_FIELDS)
            .execute()
        )

        return format_file_info(file)

    @_handle_http_error
    def update_metadata(
        self,
        file_id: str,
        name: str | None = None,
        description: str | None = None,
    ) -> dict:
        """Update a file's metadata."""
        body: dict = {}
        if name is not None:
            body["name"] = name
        if description is not None:
            body["description"] = description

        if not body:
            raise DriveApiError("At least one of 'name' or 'description' must be provided.")

        file = (
            self.service.files()
            .update(
                fileId=file_id,
                body=body,
                fields="id, name, description",
            )
            .execute()
        )

        return {
            "file_id": file["id"],
            "name": file.get("name"),
            "description": file.get("description"),
        }

    # ── Utilities ────────────────────────────────────────────────

    @_handle_http_error
    def list_recent(self, page_size: int = 20, page_token: str | None = None) -> dict:
        """List recently accessed files."""
        kwargs: dict = {
            "q": "trashed = false",
            "pageSize": page_size,
            "orderBy": "viewedByMeTime desc",
            "fields": DEFAULT_FILE_LIST_FIELDS,
        }
        if page_token:
            kwargs["pageToken"] = page_token

        result = (
            self.service.files()
            .list(**kwargs)
            .execute()
        )

        return self._format_file_list(result)

    # ── Revisions ────────────────────────────────────────────────

    @_handle_http_error
    def list_revisions(self, file_id: str, page_size: int = 20, page_token: str | None = None) -> dict:
        """List revisions (version history) of a file."""
        # Get file name for context
        meta = (
            self.service.files()
            .get(fileId=file_id, fields="id, name, mimeType")
            .execute()
        )

        kwargs: dict = {
            "fileId": file_id,
            "pageSize": page_size,
            "fields": "nextPageToken, revisions(id, modifiedTime, lastModifyingUser, size, keepForever, originalFilename)",
        }
        if page_token:
            kwargs["pageToken"] = page_token

        result = self.service.revisions().list(**kwargs).execute()

        revisions = []
        for rev in result.get("revisions", []):
            info: dict = {
                "revision_id": rev["id"],
                "modified_time": rev.get("modifiedTime"),
            }
            if rev.get("lastModifyingUser"):
                user = rev["lastModifyingUser"]
                info["modified_by"] = {
                    "display_name": user.get("displayName"),
                    "email_address": user.get("emailAddress"),
                }
            if rev.get("size"):
                info["size"] = _format_size(int(rev["size"]))
            if rev.get("keepForever"):
                info["keep_forever"] = True
            revisions.append(info)

        response: dict = {
            "file_id": file_id,
            "name": meta.get("name"),
            "revisions": revisions,
        }
        if result.get("nextPageToken"):
            response["next_page_token"] = result["nextPageToken"]
        return response

    @_handle_http_error
    def get_revision(self, file_id: str, revision_id: str) -> dict:
        """Get content of a specific file revision."""
        # Get file metadata
        meta = (
            self.service.files()
            .get(fileId=file_id, fields="id, name, mimeType")
            .execute()
        )
        mime_type = meta.get("mimeType", "")
        name = meta.get("name", "")

        # Google Workspace files: export the revision
        if is_google_workspace_file(mime_type):
            export_mime = get_export_mime_type(mime_type)
            if not export_mime:
                raise DriveApiError(
                    f"Cannot export this Google Workspace file type ({mime_type})."
                )

            request = self.service.revisions().get_media(
                fileId=file_id, revisionId=revision_id
            )
            content = self._download_to_bytes(request).decode("utf-8", errors="replace")
            return {
                "file_id": file_id,
                "revision_id": revision_id,
                "name": name,
                "mime_type": mime_type,
                "content": content,
                "encoding": "text",
                "warning": (
                    "Google Workspace file revisions are returned in their native "
                    "binary format by the Drive API, not as exported text. "
                    "The content may contain non-text characters. "
                    "Use export_file for the current version instead."
                ),
            }

        # Regular files: download the revision
        request = self.service.revisions().get_media(
            fileId=file_id, revisionId=revision_id
        )
        raw = self._download_to_bytes(request)

        if is_text_mime_type(mime_type):
            content = raw.decode("utf-8", errors="replace")
            encoding = "text"
        else:
            content = base64.b64encode(raw).decode("ascii")
            encoding = "base64"

        return {
            "file_id": file_id,
            "revision_id": revision_id,
            "name": name,
            "mime_type": mime_type,
            "content": content,
            "encoding": encoding,
        }

    # ── Binary Upload ───────────────────────────────────────────

    @_handle_http_error
    def upload_binary_file(
        self,
        name: str,
        content_base64: str,
        mime_type: str,
        parent_id: str | None = None,
    ) -> dict:
        """Upload a binary file from base64-encoded content."""
        try:
            raw = base64.b64decode(content_base64)
        except Exception as exc:
            raise DriveApiError(f"Invalid base64 content: {exc}") from exc

        metadata: dict = {"name": name}
        if parent_id:
            metadata["parents"] = [parent_id]

        media = MediaInMemoryUpload(raw, mimetype=mime_type, resumable=True)

        file = (
            self.service.files()
            .create(
                body=metadata,
                media_body=media,
                fields="id, name, mimeType, webViewLink",
            )
            .execute()
        )

        return {
            "file_id": file["id"],
            "name": file["name"],
            "mime_type": file.get("mimeType"),
            "size_bytes": len(raw),
            "web_view_link": file.get("webViewLink"),
        }

    # ── Permission Update ───────────────────────────────────────

    @_handle_http_error
    def update_permission(
        self, file_id: str, permission_id: str, role: str
    ) -> dict:
        """Update an existing permission's role."""
        validate_enum(role, VALID_SHARE_ROLES, "role")

        kwargs: dict = {
            "fileId": file_id,
            "permissionId": permission_id,
            "body": {"role": role},
            "fields": "id, role, emailAddress",
        }
        if role == "owner":
            kwargs["transferOwnership"] = True

        result = self.service.permissions().update(**kwargs).execute()

        return {
            "permission_id": result["id"],
            "role": result.get("role"),
            "email": result.get("emailAddress"),
        }

    # ── Shared Drives ────────────────────────────────────────────

    @_handle_http_error
    def list_shared_drives(
        self,
        page_size: int = 20,
        page_token: str | None = None,
    ) -> dict:
        """List shared drives the user has access to."""
        kwargs: dict = {
            "pageSize": page_size,
            "fields": "nextPageToken, drives(id, name, createdTime, hidden)",
        }
        if page_token:
            kwargs["pageToken"] = page_token

        result = self.service.drives().list(**kwargs).execute()

        drives = []
        for d in result.get("drives", []):
            info: dict = {
                "drive_id": d["id"],
                "name": d.get("name"),
            }
            if d.get("createdTime"):
                info["created_time"] = d["createdTime"]
            if d.get("hidden"):
                info["hidden"] = True
            drives.append(info)

        response: dict = {"drives": drives}
        if result.get("nextPageToken"):
            response["next_page_token"] = result["nextPageToken"]
        return response

    @_handle_http_error
    def get_shared_drive(self, drive_id: str) -> dict:
        """Get metadata for a specific shared drive."""
        d = (
            self.service.drives()
            .get(driveId=drive_id, fields="id, name, createdTime, hidden")
            .execute()
        )
        info: dict = {
            "drive_id": d["id"],
            "name": d.get("name"),
        }
        if d.get("createdTime"):
            info["created_time"] = d["createdTime"]
        if d.get("hidden"):
            info["hidden"] = True
        return info


# Shared singleton instance used by all tool modules
drive = DriveClient()
