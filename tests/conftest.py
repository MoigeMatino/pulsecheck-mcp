"""A fake PulseCheck for the tests: httpx's MockTransport answers from recorded data
(tests/fixtures, from PulseCheck's own demo recording), so no test reaches a real server."""

import json
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
from mcp import Client

from pulsecheck_mcp.api import PulseCheck
from pulsecheck_mcp.server import build_server

FIXTURES = Path(__file__).parent / "fixtures"
TOKEN = "pc_test-token"
# The recording was made at 14:13 UTC on 29 December 2026.
NOW = datetime(2026, 12, 29, 14, 13, tzinfo=UTC)


def fixture(name: str):
    return json.loads((FIXTURES / name).read_text())


class FakePulseCheck:
    """Routes requests to recorded answers; a test can replace any route's answer."""

    def __init__(self):
        self.requests: list[httpx.Request] = []
        dashboard = fixture("dashboard-24h.json")
        self.routes = {"/api/v1/dashboard": lambda request: httpx.Response(200, json=dashboard)}

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.headers.get("Authorization") != f"Bearer {TOKEN}":
            return httpx.Response(401, json={"detail": "Invalid or expired token"})
        route = self.routes.get(request.url.path)
        return route(request) if route else httpx.Response(404, json={"detail": "Not Found"})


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
