"""Tests for google_drive_mcp.client module."""

from __future__ import annotations

import io
import threading
from unittest.mock import MagicMock, patch

import pytest
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaIoBaseDownload

from google_drive_mcp.client import DriveClient, _ERROR_MESSAGES
from google_drive_mcp.exceptions import (
    DriveApiError,
    DriveAuthenticationError,
    DriveNotFoundError,
    DrivePermissionError,
    DriveRateLimitError,
)


def _make_http_error(status: int, reason: str = "error") -> HttpError:
    """Create a mock HttpError with the given status code."""
    resp = MagicMock()
    resp.status = status
    return HttpError(resp=resp, content=reason.encode())


def _mock_download(mock_service, data: bytes, method="get_media", resource="files"):
    """Set up a mock for MediaIoBaseDownload by making the request return raw bytes."""
    mock_request = MagicMock()
    mock_request.execute.return_value = data
    # Use http attribute for MediaIoBaseDownload compatibility
    mock_request.uri = "https://fake.uri"
    mock_request.headers = {}

    if resource == "files":
        if method == "get_media":
            mock_service.files().get_media.return_value = mock_request
        elif method == "export_media":
            mock_service.files().export_media.return_value = mock_request
    elif resource == "revisions":
        mock_service.revisions().get_media.return_value = mock_request

    return mock_request


# ── DriveApiError ─────────────────────────────────────────────────


class TestDriveApiError:
    def test_message_and_status_code(self):
        err = DriveApiError("something went wrong", status_code=404)
        assert err.message == "something went wrong"
        assert err.status_code == 404
        assert str(err) == "something went wrong"

    def test_no_status_code(self):
        err = DriveApiError("generic error")
        assert err.status_code is None


# ── _handle_error ─────────────────────────────────────────────────


class TestHandleError:
    def test_401_resets_service_and_returns_auth_error(self, drive_client):
        http_err = _make_http_error(401)
        err = drive_client._handle_error(http_err)
        assert drive_client._service is None
        assert isinstance(err, DriveAuthenticationError)
        assert err.status_code == 401

    def test_404_returns_not_found_error(self, drive_client):
        http_err = _make_http_error(404)
        err = drive_client._handle_error(http_err)
        assert isinstance(err, DriveNotFoundError)
        assert err.status_code == 404
        assert "not found" in err.message.lower()

    def test_403_returns_permission_error(self, drive_client):
        http_err = _make_http_error(403)
        err = drive_client._handle_error(http_err)
        assert isinstance(err, DrivePermissionError)
        assert err.status_code == 403
        assert "permission denied" in err.message.lower()

    def test_429_returns_rate_limit_error(self, drive_client):
        http_err = _make_http_error(429)
        err = drive_client._handle_error(http_err)
        assert isinstance(err, DriveRateLimitError)
        assert err.status_code == 429
        assert "rate limit" in err.message.lower()

    def test_500_returns_generic_api_error(self, drive_client):
        http_err = _make_http_error(500)
        err = drive_client._handle_error(http_err)
        assert isinstance(err, DriveApiError)
        assert not isinstance(err, (DriveAuthenticationError, DrivePermissionError, DriveNotFoundError, DriveRateLimitError))
        assert err.status_code == 500
        assert "service error" in err.message.lower()

    def test_context_prefix(self, drive_client):
        http_err = _make_http_error(404)
        err = drive_client._handle_error(http_err, context="list_files")
        assert isinstance(err, DriveNotFoundError)
        assert err.message.startswith("list_files:")

    def test_unknown_4xx(self, drive_client):
        http_err = _make_http_error(418)
        err = drive_client._handle_error(http_err)
        assert err.status_code == 418
        assert "Drive API error (418)" in err.message

    def test_all_typed_errors_are_subclass_of_api_error(self):
        assert issubclass(DriveAuthenticationError, DriveApiError)
        assert issubclass(DrivePermissionError, DriveApiError)
        assert issubclass(DriveNotFoundError, DriveApiError)
        assert issubclass(DriveRateLimitError, DriveApiError)


# ── _download_to_bytes ────────────────────────────────────────────


class TestDownloadToBytes:
    def test_downloads_content(self, drive_client):
        data = b"file content bytes"
        with patch(
            "google_drive_mcp.client.MediaIoBaseDownload"
        ) as mock_dl_cls:
            mock_dl = MagicMock()
            mock_dl.next_chunk.return_value = (None, True)
            mock_dl_cls.return_value = mock_dl

            def side_effect(buffer, request):
                buffer.write(data)
                return mock_dl
            mock_dl_cls.side_effect = side_effect

            result = drive_client._download_to_bytes(MagicMock())

        assert result == data

    def test_handles_multiple_chunks(self, drive_client):
        chunk1 = b"chunk1"
        chunk2 = b"chunk2"
        with patch(
            "google_drive_mcp.client.MediaIoBaseDownload"
        ) as mock_dl_cls:
            mock_dl = MagicMock()
            mock_dl.next_chunk.side_effect = [(None, False), (None, True)]
            mock_dl_cls.return_value = mock_dl

            def side_effect(buffer, request):
                buffer.write(chunk1 + chunk2)
                return mock_dl
            mock_dl_cls.side_effect = side_effect

            result = drive_client._download_to_bytes(MagicMock())

        assert result == chunk1 + chunk2


# ── Thread Safety ────────────────────────────────────────────────


class TestThreadSafety:
    def test_has_lock(self):
        client = DriveClient()
        assert hasattr(client, "_lock")
        assert isinstance(client._lock, type(threading.Lock()))

    def test_reset_service_is_threadsafe(self, drive_client, mock_service):
        """Concurrent _reset_service calls don't corrupt state."""
        errors = []

        def reset_worker():
            try:
                for _ in range(100):
                    drive_client._reset_service()
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=reset_worker) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert errors == []


# ── list_files ────────────────────────────────────────────────────


class TestListFiles:
    def test_list_files_default(self, drive_client, mock_service):
        mock_service.files().list().execute.return_value = {
            "files": [
                {"id": "f1", "name": "file1.txt", "mimeType": "text/plain"},
                {"id": "f2", "name": "file2.txt", "mimeType": "text/plain"},
            ]
        }

        result = drive_client.list_files()

        assert len(result["files"]) == 2
        assert result["files"][0]["id"] == "f1"

    def test_list_files_with_folder_id(self, drive_client, mock_service):
        mock_service.files().list().execute.return_value = {"files": []}

        result = drive_client.list_files(folder_id="folder_123")

        assert result["files"] == []

    def test_list_files_with_pagination(self, drive_client, mock_service):
        mock_service.files().list().execute.return_value = {
            "files": [{"id": "f1", "name": "file1.txt", "mimeType": "text/plain"}],
            "nextPageToken": "token_abc",
        }

        result = drive_client.list_files()

        assert result["next_page_token"] == "token_abc"

    def test_list_files_http_error(self, drive_client, mock_service):
        mock_service.files().list().execute.side_effect = _make_http_error(403)

        with pytest.raises(DriveApiError) as exc_info:
            drive_client.list_files()
        assert exc_info.value.status_code == 403


# ── search_files ──────────────────────────────────────────────────


class TestSearchFiles:
    def test_search_returns_results(self, drive_client, mock_service):
        mock_service.files().list().execute.return_value = {
            "files": [{"id": "f1", "name": "report.pdf", "mimeType": "application/pdf"}]
        }

        result = drive_client.search_files(query="name contains 'report'")

        assert len(result["files"]) == 1
        assert result["files"][0]["name"] == "report.pdf"

    def test_search_empty_results(self, drive_client, mock_service):
        mock_service.files().list().execute.return_value = {"files": []}

        result = drive_client.search_files(query="name = 'nonexistent'")

        assert result["files"] == []

    def test_search_wraps_query_with_trashed_filter(self, drive_client, mock_service):
        mock_service.files().list().execute.return_value = {"files": []}

        drive_client.search_files(query="name contains 'test'")

        # Verify the query was wrapped with trashed filter
        call_kwargs = mock_service.files().list.call_args
        q = call_kwargs[1]["q"] if call_kwargs[1] else call_kwargs[0][0]
        assert "trashed = false" in q
        assert q.startswith("(name contains 'test')")


# ── search_file_content ──────────────────────────────────────────


class TestSearchFileContent:
    def test_search_content_basic(self, drive_client, mock_service):
        mock_service.files().list().execute.return_value = {
            "files": [{"id": "f1", "name": "report.txt", "mimeType": "text/plain"}]
        }

        result = drive_client.search_file_content(text="quarterly revenue")

        assert len(result["files"]) == 1

    def test_search_content_with_file_type(self, drive_client, mock_service):
        mock_service.files().list().execute.return_value = {"files": []}

        result = drive_client.search_file_content(
            text="budget", file_type="application/pdf"
        )

        assert result["files"] == []

    def test_search_content_escapes_single_quotes(self, drive_client, mock_service):
        mock_service.files().list().execute.return_value = {"files": []}

        drive_client.search_file_content(text="it's a test")

        call_kwargs = mock_service.files().list.call_args
        q = call_kwargs[1]["q"] if call_kwargs[1] else call_kwargs[0][0]
        assert "it\\'s a test" in q

    def test_search_content_with_pagination(self, drive_client, mock_service):
        mock_service.files().list().execute.return_value = {
            "files": [],
            "nextPageToken": "next",
        }

        result = drive_client.search_file_content(
            text="data", page_size=10, page_token="prev"
        )

        assert result["next_page_token"] == "next"

    def test_search_content_http_error(self, drive_client, mock_service):
        mock_service.files().list().execute.side_effect = _make_http_error(500)

        with pytest.raises(DriveApiError):
            drive_client.search_file_content(text="test")


# ── upload_file ───────────────────────────────────────────────────


class TestUploadFile:
    def test_upload_basic(self, drive_client, mock_service):
        mock_service.files().create().execute.return_value = {
            "id": "new_id",
            "name": "hello.txt",
            "webViewLink": "https://drive.google.com/file/d/new_id/view",
        }

        result = drive_client.upload_file(name="hello.txt", content="hello world")

        assert result["file_id"] == "new_id"
        assert result["name"] == "hello.txt"

    def test_upload_with_parent(self, drive_client, mock_service):
        mock_service.files().create().execute.return_value = {
            "id": "new_id",
            "name": "hello.txt",
            "webViewLink": None,
        }

        result = drive_client.upload_file(
            name="hello.txt", content="content", parent_id="folder_123"
        )

        assert result["file_id"] == "new_id"


# ── trash / restore ───────────────────────────────────────────────


class TestTrashRestore:
    def test_trash_file(self, drive_client, mock_service):
        mock_service.files().update().execute.return_value = {
            "id": "file_123",
            "name": "test.txt",
            "trashed": True,
        }

        result = drive_client.trash_file(file_id="file_123")

        assert result["status"] == "trashed"

    def test_restore_file(self, drive_client, mock_service):
        mock_service.files().update().execute.return_value = {
            "id": "file_123",
            "name": "test.txt",
            "trashed": False,
        }

        result = drive_client.restore_file(file_id="file_123")

        assert result["status"] == "restored"


# ── create_folder ─────────────────────────────────────────────────


class TestCreateFolder:
    def test_create_folder_basic(self, drive_client, mock_service):
        mock_service.files().create().execute.return_value = {
            "id": "folder_new",
            "name": "My Folder",
            "webViewLink": "https://drive.google.com/drive/folders/folder_new",
        }

        result = drive_client.create_folder(name="My Folder")

        assert result["folder_id"] == "folder_new"
        assert result["name"] == "My Folder"


# ── create_google_doc ─────────────────────────────────────────────


class TestCreateGoogleDoc:
    def test_create_document(self, drive_client, mock_service):
        mock_service.files().create().execute.return_value = {
            "id": "doc_new",
            "name": "New Doc",
            "mimeType": "application/vnd.google-apps.document",
            "webViewLink": "https://docs.google.com/document/d/doc_new/edit",
        }

        result = drive_client.create_google_doc(name="New Doc", doc_type="document")

        assert result["file_id"] == "doc_new"

    def test_create_invalid_type(self, drive_client):
        with pytest.raises(DriveApiError) as exc_info:
            drive_client.create_google_doc(name="Test", doc_type="invalid")
        assert "Invalid doc_type" in exc_info.value.message


# ── move / copy / rename ──────────────────────────────────────────


class TestFileOrganization:
    def test_move_file(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {"parents": ["old_parent"]}
        mock_service.files().update().execute.return_value = {
            "id": "file_123",
            "name": "test.txt",
            "parents": ["new_parent"],
        }

        result = drive_client.move_file(file_id="file_123", new_parent_id="new_parent")

        assert result["file_id"] == "file_123"
        assert "new_parent" in result["parents"]

    def test_copy_file(self, drive_client, mock_service):
        mock_service.files().copy().execute.return_value = {
            "id": "copy_123",
            "name": "Copy of test.txt",
            "webViewLink": "https://drive.google.com/file/d/copy_123/view",
        }

        result = drive_client.copy_file(file_id="file_123")

        assert result["file_id"] == "copy_123"


# ── sharing ───────────────────────────────────────────────────────


class TestSharing:
    def test_share_file(self, drive_client, mock_service):
        mock_service.permissions().create().execute.return_value = {
            "id": "perm_1",
            "role": "reader",
            "emailAddress": "friend@example.com",
        }

        result = drive_client.share_file(
            file_id="file_123", email="friend@example.com", role="reader"
        )

        assert result["permission_id"] == "perm_1"
        assert result["role"] == "reader"

    def test_share_file_invalid_role(self, drive_client):
        with pytest.raises(DriveApiError) as exc_info:
            drive_client.share_file(file_id="file_123", email="a@b.com", role="admin")
        assert "Invalid role" in exc_info.value.message

    def test_list_permissions(self, drive_client, mock_service):
        mock_service.permissions().list().execute.return_value = {
            "permissions": [
                {"id": "p1", "role": "owner", "emailAddress": "me@example.com"},
                {"id": "p2", "role": "reader", "emailAddress": "other@example.com"},
            ]
        }

        result = drive_client.list_permissions(file_id="file_123")

        assert len(result["permissions"]) == 2

    def test_remove_permission(self, drive_client, mock_service):
        mock_service.permissions().delete().execute.return_value = None

        result = drive_client.remove_permission(file_id="file_123", permission_id="perm_1")

        assert result["status"] == "removed"

    def test_create_share_link(self, drive_client, mock_service):
        mock_service.permissions().create().execute.return_value = {
            "id": "perm_anyone",
            "role": "reader",
        }
        mock_service.files().get().execute.return_value = {
            "id": "file_123",
            "name": "test.txt",
            "webViewLink": "https://drive.google.com/file/d/file_123/view",
        }

        result = drive_client.create_share_link(file_id="file_123")

        assert result["access"] == "anyone_with_link"
        assert result["role"] == "reader"

    def test_create_share_link_invalid_role(self, drive_client):
        with pytest.raises(DriveApiError) as exc_info:
            drive_client.create_share_link(file_id="file_123", role="owner")
        assert "Invalid role" in exc_info.value.message


# ── metadata ──────────────────────────────────────────────────────


class TestMetadata:
    def test_get_file_info(self, drive_client, mock_service, sample_file_metadata):
        mock_service.files().get().execute.return_value = sample_file_metadata

        result = drive_client.get_file_info(file_id="file_123")

        assert result["id"] == "file_123"
        assert result["name"] == "test_document.txt"
        assert "size_bytes" in result

    def test_update_metadata_name(self, drive_client, mock_service):
        mock_service.files().update().execute.return_value = {
            "id": "file_123",
            "name": "renamed.txt",
            "description": None,
        }

        result = drive_client.update_metadata(file_id="file_123", name="renamed.txt")

        assert result["name"] == "renamed.txt"

    def test_update_metadata_no_fields_raises(self, drive_client):
        with pytest.raises(DriveApiError) as exc_info:
            drive_client.update_metadata(file_id="file_123")
        assert "At least one" in exc_info.value.message


# ── read_file ─────────────────────────────────────────────────────


class TestReadFile:
    def test_read_google_workspace_file_exports(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {
            "id": "doc_1",
            "name": "My Doc",
            "mimeType": "application/vnd.google-apps.document",
            "size": "0",
        }
        exported_content = "Hello from Google Docs"

        with patch(
            "google_drive_mcp.client.MediaIoBaseDownload"
        ) as mock_dl_cls:
            mock_dl = MagicMock()
            mock_dl.next_chunk.return_value = (None, True)
            mock_dl_cls.return_value = mock_dl

            # Simulate buffer write
            def side_effect(buffer, request):
                buffer.write(exported_content.encode("utf-8"))
                return mock_dl

            mock_dl_cls.side_effect = side_effect

            result = drive_client.read_file(file_id="doc_1")

        assert result["file_id"] == "doc_1"
        assert result["name"] == "My Doc"
        assert result["exported_as"] == "text/plain"
        assert result["content"] == exported_content

    def test_read_google_workspace_file_no_export_mime(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {
            "id": "form_1",
            "name": "My Form",
            "mimeType": "application/vnd.google-apps.form",
            "size": "0",
        }

        with pytest.raises(DriveApiError) as exc_info:
            drive_client.read_file(file_id="form_1")
        assert "cannot be exported" in exc_info.value.message.lower()

    def test_read_regular_text_file(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {
            "id": "txt_1",
            "name": "readme.txt",
            "mimeType": "text/plain",
            "size": "100",
        }
        file_content = "Hello, World!"

        with patch(
            "google_drive_mcp.client.MediaIoBaseDownload"
        ) as mock_dl_cls:
            mock_dl = MagicMock()
            mock_dl.next_chunk.return_value = (None, True)
            mock_dl_cls.return_value = mock_dl

            def side_effect(buffer, request):
                buffer.write(file_content.encode("utf-8"))
                return mock_dl

            mock_dl_cls.side_effect = side_effect

            result = drive_client.read_file(file_id="txt_1")

        assert result["content"] == file_content
        assert result["encoding"] == "text"

    def test_read_binary_file_returns_base64(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {
            "id": "img_1",
            "name": "photo.png",
            "mimeType": "image/png",
            "size": "200",
        }
        raw_bytes = b"\x89PNG\r\n"

        with patch(
            "google_drive_mcp.client.MediaIoBaseDownload"
        ) as mock_dl_cls:
            mock_dl = MagicMock()
            mock_dl.next_chunk.return_value = (None, True)
            mock_dl_cls.return_value = mock_dl

            def side_effect(buffer, request):
                buffer.write(raw_bytes)
                return mock_dl

            mock_dl_cls.side_effect = side_effect

            result = drive_client.read_file(file_id="img_1")

        assert result["encoding"] == "base64"
        import base64
        assert base64.b64decode(result["content"]) == raw_bytes

    def test_read_file_too_large(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {
            "id": "big_1",
            "name": "huge.bin",
            "mimeType": "application/octet-stream",
            "size": str(20 * 1024 * 1024),  # 20MB > 10MB limit
        }

        with pytest.raises(DriveApiError) as exc_info:
            drive_client.read_file(file_id="big_1")
        assert "too large" in exc_info.value.message.lower()

    def test_read_file_http_error(self, drive_client, mock_service):
        mock_service.files().get().execute.side_effect = _make_http_error(404)

        with pytest.raises(DriveApiError) as exc_info:
            drive_client.read_file(file_id="nonexistent")
        assert exc_info.value.status_code == 404


# ── update_file_content ───────────────────────────────────────────


class TestUpdateFileContent:
    def test_update_success(self, drive_client, mock_service):
        mock_service.files().update().execute.return_value = {
            "id": "file_123",
            "name": "test.txt",
            "modifiedTime": "2024-06-15T12:00:00.000Z",
            "webViewLink": "https://drive.google.com/file/d/file_123/view",
        }

        result = drive_client.update_file_content(
            file_id="file_123", content="updated content"
        )

        assert result["file_id"] == "file_123"
        assert result["modified_time"] == "2024-06-15T12:00:00.000Z"

    def test_update_with_custom_mime_type(self, drive_client, mock_service):
        mock_service.files().update().execute.return_value = {
            "id": "file_123",
            "name": "data.json",
            "modifiedTime": "2024-06-15T12:00:00.000Z",
            "webViewLink": None,
        }

        result = drive_client.update_file_content(
            file_id="file_123", content='{"key": "value"}', mime_type="application/json"
        )

        assert result["file_id"] == "file_123"

    def test_update_http_error(self, drive_client, mock_service):
        mock_service.files().update().execute.side_effect = _make_http_error(403)

        with pytest.raises(DriveApiError) as exc_info:
            drive_client.update_file_content(file_id="file_123", content="new")
        assert exc_info.value.status_code == 403


# ── append_to_file ───────────────────────────────────────────────


class TestAppendToFile:
    def test_append_success(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {
            "id": "file_1",
            "name": "notes.txt",
            "mimeType": "text/plain",
            "size": "11",
        }

        with patch(
            "google_drive_mcp.client.MediaIoBaseDownload"
        ) as mock_dl_cls:
            mock_dl = MagicMock()
            mock_dl.next_chunk.return_value = (None, True)
            mock_dl_cls.return_value = mock_dl

            def side_effect(buffer, request):
                buffer.write(b"hello world")
                return mock_dl

            mock_dl_cls.side_effect = side_effect

            mock_service.files().update().execute.return_value = {
                "id": "file_1",
                "name": "notes.txt",
                "modifiedTime": "2024-06-15T12:00:00Z",
                "webViewLink": "https://drive.google.com/file/d/file_1/view",
            }

            result = drive_client.append_to_file(file_id="file_1", content="\nnew line")

        assert result["file_id"] == "file_1"
        assert result["modified_time"] == "2024-06-15T12:00:00Z"

    def test_append_to_google_workspace_file_raises(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {
            "id": "doc_1",
            "name": "My Doc",
            "mimeType": "application/vnd.google-apps.document",
            "size": "0",
        }

        with pytest.raises(DriveApiError) as exc_info:
            drive_client.append_to_file(file_id="doc_1", content="extra")
        assert "Google Workspace" in exc_info.value.message

    def test_append_to_binary_file_raises(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {
            "id": "img_1",
            "name": "photo.png",
            "mimeType": "image/png",
            "size": "200",
        }

        with pytest.raises(DriveApiError) as exc_info:
            drive_client.append_to_file(file_id="img_1", content="extra")
        assert "binary" in exc_info.value.message.lower()

    def test_append_http_error(self, drive_client, mock_service):
        mock_service.files().get().execute.side_effect = _make_http_error(404)

        with pytest.raises(DriveApiError) as exc_info:
            drive_client.append_to_file(file_id="nonexistent", content="data")
        assert exc_info.value.status_code == 404


# ── export_file ───────────────────────────────────────────────────


class TestExportFile:
    def test_export_docs_to_pdf(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {
            "id": "doc_1",
            "name": "My Doc",
            "mimeType": "application/vnd.google-apps.document",
        }
        pdf_bytes = b"%PDF-1.4 fake pdf content"

        with patch(
            "google_drive_mcp.client.MediaIoBaseDownload"
        ) as mock_dl_cls:
            mock_dl = MagicMock()
            mock_dl.next_chunk.return_value = (None, True)
            mock_dl_cls.return_value = mock_dl

            def side_effect(buffer, request):
                buffer.write(pdf_bytes)
                return mock_dl

            mock_dl_cls.side_effect = side_effect

            result = drive_client.export_file(file_id="doc_1", export_format="pdf")

        assert result["export_format"] == "pdf"
        assert result["encoding"] == "base64"

    def test_export_docs_to_txt(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {
            "id": "doc_1",
            "name": "My Doc",
            "mimeType": "application/vnd.google-apps.document",
        }
        txt_content = "Plain text content"

        with patch(
            "google_drive_mcp.client.MediaIoBaseDownload"
        ) as mock_dl_cls:
            mock_dl = MagicMock()
            mock_dl.next_chunk.return_value = (None, True)
            mock_dl_cls.return_value = mock_dl

            def side_effect(buffer, request):
                buffer.write(txt_content.encode("utf-8"))
                return mock_dl

            mock_dl_cls.side_effect = side_effect

            result = drive_client.export_file(file_id="doc_1", export_format="txt")

        assert result["encoding"] == "text"
        assert result["content"] == txt_content

    def test_export_drawings_to_svg(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {
            "id": "draw_1",
            "name": "My Drawing",
            "mimeType": "application/vnd.google-apps.drawing",
        }
        svg_content = "<svg>...</svg>"

        with patch(
            "google_drive_mcp.client.MediaIoBaseDownload"
        ) as mock_dl_cls:
            mock_dl = MagicMock()
            mock_dl.next_chunk.return_value = (None, True)
            mock_dl_cls.return_value = mock_dl

            def side_effect(buffer, request):
                buffer.write(svg_content.encode("utf-8"))
                return mock_dl

            mock_dl_cls.side_effect = side_effect

            result = drive_client.export_file(file_id="draw_1", export_format="svg")

        assert result["encoding"] == "text"
        assert result["export_mime_type"] == "image/svg+xml"

    def test_export_non_workspace_file(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {
            "id": "txt_1",
            "name": "readme.txt",
            "mimeType": "text/plain",
        }

        with pytest.raises(DriveApiError) as exc_info:
            drive_client.export_file(file_id="txt_1", export_format="pdf")
        assert "not a Google Workspace file" in exc_info.value.message

    def test_export_unsupported_format(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {
            "id": "doc_1",
            "name": "My Doc",
            "mimeType": "application/vnd.google-apps.document",
        }

        with pytest.raises(DriveApiError) as exc_info:
            drive_client.export_file(file_id="doc_1", export_format="zip")
        assert "Unsupported format" in exc_info.value.message

    def test_export_unsupported_mime_type(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {
            "id": "form_1",
            "name": "My Form",
            "mimeType": "application/vnd.google-apps.form",
        }

        with pytest.raises(DriveApiError) as exc_info:
            drive_client.export_file(file_id="form_1", export_format="pdf")
        assert "not supported" in exc_info.value.message.lower()

    def test_export_http_error(self, drive_client, mock_service):
        mock_service.files().get().execute.side_effect = _make_http_error(404)

        with pytest.raises(DriveApiError):
            drive_client.export_file(file_id="nonexistent", export_format="pdf")


# ── list_trash ────────────────────────────────────────────────────


class TestListTrash:
    def test_list_trash_returns_files(self, drive_client, mock_service):
        mock_service.files().list().execute.return_value = {
            "files": [
                {"id": "t1", "name": "trashed.txt", "mimeType": "text/plain"},
            ]
        }

        result = drive_client.list_trash()

        assert len(result["files"]) == 1
        assert result["files"][0]["id"] == "t1"

    def test_list_trash_empty(self, drive_client, mock_service):
        mock_service.files().list().execute.return_value = {"files": []}

        result = drive_client.list_trash()

        assert result["files"] == []

    def test_list_trash_with_pagination(self, drive_client, mock_service):
        mock_service.files().list().execute.return_value = {
            "files": [{"id": "t1", "name": "trashed.txt", "mimeType": "text/plain"}],
            "nextPageToken": "next_token",
        }

        result = drive_client.list_trash(page_size=10)

        assert result["next_page_token"] == "next_token"

    def test_list_trash_http_error(self, drive_client, mock_service):
        mock_service.files().list().execute.side_effect = _make_http_error(500)

        with pytest.raises(DriveApiError) as exc_info:
            drive_client.list_trash()
        assert exc_info.value.status_code == 500


# ── get_storage_quota ─────────────────────────────────────────────


# ── list_recent ───────────────────────────────────────────────────


class TestListRecent:
    def test_list_recent_files(self, drive_client, mock_service):
        mock_service.files().list().execute.return_value = {
            "files": [
                {"id": "r1", "name": "recent.txt", "mimeType": "text/plain"},
            ]
        }

        result = drive_client.list_recent()

        assert len(result["files"]) == 1
        assert result["files"][0]["id"] == "r1"

    def test_list_recent_with_pagination(self, drive_client, mock_service):
        mock_service.files().list().execute.return_value = {
            "files": [],
            "nextPageToken": "next",
        }

        result = drive_client.list_recent(page_size=5, page_token="prev")

        assert result["next_page_token"] == "next"

    def test_list_recent_http_error(self, drive_client, mock_service):
        mock_service.files().list().execute.side_effect = _make_http_error(500)

        with pytest.raises(DriveApiError):
            drive_client.list_recent()


# ── list_revisions ────────────────────────────────────────────────


class TestListRevisions:
    def test_list_revisions_basic(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {
            "id": "file_1",
            "name": "test.txt",
            "mimeType": "text/plain",
        }
        mock_service.revisions().list().execute.return_value = {
            "revisions": [
                {
                    "id": "rev_1",
                    "modifiedTime": "2024-01-01T00:00:00Z",
                    "lastModifyingUser": {
                        "displayName": "Test User",
                        "emailAddress": "test@example.com",
                    },
                    "size": "1024",
                },
                {
                    "id": "rev_2",
                    "modifiedTime": "2024-06-01T00:00:00Z",
                    "keepForever": True,
                },
            ]
        }

        result = drive_client.list_revisions(file_id="file_1")

        assert result["file_id"] == "file_1"
        assert result["name"] == "test.txt"
        assert len(result["revisions"]) == 2
        assert result["revisions"][0]["revision_id"] == "rev_1"
        assert result["revisions"][0]["modified_by"]["display_name"] == "Test User"
        assert "size" in result["revisions"][0]
        assert result["revisions"][1].get("keep_forever") is True

    def test_list_revisions_with_pagination(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {
            "id": "file_1",
            "name": "test.txt",
            "mimeType": "text/plain",
        }
        mock_service.revisions().list().execute.return_value = {
            "revisions": [{"id": "rev_1", "modifiedTime": "2024-01-01T00:00:00Z"}],
            "nextPageToken": "rev_page_2",
        }

        result = drive_client.list_revisions(file_id="file_1")

        assert result["next_page_token"] == "rev_page_2"

    def test_list_revisions_http_error(self, drive_client, mock_service):
        mock_service.files().get().execute.side_effect = _make_http_error(404)

        with pytest.raises(DriveApiError):
            drive_client.list_revisions(file_id="nonexistent")


# ── get_revision ──────────────────────────────────────────────────


class TestGetRevision:
    def test_get_revision_text_file(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {
            "id": "file_1",
            "name": "test.txt",
            "mimeType": "text/plain",
        }
        revision_content = "Old version content"

        with patch(
            "google_drive_mcp.client.MediaIoBaseDownload"
        ) as mock_dl_cls:
            mock_dl = MagicMock()
            mock_dl.next_chunk.return_value = (None, True)
            mock_dl_cls.return_value = mock_dl

            def side_effect(buffer, request):
                buffer.write(revision_content.encode("utf-8"))
                return mock_dl

            mock_dl_cls.side_effect = side_effect

            result = drive_client.get_revision(file_id="file_1", revision_id="rev_1")

        assert result["file_id"] == "file_1"
        assert result["revision_id"] == "rev_1"
        assert result["content"] == revision_content
        assert result["encoding"] == "text"

    def test_get_revision_binary_file(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {
            "id": "file_1",
            "name": "image.png",
            "mimeType": "image/png",
        }
        raw_bytes = b"\x89PNG\r\n"

        with patch(
            "google_drive_mcp.client.MediaIoBaseDownload"
        ) as mock_dl_cls:
            mock_dl = MagicMock()
            mock_dl.next_chunk.return_value = (None, True)
            mock_dl_cls.return_value = mock_dl

            def side_effect(buffer, request):
                buffer.write(raw_bytes)
                return mock_dl

            mock_dl_cls.side_effect = side_effect

            result = drive_client.get_revision(file_id="file_1", revision_id="rev_1")

        assert result["encoding"] == "base64"

    def test_get_revision_google_workspace_file(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {
            "id": "doc_1",
            "name": "My Doc",
            "mimeType": "application/vnd.google-apps.document",
        }
        doc_content = "Document revision content"

        with patch(
            "google_drive_mcp.client.MediaIoBaseDownload"
        ) as mock_dl_cls:
            mock_dl = MagicMock()
            mock_dl.next_chunk.return_value = (None, True)
            mock_dl_cls.return_value = mock_dl

            def side_effect(buffer, request):
                buffer.write(doc_content.encode("utf-8"))
                return mock_dl

            mock_dl_cls.side_effect = side_effect

            result = drive_client.get_revision(file_id="doc_1", revision_id="rev_1")

        assert result["content"] == doc_content
        assert result["encoding"] == "text"
        assert "warning" in result
        assert "binary format" in result["warning"]

    def test_get_revision_workspace_no_export(self, drive_client, mock_service):
        mock_service.files().get().execute.return_value = {
            "id": "form_1",
            "name": "My Form",
            "mimeType": "application/vnd.google-apps.form",
        }

        with pytest.raises(DriveApiError) as exc_info:
            drive_client.get_revision(file_id="form_1", revision_id="rev_1")
        assert "Cannot export" in exc_info.value.message

    def test_get_revision_http_error(self, drive_client, mock_service):
        mock_service.files().get().execute.side_effect = _make_http_error(404)

        with pytest.raises(DriveApiError):
            drive_client.get_revision(file_id="nonexistent", revision_id="rev_1")


# ── list_shared_drives ───────────────────────────────────────────


class TestListSharedDrives:
    def test_list_shared_drives_basic(self, drive_client, mock_service):
        mock_service.drives().list().execute.return_value = {
            "drives": [
                {"id": "d1", "name": "Team Drive", "createdTime": "2024-01-01T00:00:00Z"},
            ]
        }

        result = drive_client.list_shared_drives()

        assert len(result["drives"]) == 1
        assert result["drives"][0]["drive_id"] == "d1"
        assert result["drives"][0]["name"] == "Team Drive"
        assert result["drives"][0]["created_time"] == "2024-01-01T00:00:00Z"

    def test_list_shared_drives_with_pagination(self, drive_client, mock_service):
        mock_service.drives().list().execute.return_value = {
            "drives": [],
            "nextPageToken": "page2",
        }

        result = drive_client.list_shared_drives(page_size=10, page_token="page1")

        assert result["next_page_token"] == "page2"

    def test_list_shared_drives_empty(self, drive_client, mock_service):
        mock_service.drives().list().execute.return_value = {"drives": []}

        result = drive_client.list_shared_drives()

        assert result["drives"] == []

    def test_list_shared_drives_http_error(self, drive_client, mock_service):
        mock_service.drives().list().execute.side_effect = _make_http_error(403)

        with pytest.raises(DriveApiError) as exc_info:
            drive_client.list_shared_drives()
        assert exc_info.value.status_code == 403


# ── get_shared_drive ─────────────────────────────────────────────


class TestGetSharedDrive:
    def test_get_shared_drive_basic(self, drive_client, mock_service):
        mock_service.drives().get().execute.return_value = {
            "id": "d1",
            "name": "Team Drive",
            "createdTime": "2024-01-01T00:00:00Z",
        }

        result = drive_client.get_shared_drive(drive_id="d1")

        assert result["drive_id"] == "d1"
        assert result["name"] == "Team Drive"
        assert result["created_time"] == "2024-01-01T00:00:00Z"

    def test_get_shared_drive_http_error(self, drive_client, mock_service):
        mock_service.drives().get().execute.side_effect = _make_http_error(404)

        with pytest.raises(DriveApiError) as exc_info:
            drive_client.get_shared_drive(drive_id="bad_id")
        assert exc_info.value.status_code == 404
