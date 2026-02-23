"""File sharing tools for Google Drive."""

from __future__ import annotations

import asyncio
import json
from typing import Annotated

from pydantic import Field

from google_drive_mcp import mcp
from google_drive_mcp.client import drive


@mcp.tool()
async def share_file(
    file_id: Annotated[str, Field(description="The ID of the file to share.")],
    email: Annotated[str, Field(description="Email address of the person to share with.")],
    role: Annotated[str, Field(description="Permission role: 'reader', 'writer', 'commenter', or 'owner'.")] = "reader",
) -> str:
    """Share a file with another user by email address."""
    return json.dumps(await asyncio.to_thread(drive.share_file, file_id=file_id, email=email, role=role), indent=2, ensure_ascii=False)


@mcp.tool()
async def list_permissions(
    file_id: Annotated[str, Field(description="The ID of the file to list permissions for.")],
) -> str:
    """List all permissions (who has access) for a file in Google Drive."""
    return json.dumps(await asyncio.to_thread(drive.list_permissions, file_id=file_id), indent=2, ensure_ascii=False)


@mcp.tool()
async def remove_permission(
    file_id: Annotated[str, Field(description="The ID of the file.")],
    permission_id: Annotated[str, Field(description="The ID of the permission to remove.")],
) -> str:
    """Remove a specific permission from a file, revoking access for that user."""
    return json.dumps(await asyncio.to_thread(drive.remove_permission, file_id=file_id, permission_id=permission_id), indent=2, ensure_ascii=False)


@mcp.tool()
async def create_share_link(
    file_id: Annotated[str, Field(description="The ID of the file to create a share link for.")],
    role: Annotated[str, Field(description="Permission for anyone with the link: 'reader', 'writer', or 'commenter'.")] = "reader",
) -> str:
    """Create a shareable link so anyone with the link can access the file."""
    return json.dumps(await asyncio.to_thread(drive.create_share_link, file_id=file_id, role=role), indent=2, ensure_ascii=False)


@mcp.tool()
async def update_permission(
    file_id: Annotated[str, Field(description="The ID of the file.")],
    permission_id: Annotated[str, Field(description="The ID of the permission to update.")],
    role: Annotated[str, Field(description="New role: 'reader', 'writer', 'commenter', or 'owner'.")],
) -> str:
    """Update an existing permission's role on a file."""
    return json.dumps(await asyncio.to_thread(drive.update_permission, file_id=file_id, permission_id=permission_id, role=role), indent=2, ensure_ascii=False)
