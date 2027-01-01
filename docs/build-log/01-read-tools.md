# 01: Read tools, running locally

Date: 2027-01-01.

## In plain words

PulseCheck watches websites. This project lets an AI assistant such as Claude read it: you ask
"is anything down?" in a chat, and the assistant checks your PulseCheck account and answers. This
first milestone makes the server and its reading tools, running on your own computer.

## Plan

Project 4 of the portfolio, in three milestones (pulse-check decision 025 was the groundwork:
tokens the server signs in with):

1. **Read tools, local** (this entry): `list_sites`, `site_status`, `open_incidents`,
   `incident_timeline`, `recent_checks`, over stdio, tested against a fake PulseCheck.
2. **Write tools and hosting:** add, pause and resume sites (marked destructive, write token
   only); streamable HTTP; deployed free; README, video, portfolio card.
3. **OAuth**, so claude.ai's connectors can use it.

## What was done, why and how

- **Skeleton:** uv, ruff, pytest, `src/` layout, CI, CLAUDE.md, decisions 001–004.
- **`api.py`:** an async PulseCheck client that signs in with the token and turns every failure
  into a sentence: a refused token, a server waking up (502 or a timeout), a wrong URL.
- **`words.py`:** the dashboard's JSON as short text: what needs you first, then a line per site.
- **`list_sites`:** marked read-only. On the demo data it answers "Shop is down." and lists the
  five sites, down first and paused last.
- **Tests (10):** an MCP client connected in-process to the server; PulseCheck's API answered by
  `httpx.MockTransport` from PulseCheck's own demo recording, at the recording's time, so every
  "12 min ago" is exact.

## What was learned

- The current SDK is version 2, where `FastMCP` is `MCPServer`. Reading the installed source
  first avoided writing version 1 code that wouldn't import.
- The new repo would have committed with a work email by default; it now uses the GitHub noreply
  address, set per repo.

## Questions you could be asked

**Why not let the model read the JSON?**
Five sites' dashboard JSON is about 32 KB with chart series; the text is under 1 KB (973 bytes), and it's
phrased the way the dashboard says it, so the assistant repeats facts instead of re-deriving them.

**Why mark tools read-only?**
Clients use the hint to decide whether to ask the person before each call. Reading is safe to do
freely; changing things (milestone 2) will ask.

**How do you test an MCP server without Claude?**
The SDK's client connects to the server in the same process, lists and calls tools like Claude
would, and a fake PulseCheck answers from recorded data.
