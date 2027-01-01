import httpx
import pytest

from tests.conftest import text

pytestmark = pytest.mark.anyio


async def test_the_tool_is_listed_as_read_only(connect):
    async with connect() as client:
        tools = {t.name: t for t in (await client.list_tools()).tools}
    assert tools["list_sites"].annotations.read_only_hint is True


async def test_it_says_what_needs_you_first(connect):
    async with connect() as client:
        answer = text(await client.call_tool("list_sites", {}))
    first_line = answer.splitlines()[0]
    assert first_line == "Shop is down."
    # Down first, paused last; every site is there.
    order = [line.split(" (")[0] for line in answer.splitlines() if line.startswith("- ")]
    assert order == ["- Shop", "- Blog", "- API", "- Docs", "- Old site"]


async def test_each_site_line_has_the_dashboards_facts(connect):
    async with connect() as client:
        answer = text(await client.call_tool("list_sites", {}))
    shop = next(line for line in answer.splitlines() if line.startswith("- Shop"))
    assert "DOWN for 12 min, since 14:01 UTC, 29 Dec" in shop
    assert "last error: Answered with HTTP 503" in shop
    assert "uptime 98.95%" in shop and "typical response 180 ms" in shop
    assert "certificate valid, 81 days left" in shop and "open incident #5" in shop


async def test_a_recovering_site_says_it_is_settling(connect):
    async with connect() as client:
        answer = text(await client.call_tool("list_sites", {}))
    blog = next(line for line in answer.splitlines() if line.startswith("- Blog"))
    assert "back up for 22 min" in blog and "30 minutes of steady answers" in blog


async def test_it_asks_for_the_range_it_was_given(connect, fake):
    async with connect() as client:
        await client.call_tool("list_sites", {"range": "7d"})
    assert fake.requests[-1].url.params["range"] == "7d"


async def test_a_bad_range_is_explained_not_sent(connect, fake):
    async with connect() as client:
        result = await client.call_tool("list_sites", {"range": "1y"})
    assert result.is_error and "24h" in text(result)
    assert fake.requests == []


async def test_a_refused_token_says_what_to_do(connect):
    async with connect(token="pc_revoked") as client:
        result = await client.call_tool("list_sites", {})
    assert result.is_error
    assert "didn't accept the token" in text(result) and "PULSECHECK_TOKEN" in text(result)


async def test_a_sleeping_server_says_try_again(connect, fake):
    fake.routes["/api/v1/dashboard"] = lambda request: httpx.Response(502)
    async with connect() as client:
        result = await client.call_tool("list_sites", {})
    assert result.is_error and "try again in a minute" in text(result)


async def test_a_timeout_says_try_again(connect, fake):
    def slow(request):
        raise httpx.ReadTimeout("slow", request=request)

    fake.routes["/api/v1/dashboard"] = slow
    async with connect() as client:
        result = await client.call_tool("list_sites", {})
    assert result.is_error and "waking up" in text(result)


async def test_no_sites_yet(connect, fake):
    empty = {"range": "24h", "sites": [], "summary": {}, "generated_at": "2026-12-29T14:13Z"}
    fake.routes["/api/v1/dashboard"] = lambda request: httpx.Response(200, json=empty)
    async with connect() as client:
        answer = text(await client.call_tool("list_sites", {}))
    assert answer.startswith("No sites yet")
