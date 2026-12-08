"""Local A2UI server with fixture and model-generated scenes."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from budget import INITIAL, apply_budget_action, budget_components, budget_update
from pilot_kit.llm import chatgpt_signed_in, make_chat_model, provider_name
from travel import (
    TravelQueryError,
    interpretation_instruction,
    parse_interpretation,
    resolve_travel_parts,
    travel_options,
    ui_message_stream,
)
from travel_form import composed_reply, handle_submission, trip_form
from travel_surface import SURFACE_ID, apply_travel_action, composition_plan

CATALOG = "https://a2ui.org/specification/v1_0/catalogs/basic/catalog.json"
SCENARIOS = {
    "welcome": {
        "title": "Your next conversation starts here",
        "detail": "An agent can assemble a useful interface from a small, structured message.",
        "note": "Choose another example to see a different data model.",
    },
    "status": {
        "title": "Your project is ready to explore",
        "detail": "The server sent new data without changing the component layout.",
        "note": "The renderer binds each text component to the current data model.",
    },
}


def messages(scenario: str) -> list[dict]:
    """Return an A2UI v1.0 surface and data update for a known scenario."""
    return surface_messages(SCENARIOS[scenario])


def surface_messages(data: dict[str, str], *, generated: bool = False) -> list[dict]:
    return [
        {
            "version": "1.0",
            "createSurface": {"surfaceId": "demo", "catalogId": CATALOG},
        },
        {
            "version": "1.0",
            "updateComponents": {
                "surfaceId": "demo",
                "components": [
                    {
                        "id": "root",
                        "component": "Column",
                        "children": ["title", "detail", "note"]
                        + (["regenerate"] if generated else []),
                    },
                    {
                        "id": "title",
                        "component": "Text",
                        "text": {"@path": "/title"},
                    },
                    {"id": "detail", "component": "Text", "text": {"@path": "/detail"}},
                    {"id": "note", "component": "Text", "text": {"@path": "/note"}},
                ]
                + (
                    [
                        {
                            "id": "regenerate",
                            "component": "Button",
                            "child": "regenerate_label",
                            "action": {"event": {"name": "regenerate"}},
                        },
                        {
                            "id": "regenerate_label",
                            "component": "Text",
                            "text": "Generate again",
                        },
                    ]
                    if generated
                    else []
                ),
            },
        },
        {
            "version": "1.0",
            "updateDataModel": {
                "surfaceId": "demo",
                "path": "/",
                "value": data,
            },
        },
    ]


class Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        path = urlparse(self.path).path
        if path not in {"/api/generate", "/api/actions", "/api/travel/chat"}:
            self.send_error(404)
            return
        # Require a header that a cross-origin browser request cannot send without preflight.
        if self.headers.get("X-A2UI-Generate") != "1":
            self.send_error(403)
            return
        if path == "/api/travel/chat":
            self.do_travel_chat()
            return
        if path == "/api/actions":
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 4096:
                    raise ValueError("Invalid action size")
                envelope = json.loads(self.rfile.read(size))
                action = envelope["action"]
                if envelope["version"] != "1.0":
                    raise ValueError("Unknown A2UI version")
                if action["surfaceId"] == SURFACE_ID:
                    self.send_json(200, [apply_travel_action(action)])
                    return
                if action["surfaceId"] == "budget":
                    self.send_json(200, [apply_budget_action(action)])
                    return
                if (
                    action["name"] != "regenerate"
                    or action["surfaceId"] != "demo"
                    or action["sourceComponentId"] != "regenerate"
                ):
                    raise ValueError("Unknown action")
            except ValueError, KeyError, TypeError:
                self.send_json(400, {"error": "Invalid A2UI action."})
                return
        try:
            provider = provider_name()
            if provider == "openai" and not chatgpt_signed_in():
                self.send_json(
                    401,
                    {
                        "error": "Sign in locally with uv run python -m pilot_kit.chatgpt_login."
                    },
                )
                return
            reply = make_chat_model(provider=provider).invoke(
                "Write a short welcome message for an A2UI demo in plain text, up to 40 words. Describe only the welcome screen and its Generate again button."
            )
            detail = reply.text.strip()
            if not detail:
                raise ValueError("Empty model response")
        except Exception:  # noqa: BLE001 - Do not expose provider errors over HTTP.
            self.send_json(
                502,
                {
                    "error": "Generation failed. Check the model and provider credentials."
                },
            )
            return
        updates = surface_messages(
            {
                "title": "Model-generated welcome",
                "detail": detail,
                "note": f"Provider: {provider}",
            },
            generated=True,
        )
        self.send_json(200, updates[-1:] if path == "/api/actions" else updates)

    def do_travel_chat(self) -> None:
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 8192:
                raise ValueError
            body = json.loads(self.rfile.read(size))
            query = body["query"]
            question = body.get("question", "")
            if (
                not isinstance(query, dict)
                or not isinstance(question, str)
                or len(question) > 500
            ):
                raise ValueError
            defaults = {
                key: query[key]
                for key in ("country", "date", "kind", "target", "amount")
            }
            resolve_travel_parts(defaults)
            history = body.get("history", [])
            if not isinstance(history, list) or len(history) > 6:
                raise ValueError
            turns: list[tuple[str, str]] = []
            for turn in history:
                role, content = turn["role"], turn["text"]
                if (
                    role not in ("user", "assistant")
                    or not isinstance(content, str)
                    or len(content) > 220
                ):
                    raise ValueError
                turns.append(("human" if role == "user" else "ai", content))
            previous = body.get("previousPlan")
            if previous is not None:
                if not isinstance(previous, dict):
                    raise TypeError
                previous = composition_plan(previous)
        except TravelQueryError as error:
            self.send_json(400, {"error": str(error)})
            return
        except ValueError, KeyError, TypeError, AttributeError:
            self.send_json(400, {"error": "Invalid travel request."})
            return

        submission = body.get("submission")
        if submission is not None:
            # A submitted form is already structured, so no model call is needed.
            try:
                summary, parts = handle_submission(submission)
            except (ValueError, TypeError) as error:
                self.send_json(400, {"error": str(error)})
                return
            self.send_stream(summary, parts)
            return

        if question.strip():
            try:
                provider = provider_name()
                if provider == "openai" and not chatgpt_signed_in():
                    self.send_json(
                        401,
                        {
                            "error": "Sign in locally with uv run python -m pilot_kit.chatgpt_login."
                        },
                    )
                    return
                reply = (
                    make_chat_model(provider=provider, precise=True)
                    .with_retry(stop_after_attempt=3)
                    .invoke(
                        [
                            ("system", interpretation_instruction(previous)),
                            *turns,
                            ("human", question),
                        ]
                    )
                )
                query = parse_interpretation(reply.text)
            except Exception as error:  # noqa: BLE001 - Keep provider details off the HTTP response.
                self.log_error("model call failed: %s", type(error).__name__)
                self.send_json(
                    502,
                    {"error": "모델 호출에 실패했습니다. 잠시 후 다시 시도해 주세요."},
                )
                return

        try:
            intent = query.get("intent") if question.strip() else "lookup"
            if intent == "compose":
                plan = composition_plan(
                    query, previous if query.get("reuse") is True else None
                )
                summary, parts = composed_reply(plan)
            elif intent == "lookup":
                parts = resolve_travel_parts(query)
                summary = (
                    f"Sample data for {parts[0]['data']['country']} on {query['date']}."
                )
            elif intent == "clarify":
                summary = "어느 도시를 볼까요?"
                parts = [trip_form(query)]
            else:
                summary = "여행에 관한 질문에 답할 수 있습니다."
                parts = []
        except (ValueError, TypeError, KeyError) as error:
            summary = (
                str(error)
                if isinstance(error, (TravelQueryError, ValueError))
                else "도시와 원하는 여행 정보를 다시 알려주세요."
            )
            parts = []

        self.send_stream(summary, parts)

    def send_stream(self, summary: str, parts: list[dict]) -> None:
        frames = ui_message_stream(summary, parts)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("x-vercel-ai-ui-message-stream", "v1")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Content-Length", str(sum(map(len, frames))))
        self.end_headers()
        for frame in frames:
            self.wfile.write(frame)

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/travel/options":
            self.send_json(200, travel_options())
            return
        scenario = (
            path.removeprefix("/api/scenarios/")
            if path.startswith("/api/scenarios/")
            else None
        )
        if scenario == "budget":
            self.send_json(
                200,
                [
                    {
                        "version": "1.0",
                        "createSurface": {"surfaceId": "budget", "catalogId": CATALOG},
                    },
                    {
                        "version": "1.0",
                        "updateComponents": {
                            "surfaceId": "budget",
                            "components": budget_components(),
                        },
                    },
                    budget_update(INITIAL),
                ],
            )
            return
        if scenario not in SCENARIOS:
            self.send_error(404)
            return
        self.send_json(200, messages(scenario))

    def send_json(self, code: int, data: object) -> None:
        payload = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8008), Handler).serve_forever()
