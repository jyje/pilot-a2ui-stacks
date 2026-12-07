<div align="center">

# jyje/pilot-a2ui-stacks

🧪 A small, reproducible pilot for agent-generated interfaces.

[English](README.md) / [한국어](README-ko.md)

</div>

## Overview

A Python fixture API returns A2UI 1.0 messages. The official `@a2ui/web_core` message processor and `@a2ui/lit` renderer turn those messages into a browser surface. Switching examples exercises surface creation, component layout and data binding without model credentials. This is a protocol demonstration, not a live agent or an action round-trip.

## Run locally

In one terminal: `cd src && uv sync && uv run python server.py`.

In another: `cd web && pnpm install --frozen-lockfile && pnpm dev`, then open the URL printed by Vite.

Click **Generate with an LLM** to populate the same A2UI surface with model-generated text. Copy `.env.sample` to `.env` and choose `LLM_PROVIDER=openai` or `nim`. For ChatGPT, sign in from `src/` with `uv run python -m pilot_kit.chatgpt_login`. This uses experimental, unofficial LangChain OAuth. For hosted NIM, set `NVIDIA_API_KEY` locally. Use `LLM_MODEL` to override the provider default.

Click **Generate again** inside the preview to send an A2UI action and update the current surface.

Open **Travel data** for the AI SDK chat example. Select a country and snapshot date to view up to seven daily weather and currency records, or submit a natural-language lookup through the configured model. The data is synthetic.

In **여행 채팅**, ask for an itinerary, weather, malls, a map, exchange rates, or a fuel estimate. The model selects the cities and sections, then the chat renders the resulting A2UI surface inline. [Components and data sources](docs/02-travel-components-ko.md)

## Verify

`cd src && uv run ruff check . && uv run ruff format --check . && uv run ty check . && uv run pytest` and `cd web && pnpm exec playwright install chromium && pnpm test && pnpm build`.

## References

- [A2UI client integration](https://a2ui.org/guides/client-integration/)
- [A2UI messages](https://a2ui.org/concepts/messages/)
- [A2UI web renderer](https://github.com/a2ui-project/a2ui/tree/main/typescript/renderers/lit)

The A2UI project is Apache-2.0 licensed. API message structure is based on its public specification. This pilot does not vendor its source code.
