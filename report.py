"""Design review summary for GET /api/report: failed rules, blast radius, carbon and scope limits.

Standard library only. Built from the same payload as /api/state, so the report and the viewer agree.
"""
from datetime import datetime, timezone

from carbon import FACTORS_FILE, load_factors
from rules import RULES_FILE, load_rules
from state import build_state

MAX_ROWS = 50   # failures listed per rule in Markdown; the JSON format lists them all (up to the scorer cap)


def summary(state):
    """A compact JSON summary of a /api/state payload, without geometry."""
    imp, meta, cov = state["impact"], state.get("metadata") or {}, state.get("coverage")
    rr = imp["rule_results"]
    return {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "project": meta.get("project_name"), "exported_utc": meta.get("timestamp"),
        "baseline": {"slot": state.get("baseline_slot"), "label": state.get("baseline_label"),
                     "saved_utc": state.get("baseline_timestamp")},
        "coverage": cov,
        "rule_results": rr,
        "changes": {"changed_count": len(imp["changed"]), "added_count": len(imp["added_ids"]),
                    "removed_count": len(imp["removed_ids"]), "blast_radius_count": len(imp["blast_radius_ids"])},
        "room_area_deltas": imp["room_area_deltas"],
        "carbon": {"baseline_kg": imp["baseline_carbon_kg"], "current_kg": imp["current_carbon_kg"],
                   "delta_kg": imp["carbon_delta_kg"], "largest_changes": imp["carbon_breakdown"],
                   "audit": imp["carbon_audit"]},
        "baseline_geometry_alignment_pct": imp["baseline_geometry_alignment_pct"],
        "warnings": imp["warnings"],
    }


def _cell(v):
    return "" if v is None else str(v).replace("|", "/").replace("\n", " ")


def _num(v, places=1):
    return "n/a" if v is None else f"{v:,.{places}f}"


def _scope_lines(cov, audit):
    if not cov:
        return ["- No coverage record in this export. Update the Revit add-in and export again."]
    out = [f"- Scope box: {cov.get('scope_box_name') or 'whole model'}",
           f"- Elements exported: {cov.get('exported_count', 0):,} of a {cov.get('element_cap', 0):,} cap"]
    if cov.get("truncated"):
        out.append("- **Warning: the export hit the element cap. This is not a full check of the scope.**")
    links = cov.get("excluded_links") or []
    out.append(f"- Linked models not analysed: {', '.join(links) if links else 'none found'}")
    out.append(f"- Elements skipped for missing geometry: {cov.get('skipped_elements_count', 0)}")
    out.append(f"- Categories checked: {', '.join(cov.get('included_categories') or [])}")
    out.append(f"- Phases found: {', '.join(cov.get('phases_detected') or []) or 'none'}")
    out.append(f"- Carbon factors: {audit['lifecycle_stage']}, source {audit['factor_source']}")
    return out


def _rule_lines(rr):
    out = [f"{rr['failed_count']} failed, {rr['passed_count']} passed, {rr['not_applicable_count']} not applicable "
           f"({rr['failure_count']} element failures, {rr['new_failure_count']} new since the baseline).", "",
           "| Rule | Status | Checked | Skipped | Failed | Reason |", "|---|---|---|---|---|---|"]
    out += [f"| {_cell(r['id'])} | {r['status'].replace('_', ' ')} | {r['checked_count']} | {r['skipped_count']} | "
            f"{r['failed_count']} | {_cell(r['reason'])} |" for r in rr["rules"]]
    for r in (x for x in rr["rules"] if x["status"] == "failed"):
        rows = [f for f in rr["failures"] if f["rule_id"] == r["id"]]
        out += ["", f"### {r['id']}: {r['reason']}", ""]
        for f in rows[:MAX_ROWS]:
            out.append(f"- {_cell(f['element_name'] or f['element_id'])} ({_cell(f['category'])}, {f['element_id']}): "
                       f"{_cell(f['message'])}. Baseline {_cell(f['baseline_value'])}, current "
                       f"{_cell(f['current_value'])}. Status: {f['status_change'].replace('_', ' ')}.")
        if len(rows) > MAX_ROWS:
            out.append(f"- and {len(rows) - MAX_ROWS} more.")
    if rr["rule_errors"]:
        out += ["", "Rule file problems:"] + [f"- {_cell(e)}" for e in rr["rule_errors"]]
    return out


def _carbon_lines(c):
    a = c["audit"]
    out = [f"- Baseline {_num(c['baseline_kg'])} kg, current {_num(c['current_kg'])} kg, "
           f"change {_num(c['delta_kg'])} kg CO2e ({a['lifecycle_stage']})",
           f"- Elements with a carbon figure: {a['measured_element_count']}; without one: "
           f"{a['unmeasured_element_count']} (not counted as zero)",
           f"- Elements left out of the change because only one snapshot has quantities: {a['not_comparable_count']}"]
    if a["unmatched_materials"]:
        out.append("- Materials with no factor: " + ", ".join(
            f"{_cell(m['material_name'])} ({m['element_count']})" for m in a["unmatched_materials"][:10]))
    out += [f"- {_cell(r['name'])} ({r['category']}): {_num(r['delta_kg'])} kg {r['note']}".rstrip()
            for r in c["largest_changes"]]
    return out


def markdown(s):
    """The summary as a Markdown design review."""
    b, ch = s["baseline"], s["changes"]
    slot = f" (slot {b['slot']})" if b["slot"] else ""
    out = [f"# Design review: {_cell(s['project']) or 'Untitled'}", "",
           f"Exported {s['exported_utc'] or 'unknown'}. Compared with {_cell(b['label'])}{slot}, "
           f"saved {b['saved_utc'] or 'unknown'}. Report made {s['generated_utc']}.", "",
           "## Scope and exclusions", ""] + _scope_lines(s["coverage"], s["carbon"]["audit"])
    out += ["", "## Design rules", ""] + _rule_lines(s["rule_results"])
    out += ["", "## Changes and blast radius", "",
            f"- Changed {ch['changed_count']}, added {ch['added_count']}, removed {ch['removed_count']}",
            f"- Elements within two links of a change: {ch['blast_radius_count']}"]
    rooms = s["room_area_deltas"]
    if rooms:
        out += ["", "| Room | Baseline m2 | Current m2 | Change m2 | Moved boundaries |", "|---|---|---|---|---|"]
        out += [f"| {_cell(r['number'])} {_cell(r['name'])} | {_num(r['baseline_area_m2'], 2)} | "
                f"{_num(r['current_area_m2'], 2)} | {_num(r['delta_m2'], 2)} | {len(r['changed_boundary_ids'])} |"
                for r in rooms]
    out += ["", "## Embodied carbon", ""] + _carbon_lines(s["carbon"])
    out += ["", "## Warnings", ""] + ([f"- {_cell(w)}" for w in s["warnings"]] or ["- None"])
    out += ["", f"Geometry alignment with the baseline: {s['baseline_geometry_alignment_pct']}%. This measures "
            "movement only. The design rules above are the decision checks.", ""]
    return "\n".join(out)


def config_status():
    rules, rule_errors = load_rules()
    table, factor_errors = load_factors()
    return {"rules": {"file": RULES_FILE, "loaded_count": len(rules), "errors": rule_errors},
            "carbon_factors": {"file": FACTORS_FILE, "loaded_count": len(table["factors"]), "errors": factor_errors,
                               "source": table["source"], "lifecycle_stage": table["lifecycle_stage"]}}


def review_report(query):
    fmt = query.get("format", ["md"])[0]
    if fmt not in ("md", "json"):
        raise ValueError("format must be md or json.")
    s = summary(build_state(query.get("baseline", [None])[0]))
    return s if fmt == "json" else markdown(s)
