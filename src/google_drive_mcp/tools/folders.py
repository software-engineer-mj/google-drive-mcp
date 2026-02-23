"""Folder management tools for Google Drive."""

from __future__ import annotations

import asyncio
import json
from typing import Annotated

from pydantic import Field

from google_drive_mcp import mcp
from google_drive_mcp.client import drive


@mcp.tool()
async def create_folder(
    name: Annotated[str, Field(description="Name of the new folder.")],
    parent_id: Annotated[str | None, Field(description="ID of the parent folder. If not provided, creates in root.")] = None,
) -> str:
    """Create a new folder in Google Drive."""
    return json.dumps(await asyncio.to_thread(drive.create_folder, name=name, parent_id=parent_id), indent=2, ensure_ascii=False)
