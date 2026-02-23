# Contributing to Google Drive MCP Server

Thank you for your interest in contributing! This guide will help you get started.

## Development Setup

```bash
git clone https://github.com/software-engineer-mj/google-drive-mcp.git
cd google-drive-mcp
uv sync --dev
```

## Making Changes

1. Create a branch from `main`:
   ```bash
   git checkout -b feature/your-feature
   ```

2. Make your changes and ensure quality:
   ```bash
   # Run tests
   uv run pytest tests/ -v

   # Lint
   uv run ruff check src/ tests/

   # Format
   uv run ruff format src/ tests/
   ```

3. Commit your changes with a clear message and open a pull request.

## Adding a New Tool

1. Find the appropriate module in `src/google_drive_mcp/tools/` (or create a new one)
2. Add your tool function with the `@mcp.tool()` decorator:
   ```python
   from __future__ import annotations

   import asyncio
   import json
   from typing import Annotated

   from pydantic import Field

   from google_drive_mcp import mcp
   from google_drive_mcp.client import drive

   @mcp.tool()
   async def your_tool(
       file_id: Annotated[str, Field(description="The ID of the file.")],
   ) -> str:
       """Description of what this tool does."""
       return json.dumps(await asyncio.to_thread(drive.some_method, file_id=file_id), indent=2, ensure_ascii=False)
   ```
   Exceptions from `drive` propagate to FastMCP, which converts them to MCP error responses automatically.
3. Add tests in `tests/tools/test_<module>.py`
4. Run the full test suite to verify

## Code Style

- Follow existing patterns in the codebase
- Use `ruff` for linting and formatting (configured in `pyproject.toml`)
- Line length limit: 120 characters
- All tool functions must be `async` using `await asyncio.to_thread()` for sync Drive API methods

## Reporting Issues

- Use GitHub Issues to report bugs or suggest features
- Include steps to reproduce for bugs
- For security vulnerabilities, see [SECURITY.md](SECURITY.md)
