"""Local server: serves ./viewer and the JSON API used by the viewer and the Revit add-in.

GET  /api/state[?baseline=N]  current model diffed against baseline slot N (1 to 3), or the active one.
                              impact holds rule_results, room_area_deltas and carbon_audit; coverage is top level
GET  /api/report[?format=md|json&baseline=N]  design review summary (Markdown by default)
GET  /api/config              checks data/rules.json and data/carbon_factors.json and lists any problems
GET  /api/baselines           saved baseline slots
GET  /api/session             viewer session and Revit tracking state (the add-in adds ?client=revit)
GET  /api/info                identifies this server, so the add-in can tell it from a stale copy
POST /api/session/heartbeat   sent by the viewer while it is open
POST /api/session/stop        sent by the viewer when the page closes

Errors come back as JSON: error (message), error_code, file and hint. Standard library only.
Run with: python server.py
"""
import json
import os
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import baselines
import session
from report import config_status, review_report
from state import ROOT, StateError, build_state

HOST, PORT = "127.0.0.1", 8000
VIEWER_DIR = os.path.join(ROOT, "viewer")
MAX_BODY_BYTES = 1024
ALLOWED_ORIGINS = {f"http://{HOST}:{PORT}", f"http://localhost:{PORT}"}
API_VERSION = 2


def server_info():
    return {"app": "intent-impact-bridge", "api": API_VERSION, "pid": os.getpid(), "root": ROOT}


def error(message, code, hint=None):
    return {"error": message, "error_code": code, "file": None, "hint": hint}


class Server(ThreadingHTTPServer):
    # On Windows, address reuse lets a second server bind the same port silently, so two copies
    # answer at random. Turning it off there makes a busy port fail at once with a clear message.
    allow_reuse_address = os.name != "nt"
    daemon_threads = True


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=VIEWER_DIR, **kwargs)

    def end_headers(self):
        # Viewer files: the browser must check with the server on every load, so after an update it
        # never mixes new and old cached modules (that stops the viewer at "Waiting for data").
        if not self.path.startswith("/api/"):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, fmt, *args):
        if not self.path.startswith("/api/session"):  # heartbeats would flood the console
            super().log_message(fmt, *args)

    def _send_json(self, status, payload):
        """JSON for dicts; a str payload is sent as a Markdown file."""
        is_text = isinstance(payload, str)
        body = (payload if is_text else json.dumps(payload)).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/markdown; charset=utf-8" if is_text else "application/json; charset=utf-8")
        if is_text:
            self.send_header("Content-Disposition", 'inline; filename="design-review.md"')
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _respond(self, make_payload):
        try:
            self._send_json(200, make_payload())
        except StateError as exc:
            self._send_json(400, exc.payload())
        except ValueError as exc:
            self._send_json(400, error(str(exc), "bad_request"))
        except Exception as exc:  # last resort: never drop the connection silently
            self._send_json(500, error(f"Unexpected server error: {exc}", "server_error", "See the server console."))

    def _read_json_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ValueError("Content-Length is not a number.")
        if not 0 < length <= MAX_BODY_BYTES:
            raise ValueError(f"Request body must be 1 to {MAX_BODY_BYTES} bytes.")
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ValueError("Request body is not valid JSON.")

    def do_GET(self):
        url = urlsplit(self.path)
        query = parse_qs(url.query)
        if url.path == "/api/state":
            return self._respond(lambda: build_state(query.get("baseline", [None])[0]))
        if url.path == "/api/report":
            return self._respond(lambda: review_report(query))
        if url.path == "/api/config":
            return self._respond(config_status)
        if url.path == "/api/baselines":
            return self._respond(baselines.read_index)
        if url.path == "/api/session":
            from_revit = query.get("client", [""])[0] == "revit"
            return self._respond(lambda: session.status(from_revit))
        if url.path == "/api/info":
            return self._respond(server_info)
        if url.path.startswith("/api/"):
            return self._send_json(404, error("Not found.", "not_found"))
        return super().do_GET()

    def do_POST(self):
        routes = {"/api/session/heartbeat": session.heartbeat, "/api/session/stop": session.stop}
        action = routes.get(urlsplit(self.path).path)
        if action is None:
            return self._send_json(404, error("Not found.", "not_found"))
        origin = self.headers.get("Origin")
        if origin and origin not in ALLOWED_ORIGINS:  # other web pages may not stop the session
            return self._send_json(403, error("Origin not allowed.", "forbidden"))
        self._respond(lambda: action(session.client_id(self._read_json_body())))


def main():
    if not os.path.isdir(VIEWER_DIR):
        print(f"Note: {VIEWER_DIR} does not exist yet; static files will return 404.")
    try:
        server = Server((HOST, PORT), Handler)
    except OSError as exc:
        print(f"Cannot listen on {HOST}:{PORT}: {exc.strerror or exc}.\n"
              "Another program, often an older server.py, is using the port. Close it and try again, "
              "or use Launch and track in Revit, which offers to close a stale server for you.")
        sys.exit(1)
    print(f"Serving on http://{HOST}:{PORT}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
