<div align="center">

# jyje/pilot-a2ui-stacks

🧪 A small, reproducible pilot for agent-generated interfaces.

[English](README.md) / [한국어](README-ko.md)

</div>

## Overview

A Python fixture API returns A2UI 1.0 messages. The official `@a2ui/web_core` message processor and `@a2ui/lit` renderer turn those messages into a browser surface. Switching examples exercises surface creation, component layout and data binding without model credentials. This is a protocol demonstration, not a live agent or an action round-trip.

## Run locally

In one terminal: `cd src && uv sync && uv run python server.py`.

In another: `cd web && npm ci && npm run dev`, then open the URL printed by Vite.

## Verify

`cd src && uv run ruff check . && uv run ruff format --check . && uv run ty check . && uv run pytest` and `cd web && npx playwright install chromium && npm test && npm run build`.

## References

- [A2UI client integration](https://a2ui.org/guides/client-integration/)
- [A2UI messages](https://a2ui.org/concepts/messages/)
- [A2UI web renderer](https://github.com/a2ui-project/a2ui/tree/main/typescript/renderers/lit)

The A2UI project is Apache-2.0 licensed. API message structure is based on its public specification. This pilot does not vendor its source code.
