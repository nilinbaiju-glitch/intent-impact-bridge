"""Viewer session state for server.py.

The viewer sends a heartbeat while it is open and a stop notice when the page closes. If heartbeats
stop arriving, an idle timeout marks the session stopped instead. The Revit add-in polls status()
and pauses tracking when the state is "stopped". Baseline files are never touched here.
"""
import re
import threading
import time

HEARTBEAT_TIMEOUT_S = 120  # silence for this long counts as closed (browsers slow timers in hidden tabs)
CLOSE_GRACE_S = 6          # a page reload sends a stop notice, then a new heartbeat within this window
MAX_CLIENTS = 20
REVIT_POLL_WINDOW_S = 10   # the add-in polls every 3 s while tracking; silence for this long means paused
_CLIENT_ID = re.compile(r"^[A-Za-z0-9-]{8,64}$")
_revit_seen = None         # monotonic time of the add-in's last poll

_lock = threading.Lock()
_clients = {}  # client id -> monotonic time of the last heartbeat
_closing = {}  # client id -> monotonic time its stop notice arrived
_status = {"state": "waiting", "reason": "no viewer has connected yet", "since": time.time()}


def client_id(payload):
    """Return the client id from a request body, or raise ValueError."""
    cid = payload.get("client") if isinstance(payload, dict) else None
    if not isinstance(cid, str) or not _CLIENT_ID.match(cid):
        raise ValueError("A valid 'client' id is required.")
    return cid


def heartbeat(cid):
    now = time.monotonic()
    with _lock:
        _expire(now)
        if cid not in _clients and len(_clients) >= MAX_CLIENTS:
            oldest = min(_clients, key=_clients.get)
            _clients.pop(oldest)
            _closing.pop(oldest, None)
        _clients[cid] = now
        _closing.pop(cid, None)
        _set("active", "viewer open")
        return _snapshot()


def stop(cid):
    """Mark one viewer as closing. It counts as gone after CLOSE_GRACE_S unless it sends another heartbeat."""
    with _lock:
        if cid in _clients:
            _closing[cid] = time.monotonic()
        return _snapshot()


def status(from_revit=False):
    """Current state. The add-in polls with from_revit=True, which marks Revit tracking as active."""
    global _revit_seen
    now = time.monotonic()
    with _lock:
        if from_revit:
            _revit_seen = now
        _expire(now)
        return _snapshot()


def _expire(now):
    closed = timed_out = False
    for cid, t in list(_closing.items()):
        if now - t >= CLOSE_GRACE_S:
            _closing.pop(cid)
            _clients.pop(cid, None)
            closed = True
    for cid, t in list(_clients.items()):
        if now - t > HEARTBEAT_TIMEOUT_S:
            _clients.pop(cid)
            _closing.pop(cid, None)
            timed_out = True
    if _status["state"] == "active" and not _clients:
        if timed_out and not closed:
            _set("stopped", f"no heartbeat from the viewer for {HEARTBEAT_TIMEOUT_S} seconds")
        else:
            _set("stopped", "the viewer was closed")


def _set(state, reason):
    if _status["state"] != state:
        _status.update(state=state, reason=reason, since=time.time())


def _snapshot():
    age = None if _revit_seen is None else time.monotonic() - _revit_seen
    return {"state": _status["state"], "reason": _status["reason"], "since": _status["since"],
            "viewers": len(_clients) - len(_closing), "heartbeat_timeout_s": HEARTBEAT_TIMEOUT_S,
            "revit_tracking": age is not None and age <= REVIT_POLL_WINDOW_S,
            "revit_seen_s_ago": None if age is None else round(age, 1)}
