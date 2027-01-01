.PHONY: install lint test check run

install:
	uv sync

lint:
	uv run ruff check .
	uv run ruff format --check .

test:
	uv run pytest -q

check: lint test

# The server on stdio, for a quick try. Needs PULSECHECK_TOKEN (and PULSECHECK_URL for a local
# PulseCheck); MCP clients start it themselves (see the README).
run:
	uv run pulsecheck-mcp
