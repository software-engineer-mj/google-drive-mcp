"""Tests for file sharing tools."""

from __future__ import annotations

import json
from unittest.mock import patch

import pytest

from google_drive_mcp.exceptions import DriveApiError


@pytest.fixture()
def mock_drive():
    with patch("google_drive_mcp.tools.sharing.drive") as mock:
        yield mock


@pytest.mark.asyncio
class TestShareFileTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.sharing import share_file

        mock_drive.share_file.return_value = {
            "permission_id": "p1",
            "role": "reader",
            "email": "a@b.com",
        }
        result = json.loads(await share_file(file_id="f1", email="a@b.com"))
        assert result["permission_id"] == "p1"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.sharing import share_file

        mock_drive.share_file.side_effect = DriveApiError("err", status_code=403)
        with pytest.raises(DriveApiError):
            await share_file(file_id="f1", email="a@b.com")


@pytest.mark.asyncio
class TestListPermissionsTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.sharing import list_permissions

        mock_drive.list_permissions.return_value = {"permissions": [{"id": "p1"}]}
        result = json.loads(await list_permissions(file_id="f1"))
        assert len(result["permissions"]) == 1

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.sharing import list_permissions

        mock_drive.list_permissions.side_effect = DriveApiError("err", status_code=404)
        with pytest.raises(DriveApiError):
            await list_permissions(file_id="f1")


@pytest.mark.asyncio
class TestRemovePermissionTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.sharing import remove_permission

        mock_drive.remove_permission.return_value = {"status": "removed"}
        result = json.loads(await remove_permission(file_id="f1", permission_id="p1"))
        assert result["status"] == "removed"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.sharing import remove_permission

        mock_drive.remove_permission.side_effect = DriveApiError("err", status_code=404)
        with pytest.raises(DriveApiError):
            await remove_permission(file_id="f1", permission_id="p1")


@pytest.mark.asyncio
class TestCreateShareLinkTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.sharing import create_share_link

        mock_drive.create_share_link.return_value = {
            "file_id": "f1",
            "access": "anyone_with_link",
        }
        result = json.loads(await create_share_link(file_id="f1"))
        assert result["access"] == "anyone_with_link"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.sharing import create_share_link

        mock_drive.create_share_link.side_effect = DriveApiError("err", status_code=403)
        with pytest.raises(DriveApiError):
            await create_share_link(file_id="f1")


@pytest.mark.asyncio
class TestUpdatePermissionTool:
    async def test_success(self, mock_drive):
        from google_drive_mcp.tools.sharing import update_permission

        mock_drive.update_permission.return_value = {
            "permission_id": "p1",
            "role": "writer",
            "email": "a@b.com",
        }
        result = json.loads(await update_permission(file_id="f1", permission_id="p1", role="writer"))
        assert result["role"] == "writer"

    async def test_drive_api_error(self, mock_drive):
        from google_drive_mcp.tools.sharing import update_permission

        mock_drive.update_permission.side_effect = DriveApiError("err", status_code=404)
        with pytest.raises(DriveApiError):
            await update_permission(file_id="f1", permission_id="bad", role="reader")
