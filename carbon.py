"""Embodied carbon from exported material quantities and the factor table in data/carbon_factors.json.

Per element, first match wins:
  1. carbon_kg set on the element in Revit (an explicit total)
  2. each material's volume (or area) times the first factor whose keyword is in the material name
Elements with no usable quantities are unmeasured: their carbon is None, never a silent 0.
Carbon depends only on materials and quantities, so moving an element gives a delta of exactly 0.
Rooms are spaces, not built elements, so they are not counted.
"""
from datafiles import is_number, load_config

FACTORS_FILE = "carbon_factors.json"
NOT_COUNTED = ("Rooms",)
CARBON_TOL_KG = 0.1
BREAKDOWN_ROWS = 10
MAX_FACTORS, MAX_MATERIALS, MAX_UNMATCHED_ROWS = 500, 50, 50


def load_factors():
    """Return (table, errors). A bad factor is skipped and reported; it never stops scoring."""
    data, error = load_config(FACTORS_FILE)
    table = {"source": None, "lifecycle_stage": None, "factors": []}
    if error:
        return table, [error]
    table["source"] = str(data.get("source") or "unlabelled")
    table["lifecycle_stage"] = str(data.get("lifecycle_stage") or "not stated")
    rows = data.get("factors")
    if not isinstance(rows, list):
        return table, [f"{FACTORS_FILE}: 'factors' must be a list."]
    errors = []
    for i, f in enumerate(rows[:MAX_FACTORS]):
        fid = f.get("id") if isinstance(f, dict) else None
        if not fid:
            errors.append(f"{FACTORS_FILE}: factor {i + 1} needs an id.")
            continue
        kws = [str(k).lower().strip() for k in f.get("keywords") or [] if str(k).strip()]
        m3, m2 = f.get("kgCO2e_per_m3"), f.get("kgCO2e_per_m2")
        m3, m2 = (m3 if is_number(m3) and m3 >= 0 else None), (m2 if is_number(m2) and m2 >= 0 else None)
        if not kws or (m3 is None and m2 is None):
            errors.append(f"{FACTORS_FILE}: factor {fid} needs keywords and a kgCO2e_per_m3 or kgCO2e_per_m2 of 0 or more.")
            continue
        table["factors"].append({"id": str(fid), "keywords": kws, "per_m3": m3, "per_m2": m2})
    return table, errors


def _match(name, factors):
    low = name.lower()
    return next((f for f in factors if any(k in low for k in f["keywords"])), None)


def _set(el, kg, source, rows, unmatched):
    el["carbon_kg_calc"] = None if kg is None else round(kg, 1)
    el["carbon_source"], el["carbon_materials"] = source, rows
    return unmatched


def element_carbon(el, factors):
    """Write carbon_kg_calc, carbon_source and carbon_materials onto el. Return unmatched material names."""
    if el.get("category") in NOT_COUNTED:
        return _set(el, None, "not counted (space)", [], [])
    if is_number(el.get("carbon_kg")):
        return _set(el, float(el["carbon_kg"]), "parameter", [], [])
    mats = el.get("materials")
    if not isinstance(mats, list) or not mats:
        return _set(el, None, "unmeasured", [], [])
    rows, unmatched, total = [], [], 0.0
    for m in (x for x in mats[:MAX_MATERIALS] if isinstance(x, dict)):
        name = str(m.get("material_name") or "Unnamed material")
        vol, area, f = m.get("volume_m3"), m.get("area_m2"), _match(name, factors)
        row = {"material_name": name, "factor_id": f and f["id"], "quantity": None, "unit": None, "factor": None, "kg": None}
        if f and f["per_m3"] is not None and is_number(vol):
            row.update(quantity=vol, unit="m3", factor=f["per_m3"])
        elif f and f["per_m2"] is not None and is_number(area):
            row.update(quantity=area, unit="m2", factor=f["per_m2"])
        else:
            unmatched.append(name if f is None else f"{name} (no {('m3' if f['per_m3'] is not None else 'm2')} quantity)")
            rows.append(row)
            continue
        row["kg"] = round(row["quantity"] * row["factor"], 2)
        total += row["quantity"] * row["factor"]
        rows.append(row)
    if len(unmatched) == len(rows):
        return _set(el, None, "unmatched materials", rows, unmatched)
    return _set(el, total, "materials (partial)" if unmatched else "materials", rows, unmatched)


def _pair_delta(b, c):
    """Carbon change for one element id, or None if it cannot be compared fairly."""
    bk, ck = b and b["carbon_kg_calc"], c and c["carbon_kg_calc"]
    if b and c:
        return None if bk is None or ck is None else ck - bk
    return (ck if c else -bk) if (ck if c else bk) is not None else 0.0


def carbon_report(base, curr):
    """Carbon for both snapshots, the comparable delta and an audit of what could not be measured."""
    table, errors = load_factors()
    unmatched = {}
    for el in base.values():
        element_carbon(el, table["factors"])
    for el in curr.values():
        for name in set(element_carbon(el, table["factors"])):
            unmatched[name] = unmatched.get(name, 0) + 1
    delta, rows, not_comparable = 0.0, [], 0
    for eid in set(base) | set(curr):
        b, c = base.get(eid), curr.get(eid)
        d = _pair_delta(b, c)
        if d is None:
            not_comparable += (b["carbon_kg_calc"] is not None) or (c["carbon_kg_calc"] is not None)
            continue
        delta += d
        if abs(d) > CARBON_TOL_KG:
            el = c or b
            rows.append({"id": eid, "name": el.get("name"), "category": el.get("category"),
                         "baseline_kg": b and b["carbon_kg_calc"], "current_kg": c and c["carbon_kg_calc"],
                         "delta_kg": round(d, 1), "source": el["carbon_source"],
                         "note": "added" if not b else "removed" if not c else ""})
    sources = {}
    for el in curr.values():
        sources[el["carbon_source"]] = sources.get(el["carbon_source"], 0) + 1
    total = lambda els: round(sum(e["carbon_kg_calc"] or 0.0 for e in els), 1)
    audit = {
        "factor_source": table["source"], "lifecycle_stage": table["lifecycle_stage"],
        "factor_count": len(table["factors"]), "factor_errors": errors,
        "measured_element_count": sum(1 for e in curr.values() if e["carbon_kg_calc"] is not None),
        "unmeasured_element_count": sum(1 for e in curr.values()
                                        if e["carbon_kg_calc"] is None and e.get("category") not in NOT_COUNTED),
        "partial_element_count": sources.get("materials (partial)", 0),
        "not_comparable_count": int(not_comparable),
        "unmatched_materials": [{"material_name": k, "element_count": v} for k, v in
                                sorted(unmatched.items(), key=lambda kv: (-kv[1], kv[0]))[:MAX_UNMATCHED_ROWS]],
    }
    return {
        "baseline_carbon_kg": total(base.values()), "current_carbon_kg": total(curr.values()),
        "carbon_delta_kg": round(delta, 1),
        "carbon_breakdown": sorted(rows, key=lambda r: -abs(r["delta_kg"]))[:BREAKDOWN_ROWS],
        "carbon_sources": sources, "carbon_audit": audit,
    }
