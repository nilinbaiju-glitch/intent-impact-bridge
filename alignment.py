"""Baseline geometry alignment: a weighted measure of how far geometry has moved from the baseline.

This is not a measure of design intent. Design decisions are checked by the explicit rules in
data/rules.json (see rules.py). The weights below are returned with every report so they can be inspected.
"""
import math

# Per role: (shift allowed free in m, shift that loses all alignment in m, size change that loses all alignment)
ROLES = {"primary": (0.01, 0.5, 0.2), "secondary": (0.05, 1.0, 0.35),
         "opening": (0.05, 1.5, 0.5), "space": (0.10, 2.0, 0.5)}
CATEGORY_ROLES = {"Walls": "primary", "Roofs": "primary", "Floors": "primary",
                  "Curtain Panels": "secondary", "Doors": "opening", "Rooms": "space"}
TYPE_SWAP_LOSS = 0.3     # share of an element's alignment lost when its type changes
ADDED_WEIGHT = 0.5       # added elements count at this share of their weight, all of it lost
BREAKDOWN_ROWS = 10


def weights():
    """The weighting used, so the percentage is never a black box."""
    return {
        "roles": {r: {"free_shift_m": v[0], "full_loss_shift_m": v[1], "full_loss_size_change_pct": v[2] * 100}
                  for r, v in ROLES.items()},
        "category_default_roles": CATEGORY_ROLES,
        "type_change_loss_pct": TYPE_SWAP_LOSS * 100,
        "added_element_weight_share": ADDED_WEIGHT,
        "element_weight": "intent_weight from Revit (Intent_Weight parameter or category default)",
    }


def dims(el):
    return [hi - lo for lo, hi in zip(el["bounds_min"], el["bounds_max"])]


def shift_m(b, c):
    """Translation in metres. Per axis, both faces must move the same way; a one-sided stretch is a resize."""
    moves = []
    for lo_b, lo_c, hi_b, hi_c in zip(b["bounds_min"], c["bounds_min"], b["bounds_max"], c["bounds_max"]):
        d_lo, d_hi = lo_c - lo_b, hi_c - hi_b
        moves.append(min(abs(d_lo), abs(d_hi)) if d_lo * d_hi > 0 else 0.0)
    return math.hypot(*moves)


def role(el):
    r = str(el.get("intent_role") or "").lower()
    return r if r in ROLES else CATEGORY_ROLES.get(el.get("category"), "secondary")


def compare(b, c, tol):
    """Return (share of alignment kept, reasons, shift_m, size change fraction, type changed)."""
    rl = role(b)
    free, full, size_full = ROLES[rl]
    shift = shift_m(b, c)
    db, dc = dims(b), dims(c)
    resized = max(abs(x - y) for x, y in zip(db, dc)) > tol
    size = max(abs(x - y) / max(x, 0.1) for x, y in zip(db, dc)) if resized else 0.0
    type_changed = bool(b.get("type_name")) and c.get("type_name") not in (None, b.get("type_name"))
    shift_loss = min(1.0, max(0.0, (shift - free) / (full - free))) if shift > tol else 0.0
    size_loss = min(1.0, size / size_full)
    type_loss = TYPE_SWAP_LOSS if type_changed else 0.0
    reasons = []
    if shift_loss:
        reasons.append(f"moved {shift:.2f} m ({rl} full loss at {full:.2f} m)")
    if size_loss:
        reasons.append(f"size changed {size * 100:.0f}% ({rl} full loss at {size_full * 100:.0f}%)")
    if type_loss:
        reasons.append(f"type changed from {b['type_name']} to {c['type_name']}")
    return (1 - shift_loss) * (1 - size_loss) * (1 - type_loss), reasons, shift, size, type_changed


def _row(el, weight, kept, reasons):
    return {"id": el["id"], "name": el.get("name"), "category": el.get("category"), "role": role(el),
            "weight": weight, "retained_pct": round(100 * kept, 1), "lost_weight": weight * (1 - kept),
            "reasons": reasons}


def summarise(rows):
    """Overall percentage, percentage by role and the largest losses."""
    total = sum(r["weight"] for r in rows)
    lost = sum(r["lost_weight"] for r in rows)
    pct = 100.0 * (total - lost) / total if total else 100.0
    by_role = {}
    for r in rows:
        t = by_role.setdefault(r["role"], [0.0, 0.0])
        t[0], t[1] = t[0] + r["weight"] - r["lost_weight"], t[1] + r["weight"]
    drops = sorted((r for r in rows if r["lost_weight"] > 1e-9), key=lambda r: -r["lost_weight"])[:BREAKDOWN_ROWS]
    for r in drops:
        r["lost_weight"] = round(r["lost_weight"], 3)
    return (round(pct, 1),
            {k: round(100 * v[0] / v[1], 1) if v[1] else 100.0 for k, v in sorted(by_role.items())}, drops)


def row_for(b, c, tol):
    """One alignment row plus the change details for an element (c is None when removed)."""
    w = float(b["intent_weight"])
    if c is None:
        return _row(b, w, 0.0, ["removed since baseline"]), None
    kept, reasons, shift, size, type_changed = compare(b, c, tol)
    detail = {"shift_m": round(shift, 3), "size_change_pct": round(size * 100, 1), "type_changed": type_changed,
              "role": role(b), "retained_pct": round(100 * kept, 1), "reasons": reasons,
              "moved": shift > tol, "resized": size > 0}
    return _row(b, w, kept, reasons), detail


def added_row(c):
    return _row(c, ADDED_WEIGHT * float(c["intent_weight"]), 0.0, ["added since baseline"])
