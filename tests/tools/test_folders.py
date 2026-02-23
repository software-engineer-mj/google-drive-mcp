"""Tests for folder management tools."""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from google_drive_mcp.exceptions import DriveApiError


@pytest.fixture()
def mock_drive():
    with patch("google_drive_mcp.tools.folders.drive") as mock:
        yield mock


@pytest.mark.asyncio
class TestCreateFolderTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.folders import create_folder

        mock_drive.create_folder.return_value = {"folder_id": "fld1", "name": "New"}
        result = json.loads(await create_folder(name="New"))
        assert result["folder_id"] == "fld1"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.folders import create_folder

        mock_drive.create_folder.side_effect = DriveApiError("err", status_code=403)
        with pytest.raises(DriveApiError):
            await create_folder(name="New")
