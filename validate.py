"""Structure and limit checks for exported model snapshots (baseline and latest state).

Standard library only. Raises ValueError with a plain message naming the file and element.
"""
from datafiles import is_number

MAX_ELEMENTS = 2000
REQUIRED_KEYS = ("id", "bounds_min", "bounds_max", "intent_weight", "connected_ids")
NUMBER_KEYS = ("intent_weight", "carbon_kg", "area_m2", "volume_m3",
               "door_width_m", "door_clear_width_m", "door_height_m")


def validate_snapshot(data, label):
    """Check structure and limits. Return {id: element} or raise ValueError."""
    if not isinstance(data, dict) or not isinstance(data.get("elements"), list):
        raise ValueError(f"{label}: expected an object with an 'elements' list.")
    elements = data["elements"]
    if len(elements) > MAX_ELEMENTS:
        raise ValueError(f"{label}: {len(elements)} elements exceeds the cap of {MAX_ELEMENTS}.")
    by_id = {}
    for i, el in enumerate(elements):
        if not isinstance(el, dict):
            raise ValueError(f"{label}: element {i} is not an object.")
        missing = [k for k in REQUIRED_KEYS if k not in el]
        if missing:
            raise ValueError(f"{label}: element {el.get('id', i)} is missing keys: {', '.join(missing)}.")
        for key in ("bounds_min", "bounds_max"):
            b = el[key]
            if not (isinstance(b, list) and len(b) == 3 and all(is_number(v) for v in b)):
                raise ValueError(f"{label}: element {el['id']} has an invalid {key} (need 3 numbers).")
        for key in NUMBER_KEYS:
            if el.get(key) is not None and not is_number(el[key]):
                raise ValueError(f"{label}: element {el['id']} has a non-numeric {key}.")
        for key in ("connected_ids", "materials"):
            if key in el and el[key] is not None and not isinstance(el[key], list):
                raise ValueError(f"{label}: element {el['id']} has {key} that is not a list.")
        if el.get("room") is not None and not isinstance(el["room"], dict):
            raise ValueError(f"{label}: element {el['id']} has room data that is not an object.")
        if el["id"] in by_id:
            raise ValueError(f"{label}: duplicate element id {el['id']}.")
        by_id[el["id"]] = el
    return by_id
