"""The MCP server: PulseCheck's answers as tools an AI assistant can call.

Run it locally for Claude Code or Claude Desktop (stdio):

    PULSECHECK_TOKEN=pc_... uv run pulsecheck-mcp

Every tool here only reads, and says so (read_only_hint), so a client can let the model call it
without asking each time. A read token is enough.
"""

import logging
import os
import sys
from collections.abc import Callable
from datetime import UTC, datetime

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from pulsecheck_mcp import words
from pulsecheck_mcp.api import PulseCheck, PulseCheckError

DEFAULT_URL = "https://pulsecheck-ytvr.onrender.com"
READ_ONLY = ToolAnnotations(read_only_hint=True, open_world_hint=False)

INSTRUCTIONS = """\
PulseCheck watches websites: whether they answer, how fast, and when their HTTPS certificates
expire. These tools read one person's PulseCheck account. Start with list_sites to answer "is
anything down?" or "how are my sites?". Report what the tools say; don't guess causes they don't
state. Times are UTC."""


def build_server(
    pulsecheck: PulseCheck, now: Callable[[], datetime] = lambda: datetime.now(UTC)
) -> MCPServer:
    server = MCPServer("pulsecheck", instructions=INSTRUCTIONS)

    @server.tool(title="List sites and their status", annotations=READ_ONLY)
    async def list_sites(range: str = "24h") -> str:
        """Whether anything needs attention, then every site: up, down or paused and since when,
        uptime, typical response time, certificate days left and open incidents.

        range: the period for uptime and response times: "24h", "7d" or "30d".
        """
        if range not in ("24h", "7d", "30d"):
            raise ToolError('range must be "24h", "7d" or "30d".')
        try:
            dashboard = await pulsecheck.dashboard(range)
        except PulseCheckError as e:
            raise ToolError(str(e)) from None
        return words.overview(dashboard, now())

    return server


def main() -> None:
    token = os.environ.get("PULSECHECK_TOKEN", "").strip()
    if not token:
        sys.exit(
            "Set PULSECHECK_TOKEN to a PulseCheck personal access token (a read token is enough)."
        )
    # httpx logs every request at INFO; on stdio that's noise in the client's log.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    pulsecheck = PulseCheck(os.environ.get("PULSECHECK_URL", DEFAULT_URL), token)
    build_server(pulsecheck).run("stdio")


if __name__ == "__main__":
    main()
