FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

WORKDIR /app

# Copy dependency files first for layer caching
COPY pyproject.toml uv.lock ./

# Install dependencies (no dev extras, use the lockfile)
RUN uv sync --frozen --no-dev

# Copy source
COPY src/ ./src/

# Run the MCP server (stdio transport by default)
CMD ["uv", "run", "python", "-m", "google_drive_mcp"]
