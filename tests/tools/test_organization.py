"""Tests for file organization tools."""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from google_drive_mcp.exceptions import DriveApiError


@pytest.fixture()
def mock_drive():
    with patch("google_drive_mcp.tools.organization.drive") as mock:
        yield mock


@pytest.mark.asyncio
class TestMoveFileTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.organization import move_file

        mock_drive.move_file.return_value = {"file_id": "f1", "parents": ["fld2"]}
        result = json.loads(await move_file(file_id="f1", new_parent_id="fld2"))
        assert result["file_id"] == "f1"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.organization import move_file

        mock_drive.move_file.side_effect = DriveApiError("err", status_code=404)
        with pytest.raises(DriveApiError):
            await move_file(file_id="f1", new_parent_id="fld2")


@pytest.mark.asyncio
class TestCopyFileTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.organization import copy_file

        mock_drive.copy_file.return_value = {"file_id": "copy1", "name": "Copy"}
        result = json.loads(await copy_file(file_id="f1"))
        assert result["file_id"] == "copy1"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.organization import copy_file

        mock_drive.copy_file.side_effect = DriveApiError("err", status_code=404)
        with pytest.raises(DriveApiError):
            await copy_file(file_id="f1")
