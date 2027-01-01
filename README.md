# pulsecheck-mcp

**Ask your AI assistant whether your websites are up, and get the answer from your own
[PulseCheck](https://github.com/MoigeMatino/pulse-check) account.**

An [MCP](https://modelcontextprotocol.io) server: it gives Claude (or any MCP client) tools that
read PulseCheck, the uptime and certificate monitor. Ask "is anything down?" and the assistant
calls `list_sites` and answers from the same facts the dashboard shows:

```text
Shop is down.
4 watched, 1 paused. Over the last 24 hours: 1140 checks, uptime 99.47%, 2 open incident(s).

- Shop (https://shop.example): DOWN for 12 min, since 14:01 UTC, 29 Dec; last error: Answered
  with HTTP 503; uptime 98.95%; typical response 180 ms; certificate valid, 81 days left; open
  incident #5.
- Blog (https://blog.example): back up for 22 min, since 13:51 UTC, 29 Dec; settling: ...
```

> **Status, 1 January 2027: being built** (milestone 1 of 3, [build log](docs/build-log/README.md)).
> Five read tools work, locally over stdio, with 36 tests. Write tools and a hosted version come
> next. It needs PulseCheck's personal access tokens
> ([pulse-check #171](https://github.com/MoigeMatino/pulse-check/pull/171)).

## Contents

- [How it works](#how-it-works)
- [Tools](#tools)
- [Use it with Claude](#use-it-with-claude)
- [Development](#development)
- [Documentation](#documentation)

## How it works

- The server talks to PulseCheck **only through its public API**, signed in with your personal
  access token. It sees exactly what you see in the dashboard, and never touches the database.
- Tools answer in **short plain text**, not raw JSON: fewer tokens for the model, and phrased the
  way the dashboard phrases it, so the assistant's answer matches what you'd see there.
- **Read tools are marked read-only**, so a client can let the model call them without asking
  each time. A read token is enough for them.
- **Failures say what to do next**: a refused token, a sleeping free server, a wrong URL.

## Tools

| Tool | What it answers |
|---|---|
| `list_sites` | Is anything wrong? Then every site: status and since when, uptime, typical response time, certificate days left, open incidents. `range`: `24h`, `7d` or `30d`. |
| `site_status` | One site in detail: the last error, when it was last checked, typical and slowest response times, what its latest checks did, open incidents. |
| `open_incidents` | What's still open or recovering, across all sites: how long, the last error, who was alerted, and PulseCheck's explanation when there is one. |
| `incident_timeline` | A site's incidents, newest first: how long each lasted and how it ended. |
| `recent_checks` | A site's checks in the last 1 to 24 hours, newest first: status code and time, or the error. `failed_only` for failures. |

A site can be named by its name, its address or its id ("shop", "shop.example"); if a name matches
more than one site, the tool asks which.

All five only read, and are marked read-only.

## Use it with Claude

1. In PulseCheck, make a **read** token (`POST /api/v1/auth/api-keys` while signed in; a page
   for it is coming). It's shown once.
2. **Claude Code:**
   ```bash
   claude mcp add pulsecheck --env PULSECHECK_TOKEN=pc_... -- uv run --directory /path/to/pulsecheck-mcp pulsecheck-mcp
   ```
   **Claude Desktop** (`claude_desktop_config.json`):
   ```json
   {
     "mcpServers": {
       "pulsecheck": {
         "command": "uv",
         "args": ["run", "--directory", "/path/to/pulsecheck-mcp", "pulsecheck-mcp"],
         "env": { "PULSECHECK_TOKEN": "pc_..." }
       }
     }
   }
   ```
3. Ask: "Is anything down on PulseCheck?"

`PULSECHECK_URL` defaults to the live PulseCheck (https://pulsecheck-ytvr.onrender.com); set it
for your own copy.

## Development

```bash
make install   # uv sync
make check     # ruff and pytest
```

Tests connect an MCP client to the server in-process and answer PulseCheck's API from recorded
data (`tests/fixtures`, from PulseCheck's demo), so no test reaches a real server.

## Documentation

- [Build log](docs/build-log/README.md): each milestone's plan, what was done and what was learned.
- [DECISIONS.md](DECISIONS.md): the choices and their trade-offs.
- [Explainer](docs/explainer.md): the ideas, in plain words.

MIT licence.
