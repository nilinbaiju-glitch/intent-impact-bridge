"""A small model in the same shape the Revit add-in writes, plus the edits the end-to-end tests apply.

Ids follow the add-in: Revit UniqueIds. Quantities are chosen so expected carbon is easy to check by hand:
the primary wall holds 3.0 m3 of concrete, the partition 1.5 m3 of plasterboard, the door 0.1 m3 of timber.
The floor has no material layers, so it must be reported as unmeasured, never as zero carbon.
"""
import copy

W1, W2, D1, R1, F1 = "wall-primary-0001", "wall-partition-0002", "door-0003", "room-0004", "floor-0005"


def _el(eid, cat, name, lo, hi, **extra):
    el = {"id": eid, "category": cat, "name": name, "type_name": name, "bounds_min": lo, "bounds_max": hi,
          "intent_weight": 0.8, "connected_ids": [], "phase_created": "New Construction"}
    el.update(extra)
    return el


def model(scope="Main Building", truncated=False, links=()):
    els = [
        _el(W1, "Walls", "Exterior - 300mm Concrete", [0, 0, 0], [5, 0.3, 3], intent_role="primary",
            quantity_source="material_layers", opening_ids=[D1], opening_count=1, connected_ids=[R1, F1],
            materials=[{"material_name": "Concrete, Cast-in-Place", "volume_m3": 3.0, "area_m2": 15.0}]),
        _el(W2, "Walls", "Interior - 100mm Partition", [0, 4, 0], [5, 4.1, 3], intent_role="secondary",
            quantity_source="material_layers", connected_ids=[R1],
            materials=[{"material_name": "Gypsum Wall Board", "volume_m3": 1.5, "area_m2": 15.0}]),
        _el(D1, "Doors", "0900 x 2100mm", [1, 0, 0], [1.9, 0.3, 2.1], family_name="M_Single-Flush",
            host_id=W1, door_width_m=0.9, door_height_m=2.1, quantity_source="material_layers",
            materials=[{"material_name": "Door - Panel Timber", "volume_m3": 0.1}], connected_ids=[W1]),
        _el(R1, "Rooms", "1 Office", [0, 0.3, 0], [5, 4, 3], connected_ids=[W1, W2],
            room={"number": "1", "name": "Office", "area_m2": 18.5, "boundary_ids": [W1, W2]}),
        _el(F1, "Floors", "Generic Floor", [0, 0, -0.3], [5, 4.1, 0], quantity_source="unmeasured"),
    ]
    n = len(els)
    return {
        "metadata": {"project_name": "E2E", "source": f"scope box {scope}", "scope_box": scope,
                     "truncated": truncated, "max_elements": 1500, "element_count": n, "exporter": "revit_addin"},
        "coverage": {"scope_box_name": scope, "exported_count": 1500 if truncated else n, "element_cap": 1500,
                     "truncated": truncated, "excluded_links": list(links), "excluded_link_count": len(links),
                     "skipped_elements_count": 0, "included_categories": ["Walls", "Doors", "Rooms", "Floors"],
                     "phases_detected": ["New Construction"]},
        "elements": els,
    }


def _find(snap, eid):
    return next(e for e in snap["elements"] if e["id"] == eid)


def shift(snap, ids, dx=0.0, dy=0.0):
    """A pure move: bounds (and any mesh vertices) shift, nothing else changes."""
    out = copy.deepcopy(snap)
    for eid in ids:
        el = _find(out, eid)
        for key in ("bounds_min", "bounds_max"):
            el[key] = [el[key][0] + dx, el[key][1] + dy, el[key][2]]
        if isinstance(el.get("vertices"), list):
            el["vertices"] = [v + (dx if i % 3 == 0 else dy if i % 3 == 1 else 0) for i, v in enumerate(el["vertices"])]
    return out


def edit(snap, eid, **changes):
    out = copy.deepcopy(snap)
    _find(out, eid).update(copy.deepcopy(changes))
    return out


def room_area(snap, area):
    out = copy.deepcopy(snap)
    _find(out, R1)["room"]["area_m2"] = area
    return out
