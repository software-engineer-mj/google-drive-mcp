"""Tests for shared drives management tools."""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from google_drive_mcp.exceptions import DriveApiError


@pytest.fixture()
def mock_drive():
    with patch("google_drive_mcp.tools.drives.drive") as mock:
        yield mock


@pytest.mark.asyncio
class TestListSharedDrivesTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.drives import list_shared_drives

        mock_drive.list_shared_drives.return_value = {
            "drives": [{"drive_id": "d1", "name": "Team Drive"}]
        }
        result = json.loads(await list_shared_drives())
        assert len(result["drives"]) == 1
        assert result["drives"][0]["drive_id"] == "d1"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.drives import list_shared_drives

        mock_drive.list_shared_drives.side_effect = DriveApiError("err", status_code=403)
        with pytest.raises(DriveApiError):
            await list_shared_drives()


@pytest.mark.asyncio
class TestGetSharedDriveTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.drives import get_shared_drive

        mock_drive.get_shared_drive.return_value = {
            "drive_id": "d1",
            "name": "Team Drive",
        }
        result = json.loads(await get_shared_drive(drive_id="d1"))
        assert result["drive_id"] == "d1"
        assert result["name"] == "Team Drive"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.drives import get_shared_drive

        mock_drive.get_shared_drive.side_effect = DriveApiError("not found", status_code=404)
        with pytest.raises(DriveApiError):
            await get_shared_drive(drive_id="bad_id")
