"""Tests for file management tools."""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from google_drive_mcp.exceptions import DriveApiError


@pytest.fixture()
def mock_drive():
    with patch("google_drive_mcp.tools.files.drive") as mock:
        yield mock


@pytest.mark.asyncio
class TestListFilesTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.files import list_files

        mock_drive.list_files.return_value = {"files": [{"id": "f1"}]}
        result = json.loads(await list_files())
        assert result["files"][0]["id"] == "f1"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.files import list_files

        mock_drive.list_files.side_effect = DriveApiError("denied", status_code=403)
        with pytest.raises(DriveApiError):
            await list_files()

    async def test_unexpected_error(self, mock_drive):
        from google_drive_mcp.tools.files import list_files

        mock_drive.list_files.side_effect = RuntimeError("boom")
        with pytest.raises(RuntimeError):
            await list_files()


@pytest.mark.asyncio
class TestSearchFilesTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.files import search_files

        mock_drive.search_files.return_value = {"files": []}
        result = json.loads(await search_files(query="name = 'test'"))
        assert result["files"] == []

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.files import search_files

        mock_drive.search_files.side_effect = DriveApiError("err", status_code=400)
        with pytest.raises(DriveApiError):
            await search_files(query="bad")


@pytest.mark.asyncio
class TestSearchFileContentTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.files import search_file_content

        mock_drive.search_file_content.return_value = {
            "files": [{"id": "f1", "name": "notes.txt"}]
        }
        result = json.loads(await search_file_content(text="meeting notes"))
        assert len(result["files"]) == 1
        assert result["files"][0]["id"] == "f1"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.files import search_file_content

        mock_drive.search_file_content.side_effect = DriveApiError("err", status_code=500)
        with pytest.raises(DriveApiError):
            await search_file_content(text="test")


@pytest.mark.asyncio
class TestReadFileTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.files import read_file

        mock_drive.read_file.return_value = {"file_id": "f1", "content": "hello"}
        result = json.loads(await read_file(file_id="f1"))
        assert result["content"] == "hello"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.files import read_file

        mock_drive.read_file.side_effect = DriveApiError("not found", status_code=404)
        with pytest.raises(DriveApiError):
            await read_file(file_id="bad")


@pytest.mark.asyncio
class TestUploadFileTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.files import upload_file

        mock_drive.upload_file.return_value = {"file_id": "new", "name": "test.txt"}
        result = json.loads(await upload_file(name="test.txt", content="data"))
        assert result["file_id"] == "new"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.files import upload_file

        mock_drive.upload_file.side_effect = DriveApiError("err", status_code=500)
        with pytest.raises(DriveApiError):
            await upload_file(name="test.txt", content="data")


@pytest.mark.asyncio
class TestUpdateFileContentTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.files import update_file_content

        mock_drive.update_file_content.return_value = {"file_id": "f1", "name": "test.txt"}
        result = json.loads(await update_file_content(file_id="f1", content="new"))
        assert result["file_id"] == "f1"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.files import update_file_content

        mock_drive.update_file_content.side_effect = DriveApiError("err", status_code=403)
        with pytest.raises(DriveApiError):
            await update_file_content(file_id="f1", content="new")


@pytest.mark.asyncio
class TestAppendToFileTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.files import append_to_file

        mock_drive.append_to_file.return_value = {
            "file_id": "f1",
            "name": "test.txt",
            "modified_time": "2024-06-15T12:00:00Z",
        }
        result = json.loads(await append_to_file(file_id="f1", content="\nnew line"))
        assert result["file_id"] == "f1"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.files import append_to_file

        mock_drive.append_to_file.side_effect = DriveApiError("not text", status_code=400)
        with pytest.raises(DriveApiError):
            await append_to_file(file_id="f1", content="data")


@pytest.mark.asyncio
class TestExportFileTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.files import export_file

        mock_drive.export_file.return_value = {
            "file_id": "f1",
            "export_format": "pdf",
            "content": "base64data",
        }
        result = json.loads(await export_file(file_id="f1", export_format="pdf"))
        assert result["export_format"] == "pdf"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.files import export_file

        mock_drive.export_file.side_effect = DriveApiError("err", status_code=404)
        with pytest.raises(DriveApiError):
            await export_file(file_id="f1", export_format="pdf")


@pytest.mark.asyncio
class TestCreateGoogleDocTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.files import create_google_doc

        mock_drive.create_google_doc.return_value = {"file_id": "doc1", "name": "New Doc"}
        result = json.loads(await create_google_doc(name="New Doc"))
        assert result["file_id"] == "doc1"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.files import create_google_doc

        mock_drive.create_google_doc.side_effect = DriveApiError("invalid", status_code=400)
        with pytest.raises(DriveApiError):
            await create_google_doc(name="New Doc", doc_type="bad")


@pytest.mark.asyncio
class TestUploadBinaryFileTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.files import upload_binary_file

        mock_drive.upload_binary_file.return_value = {
            "file_id": "bin1",
            "name": "image.png",
            "mime_type": "image/png",
            "size_bytes": 1024,
            "web_view_link": "https://drive.google.com/file/d/bin1/view",
        }
        result = json.loads(
            await upload_binary_file(name="image.png", content_base64="aGVsbG8=", mime_type="image/png")
        )
        assert result["file_id"] == "bin1"
        assert result["mime_type"] == "image/png"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.files import upload_binary_file

        mock_drive.upload_binary_file.side_effect = DriveApiError("Invalid base64", status_code=400)
        with pytest.raises(DriveApiError):
            await upload_binary_file(name="bad.bin", content_base64="!!!", mime_type="application/octet-stream")
