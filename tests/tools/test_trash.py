"""Tests for trash management tools."""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from google_drive_mcp.exceptions import DriveApiError


@pytest.fixture()
def mock_drive():
    with patch("google_drive_mcp.tools.trash.drive") as mock:
        yield mock


@pytest.mark.asyncio
class TestTrashFileTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.trash import trash_file

        mock_drive.trash_file.return_value = {"status": "trashed", "file_id": "f1"}
        result = json.loads(await trash_file(file_id="f1"))
        assert result["status"] == "trashed"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.trash import trash_file

        mock_drive.trash_file.side_effect = DriveApiError("err", status_code=404)
        with pytest.raises(DriveApiError):
            await trash_file(file_id="f1")


@pytest.mark.asyncio
class TestRestoreFileTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.trash import restore_file

        mock_drive.restore_file.return_value = {"status": "restored", "file_id": "f1"}
        result = json.loads(await restore_file(file_id="f1"))
        assert result["status"] == "restored"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.trash import restore_file

        mock_drive.restore_file.side_effect = DriveApiError("err", status_code=404)
        with pytest.raises(DriveApiError):
            await restore_file(file_id="f1")


@pytest.mark.asyncio
class TestListTrashTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.trash import list_trash

        mock_drive.list_trash.return_value = {"files": []}
        result = json.loads(await list_trash())
        assert result["files"] == []

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.trash import list_trash

        mock_drive.list_trash.side_effect = DriveApiError("err", status_code=500)
        with pytest.raises(DriveApiError):
            await list_trash()
