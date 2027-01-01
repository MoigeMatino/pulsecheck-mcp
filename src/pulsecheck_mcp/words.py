"""PulseCheck's answers, put into short plain text for the model to read and repeat.

Text, not raw JSON: it costs the model fewer tokens, and the facts arrive already phrased the way
the PulseCheck dashboard phrases them, so the assistant's answer matches what the person would see
there. Times are UTC, and every "ago" is worked out from `now`, passed in so tests are exact.
"""

from datetime import UTC, datetime

STATUS_WORDS = {
    "down": "DOWN",
    "recovering": "back up",
    "waiting": "waiting for its first check",
    "up": "up",
    "paused": "paused (checks stopped)",
}
# The order a person wants to read them in: what needs them first.
STATUS_ORDER = ["down", "recovering", "waiting", "up", "paused"]


def parse(stamp: str) -> datetime:
    when = datetime.fromisoformat(stamp)
    return when if when.tzinfo else when.replace(tzinfo=UTC)


def clock(stamp: str) -> str:
    return parse(stamp).strftime("%H:%M UTC, %d %b")


def span(seconds: float) -> str:
    minutes = int(seconds // 60)
    if minutes < 1:
        return "under a minute"
    if minutes < 60:
        return f"{minutes} min"
    hours, minutes = divmod(minutes, 60)
    if hours < 48:
        return f"{hours} h {minutes} min" if minutes else f"{hours} h"
    return f"{hours // 24} days"


def ago(stamp: str, now: datetime) -> str:
    return span((now - parse(stamp)).total_seconds())


def certificate(cert: dict) -> str:
    if not cert["check_enabled"]:
        return "certificate checks off"
    if cert["valid"] is None:
        return "certificate not checked yet"
    if not cert["valid"]:
        return f"certificate INVALID ({cert['error'] or 'no reason given'})"
    days = cert["days_left"]
    soon = " (renew soon)" if days is not None and days <= cert["warning_days"] else ""
    return f"certificate valid, {days} days left{soon}"


def site_line(site: dict, now: datetime) -> str:
    status = STATUS_WORDS.get(site["status"], site["status"])
    parts = [f"{site['name']} ({site['url']}): {status}"]
    if site["status_since"] and site["status"] != "paused":
        parts[0] += f" for {ago(site['status_since'], now)}, since {clock(site['status_since'])}"
    if site["status"] == "recovering":
        parts.append(
            "settling: PulseCheck waits for 30 minutes of steady answers "
            "before closing the incident"
        )
    if site["status"] == "down" and site["last_error"]:
        parts.append(f"last error: {site['last_error']}")
    if site["uptime_percent"] is not None:
        parts.append(f"uptime {site['uptime_percent']:g}%")
    if site["response_ms_p50"] is not None:
        parts.append(f"typical response {site['response_ms_p50']} ms")
    parts.append(certificate(site["certificate"]))
    if site["open_incidents"]:
        ids = ", ".join(f"#{i['id']}" for i in site["open_incidents"])
        parts.append(f"open incident {ids}")
    return "; ".join(parts) + "."


def overview(dashboard: dict, now: datetime) -> str:
    """The answer to "is anything wrong?", then one line per site, those that need you first."""
    sites = sorted(dashboard["sites"], key=lambda s: STATUS_ORDER.index(s["status"]))
    if not sites:
        return "No sites yet. Add one in PulseCheck to start watching it."
    watched = [s for s in sites if s["status"] != "paused"]
    trouble = [s for s in watched if s["status"] == "down"]
    settling = [s for s in watched if s["status"] == "recovering"]
    if trouble:
        names = ", ".join(s["name"] for s in trouble)
        head = f"{names} {'is' if len(trouble) == 1 else 'are'} down."
    elif settling:
        names = ", ".join(s["name"] for s in settling)
        head = f"Everything is answering; {names} recently recovered."
    else:
        head = f"All {len(watched)} watched sites are up."
    summary = dashboard["summary"]
    range_words = {"24h": "the last 24 hours", "7d": "the last 7 days", "30d": "the last 30 days"}
    facts = (
        f"{len(watched)} watched, {len(sites) - len(watched)} paused. "
        f"Over {range_words.get(dashboard['range'], dashboard['range'])}: "
        f"{summary['checks']} checks, uptime {summary['uptime_percent']:g}%, "
        f"{summary['open_incidents']} open incident(s)."
    )
    lines = [head, facts, ""] + [f"- {site_line(s, now)}" for s in sites]
    lines.append(f"\nAs of {clock(dashboard['generated_at'])}.")
    return "\n".join(lines)
