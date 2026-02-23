"""Input validation utilities for Google Drive MCP tools."""

from google_drive_mcp.exceptions import DriveApiError

VALID_SHARE_ROLES = {"reader", "writer", "commenter", "owner"}
VALID_LINK_ROLES = {"reader", "writer", "commenter"}


def validate_enum(value: str, allowed: set[str], param_name: str) -> str:
    """Validate that value is in the allowed set. Raises DriveApiError if invalid."""
    if value not in allowed:
        raise DriveApiError(
            f"Invalid {param_name}: '{value}'. Must be one of: {', '.join(sorted(allowed))}"
        )
    return value
