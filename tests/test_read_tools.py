import httpx
import pytest

from tests.conftest import text

pytestmark = pytest.mark.anyio


async def call(connect, tool, **arguments):
    async with connect() as client:
        return await client.call_tool(tool, arguments)


async def test_every_tool_is_read_only(connect):
    async with connect() as client:
        tools = (await client.list_tools()).tools
    assert {t.name for t in tools} == {
        "list_sites",
        "site_status",
        "open_incidents",
        "incident_timeline",
        "recent_checks",
    }
    assert all(t.annotations.read_only_hint for t in tools)


# --- finding the site a person means ---------------------------------------------------------


@pytest.mark.parametrize("site", ["Shop", "shop", "https://shop.example/", "shop.example", "sho"])
async def test_a_site_is_found_by_name_or_address(connect, site):
    answer = text(await call(connect, "site_status", site=site))
    assert answer.startswith("Shop (https://shop.example): DOWN")


async def test_an_ambiguous_name_asks_which(connect):
    result = await call(connect, "site_status", site="o")  # Shop, Blog, Docs, Old site
    assert result.is_error and "more than one site" in text(result)


async def test_an_unknown_site_lists_the_real_ones(connect):
    result = await call(connect, "site_status", site="Wiki")
    assert result.is_error
    assert 'No site matches "Wiki"' in text(result) and "Shop, Blog, API, Docs, Old site" in text(
        result
    )


# --- site_status ------------------------------------------------------------------------------


async def test_site_status_says_what_the_latest_checks_did(connect, fake):
    answer = text(await call(connect, "site_status", site="Shop"))
    assert "Last checked 2 min ago (14:11 UTC, 29 Dec)." in answer
    assert "The last 48 checks: 45 passed, 3 failed; the latest 3 in a row failed." in answer
    assert "180 ms typical, 236 ms for the slowest 5%" in answer
    assert "Open incident #5 (down, open): started 14:01 UTC, 29 Dec" in answer
    # It asked for that one site, not the whole dashboard again.
    assert fake.requests[-1].url.params["website_id"] == "ab687065-6601-4499-a84d-548b3cdec1df"


async def test_site_status_of_a_healthy_site(connect):
    answer = text(await call(connect, "site_status", site="Docs"))
    assert "up for 37 days" in answer and "the latest passed" in answer
    assert "renew soon" in answer  # 12 days left, warning at 30


# --- open_incidents ---------------------------------------------------------------------------


async def test_open_incidents_lists_only_unresolved_ones(connect, fake):
    answer = text(await call(connect, "open_incidents"))
    assert [line.split(":")[0] for line in answer.splitlines()] == ["- #5 Shop", "- #4 Blog"]
    assert fake.requests[-1].url.params["active_only"] == "true"


async def test_an_open_incident_says_how_long_and_who_was_told(connect):
    answer = text(await call(connect, "open_incidents"))
    shop = answer.splitlines()[0]
    assert "outage, open; started 14:01 UTC, 29 Dec; going on for 12 min" in shop
    assert "3 failed check(s); last error: Answered with HTTP 503" in shop
    assert "alerted: down by email" in shop


async def test_a_recovering_incident_says_it_was_down_not_that_it_still_is(connect):
    blog = text(await call(connect, "open_incidents")).splitlines()[1]
    assert "outage, recovering" in blog and "going on" not in blog
    assert "was down for 20 min, back up since 13:51 UTC, 29 Dec, settling" in blog


async def test_alert_kinds_are_in_words(connect):
    answer = text(await call(connect, "incident_timeline", site="API"))
    assert "alerted: down by email, back up by email" in answer
    assert "certificate invalid by email, certificate fixed by email" in answer
    assert "_" not in answer


async def test_no_open_incidents(connect, fake):
    fake.incident_list = [i for i in fake.incident_list if i["state"] == "resolved"]
    answer = text(await call(connect, "open_incidents"))
    assert answer == "No open incidents: nothing is down."


async def test_an_explanation_is_shown_only_when_it_finished(connect, fake):
    explained = {
        "status": "done",
        "likely_cause": "The server answered 503: overloaded or being deployed.",
        "confidence": "medium",
        "check_first": ["the host's status page", "the last deploy"],
    }
    fake.incident_list[0] = {**fake.incident_list[0], "explanation": explained}
    fake.incident_list[1] = {**fake.incident_list[1], "explanation": {"status": "failed"}}
    answer = text(await call(connect, "open_incidents"))
    assert "PulseCheck's explanation (medium confidence): The server answered 503" in answer
    assert "Check first: the host's status page; the last deploy." in answer
    assert answer.count("PulseCheck's explanation") == 1


# --- incident_timeline ------------------------------------------------------------------------


async def test_a_sites_history_says_how_each_incident_ended(connect):
    answer = text(await call(connect, "incident_timeline", site="API"))
    lines = answer.splitlines()
    assert [line.split(":")[0] for line in lines] == ["- #2 API", "- #1 API"]
    assert "outage, resolved" in lines[0] and "lasted 15 min (recovered)" in lines[0]
    assert "lasted 24 h" in lines[1]


async def test_a_site_with_no_incidents(connect):
    answer = text(await call(connect, "incident_timeline", site="Docs"))
    assert answer == "Docs has had no incidents."


async def test_the_limit_is_checked(connect, fake):
    result = await call(connect, "incident_timeline", site="API", limit=500)
    assert result.is_error and "between 1 and 50" in text(result)


# --- recent_checks ----------------------------------------------------------------------------


async def test_recent_checks_newest_first_within_the_window(connect, fake):
    answer = text(await call(connect, "recent_checks", site="Shop", hours=1))
    assert answer.splitlines()[0] == "Shop: 3 checks in the last 1 hour(s), newest first."
    assert answer.splitlines()[1] == "- 14:11 UTC, 29 Dec: FAILED, Answered with HTTP 503"
    assert fake.requests[-1].url.params["after"].startswith("2026-12-29T13:13")


async def test_failed_only_asks_pulsecheck_for_failures(connect, fake):
    await call(connect, "recent_checks", site="Shop", failed_only=True)
    assert fake.requests[-1].url.params["is_up"] == "false"


async def test_up_checks_show_code_and_time(connect, fake):
    up = {
        "id": 1,
        "website_id": "37d0bc19-f9d5-4aec-894e-86a4ac812d69",
        "timestamp": "2026-12-29T14:10:00",
        "is_up": True,
        "status_code": 200,
        "response_time": 97,
        "error_message": None,
    }
    fake.failed_checks["37d0bc19-f9d5-4aec-894e-86a4ac812d69"] = [up]
    answer = text(await call(connect, "recent_checks", site="Docs"))
    assert "- 14:10 UTC, 29 Dec: up, HTTP 200, 97 ms" in answer


async def test_more_than_a_page_of_checks_is_followed(connect, fake):
    site = "37d0bc19-f9d5-4aec-894e-86a4ac812d69"
    fake.failed_checks[site] = [
        {
            "id": n,
            "website_id": site,
            "timestamp": f"2026-12-29T{12 + n // 60:02d}:{n % 60:02d}:00",
            "is_up": True,
            "status_code": 200,
            "response_time": 90,
            "error_message": None,
        }
        for n in range(130)
    ]
    answer = text(await call(connect, "recent_checks", site="Docs", hours=3))
    assert answer.startswith("Docs: 130 checks")
    pages = [r for r in fake.requests if r.url.path.endswith("uptime-logs")]
    assert len(pages) == 2


async def test_no_checks_in_the_window(connect):
    answer = text(await call(connect, "recent_checks", site="Docs"))
    assert answer == "No checks for Docs in the last 2 hour(s)."


async def test_hours_are_checked(connect, fake):
    result = await call(connect, "recent_checks", site="Shop", hours=48)
    assert result.is_error and "between 1 and 24" in text(result)


async def test_errors_reach_every_tool(connect, fake):
    fake.routes["/api/v1/incidents"] = lambda request: httpx.Response(503)
    result = await call(connect, "open_incidents")
    assert result.is_error and "try again in a minute" in text(result)
