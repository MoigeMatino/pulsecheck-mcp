"""PulseCheck's HTTP API, as this server uses it: read-only calls, signed in with a personal
access token, and every failure turned into a sentence a person (or a model) can act on.

The server never touches PulseCheck's database: it sees exactly what the token's owner would see
in the dashboard, and no more.
"""

from typing import Any

import httpx

TIMEOUT = httpx.Timeout(20.0, connect=10.0)


class PulseCheckError(Exception):
    """A failure to pass on to the model as it is: the message says what to do next."""


class PulseCheck:
    def __init__(
        self, base_url: str, token: str, transport: httpx.AsyncBaseTransport | None = None
    ):
        self.base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            base_url=f"{self.base_url}/api/v1",
            headers={"Authorization": f"Bearer {token}", "User-Agent": "pulsecheck-mcp"},
            timeout=TIMEOUT,
            transport=transport,
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def get(self, path: str, **params: Any) -> Any:
        params = {k: v for k, v in params.items() if v is not None}
        try:
            response = await self._client.get(path, params=params)
        except httpx.TimeoutException:
            raise PulseCheckError(
                "PulseCheck didn't answer within 20 seconds. A free server may be waking up: "
                "try again in a minute."
            ) from None
        except httpx.HTTPError as e:
            raise PulseCheckError(
                f"Couldn't reach PulseCheck at {self.base_url} ({type(e).__name__}). "
                "Check PULSECHECK_URL."
            ) from None
        if response.status_code == 401:
            raise PulseCheckError(
                "PulseCheck didn't accept the token: it may be wrong, expired or revoked. Make a "
                "new one in PulseCheck and set it as PULSECHECK_TOKEN."
            )
        if response.status_code == 403:
            raise PulseCheckError(_detail(response) or "This token isn't allowed to do that.")
        if response.status_code == 404:
            raise PulseCheckError(_detail(response) or "PulseCheck has no such thing.")
        if response.status_code >= 500:
            raise PulseCheckError(
                f"PulseCheck answered with an error ({response.status_code}). If it was asleep, "
                "it's waking up now: try again in a minute."
            )
        response.raise_for_status()
        return response.json()

    async def dashboard(self, range: str = "24h", website_id: str | None = None) -> dict:
        return await self.get("/dashboard", range=range, website_id=website_id)

    async def incidents(self, active_only: bool, limit: int) -> list[dict]:
        answer = await self.get("/incidents", active_only=active_only, limit=limit)
        return answer["data"]

    async def site_incidents(self, website_id: str, limit: int) -> list[dict]:
        answer = await self.get(f"/websites/{website_id}/incidents", limit=limit)
        return answer["data"]

    async def checks_since(
        self, website_id: str, after: str, failed_only: bool, pages: int = 3
    ) -> list[dict]:
        """Checks after a time, oldest first, following PulseCheck's pages (100 each), at most
        `pages` of them."""
        found: list[dict] = []
        for _ in range(pages):
            page = await self.get(
                f"/websites/{website_id}/uptime-logs",
                after=after,
                limit=100,
                is_up=False if failed_only else None,
            )
            found += page["data"]
            if not page["has_next"] or not page["next_cursor"]:
                break
            after = page["next_cursor"]
        return found


def _detail(response: httpx.Response) -> str | None:
    try:
        detail = response.json().get("detail")
    except ValueError:
        return None
    return detail if isinstance(detail, str) else None
