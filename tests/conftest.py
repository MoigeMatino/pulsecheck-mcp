"""A fake PulseCheck for the tests: httpx's MockTransport answers from recorded data
(tests/fixtures, from PulseCheck's own demo recording), so no test reaches a real server."""

import json
import re
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from mcp import Client

from pulsecheck_mcp.api import PulseCheck
from pulsecheck_mcp.server import build_server
from pulsecheck_mcp.words import parse

FIXTURES = Path(__file__).parent / "fixtures"
TOKEN = "pc_test-token"
# The recording was made at 14:13 UTC on 29 December 2026.
NOW = datetime(2026, 12, 29, 14, 13, tzinfo=UTC)


def fixture(name: str):
    return json.loads((FIXTURES / name).read_text())


class FakePulseCheck:
    """PulseCheck's API, answered from recorded data the way PulseCheck would: filtering by site,
    state and time, and paging checks 100 at a time. `routes` overrides any path's answer."""

    def __init__(self):
        self.requests: list[httpx.Request] = []
        self.routes: dict = {}
        self.dashboard = fixture("dashboard-24h.json")
        self.incident_list = fixture("incidents.json")["data"]
        self.failed_checks = fixture("failed-checks.json")

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.headers.get("Authorization") != f"Bearer {TOKEN}":
            return httpx.Response(401, json={"detail": "Invalid or expired token"})
        path, params = request.url.path, request.url.params
        if path in self.routes:
            return self.routes[path](request)
        if path == "/api/v1/dashboard":
            answer = dict(self.dashboard)
            if "website_id" in params:
                answer["sites"] = [s for s in answer["sites"] if s["id"] == params["website_id"]]
            return httpx.Response(200, json=answer)
        if path == "/api/v1/incidents":
            items = self.incident_list
            if params.get("active_only") == "true":
                items = [i for i in items if i["state"] != "resolved"]
            return httpx.Response(200, json={"data": items[: int(params.get("limit", 50))]})
        if match := re.fullmatch(r"/api/v1/websites/([^/]+)/incidents", path):
            items = [i for i in self.incident_list if i["website_id"] == match[1]]
            return httpx.Response(200, json={"data": items[: int(params.get("limit", 50))]})
        if match := re.fullmatch(r"/api/v1/websites/([^/]+)/uptime-logs", path):
            after = parse(params["after"])
            items = [
                c for c in self.failed_checks.get(match[1], []) if parse(c["timestamp"]) > after
            ]
            if params.get("is_up") == "true":
                items = [c for c in items if c["is_up"]]
            page = items[:100]
            more = len(items) > 100
            cursor = page[-1]["timestamp"] if more else None
            return httpx.Response(200, json={"data": page, "has_next": more, "next_cursor": cursor})
        return httpx.Response(404, json={"detail": "Not Found"})


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def fake():
    return FakePulseCheck()


@pytest.fixture
def connect(fake):
    """Returns an async context manager: an MCP client connected, in-process, to the server."""

    def open_client(token: str = TOKEN):
        transport = httpx.MockTransport(fake.handle)
        pulsecheck = PulseCheck("https://pulsecheck.test", token, transport=transport)
        return Client(build_server(pulsecheck, now=lambda: NOW))

    return open_client


def text(result) -> str:
    return "\n".join(block.text for block in result.content)
