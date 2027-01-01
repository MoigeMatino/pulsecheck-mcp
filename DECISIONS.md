# Decisions

Each choice, why, and what it costs.

## 001. A separate repo that uses PulseCheck's public API (1 January 2027)

**Decision.** The MCP server is its own project, and reads PulseCheck only through its HTTP API,
signed in with the person's personal access token.
**Why.** It sees exactly what the person sees, through the same permission checks as the
dashboard, so per-user isolation comes for free. It can run anywhere (on a laptop, or hosted)
and against any PulseCheck. And it shows the API is good enough for a real client.
**Cost.** One more network hop than reading the database, and the API must offer what the tools
need: tools are shaped by existing routes (the dashboard route already returns every site's
status), and anything missing is added to PulseCheck first.

## 002. The official MCP Python SDK, version 2 (1 January 2027)

**Decision.** `mcp` 2.4 (pinned `>=2.4,<3`): `MCPServer`, `ToolError` for failures the model
should read, and the SDK's in-process `Client` for tests. `httpx` for PulseCheck's API.
**Why.** The official SDK follows the protocol as it changes. Version 2 renamed `FastMCP` to
`MCPServer`; the code was written against the installed source, not from memory of version 1.
**Cost.** A major version that is new; the pin keeps a version 3 from arriving unannounced.

## 003. Version 1 signs in with a token; OAuth comes later (1 January 2027)

**Decision.** The token is set as `PULSECHECK_TOKEN` (stdio), and later sent in a header (hosted).
OAuth, which claude.ai's custom connectors expect, is a later milestone.
**Why.** Tokens work today in Claude Code, Claude Desktop and scripts, and PulseCheck's tokens
are hashed, scoped and revocable (pulse-check decision 025). OAuth is a project of its own.
**Cost.** Until OAuth, claude.ai's web connectors can't use it.

## 004. Tools answer in plain text, phrased like the dashboard (1 January 2027)

**Decision.** Tools return short text built from PulseCheck's JSON, not the JSON itself.
**Why.** The dashboard's answer for five sites is about 32 KB of JSON (chart series included);
the text is under 1 KB (973 bytes), about 33 times smaller. The model reads fewer tokens, and repeats facts in the dashboard's own
words instead of re-deriving them.
**Cost.** A client that wants data, not words, gets text; structured output can be added per
tool if one needs it.
