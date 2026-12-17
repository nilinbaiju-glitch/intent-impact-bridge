"""Test harness for test_e2e.py: a temporary copy of the project with its own server on a free port.

The copy means data/ and any server already running on port 8000 are never touched.
"""
import glob
import json
import os
import shutil
import sys
import tempfile
import threading
import urllib.error
import urllib.request

import e2e_fixture as fx

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix="iib_e2e_")
for py in glob.glob(os.path.join(SRC, "*.py")):
    shutil.copy(py, TMP)
shutil.copytree(os.path.join(SRC, "viewer"), os.path.join(TMP, "viewer"))
os.makedirs(os.path.join(TMP, "data"))
for name in ("rules.json", "carbon_factors.json"):
    shutil.copy(os.path.join(SRC, "data", name), os.path.join(TMP, "data", name))
sys.path.insert(0, TMP)
import server  # noqa: E402  (imported from the copy, so it reads the copy's data folder)

server.Handler.log_message = lambda *args: None  # keep the test output to results only
srv = server.Server(("127.0.0.1", 0), server.Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}"
results = []


def write(name, data):
    with open(os.path.join(TMP, "data", name), "w", encoding="utf-8") as f:
        json.dump(data, f)


def get(path):
    try:
        with urllib.request.urlopen(BASE + path, timeout=30) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8")


def run(current, baseline=None):
    """Save baseline slot 1 and the current export, then return /api/state and the Markdown report."""
    base = baseline or fx.model()
    write("baseline_1.json", base)
    write("baselines_index.json", {"max_slots": 3, "active_slot": 1, "slots": [
        {"slot": 1, "file": "baseline_1.json", "label": "E2E baseline", "timestamp": "2026-12-15T09:00:00Z"}]})
    write("latest_state.json", current)
    status, body = get("/api/state")
    assert status == 200, body[:300]
    return json.loads(body), get("/api/report")[1]


def check(name, ok, detail=""):
    results.append(ok)
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else f"\n      {detail}"))


def rule(state, rid):
    return next(r for r in state["impact"]["rule_results"]["rules"] if r["id"] == rid)


def fails(state, rid):
    return {f["element_id"]: f for f in state["impact"]["rule_results"]["failures"] if f["rule_id"] == rid}



def finish():
    """Stop the server, remove the copy and return the exit code."""
    srv.shutdown()
    shutil.rmtree(TMP, ignore_errors=True)
    print(f"\n{sum(results)} passed, {len(results) - sum(results)} failed.")
    return 0 if all(results) else 1
