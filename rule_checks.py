"""The four rule types in data/rules.json. Each check returns (checked, skipped, failures).

checked counts elements the rule could test. skipped counts elements it covers but could not test
(for example a door with no width or a room that is not placed), so missing data is never a silent pass.
"""
from alignment import shift_m
from datafiles import is_number

EPS = 1e-9


def _fail(el, message, baseline_value, current_value, unit, status_change, **extra):
    row = {"element_id": el.get("id"), "element_name": el.get("name"), "category": el.get("category"),
           "message": message, "baseline_value": baseline_value, "current_value": current_value,
           "unit": unit, "status_change": status_change}
    row.update(extra)
    return row


def _status(base, eid, before, failing_before):
    """new: passed before or did not exist. existing: failed before too. no_baseline_value: the baseline
    element has no value for this check (for example a baseline saved before door widths were exported)."""
    if eid in base and before is None:
        return "no_baseline_value"
    return "existing" if failing_before else "new"


def _door_width(el):
    if not el:
        return None, None
    if is_number(el.get("door_clear_width_m")):
        return el["door_clear_width_m"], "clear width"
    if is_number(el.get("door_width_m")):
        return el["door_width_m"], "overall width (the family has no clear width parameter)"
    return None, None


def min_door_width(rule, base, curr, pick):
    limit, checked, skipped, out = rule["value"], 0, 0, []
    for eid, c in curr.items():
        if not pick(c):
            continue
        width, basis = _door_width(c)
        if width is None:
            skipped += 1
            continue
        checked += 1
        if width >= limit - EPS:
            continue
        before, _ = _door_width(base.get(eid))
        failing_before = before is not None and before < limit - EPS
        out.append(_fail(c, f"{basis} is {width:.3f} m, below the {limit:.3f} m minimum", before, width, "m",
                         _status(base, eid, before, failing_before), basis=basis))
    return checked, skipped, out


def _room_area(el):
    room = el.get("room") if el else None
    area = room.get("area_m2") if isinstance(room, dict) else None
    return area if is_number(area) and area > 0 else None


def min_room_area(rule, base, curr, pick):
    minimum, max_drop = rule.get("value"), rule.get("max_drop_pct")
    checked, skipped, out = 0, 0, []
    for eid, c in curr.items():
        if not pick(c):
            continue
        area = _room_area(c)
        if area is None:
            skipped += 1   # not placed or not enclosed, so Revit reports no area
            continue
        checked += 1
        before = _room_area(base.get(eid))
        if is_number(minimum) and area < minimum - EPS:
            failing_before = before is not None and before < minimum - EPS
            out.append(_fail(c, f"area is {area:.2f} m2, below the {minimum:.2f} m2 minimum", before, area, "m2",
                             _status(base, eid, before, failing_before)))
        elif is_number(max_drop) and before:
            drop = 100.0 * (before - area) / before
            if drop > max_drop + EPS:
                out.append(_fail(c, f"area fell {drop:.1f}% from {before:.2f} m2 (limit {max_drop:.1f}%)",
                                 before, area, "m2", "new"))
    return checked, skipped, out


def max_shift(rule, base, curr, pick):
    limit, checked, out = rule["value"], 0, []
    for eid, b in base.items():
        c = curr.get(eid)
        if c is None or not pick(b):
            continue
        checked += 1
        moved = shift_m(b, c)
        if moved > limit + EPS:
            out.append(_fail(c, f"moved {moved:.3f} m, more than the {limit:.3f} m tolerance",
                             b["bounds_min"], c["bounds_min"], "m (bounding box min corner)", "new",
                             measured_value=round(moved, 4)))
    return checked, 0, out


def preserve_element(rule, base, curr, pick):
    openings = bool(rule.get("include_hosted_openings"))
    checked, out = 0, []
    for eid, b in base.items():
        if not pick(b):
            continue
        checked += 1
        host_gone = eid not in curr
        if host_gone:
            out.append(_fail(b, "deleted since baseline", "present", "deleted", None, "new"))
        # Revit deletes a host's doors and windows with it, so list them either way: each needs its own sign-off.
        for oid in (b.get("opening_ids") or []) if openings else []:
            if oid not in curr:
                ob = base.get(oid) or {"id": oid, "name": "Hosted opening"}
                how = "deleted along with its host" if host_gone else "hosted opening deleted from"
                out.append(_fail(ob, f"{how} {b.get('name') or eid}", "present", "deleted",
                                 None, "new", host_id=eid))
    return checked, 0, out


CHECKS = {"min_door_width_m": min_door_width, "min_room_area_m2": min_room_area,
          "max_shift_m": max_shift, "preserve_element": preserve_element}
