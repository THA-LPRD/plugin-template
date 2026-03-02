# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

LPRD plugin template. Base project configuration for creating new LPRD plugins.

## Development Commands

- `poe run` - Start plugin server on port 8001 [Note: Don't use this unless otherwise told to]
- `poe format` - Format code with black and isort
- `poe lint` - Lint code with black --check, isort --check, ty check, and ruff check

**Do not run:** `poe run` (assume already running)

## Code Style Guidelines

### Comments Policy

- **NEVER use comments that simply restate the code**
    - BAD: `# Create async PostgreSQL engine`
    - BAD: `# Initialize database`
    - BAD: `# Loop through items`

- **Use logging instead of comments for explaining flow**
    - If you think a comment adds value, make it a debug log
    - Logs serve as both documentation and troubleshooting tools
    - Example: `self._logger.debug("Initializing database engine...")`

- **Only use comments for**:
    - Non-obvious business logic or algorithms
    - Workarounds for bugs or unexpected behavior
    - TODOs for future improvements

## Important Notes

- The project uses `uv` for dependency management instead of pip/poetry