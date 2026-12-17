"""Self-tests for the scorer. Run: python scorer.py (or python selftest.py). Exits 1 if any test fails.

The tests use a small in-memory model and fixed rules and factors, so editing data/rules.json or
data/carbon_factors.json does not change the results. Test 0 checks that those two files load cleanly.
"""
import copy
import sys

import carbon
import rules
from scorer import diff_and_score

RULES = [
    {"id": "door_width", "type": "min_door_width_m", "value": 0.80, "applies_to": {"category": "Doors"},
     "reason": "Approved Doc M accessible door width"},
    {"id": "room_area", "type": "min_room_area_m2", "value": 6.5, "max_drop_pct": 10,
     "applies_to": {"category": "Rooms"}, "reason": "Rooms keep their briefed area"},
    {"id": "grid_lock", "type": "max_shift_m", "value": 0.025, "applies_to": {"role": "primary"},
     "reason": "Primary structural grid lock"},
    {"id": "partitions", "type": "max_shift_m", "value": 0.30, "applies_to": {"role": "secondary"},
     "reason": "Internal partitions may move up to 300 mm"},
    {"id": "keep_primary", "type": "preserve_element", "include_hosted_openings": True,
     "applies_to": {"role": "primary"}, "reason": "Deleting primary elements needs sign-off"},
]
FACTORS = {"source": "selftest", "lifecycle_stage": "A1-A3", "factors": [
    {"id": "timber", "keywords": ["timber"], "per_m3": 200, "per_m2": None},
    {"id": "concrete", "keywords": ["concrete"], "per_m3": 250, "per_m2": None}]}


def _el(eid, cat, role, lo, hi, **extra):
    el = {"id": eid, "category": cat, "name": eid, "intent_role": role, "bounds_min": lo, "bounds_max": hi,
          "intent_weight": 0.8, "connected_ids": []}
    el.update(extra)
    return el


def _model():
    wall = lambda eid, role, y: _el(eid, "Walls", role, [0, y, 0], [5, y + 0.2, 3],
                                    materials=[{"material_name": "Concrete", "volume_m3": 3.0, "area_m2": 15.0}],
                                    opening_ids=["D1"] if eid == "W1" else [], connected_ids=["R1"])
    return {"elements": [
        wall("W1", "primary", 0), wall("W2", "secondary", 4),
        _el("D1", "Doors", None, [1, 0, 0], [1.9, 0.2, 2.1], door_width_m=0.9, host_id="W1",
            materials=[{"material_name": "Timber", "volume_m3": 0.1}], connected_ids=["W1"]),
        _el("R1", "Rooms", None, [0, 0.2, 0], [5, 4, 3], connected_ids=["W1", "W2"],
            room={"number": "1", "name": "Office", "area_m2": 19.0, "boundary_ids": ["W1", "W2"]}),
        _el("F1", "Floors", None, [0, 0, -0.3], [5, 4.2, 0]),   # no materials: must be unmeasured
    ]}


def _find(data, eid):
    return next(e for e in data["elements"] if e["id"] == eid)


def _move(el, dx=0.0, dy=0.0):
    el["bounds_min"] = [el["bounds_min"][0] + dx, el["bounds_min"][1] + dy, el["bounds_min"][2]]
    el["bounds_max"] = [el["bounds_max"][0] + dx, el["bounds_max"][1] + dy, el["bounds_max"][2]]


def _failed(report):
    return sorted({f["rule_id"] for f in report["rule_results"]["failures"]})


def main():
    results = []
    check = lambda name, ok, detail="": results.append((name, bool(ok), detail))

    _, rule_errors = rules.load_rules()
    _, factor_errors = carbon.load_factors()
    check("0. data/rules.json and data/carbon_factors.json load with no errors",
          not rule_errors and not factor_errors, "; ".join(rule_errors + factor_errors))

    rules.load_rules = lambda: (copy.deepcopy(RULES), [])
    carbon.load_factors = lambda: (copy.deepcopy(FACTORS), [])
    base = _model()

    cur = copy.deepcopy(base)
    _move(_find(cur, "W1"), dx=0.05)               # 50 mm move of a primary wall
    _find(cur, "D1")["door_width_m"] = 0.75        # door narrowed below 0.80 m
    r = diff_and_score(base, copy.deepcopy(cur))
    check("a. small primary move and narrower door fail grid lock and door width",
          _failed(r) == ["door_width", "grid_lock"], f"failed rules: {_failed(r)}")

    cur = copy.deepcopy(base)
    _move(_find(cur, "W2"), dy=-0.25)              # partition moves 250 mm into the room
    _find(cur, "R1")["room"]["area_m2"] = 17.75    # Revit recomputes the room area
    r = diff_and_score(base, copy.deepcopy(cur))
    rows = r["room_area_deltas"]
    check("b. wall shift reports the room area change and its moved boundary",
          len(rows) == 1 and rows[0]["delta_m2"] == -1.25 and rows[0]["changed_boundary_ids"] == ["W2"],
          f"room_area_deltas: {rows}")
    check("b. partition inside its 300 mm tolerance and a 6.6% area drop both pass",
          _failed(r) == [], f"failed rules: {_failed(r)}")
    check("c. pure move leaves the carbon delta at exactly 0.0",
          r["carbon_delta_kg"] == 0.0 and all(c["carbon_change_kg"] == 0.0 for c in r["changed"]),
          f"carbon_delta_kg {r['carbon_delta_kg']}")

    cur = copy.deepcopy(base)
    _find(cur, "W1")["materials"][0]["material_name"] = "Timber"   # concrete swapped for timber
    r = diff_and_score(base, cur)
    check("c. material swap changes carbon by 3 m3 x (200 - 250) = -150 kg",
          r["carbon_delta_kg"] == -150.0, f"carbon_delta_kg {r['carbon_delta_kg']}")
    audit = r["carbon_audit"]
    check("d. element with no quantities is unmeasured, not zero",
          audit["unmeasured_element_count"] == 1 and _find(cur, "F1").get("carbon_kg_calc") is None
          and r["current_carbon_kg"] == 3 * 200 + 3 * 250 + 0.1 * 200, f"audit: {audit}")

    cur = copy.deepcopy(base)
    cur["elements"] = [e for e in cur["elements"] if e["id"] != "D1"]
    r = diff_and_score(base, cur)
    check("e. deleting a hosted door fails the preserve rule", _failed(r) == ["keep_primary"],
          f"failed rules: {_failed(r)}")

    for name, ok, detail in results:
        print(("PASS  " if ok else "FAIL  ") + name + ("" if ok or not detail else f"\n      {detail}"))
    failed = sum(not ok for _, ok, _ in results)
    print(f"\n{len(results) - failed} passed, {failed} failed.")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
