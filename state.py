"""Builds the /api/state payload: the current model state diffed against the chosen baseline.

Standard library only. Used by server.py and report.py. Every input problem becomes a StateError with
a code, the file involved and a hint, so the viewer can say what went wrong instead of failing.
"""
import json
import os
import time

import baselines
from scorer import diff_and_score

ROOT = os.path.dirname(os.path.abspath(__file__))
LATEST_PATH = os.path.join(ROOT, "data", "latest_state.json")
MAX_FILE_BYTES = 20 * 1024 * 1024  # refuse very large files before parsing
RETRY_WAIT_S = 0.25                # a file being replaced by Revit can fail to parse once


class StateError(Exception):
    """A problem with the input files that the client should see as a 400."""

    def __init__(self, message, code="bad_input", file=None, hint=None):
        super().__init__(message)
        self.code, self.file, self.hint = code, file, hint

    def payload(self):
        return {"error": str(self), "error_code": self.code, "file": self.file, "hint": self.hint}


def _read_json(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def _load_json(path):
    name = os.path.basename(path)
    if not os.path.isfile(path):
        raise StateError(f"{name} not found.", "file_missing", name, "Use Launch and track or Save baseline in Revit.")
    if os.path.getsize(path) > MAX_FILE_BYTES:
        raise StateError(f"{name} is larger than {MAX_FILE_BYTES // (1024 * 1024)} MB.", "file_too_large", name,
                         "Use a smaller scope box in Revit.")
    for attempt in (1, 2):
        try:
            data = _read_json(path)
            break
        except json.JSONDecodeError as exc:
            if attempt == 2:
                raise StateError(f"{name} is not valid JSON: {exc.msg} (line {exc.lineno}).", "invalid_json", name,
                                 "Export again from Revit. If it keeps failing, the file was edited by hand.")
            time.sleep(RETRY_WAIT_S)
        except (OSError, UnicodeDecodeError) as exc:
            raise StateError(f"{name} could not be read: {exc}.", "read_failed", name, "Check the file is not locked.")
    if not isinstance(data, dict) or not isinstance(data.get("elements"), list):
        raise StateError(f"{name} has no 'elements' list.", "invalid_snapshot", name, "Export again from Revit.")
    return data


def _meta(data):
    m = data.get("metadata") if isinstance(data, dict) else None
    return m if isinstance(m, dict) else {}


def _coverage(data):
    c = data.get("coverage") if isinstance(data, dict) else None
    return c if isinstance(c, dict) else None


def _extra_warnings(baseline_path, baseline, latest):
    if baseline_path is None:
        return ["No baseline saved yet, so the model is compared with itself. Use Save baseline in Revit."]
    b, l, out = _meta(baseline), _meta(latest), []
    if b.get("source") and l.get("source") and b["source"] != l["source"]:
        out.append(f"The baseline covers {b['source']} but the current export covers {l['source']}. "
                   "Elements outside the overlap show as added or removed.")
    if b.get("project_name") and l.get("project_name") and b["project_name"] != l["project_name"]:
        out.append(f"The baseline is from {b['project_name']} but the current export is from {l['project_name']}.")
    cov, b_cov = _coverage(latest), _coverage(baseline) or {}
    if b.get("truncated") or l.get("truncated") or b_cov.get("truncated") or (cov or {}).get("truncated"):
        cap = (cov or b_cov).get("element_cap") or l.get("max_elements") or "the"
        out.append(f"An export hit the {cap} element cap, so some elements are missing from the comparison. "
                   "This is not a full check of the scope.")
    if cov is None:
        out.append("The current export has no coverage record. Update the Revit add-in and export again.")
        return out
    links, n_links = cov.get("excluded_links") or [], cov.get("excluded_link_count") or 0
    if n_links:
        shown = ", ".join(str(x) for x in links[:3]) + (" and others" if len(links) > 3 else "")
        out.append(f"{n_links} linked models are not analysed: {shown}.")
    if cov.get("skipped_elements_count"):
        out.append(f"{cov['skipped_elements_count']} elements were skipped because Revit gave them no usable geometry.")
    return out


def build_state(requested_slot=None):
    """Load the current state and the chosen baseline, diff them and return the combined payload."""
    try:
        baseline_path, baseline_label, slot = baselines.resolve(requested_slot)
    except ValueError as exc:
        raise StateError(str(exc), "bad_slot", None, "Pick a saved slot from the baseline list.")
    latest_path = LATEST_PATH if os.path.isfile(LATEST_PATH) else baseline_path
    if latest_path is None:
        raise StateError("No model state found yet.", "no_state", None, "Use Launch and track or Save baseline in Revit.")
    latest = _load_json(latest_path)
    baseline = _load_json(baseline_path or latest_path)
    names = (os.path.basename(baseline_path or latest_path), os.path.basename(latest_path))
    try:
        impact = diff_and_score(baseline, latest, labels=names)
    except ValueError as exc:
        raise StateError(str(exc), "invalid_snapshot", None, "Export again from Revit or save a new baseline.")
    impact.setdefault("warnings", []).extend(_extra_warnings(baseline_path, baseline, latest))
    b_meta = _meta(baseline) if baseline_path else {}
    return {
        "metadata": _meta(latest),
        "coverage": _coverage(latest),
        "baseline_coverage": _coverage(baseline) if baseline_path else None,
        "elements": latest["elements"],
        "baseline_elements": baseline["elements"],
        "impact": impact,
        "latest_source": os.path.basename(latest_path),
        "latest_mtime": os.path.getmtime(latest_path),
        "baseline_slot": slot,
        "baseline_label": baseline_label,
        "baseline_timestamp": b_meta.get("timestamp"),
        "baseline_scope": b_meta.get("source"),
        "baseline_mtime": os.path.getmtime(baseline_path) if baseline_path else None,
    }
