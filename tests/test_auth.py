"""Tests for google_drive_mcp.auth module."""

from __future__ import annotations

import os
from unittest.mock import MagicMock, mock_open, patch

import pytest

from google_drive_mcp.auth import (
    DEFAULT_CREDENTIALS_PATH,
    DEFAULT_TOKEN_PATH,
    SCOPES,
    _run_auth_flow,
    build_drive_service,
    get_credentials,
)


def _patch_token_write():
    """Return patches for the secure token write (os.open + os.fdopen)."""
    return (
        patch("google_drive_mcp.auth.os.open", return_value=99),
        patch("google_drive_mcp.auth.os.fdopen", new_callable=mock_open),
    )


# ── get_credentials ───────────────────────────────────────────────


class TestGetCredentials:
    @patch("google_drive_mcp.auth.os.path.exists")
    @patch("google_drive_mcp.auth.Credentials.from_authorized_user_file")
    def test_loads_existing_valid_token(self, mock_from_file, mock_exists):
        mock_exists.return_value = True
        mock_creds = MagicMock()
        mock_creds.valid = True
        mock_from_file.return_value = mock_creds

        result = get_credentials()

        assert result is mock_creds
        mock_from_file.assert_called_once_with(DEFAULT_TOKEN_PATH, SCOPES)

    @patch("google_drive_mcp.auth.os.path.exists")
    @patch("google_drive_mcp.auth.Credentials.from_authorized_user_file")
    @patch("google_drive_mcp.auth.Request")
    def test_refreshes_expired_token(self, mock_request, mock_from_file, mock_exists):
        p_open, p_fdopen = _patch_token_write()
        with p_open, p_fdopen:
            mock_exists.return_value = True
            mock_creds = MagicMock()
            mock_creds.valid = False
            mock_creds.expired = True
            mock_creds.refresh_token = "refresh_token_value"
            mock_creds.to_json.return_value = '{"token": "new"}'
            mock_from_file.return_value = mock_creds

            result = get_credentials()

            assert result is mock_creds
            mock_creds.refresh.assert_called_once()

    @patch("google_drive_mcp.auth.os.path.exists")
    @patch("google_drive_mcp.auth.Credentials.from_authorized_user_file")
    @patch("google_drive_mcp.auth._run_auth_flow")
    def test_refresh_failure_triggers_new_flow(
        self, mock_auth_flow, mock_from_file, mock_exists
    ):
        from google.auth.exceptions import RefreshError

        p_open, p_fdopen = _patch_token_write()
        with p_open, p_fdopen:
            mock_exists.return_value = True
            mock_creds = MagicMock()
            mock_creds.valid = False
            mock_creds.expired = True
            mock_creds.refresh_token = "old_refresh"
            mock_creds.refresh.side_effect = RefreshError("token expired")
            mock_from_file.return_value = mock_creds

            new_creds = MagicMock()
            new_creds.to_json.return_value = '{"token": "brand_new"}'
            mock_auth_flow.return_value = new_creds

            result = get_credentials()

            assert result is new_creds
            mock_auth_flow.assert_called_once()

    @patch("google_drive_mcp.auth.os.path.exists")
    @patch("google_drive_mcp.auth._run_auth_flow")
    def test_no_token_file_runs_auth_flow(self, mock_auth_flow, mock_exists):
        p_open, p_fdopen = _patch_token_write()
        with p_open, p_fdopen:
            mock_exists.return_value = False

            new_creds = MagicMock()
            new_creds.to_json.return_value = '{"token": "new"}'
            mock_auth_flow.return_value = new_creds

            result = get_credentials()

            assert result is new_creds
            mock_auth_flow.assert_called_once()

    @patch("google_drive_mcp.auth.os.path.exists")
    @patch("google_drive_mcp.auth.Credentials.from_authorized_user_file")
    @patch("google_drive_mcp.auth._run_auth_flow")
    def test_invalid_token_file_runs_auth_flow(
        self, mock_auth_flow, mock_from_file, mock_exists
    ):
        p_open, p_fdopen = _patch_token_write()
        with p_open, p_fdopen:
            mock_exists.return_value = True
            mock_from_file.side_effect = Exception("corrupt token")

            new_creds = MagicMock()
            new_creds.to_json.return_value = '{"token": "new"}'
            mock_auth_flow.return_value = new_creds

            result = get_credentials()

            assert result is new_creds

    @patch.dict("os.environ", {
        "GOOGLE_DRIVE_CREDENTIALS_PATH": "/custom/creds.json",
        "GOOGLE_DRIVE_TOKEN_PATH": "/custom/token.json",
    })
    @patch("google_drive_mcp.auth.os.path.exists")
    @patch("google_drive_mcp.auth._run_auth_flow")
    def test_uses_env_var_paths(self, mock_auth_flow, mock_exists):
        p_open, p_fdopen = _patch_token_write()
        with p_open, p_fdopen:
            mock_exists.return_value = False
            new_creds = MagicMock()
            new_creds.to_json.return_value = '{"token": "new"}'
            mock_auth_flow.return_value = new_creds

            get_credentials()

            mock_auth_flow.assert_called_once_with("/custom/creds.json")

    @patch("google_drive_mcp.auth.os.path.exists")
    @patch("google_drive_mcp.auth._run_auth_flow")
    def test_saves_token_with_600_permissions(self, mock_auth_flow, mock_exists):
        p_open, p_fdopen = _patch_token_write()
        with p_open as mock_os_open, p_fdopen as mock_os_fdopen:
            mock_exists.return_value = False
            new_creds = MagicMock()
            new_creds.to_json.return_value = '{"token": "saved"}'
            mock_auth_flow.return_value = new_creds

            get_credentials()

            mock_os_open.assert_called_once_with(
                DEFAULT_TOKEN_PATH,
                os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
                0o600,
            )
            mock_os_fdopen.assert_called_once_with(99, "w")
            mock_os_fdopen().write.assert_called_once_with('{"token": "saved"}')


# ── _run_auth_flow ────────────────────────────────────────────────


class TestRunAuthFlow:
    @patch("google_drive_mcp.auth.os.path.exists", return_value=False)
    def test_raises_if_credentials_missing(self, mock_exists):
        with pytest.raises(FileNotFoundError) as exc_info:
            _run_auth_flow("nonexistent/credentials.json")
        assert "credentials.json not found" in str(exc_info.value)

    @patch("google_drive_mcp.auth.os.path.exists", return_value=True)
    @patch("google_drive_mcp.auth.InstalledAppFlow.from_client_secrets_file")
    def test_runs_local_server_flow(self, mock_flow_cls, mock_exists):
        mock_flow = MagicMock()
        mock_creds = MagicMock()
        mock_flow.run_local_server.return_value = mock_creds
        mock_flow_cls.return_value = mock_flow

        result = _run_auth_flow("credentials.json")

        assert result is mock_creds
        mock_flow_cls.assert_called_once_with("credentials.json", SCOPES)
        mock_flow.run_local_server.assert_called_once_with(port=0)


# ── build_drive_service ───────────────────────────────────────────


class TestBuildDriveService:
    @patch("google_drive_mcp.auth.get_credentials")
    @patch("google_drive_mcp.auth.build")
    def test_builds_drive_v3_service(self, mock_build, mock_get_creds):
        mock_creds = MagicMock()
        mock_get_creds.return_value = mock_creds
        mock_service = MagicMock()
        mock_build.return_value = mock_service

        result = build_drive_service()

        assert result is mock_service
        mock_build.assert_called_once_with("drive", "v3", credentials=mock_creds)
