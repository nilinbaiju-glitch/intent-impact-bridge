"""Safe loading of the small editable JSON files in data/ (rules.json, carbon_factors.json).

Standard library only. A missing or broken file never raises: the caller gets an error message instead.
"""
import json
import os

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
MAX_CONFIG_BYTES = 512 * 1024


def load_config(name):
    """Return (data, error). data is a dict or None; error is a plain message or None."""
    path = os.path.join(DATA_DIR, name)
    if not os.path.isfile(path):
        return None, f"{name} not found in the data folder."
    if os.path.getsize(path) > MAX_CONFIG_BYTES:
        return None, f"{name} is larger than {MAX_CONFIG_BYTES // 1024} KB."
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as exc:
        return None, f"{name} is not valid JSON: {exc.msg} (line {exc.lineno})."
    except (OSError, UnicodeDecodeError) as exc:
        return None, f"{name} could not be read: {exc}."
    if not isinstance(data, dict):
        return None, f"{name} must hold a JSON object."
    return data, None


def is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) != float("inf")
