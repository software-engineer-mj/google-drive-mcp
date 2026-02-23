"""Tests for metadata tools."""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from google_drive_mcp.exceptions import DriveApiError


@pytest.fixture()
def mock_drive():
    with patch("google_drive_mcp.tools.metadata.drive") as mock:
        yield mock


@pytest.mark.asyncio
class TestGetFileInfoTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.metadata import get_file_info

        mock_drive.get_file_info.return_value = {"id": "f1", "name": "test.txt"}
        result = json.loads(await get_file_info(file_id="f1"))
        assert result["id"] == "f1"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.metadata import get_file_info

        mock_drive.get_file_info.side_effect = DriveApiError("err", status_code=404)
        with pytest.raises(DriveApiError):
            await get_file_info(file_id="f1")


@pytest.mark.asyncio
class TestUpdateMetadataTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.metadata import update_metadata

        mock_drive.update_metadata.return_value = {"file_id": "f1", "name": "new.txt"}
        result = json.loads(await update_metadata(file_id="f1", name="new.txt"))
        assert result["name"] == "new.txt"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.metadata import update_metadata

        mock_drive.update_metadata.side_effect = DriveApiError("err", status_code=400)
        with pytest.raises(DriveApiError):
            await update_metadata(file_id="f1")
