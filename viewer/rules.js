// Design Rules panel: failed rules first, each failure clickable to focus its element in 3D.
// Text only goes in through textContent, so rule files and model names cannot inject markup.
const MAX_ROWS = 25; // failures listed per rule; the exported report lists them all
const STATUS = { failed: 'Failed', passed: 'Passed', not_applicable: 'Not applicable' };
const ORDER = { failed: 0, passed: 1, not_applicable: 2 };

const node = (tag, cls, text) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = String(text);
  return n;
};

/** Map of element id to its failures, for the inspector and the failed-only filter. */
export function failuresById(rr) {
  const map = new Map();
  for (const f of Array.isArray(rr?.failures) ? rr.failures : []) {
    if (!map.has(f.element_id)) map.set(f.element_id, []);
    map.get(f.element_id).push(f);
  }
  return map;
}

function failureRow(f, onPick) {
  const b = node('button', 'rule-fail');
  b.type = 'button';
  b.title = 'Focus this element in 3D';
  const status = f.status_change === 'new' ? 'New' : f.status_change === 'existing' ? 'Existing' : 'No baseline value';
  b.append(node('span', 'rule-el', `${f.element_name || f.element_id} (${f.category || '?'})`),
    node('span', 'rule-msg', `${f.message}.`), node('span', `rule-tag ${f.status_change}`, status));
  b.addEventListener('click', () => onPick(f.element_id));
  return b;
}

function ruleBlock(r, rows, onPick) {
  const d = node('details', `rule ${r.status}`);
  d.open = r.status === 'failed';
  const s = node('summary');
  const counts = r.status === 'failed' ? `${r.failed_count} of ${r.checked_count} fail`
    : r.status === 'passed' ? `${r.checked_count} checked` : 'nothing to check';
  s.append(node('span', `rule-pill ${r.status}`, STATUS[r.status] || r.status), node('span', 'rule-id', r.id),
    node('span', 'rule-count', counts));
  d.append(s, node('div', 'rule-why', `Why this rule exists: ${r.reason}`));
  if (r.skipped_count) d.append(node('div', 'rule-why', `${r.skipped_count} elements could not be checked (missing data).`));
  d.append(...rows.slice(0, MAX_ROWS).map((f) => failureRow(f, onPick)));
  if (rows.length > MAX_ROWS) d.append(node('div', 'rule-why', `and ${rows.length - MAX_ROWS} more in the exported summary.`));
  return d;
}

/** Fill the panel. onPick(id) focuses an element. */
export function renderRules(box, rr, onPick) {
  if (!rr || !Array.isArray(rr.rules)) {
    box.replaceChildren(node('div', 'badge warn', 'No rule results. Check data/rules.json.'));
    return;
  }
  const head = node('div', rr.failed_count ? 'rules-head fail' : 'rules-head pass',
    rr.failed_count ? `${rr.failed_count} of ${rr.rule_count} rules failed, ${rr.new_failure_count} new failures`
      : `All ${rr.passed_count} applicable rules passed`);
  const sub = node('div', 'rule-why', `${rr.passed_count} passed, ${rr.not_applicable_count} not applicable.`);
  const byRule = new Map();
  for (const f of rr.failures || []) {
    if (!byRule.has(f.rule_id)) byRule.set(f.rule_id, []);
    byRule.get(f.rule_id).push(f);
  }
  const blocks = [...rr.rules].sort((a, b) => (ORDER[a.status] ?? 3) - (ORDER[b.status] ?? 3))
    .map((r) => ruleBlock(r, byRule.get(r.id) || [], onPick));
  const errs = (rr.rule_errors || []).map((e) => node('div', 'badge warn', e));
  if (rr.failures_truncated) errs.push(node('div', 'badge warn', 'Only the first failures are listed.'));
  box.replaceChildren(head, sub, ...errs, ...blocks);
}
