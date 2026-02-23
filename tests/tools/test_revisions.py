"""Tests for revision tools."""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from google_drive_mcp.exceptions import DriveApiError


@pytest.fixture()
def mock_drive():
    with patch("google_drive_mcp.tools.revisions.drive") as mock:
        yield mock


@pytest.mark.asyncio
class TestListRevisionsTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.revisions import list_revisions

        mock_drive.list_revisions.return_value = {
            "file_id": "f1",
            "revisions": [{"revision_id": "r1"}],
        }
        result = json.loads(await list_revisions(file_id="f1"))
        assert len(result["revisions"]) == 1

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.revisions import list_revisions

        mock_drive.list_revisions.side_effect = DriveApiError("err", status_code=404)
        with pytest.raises(DriveApiError):
            await list_revisions(file_id="f1")


@pytest.mark.asyncio
class TestGetRevisionTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.revisions import get_revision

        mock_drive.get_revision.return_value = {
            "file_id": "f1",
            "revision_id": "rev1",
            "content": "old",
        }
        result = json.loads(await get_revision(file_id="f1", revision_id="rev1"))
        assert result["content"] == "old"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.revisions import get_revision

        mock_drive.get_revision.side_effect = DriveApiError("err", status_code=404)
        with pytest.raises(DriveApiError):
            await get_revision(file_id="f1", revision_id="rev1")
