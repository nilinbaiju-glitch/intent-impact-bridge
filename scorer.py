"""Diff a current model state against a baseline and report the impact.

Standard library only. The decision signal is rule_results: explicit pass/fail rules from
data/rules.json (rules.py). Carbon comes from exported material quantities and data/carbon_factors.json
(carbon.py). baseline_geometry_alignment_pct is a weighted displacement measure (alignment.py) and is
not a measure of design intent. Run this file directly for the self-tests in selftest.py.
"""
from collections import deque

import alignment
from carbon import CARBON_TOL_KG, carbon_report
from datafiles import is_number
from rules import run_rules
from validate import validate_snapshot as _validate

ALIGNMENT_LIMIT_PCT = 80.0
BLAST_LIMIT = 4
MAX_HOPS = 2
ROOM_AREA_TOL_M2 = 0.01
MAX_ROOM_ROWS = 100


def _blast_radius(changed_ids, graphs):
    """Follow connected_ids 1 to MAX_HOPS hops out from changed elements."""
    seen, reached = set(changed_ids), set()
    queue = deque((cid, 0) for cid in changed_ids)
    while queue:
        node, depth = queue.popleft()
        if depth == MAX_HOPS:
            continue
        for graph in graphs:
            for nxt in graph.get(node, {}).get("connected_ids") or []:
                if nxt not in seen:
                    seen.add(nxt)
                    reached.add(nxt)
                    queue.append((nxt, depth + 1))
    return sorted(reached)


def _room_area_deltas(base, curr, changed_ids):
    """Rooms whose area changed or whose bounding elements changed."""
    rows = []
    for eid, c in curr.items():
        b = base.get(eid)
        br, cr = (b or {}).get("room"), c.get("room")
        if not isinstance(br, dict) or not isinstance(cr, dict):
            continue
        ba, ca = br.get("area_m2"), cr.get("area_m2")
        if not is_number(ba) or not is_number(ca):
            continue
        b_ids, c_ids = set(br.get("boundary_ids") or []), set(cr.get("boundary_ids") or [])
        moved = sorted((b_ids | c_ids) & changed_ids)
        if abs(ca - ba) < ROOM_AREA_TOL_M2 and not moved and b_ids == c_ids:
            continue
        rows.append({"id": eid, "number": cr.get("number"), "name": cr.get("name"),
                     "baseline_area_m2": ba, "current_area_m2": ca, "delta_m2": round(ca - ba, 3),
                     "delta_pct": round(100.0 * (ca - ba) / ba, 1) if ba else None,
                     "changed_boundary_ids": moved, "boundary_set_changed": b_ids != c_ids})
    return sorted(rows, key=lambda r: -abs(r["delta_m2"]))[:MAX_ROOM_ROWS]


def diff_and_score(baseline_data, current_data, move_tolerance_m=0.01, labels=("baseline", "current")):
    """Compare current against baseline and return the review report. labels name the inputs in errors."""
    base = _validate(baseline_data, labels[0])
    curr = _validate(current_data, labels[1])
    carbon = carbon_report(base, curr)
    added = sorted(set(curr) - set(base))
    removed = sorted(set(base) - set(curr))
    changed, rows = [], []
    for eid, b in base.items():
        c = curr.get(eid)
        row, detail = alignment.row_for(b, c, move_tolerance_m)
        rows.append(row)
        if detail is None:
            continue
        kg_b, kg_c = b["carbon_kg_calc"], c["carbon_kg_calc"]
        carbon_diff = kg_c - kg_b if kg_b is not None and kg_c is not None else 0.0
        # Only compare materials when both snapshots have them (older baselines do not).
        materials_changed = "materials" in b and "materials" in c and b["materials"] != c["materials"]
        moved, resized = detail.pop("moved"), detail.pop("resized")
        if moved or resized or detail["type_changed"] or materials_changed or abs(carbon_diff) > CARBON_TOL_KG:
            changed.append({"id": eid, **detail, "materials_changed": materials_changed,
                            "carbon_change_kg": round(carbon_diff, 1)})
    rows.extend(alignment.added_row(curr[eid]) for eid in added)
    pct, by_role, drops = alignment.summarise(rows)
    blast = _blast_radius([c["id"] for c in changed] + added + removed, (curr, base))
    rule_results = run_rules(base, curr)
    audit = carbon["carbon_audit"]

    warnings = []
    if rule_results["failed_count"]:
        warnings.append(f"{rule_results['failed_count']} of {rule_results['rule_count']} design rules failed "
                        f"({rule_results['new_failure_count']} new since the baseline).")
    warnings += rule_results["rule_errors"] + audit["factor_errors"]
    if audit["not_comparable_count"]:
        warnings.append(f"{audit['not_comparable_count']} elements have material quantities in only one snapshot, "
                        "so their carbon is left out of the delta. Save a new baseline to compare them.")
    if audit["unmeasured_element_count"]:
        warnings.append(f"{audit['unmeasured_element_count']} elements have no carbon figure (no quantities or "
                        "no matching factor). They are not counted as zero.")
    if pct < ALIGNMENT_LIMIT_PCT:
        warnings.append(f"Geometry alignment is {pct:.1f}%, below {ALIGNMENT_LIMIT_PCT:.0f}%.")
    if len(blast) > BLAST_LIMIT:
        warnings.append(f"Blast radius covers {len(blast)} elements, above the limit of {BLAST_LIMIT}.")

    return {
        "rule_results": rule_results,
        "changed": changed, "added_ids": added, "removed_ids": removed,
        "blast_radius_ids": blast,
        "room_area_deltas": _room_area_deltas(base, curr, {c["id"] for c in changed} | set(removed)),
        "baseline_geometry_alignment_pct": pct,
        "geometry_alignment_by_role": by_role,
        "geometry_alignment_breakdown": drops,
        "geometry_alignment_weights": alignment.weights(),
        **carbon,
        "warnings": warnings,
    }


if __name__ == "__main__":
    import selftest
    selftest.main()
