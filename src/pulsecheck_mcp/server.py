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
from datetime import UTC, datetime, timedelta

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

    async def find_site(site: str) -> dict:
        """The one site a person means: by id, name or address, in that order."""
        sites = (await pulsecheck.dashboard("24h"))["sites"]
        wanted = site.strip().lower().removeprefix("https://").removeprefix("http://")
        wanted = wanted.rstrip("/")
        for match in (
            lambda s: s["id"] == site.strip(),
            lambda s: s["name"].lower() == wanted,
            lambda s: s["url"].lower().split("://")[-1].rstrip("/") == wanted,
            lambda s: wanted in s["name"].lower() or wanted in s["url"].lower(),
        ):
            found = [s for s in sites if match(s)]
            if len(found) == 1:
                return found[0]
            if len(found) > 1:
                names = ", ".join(f"{s['name']} ({s['url']})" for s in found)
                raise ToolError(f'"{site}" matches more than one site: {names}. Say which.')
        names = ", ".join(s["name"] for s in sites) or "none yet"
        raise ToolError(f'No site matches "{site}". The sites are: {names}.')

    async def call(work):
        try:
            return await work()
        except PulseCheckError as e:
            raise ToolError(str(e)) from None

    @server.tool(title="One site in detail", annotations=READ_ONLY)
    async def site_status(site: str, range: str = "24h") -> str:
        """One site: status and since when, the last error, uptime, response times, certificate,
        what its latest checks did, and open incidents.

        site: the site's name, address or id, as list_sites shows them.
        range: "24h", "7d" or "30d".
        """
        if range not in ("24h", "7d", "30d"):
            raise ToolError('range must be "24h", "7d" or "30d".')

        async def work():
            found = await find_site(site)
            dashboard = await pulsecheck.dashboard(range, website_id=found["id"])
            return words.site_detail(dashboard["sites"][0], range, now())

        return await call(work)

    @server.tool(title="Open incidents", annotations=READ_ONLY)
    async def open_incidents() -> str:
        """Incidents still open or recovering, across all sites: when they started, how long
        they've lasted, the last error, which alerts went out, and PulseCheck's explanation when
        there is one."""

        async def work():
            found = await pulsecheck.incidents(active_only=True, limit=50)
            return words.incidents(found, now(), "No open incidents: nothing is down.")

        return await call(work)

    @server.tool(title="A site's incident history", annotations=READ_ONLY)
    async def incident_timeline(site: str, limit: int = 10) -> str:
        """A site's incidents, open ones first, then the most recent: how long each lasted, how it
        ended, the last error and the alerts sent.

        site: the site's name, address or id. limit: how many, 1 to 50.
        """
        if not 1 <= limit <= 50:
            raise ToolError("limit must be between 1 and 50.")

        async def work():
            found = await find_site(site)
            items = await pulsecheck.site_incidents(found["id"], limit)
            return words.incidents(items, now(), f"{found['name']} has had no incidents.")

        return await call(work)

    @server.tool(title="A site's recent checks", annotations=READ_ONLY)
    async def recent_checks(site: str, hours: int = 2, failed_only: bool = False) -> str:
        """Each check of a site in the last few hours, newest first: up with its status code and
        response time, or failed with the error.

        site: the site's name, address or id. hours: 1 to 24. failed_only: only failed checks.
        """
        if not 1 <= hours <= 24:
            raise ToolError("hours must be between 1 and 24.")

        async def work():
            found = await find_site(site)
            after = (now() - timedelta(hours=hours)).isoformat()
            items = await pulsecheck.checks_since(found["id"], after, failed_only)
            return words.checks(items, found["name"], hours, failed_only)

        return await call(work)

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
