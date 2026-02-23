"""OAuth 2.0 authentication for Google Drive API."""

from __future__ import annotations

import logging
import os

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/drive"]
DEFAULT_CREDENTIALS_PATH = "credentials.json"
DEFAULT_TOKEN_PATH = "token.json"


def get_credentials():
    """Get valid OAuth 2.0 credentials, running the auth flow if needed.

    Uses environment variables:
        GOOGLE_DRIVE_CREDENTIALS_PATH: path to OAuth 2.0 credentials JSON
        GOOGLE_DRIVE_TOKEN_PATH: path for token storage (default: token.json)

    Returns:
        Valid Google OAuth 2.0 credentials.

    Raises:
        FileNotFoundError: If credentials file is not found.
    """
    return _get_oauth_credentials()


def _get_oauth_credentials():
    """Get valid OAuth 2.0 credentials, running the auth flow if needed."""
    credentials_path = os.environ.get("GOOGLE_DRIVE_CREDENTIALS_PATH", DEFAULT_CREDENTIALS_PATH)
    token_path = os.environ.get("GOOGLE_DRIVE_TOKEN_PATH", DEFAULT_TOKEN_PATH)

    creds = None

    # Load existing token if available
    if os.path.exists(token_path):
        try:
            creds = Credentials.from_authorized_user_file(token_path, SCOPES)
        except Exception:
            logger.warning("Failed to load token.json, will re-authenticate.")
            creds = None

    # Refresh or run new auth flow
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except RefreshError:
                logger.warning("Token refresh failed, running new auth flow.")
                creds = _run_auth_flow(credentials_path)
        else:
            creds = _run_auth_flow(credentials_path)

        # Save token for future use with restricted permissions (0o600)
        fd = os.open(token_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(creds.to_json())
        logger.info("Credentials saved to %s", token_path)

    return creds


def _run_auth_flow(credentials_path: str) -> Credentials:
    """Run the OAuth 2.0 installed app flow."""
    if not os.path.exists(credentials_path):
        raise FileNotFoundError(
            f"credentials.json not found at '{credentials_path}'. "
            "Download it from Google Cloud Console > APIs & Services > Credentials. "
            "Set GOOGLE_DRIVE_CREDENTIALS_PATH to specify a custom path."
        )

    flow = InstalledAppFlow.from_client_secrets_file(credentials_path, SCOPES)
    creds = flow.run_local_server(port=0)
    return creds


def build_drive_service():
    """Build and return an authenticated Google Drive API v3 service."""
    creds = get_credentials()
    return build("drive", "v3", credentials=creds)
