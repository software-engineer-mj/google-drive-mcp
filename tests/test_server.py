"""Tests for google_drive_mcp entry point."""

from __future__ import annotations

from unittest.mock import patch


class TestMain:
    @patch("google_drive_mcp.__main__.mcp")
    def test_main_runs_stdio_transport(self, mock_mcp):
        from google_drive_mcp.__main__ import main

        main()

        mock_mcp.run.assert_called_once_with(transport="stdio")
