"""Entry point for the Google Drive MCP server.

Auto-discovers and imports all tool modules under google_drive_mcp.tools/
to trigger registration, then starts the server with stdio transport.

Usage:
    python -m google_drive_mcp
"""

import importlib
import logging
import os
import pkgutil
import sys

_log_level = os.environ.get("GOOGLE_DRIVE_MCP_LOG_LEVEL", "INFO")
logging.basicConfig(
    level=getattr(logging, _log_level.upper(), logging.INFO),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.StreamHandler(sys.stderr)],
)
logger = logging.getLogger(__name__)

import google_drive_mcp.tools  # noqa: E402
from google_drive_mcp import mcp  # noqa: E402

# Auto-discover and import all tool modules
for module_info in pkgutil.iter_modules(google_drive_mcp.tools.__path__):
    importlib.import_module(f"google_drive_mcp.tools.{module_info.name}")
    logger.debug("Registered tool module: %s", module_info.name)


def main() -> None:
    transport = os.environ.get("GOOGLE_DRIVE_MCP_TRANSPORT", "stdio")
    logger.info("Starting Google Drive MCP Server (transport=%s)", transport)
    mcp.run(transport=transport)


if __name__ == "__main__":
    main()
