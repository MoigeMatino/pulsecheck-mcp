# CLAUDE.md

Project rules for Claude Code. Read this before doing anything in this repo.

## What this is

An MCP server for PulseCheck (https://github.com/MoigeMatino/pulse-check): it lets an AI assistant
answer "is anything down?" from a person's real PulseCheck account. It talks to PulseCheck only
through its public HTTP API, signed in with the person's personal access token. It is a portfolio
project, so honest results and clear code matter more than cleverness.

## Commands

- `make install` sets up the environment with uv (Python 3.12).
- `make check` runs ruff (lint and format) and pytest. Run it before saying any task is done.
- `make run` starts the server on stdio; it needs `PULSECHECK_TOKEN`.

## Hard rules

- Never read, print, or log a token, `.env`, or any API key. Tokens never appear in tool output,
  errors or logs.
- Tests never reach a real PulseCheck or any website: the fake in `tests/conftest.py` answers
  from recorded data.
- Tools say what they do: read-only tools are marked `read_only_hint`; anything that changes
  PulseCheck is marked destructive and needs a write token.
- Tool output states what PulseCheck returned. It never guesses causes PulseCheck didn't give.
- Do not add dependencies without asking first.
- One issue per branch, named `issue-N-short-name`, from a fresh `main`, with a pull request that
  says `Closes #N`. The owner reviews and merges; never merge or push to `main`. Do not add Claude
  attribution to commits or pull requests (no Co-Authored-By or "Generated with" lines). Commit with
  the owner's GitHub noreply address.
- Document every milestone in `docs/build-log/`: the plan before starting, then what was done, why,
  how, and what was learned. Each entry opens with "In plain words" (one paragraph for a
  non-technical reader) and ends with "Questions you could be asked". Record choices in
  `DECISIONS.md` and keep `docs/explainer.md` and the README (with its Contents list) current.
