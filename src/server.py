"""Local A2UI fixture server. No model or external credentials are required."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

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
    if scenario not in SCENARIOS:
        raise KeyError(scenario)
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
                        "children": ["title", "detail", "note"],
                    },
                    {
                        "id": "title",
                        "component": "Text",
                        "text": {"@path": "/title"},
                    },
                    {"id": "detail", "component": "Text", "text": {"@path": "/detail"}},
                    {"id": "note", "component": "Text", "text": {"@path": "/note"}},
                ],
            },
        },
        {
            "version": "1.0",
            "updateDataModel": {
                "surfaceId": "demo",
                "path": "/",
                "value": SCENARIOS[scenario],
            },
        },
    ]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        path = urlparse(self.path).path
        scenario = (
            path.removeprefix("/api/scenarios/")
            if path.startswith("/api/scenarios/")
            else None
        )
        if scenario not in SCENARIOS:
            self.send_error(404)
            return
        payload = json.dumps(messages(scenario)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8008), Handler).serve_forever()
