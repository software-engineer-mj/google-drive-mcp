"""Revisions tools for Google Drive."""

from __future__ import annotations

import asyncio
import json
from typing import Annotated

from pydantic import Field

from google_drive_mcp import mcp
from google_drive_mcp.client import drive


@mcp.tool()
async def list_revisions(
    file_id: Annotated[str, Field(description="The ID of the file to list revisions for.")],
    page_size: Annotated[int, Field(description="Maximum number of revisions to return (1-100).", ge=1, le=100)] = 20,
    page_token: Annotated[str | None, Field(description="Token for the next page of results.")] = None,
) -> str:
    """List the revision history (versions) of a file. Shows who modified it and when."""
    return json.dumps(await asyncio.to_thread(drive.list_revisions, file_id=file_id, page_size=page_size, page_token=page_token), indent=2, ensure_ascii=False)


@mcp.tool()
async def get_revision(
    file_id: Annotated[str, Field(description="The ID of the file.")],
    revision_id: Annotated[str, Field(description="The ID of the revision to retrieve.")],
) -> str:
    """Download the content of a specific file revision (version)."""
    return json.dumps(await asyncio.to_thread(drive.get_revision, file_id=file_id, revision_id=revision_id), indent=2, ensure_ascii=False)
