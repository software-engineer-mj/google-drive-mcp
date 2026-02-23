"""File management tools for Google Drive."""

from __future__ import annotations

import asyncio
import json
from typing import Annotated

from pydantic import Field

from google_drive_mcp import mcp
from google_drive_mcp.client import drive


@mcp.tool()
async def list_files(
    folder_id: Annotated[str | None, Field(description="ID of the folder to list files from. If not provided, lists from root.")] = None,
    page_size: Annotated[int, Field(description="Maximum number of files to return (1-100).", ge=1, le=100)] = 20,
    order_by: Annotated[str, Field(description="Sort order. Options: 'name', 'modifiedTime', 'createdTime'. Append ' desc' for descending.")] = "modifiedTime desc",
    page_token: Annotated[str | None, Field(description="Token for the next page of results.")] = None,
    corpora: Annotated[str | None, Field(description="Source of files: 'user' (default), 'drive' (specific shared drive), or 'allDrives'.")] = None,
    drive_id: Annotated[str | None, Field(description="ID of the shared drive when corpora='drive'.")] = None,
) -> str:
    """List files in Google Drive, optionally within a specific folder."""
    return json.dumps(await asyncio.to_thread(drive.list_files, folder_id=folder_id, page_size=page_size, order_by=order_by, page_token=page_token, corpora=corpora, drive_id=drive_id), indent=2, ensure_ascii=False)


@mcp.tool()
async def search_files(
    query: Annotated[str, Field(description="Google Drive search query. Examples: \"name contains 'report'\", \"mimeType = 'application/pdf'\".")],
    page_size: Annotated[int, Field(description="Maximum number of results to return (1-100).", ge=1, le=100)] = 20,
    page_token: Annotated[str | None, Field(description="Token for the next page of results.")] = None,
    corpora: Annotated[str | None, Field(description="Source of files: 'user' (default), 'drive', or 'allDrives'.")] = None,
    drive_id: Annotated[str | None, Field(description="ID of the shared drive when corpora='drive'.")] = None,
) -> str:
    """Search for files in Google Drive using query syntax."""
    return json.dumps(await asyncio.to_thread(drive.search_files, query=query, page_size=page_size, page_token=page_token, corpora=corpora, drive_id=drive_id), indent=2, ensure_ascii=False)


@mcp.tool()
async def search_file_content(
    text: Annotated[str, Field(description="The text to search for within file contents.")],
    file_type: Annotated[str | None, Field(description="Optional MIME type filter (e.g., 'text/plain', 'application/pdf').")] = None,
    page_size: Annotated[int, Field(description="Maximum number of results to return (1-100).", ge=1, le=100)] = 20,
    page_token: Annotated[str | None, Field(description="Token for the next page of results.")] = None,
    corpora: Annotated[str | None, Field(description="Source of files: 'user' (default), 'drive', or 'allDrives'.")] = None,
    drive_id: Annotated[str | None, Field(description="ID of the shared drive when corpora='drive'.")] = None,
) -> str:
    """Search for files by their text content. Finds files containing the specified text."""
    return json.dumps(await asyncio.to_thread(drive.search_file_content, text=text, file_type=file_type, page_size=page_size, page_token=page_token, corpora=corpora, drive_id=drive_id), indent=2, ensure_ascii=False)


@mcp.tool()
async def read_file(
    file_id: Annotated[str, Field(description="The ID of the file to read.")],
) -> str:
    """Read the content of a file from Google Drive. Google Docs/Sheets/Slides are automatically exported to text/CSV format."""
    return json.dumps(await asyncio.to_thread(drive.read_file, file_id=file_id), indent=2, ensure_ascii=False)


@mcp.tool()
async def upload_file(
    name: Annotated[str, Field(description="Name for the file in Google Drive (e.g., 'report.txt').")],
    content: Annotated[str, Field(description="Text content of the file to upload.")],
    mime_type: Annotated[str, Field(description="MIME type of the file (e.g., 'text/plain', 'application/json').")] = "text/plain",
    parent_id: Annotated[str | None, Field(description="ID of the parent folder. If not provided, uploads to root.")] = None,
) -> str:
    """Upload a new file to Google Drive with the given text content."""
    return json.dumps(await asyncio.to_thread(drive.upload_file, name=name, content=content, mime_type=mime_type, parent_id=parent_id), indent=2, ensure_ascii=False)


@mcp.tool()
async def update_file_content(
    file_id: Annotated[str, Field(description="The ID of the file to update.")],
    content: Annotated[str, Field(description="New text content for the file.")],
    mime_type: Annotated[str, Field(description="MIME type of the content (e.g., 'text/plain', 'application/json').")] = "text/plain",
) -> str:
    """Update the content of an existing file in Google Drive."""
    return json.dumps(await asyncio.to_thread(drive.update_file_content, file_id=file_id, content=content, mime_type=mime_type), indent=2, ensure_ascii=False)


@mcp.tool()
async def append_to_file(
    file_id: Annotated[str, Field(description="The ID of the text file to append to.")],
    content: Annotated[str, Field(description="Text content to append to the end of the file.")],
    mime_type: Annotated[str, Field(description="MIME type of the file (e.g., 'text/plain', 'application/json').")] = "text/plain",
) -> str:
    """Append text content to the end of an existing text file. Does not work with Google Docs/Sheets/Slides."""
    return json.dumps(await asyncio.to_thread(drive.append_to_file, file_id=file_id, content=content, mime_type=mime_type), indent=2, ensure_ascii=False)


@mcp.tool()
async def export_file(
    file_id: Annotated[str, Field(description="The ID of the Google Workspace file to export.")],
    export_format: Annotated[str, Field(description="Target format. Google Docs: 'pdf', 'docx', 'odt', 'txt', 'html'. Sheets: 'pdf', 'xlsx', 'ods', 'csv', 'tsv'. Slides: 'pdf', 'pptx', 'txt'. Drawings: 'pdf', 'png', 'svg'.")],
) -> str:
    """Export a Google Docs/Sheets/Slides/Drawings file to a specific format like PDF, DOCX, XLSX, etc."""
    return json.dumps(await asyncio.to_thread(drive.export_file, file_id=file_id, export_format=export_format), indent=2, ensure_ascii=False)


@mcp.tool()
async def create_google_doc(
    name: Annotated[str, Field(description="Name of the new document.")],
    doc_type: Annotated[str, Field(description="Type of document: 'document' (Google Docs), 'spreadsheet' (Google Sheets), or 'presentation' (Google Slides).")] = "document",
    parent_id: Annotated[str | None, Field(description="ID of the parent folder. If not provided, creates in root.")] = None,
) -> str:
    """Create a new blank Google Docs, Sheets, or Slides file."""
    return json.dumps(await asyncio.to_thread(drive.create_google_doc, name=name, doc_type=doc_type, parent_id=parent_id), indent=2, ensure_ascii=False)


@mcp.tool()
async def upload_binary_file(
    name: Annotated[str, Field(description="Name for the file in Google Drive.")],
    content_base64: Annotated[str, Field(description="Base64-encoded binary content of the file.")],
    mime_type: Annotated[str, Field(description="MIME type of the file (e.g., 'image/png', 'application/pdf').")],
    parent_id: Annotated[str | None, Field(description="ID of the parent folder. If not provided, uploads to root.")] = None,
) -> str:
    """Upload a binary file to Google Drive using base64-encoded content."""
    return json.dumps(await asyncio.to_thread(drive.upload_binary_file, name=name, content_base64=content_base64, mime_type=mime_type, parent_id=parent_id), indent=2, ensure_ascii=False)
