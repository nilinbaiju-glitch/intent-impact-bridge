"""Baseline slots for server.py.

The Revit add-in saves up to 3 baselines as data/baseline_1.json to baseline_3.json and lists them in
data/baselines_index.json. When no slot has been saved, data/baseline_state.json (written by the Dynamo
exporter) is used. Nothing here writes or deletes files.
"""
import json
import os

MAX_SLOTS = 3
MAX_INDEX_BYTES = 1024 * 1024
DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
INDEX_PATH = os.path.join(DATA_DIR, "baselines_index.json")
LEGACY_PATH = os.path.join(DATA_DIR, "baseline_state.json")


def slot_path(n):
    return os.path.join(DATA_DIR, f"baseline_{n}.json")


def _text(value, limit=120):
    return value[:limit] if isinstance(value, str) else ""


def _raw_index():
    try:
        if os.path.getsize(INDEX_PATH) > MAX_INDEX_BYTES:
            return {}
        with open(INDEX_PATH, encoding="utf-8-sig") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}  # missing or damaged index: fall back on the slot files themselves


def _slot_number(value):
    return value if isinstance(value, int) and not isinstance(value, bool) and 1 <= value <= MAX_SLOTS else None


def read_index():
    """Saved slots whose files exist, and the slot used by default. Never raises."""
    raw = _raw_index()
    entries = {}
    for s in raw.get("slots") if isinstance(raw.get("slots"), list) else []:
        n = _slot_number(s.get("slot")) if isinstance(s, dict) else None
        if n and n not in entries:
            entries[n] = s
    slots = []
    for n in range(1, MAX_SLOTS + 1):
        if not os.path.isfile(slot_path(n)):
            continue
        s = entries.get(n, {})
        count = s.get("element_count")
        slots.append({"slot": n, "label": _text(s.get("label")) or f"Slot {n}",
                      "timestamp": _text(s.get("timestamp"), 40), "scope_box": _text(s.get("scope_box")),
                      "element_count": count if isinstance(count, int) and not isinstance(count, bool) else None})
    active = _slot_number(raw.get("active_slot"))
    if active not in [s["slot"] for s in slots]:
        active = max(slots, key=lambda s: (s["timestamp"], s["slot"]))["slot"] if slots else None
    return {"max_slots": MAX_SLOTS, "active_slot": active, "slots": slots, "legacy": os.path.isfile(LEGACY_PATH)}


def resolve(requested=None):
    """Return (path or None, label, slot or None) for the baseline to compare against.

    Raises ValueError for a slot request that is malformed, out of range or empty.
    """
    index = read_index()
    by_slot = {s["slot"]: s for s in index["slots"]}
    if requested not in (None, ""):
        try:
            n = int(requested)
        except (TypeError, ValueError):
            raise ValueError(f"Baseline slot must be a number from 1 to {MAX_SLOTS}.")
        if not 1 <= n <= MAX_SLOTS:
            raise ValueError(f"Baseline slot must be a number from 1 to {MAX_SLOTS}.")
        if n not in by_slot:
            raise ValueError(f"Baseline slot {n} is empty. Save a baseline into it from Revit first.")
        return slot_path(n), by_slot[n]["label"], n
    n = index["active_slot"]
    if n:
        return slot_path(n), by_slot[n]["label"], n
    if index["legacy"]:
        return LEGACY_PATH, "baseline_state.json", None
    return None, "none saved", None
