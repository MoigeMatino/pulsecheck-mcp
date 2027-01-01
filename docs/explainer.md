# pulsecheck-mcp, explained

## What MCP is

The Model Context Protocol is a standard way for an AI assistant to use outside tools. A program
(the **server**) lists tools with a name, a description and the inputs they take; the assistant
(the **client**, such as Claude) decides when to call one, and reads the answer. One server works
with every client that speaks MCP.

## What this server does

It gives the assistant tools that read your PulseCheck account. Ask "is anything down?", and the
assistant calls `list_sites`, which asks PulseCheck for the dashboard and answers in a few lines:
what needs you first, then each site. Follow-up questions use the others: "what's wrong with the
shop?" (`site_status`), "what's still broken?" (`open_incidents`), "has the API gone down
before?" (`incident_timeline`), "show me the shop's last checks" (`recent_checks`). The assistant
picks the tool from its description; you never name it.

## How it signs in

With a **personal access token** you make in PulseCheck: `pc_` and 43 random characters, shown
once. A **read** token can only look, which is all these tools need. PulseCheck keeps only a
fingerprint (hash) of it, and you can revoke it at any time.

## How it runs

- **stdio (now):** the client starts the server on your computer and talks to it through its
  input and output. Nothing is exposed to the internet.
- **Streamable HTTP (next):** the server runs on a host and clients connect to its address.

## Words worth knowing

- **Tool:** something the server offers the assistant, like a function it can call.
- **Annotations / read-only hint:** labels a tool carries so the client knows whether calling it
  can change anything, and so whether to ask you first.
- **Transport:** how client and server exchange messages: stdio (a local program) or HTTP.
