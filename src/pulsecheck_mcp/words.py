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
ALERT_WORDS = {
    "down": "down",
    "back_up": "back up",
    "ssl_invalid": "certificate invalid",
    "ssl_fixed": "certificate fixed",
    "ssl_expiring": "certificate expiring",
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


def site_detail(site: dict, range: str, now: datetime) -> str:
    """One site: its line from the overview, then what the last checks did and its incidents."""
    lines = [site_line(site, now)]
    if site["last_checked"]:
        lines.append(
            f"Last checked {ago(site['last_checked'], now)} ago ({clock(site['last_checked'])})."
        )
    if site["response_ms_p95"] is not None:
        lines.append(
            f"Over {range}: {site['checks']} checks; response "
            f"{site['response_ms_p50']} ms typical, "
            f"{site['response_ms_p95']} ms for the slowest 5%."
        )
    recent = site["recent_checks"]
    if recent:
        failed = recent.count(False)
        streak = len(recent) - len("".join("x" if ok else "." for ok in recent).rstrip("."))
        text = f"The last {len(recent)} checks: {len(recent) - failed} passed, {failed} failed"
        text += f"; the latest {streak} in a row failed." if streak else "; the latest passed."
        lines.append(text)
    for incident in site["open_incidents"]:
        lines.append(
            f"Open incident #{incident['id']} ({incident['kind']}, {incident['state']}): "
            f"started {clock(incident['started_at'])}, down {incident['times_down']} time(s)."
        )
    return "\n".join(lines)


def incident_line(incident: dict, now: datetime) -> str:
    kind = "certificate problem" if incident["kind"] == "ssl" else "outage"
    head = f"#{incident['id']} {incident['website_name']}: {kind}, {incident['state']}"
    parts = [head, f"started {clock(incident['started_at'])}"]
    if incident["state"] == "resolved":
        how = "checks stopped" if incident.get("ended_by") == "checks_stopped" else "recovered"
        parts.append(f"lasted {span(incident['duration_seconds'])} ({how})")
    elif incident["state"] == "recovering":
        # Back up, and PulseCheck is waiting to be sure: the duration ran until the recovery.
        back = (
            f", back up since {clock(incident['recovered_at'])}"
            if incident.get("recovered_at")
            else ""
        )
        parts.append(f"was down for {span(incident['duration_seconds'])}{back}, settling")
    else:
        parts.append(f"going on for {span(incident['duration_seconds'])}")
    if incident["times_down"] > 1:
        parts.append(f"went down {incident['times_down']} times")
    parts.append(f"{incident['failed_checks']} failed check(s)")
    if incident.get("last_error"):
        parts.append(f"last error: {incident['last_error']}")
    sent = [a for a in incident.get("alerts", []) if a["status"] == "sent"]
    failed = [a for a in incident.get("alerts", []) if a["status"] == "failed"]
    if sent:
        said = (f"{ALERT_WORDS.get(a['kind'], a['kind'])} by {a['channel']}" for a in sent)
        parts.append("alerted: " + ", ".join(said))
    if failed:
        parts.append("alerts that failed to send: " + ", ".join(a["channel"] for a in failed))
    line = "; ".join(parts) + "."
    explanation = incident.get("explanation")
    if explanation and explanation.get("status") == "done" and explanation.get("likely_cause"):
        line += (
            f"\n  PulseCheck's explanation ({explanation.get('confidence') or 'unrated'} "
            f"confidence): {explanation['likely_cause']}"
        )
        if explanation.get("check_first"):
            line += " Check first: " + "; ".join(explanation["check_first"]) + "."
    return line


def incidents(items: list[dict], now: datetime, empty: str) -> str:
    if not items:
        return empty
    return "\n".join(f"- {incident_line(i, now)}" for i in items)


def checks(items: list[dict], site: str, hours: int, failed_only: bool) -> str:
    what = "failed checks" if failed_only else "checks"
    if not items:
        return f"No {what} for {site} in the last {hours} hour(s)."
    lines = [f"{site}: {len(items)} {what} in the last {hours} hour(s), newest first."]
    for check in reversed(items):
        if check["is_up"]:
            code = f"HTTP {check['status_code']}, " if check["status_code"] else ""
            lines.append(f"- {clock(check['timestamp'])}: up, {code}{check['response_time']} ms")
        else:
            lines.append(f"- {clock(check['timestamp'])}: FAILED, {check['error_message']}")
    return "\n".join(lines)
