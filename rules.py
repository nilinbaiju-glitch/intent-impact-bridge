"""Explicit pass/fail design rules from data/rules.json, checked against the baseline and current snapshot.

A rule fails if any element it covers fails, passes if it tested at least one element and none failed,
and is not applicable if it found nothing it could test. Each failure names the rule, the reason it
exists, the element, and its baseline and current values. A broken rule is reported and skipped.
"""
from alignment import role
from datafiles import is_number, load_config
from rule_checks import CHECKS

RULES_FILE = "rules.json"
MAX_RULES, MAX_FAILURES = 200, 300
FILTER_KEYS = ("category", "role", "family_name", "name_contains", "ids")
NEEDS_VALUE = ("min_door_width_m", "max_shift_m")


def _check_rule(r, seen):
    """Return an error message for a bad rule, or None."""
    if not isinstance(r, dict) or not r.get("id") or r.get("id") in seen:
        return "needs a unique id."
    if r.get("type") not in CHECKS:
        return f"has an unknown type '{r.get('type')}'. Known types: {', '.join(CHECKS)}."
    for key in ("value", "max_drop_pct"):
        if key in r and not (is_number(r[key]) and r[key] >= 0):
            return f"has a {key} that is not a number of 0 or more."
    if r["type"] in NEEDS_VALUE and "value" not in r:
        return "needs a value."
    if r["type"] == "min_room_area_m2" and "value" not in r and "max_drop_pct" not in r:
        return "needs a value, a max_drop_pct, or both."
    applies = r.get("applies_to", {})
    if not isinstance(applies, dict) or any(k not in FILTER_KEYS for k in applies):
        return f"has an applies_to that may only use: {', '.join(FILTER_KEYS)}."
    return None


def load_rules():
    """Return (valid rules, error messages). Never raises."""
    data, error = load_config(RULES_FILE)
    if error:
        return [], [error]
    rows = data.get("rules")
    if not isinstance(rows, list):
        return [], [f"{RULES_FILE}: 'rules' must be a list."]
    rules, errors, seen = [], [], set()
    for i, r in enumerate(rows[:MAX_RULES]):
        problem = _check_rule(r, seen)
        if problem:
            name = r.get("id") if isinstance(r, dict) and r.get("id") else i + 1
            errors.append(f"{RULES_FILE}: rule {name} {problem} It was skipped.")
            continue
        seen.add(r["id"])
        rules.append(r)
    if len(rows) > MAX_RULES:
        errors.append(f"{RULES_FILE}: only the first {MAX_RULES} rules were checked.")
    return rules, errors


def _is(value, wanted):
    return value in wanted if isinstance(wanted, list) else value == wanted


def matches(el, applies):
    """True if el meets every filter in applies_to. A list value means any of these."""
    for key, want in applies.items():
        if key == "category" and not _is(el.get("category"), want):
            return False
        if key == "role" and not _is(role(el), want):
            return False
        if key == "family_name" and not _is(el.get("family_name"), want):
            return False
        if key == "name_contains" and str(want).lower() not in str(el.get("name") or "").lower():
            return False
        if key == "ids" and el.get("id") not in (want if isinstance(want, list) else [want]):
            return False
    return True


def run_rules(base, curr):
    """Run every rule. One rule that errors is reported and does not stop the others."""
    rules, errors = load_rules()
    summary, failures = [], []
    for r in rules:
        applies = r.get("applies_to", {})
        try:
            checked, skipped, fails = CHECKS[r["type"]](r, base, curr, lambda el, a=applies: matches(el, a))
        except (KeyError, TypeError, ValueError) as exc:
            errors.append(f"Rule {r['id']} could not run: {exc}.")
            continue
        status = "failed" if fails else "passed" if checked else "not_applicable"
        reason = str(r.get("reason") or "No reason given in rules.json")
        for f in fails:
            f.update(rule_id=r["id"], rule_type=r["type"], reason=reason)
        failures.extend(fails)
        summary.append({"id": r["id"], "type": r["type"], "reason": reason, "status": status,
                        "checked_count": checked, "skipped_count": skipped, "failed_count": len(fails)})
    failures.sort(key=lambda f: f["status_change"] != "new")   # new failures first, rule order kept
    count = lambda s: sum(1 for x in summary if x["status"] == s)
    return {
        "passed_count": count("passed"), "failed_count": count("failed"),
        "not_applicable_count": count("not_applicable"), "rule_count": len(summary),
        "failure_count": len(failures), "new_failure_count": sum(f["status_change"] == "new" for f in failures),
        "rules": summary, "failures": failures[:MAX_FAILURES], "failures_truncated": len(failures) > MAX_FAILURES,
        "rule_errors": errors,
    }
