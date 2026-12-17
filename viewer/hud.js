// Side panel content: metric tiles, carbon notes, warnings and the geometry alignment breakdown.
const $ = (id) => document.getElementById(id);

const node = (tag, cls, text) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text !== undefined) n.textContent = String(text);
  return n;
};

const badge = (text, kind) => node('div', `badge ${kind}`, text);
const kg = (v) => (Number.isFinite(v) ? v.toLocaleString('en-GB') : 'n/a');

function carbonNote(imp) {
  const a = imp.carbon_audit;
  const lines = [`Baseline ${kg(imp.baseline_carbon_kg)} kg, now ${kg(imp.current_carbon_kg)} kg.`];
  if (a) {
    lines.push(`${a.lifecycle_stage}, factors: ${a.factor_source}.`);
    if (a.unmeasured_element_count) lines.push(`${a.unmeasured_element_count} elements have no carbon figure.`);
    if (a.not_comparable_count) lines.push(`${a.not_comparable_count} left out of the change (quantities in one snapshot only).`);
    const top = (a.unmatched_materials || []).slice(0, 4).map((m) => `${m.material_name} (${m.element_count})`);
    if (top.length) lines.push(`No factor for: ${top.join(', ')}.`);
  }
  return lines.join(' ');
}

/** The disclosure under the Geometry Alignment tile: weights, scores by role and the largest losses. */
function alignmentDetail(imp, onPick) {
  const d = node('details', 'align');
  d.append(node('summary', '', 'How Geometry Alignment is weighted'),
    node('p', 'note', 'Measures movement from the baseline only. It is not a design check: use the rules above for decisions.'));
  const w = imp.geometry_alignment_weights;
  if (w?.roles) {
    const t = node('table', 'mini');
    const head = node('tr');
    ['Role', 'Free (m)', 'Full loss (m)', 'Size loss', 'Score'].forEach((h) => head.append(node('th', '', h)));
    t.append(head);
    for (const [role, v] of Object.entries(w.roles)) {
      const tr = node('tr');
      const score = imp.geometry_alignment_by_role?.[role];
      [role, v.free_shift_m, v.full_loss_shift_m, `${v.full_loss_size_change_pct}%`, score === undefined ? '' : `${score}%`]
        .forEach((c) => tr.append(node('td', '', c)));
      t.append(tr);
    }
    d.append(t, node('p', 'note', `Type change costs ${w.type_change_loss_pct}% of an element's weight. Added elements count at `
      + `${w.added_element_weight_share * 100}% weight. Element weight: ${w.element_weight}.`));
  }
  for (const r of imp.geometry_alignment_breakdown || []) {
    const row = badge(`${r.name || r.category}: ${r.retained_pct}% aligned. ${(r.reasons || []).join('; ')}`, 'drop');
    row.classList.add('clickable');
    row.addEventListener('click', () => onPick(r.id));
    d.append(row);
  }
  return d;
}

/** Fill the metric tiles, warnings and alignment detail. onPick(id) focuses an element. */
export function setMetrics(state, imp, changedCount, onPick) {
  const pct = imp.baseline_geometry_alignment_pct, d = imp.carbon_delta_kg;
  $('m-alignment').textContent = Number.isFinite(pct) ? `${pct.toFixed(1)}%` : 'n/a';
  $('m-changed').textContent = changedCount;
  $('m-blast').textContent = (imp.blast_radius_ids || []).length;
  $('m-carbon').textContent = Number.isFinite(d) ? (d > 0 ? '+' : '') + d.toLocaleString('en-GB') : 'n/a';
  $('carbon-detail').textContent = carbonNote(imp);
  $('align-detail').replaceChildren(alignmentDetail(imp, onPick));
  const was = $('align-detail').dataset.open === '1';
  const det = $('align-detail').querySelector('details');
  det.open = was;
  det.addEventListener('toggle', () => { $('align-detail').dataset.open = det.open ? '1' : '0'; });
  const warnings = Array.isArray(imp.warnings) ? imp.warnings : [];
  $('warnings').replaceChildren(...(warnings.length ? warnings.map((w) => badge(w, 'warn')) : [badge('No warnings', 'ok')]));
  const when = Number.isFinite(state.latest_mtime) ? new Date(state.latest_mtime * 1000).toLocaleString('en-GB') : '?';
  $('meta').textContent = `${state.metadata?.project_name || 'Untitled'} · ${state.metadata?.source || state.latest_source || '?'}`
    + ` · exported ${when}`;
}
